from __future__ import annotations

import hashlib
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Callable, Any

try:
    import dropbox
    from dropbox.common import PathRoot
    from dropbox.files import FileMetadata, FolderMetadata, WriteMode, UploadSessionCursor, CommitInfo
    from dropbox.oauth import DropboxOAuth2FlowNoRedirect
    from dropbox.exceptions import ApiError
except Exception:  # pragma: no cover - build/runtime dependency guard
    dropbox = None
    PathRoot = None
    FileMetadata = FolderMetadata = WriteMode = None
    DropboxOAuth2FlowNoRedirect = None
    ApiError = Exception

from .storage import Storage

DROPBOX_DESTINATION = "/TPS/TOUR PHOTO BACKUPS/From TEMP CLOUD FOLDER"
DROPBOX_BLOCK = 4 * 1024 * 1024
UPLOAD_CHUNK = 8 * 1024 * 1024
SIMPLE_UPLOAD_LIMIT = 8 * 1024 * 1024


class DropboxBackupError(RuntimeError):
    pass


class DropboxUploadPaused(DropboxBackupError):
    """Normal user-requested pause; the remaining files stay queued for a later launch."""
    pass


def dropbox_content_hash(path: Path) -> str:
    """Dropbox content hash: SHA-256 of concatenated 4 MiB block SHA-256 digests."""
    overall = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            block = f.read(DROPBOX_BLOCK)
            if not block:
                break
            overall.update(hashlib.sha256(block).digest())
    return overall.hexdigest()


class DropboxBackupClient:
    def __init__(self, storage: Storage):
        self.storage = storage
        self._oauth_flow = None

    @property
    def destination(self) -> str:
        return DROPBOX_DESTINATION

    def configured(self) -> bool:
        return bool(self.storage.get_setting("dropbox_app_key", "").strip() and self.storage.get_setting("dropbox_refresh_token", "").strip())

    def connection_label(self) -> str:
        if not self.configured():
            return "Not connected"
        name = self.storage.get_setting("dropbox_account_name", "")
        email = self.storage.get_setting("dropbox_account_email", "")
        if name and email:
            return f"Connected • {name} ({email})"
        return "Connected"

    def start_oauth(self, app_key: str) -> str:
        if dropbox is None or DropboxOAuth2FlowNoRedirect is None:
            raise DropboxBackupError("Dropbox support is not installed in this build")
        app_key = (app_key or "").strip()
        if not app_key:
            raise DropboxBackupError("Enter the Dropbox App key first")
        self._oauth_flow = DropboxOAuth2FlowNoRedirect(
            app_key,
            token_access_type="offline",
            scope=["account_info.read", "files.metadata.read", "files.content.write"],
            use_pkce=True,
            timeout=120,
        )
        url = self._oauth_flow.start()
        webbrowser.open(url, new=2)
        return url

    def finish_oauth(self, code: str, app_key: str) -> tuple[str, str]:
        if not self._oauth_flow:
            raise DropboxBackupError("Start the Dropbox connection first")
        code = (code or "").strip()
        if not code:
            raise DropboxBackupError("No Dropbox authorization code was entered")
        try:
            result = self._oauth_flow.finish(code)
        finally:
            self._oauth_flow = None
        if not result.refresh_token:
            raise DropboxBackupError("Dropbox did not return an offline refresh token")
        self.storage.set_setting("dropbox_app_key", app_key.strip())
        self.storage.set_setting("dropbox_refresh_token", result.refresh_token)
        dbx = dropbox.Dropbox(
            oauth2_access_token=result.access_token,
            user_agent="TPSPhotoImportBackup/1.1.0",
            timeout=120,
        )
        acct = dbx.users_get_current_account()
        self.storage.set_setting("dropbox_account_name", acct.name.display_name)
        self.storage.set_setting("dropbox_account_email", acct.email)
        self.storage.set_setting("dropbox_root_namespace_id", acct.root_info.root_namespace_id)
        self._rooted_client(dbx=dbx, account=acct)  # validates path-root support
        return acct.name.display_name, acct.email

    def disconnect(self) -> None:
        for key, value in (
            ("dropbox_refresh_token", ""),
            ("dropbox_account_name", ""),
            ("dropbox_account_email", ""),
            ("dropbox_root_namespace_id", ""),
        ):
            self.storage.set_setting(key, value)

    def _client(self):
        if dropbox is None:
            raise DropboxBackupError("Dropbox support is not installed in this build")
        app_key = self.storage.get_setting("dropbox_app_key", "").strip()
        refresh = self.storage.get_setting("dropbox_refresh_token", "").strip()
        if not app_key or not refresh:
            raise DropboxBackupError("Dropbox is not connected")
        dbx = dropbox.Dropbox(
            oauth2_refresh_token=refresh,
            app_key=app_key,
            user_agent="TPSPhotoImportBackup/1.1.0",
            timeout=180,
            max_retries_on_error=4,
            max_retries_on_rate_limit=5,
            auto_content_hash=True,
        )
        acct = dbx.users_get_current_account()
        # Save these again in case the team/account root changed.
        self.storage.set_setting("dropbox_account_name", acct.name.display_name)
        self.storage.set_setting("dropbox_account_email", acct.email)
        self.storage.set_setting("dropbox_root_namespace_id", acct.root_info.root_namespace_id)
        return self._rooted_client(dbx=dbx, account=acct), acct

    def _rooted_client(self, dbx, account):
        root_id = account.root_info.root_namespace_id
        return dbx.with_path_root(PathRoot.root(root_id))

    def test_connection(self) -> tuple[bool, str]:
        try:
            dbx, acct = self._client()
            meta = dbx.files_get_metadata(DROPBOX_DESTINATION)
            if not isinstance(meta, FolderMetadata):
                return False, "Configured Dropbox destination is not a folder"
            return True, f"Connected as {acct.name.display_name} • destination accessible"
        except Exception as exc:
            return False, str(exc)

    def _remote_metadata(self, dbx, path: str):
        try:
            return dbx.files_get_metadata(path)
        except ApiError as exc:
            # Dropbox path/not_found errors are normal when a file/folder is not uploaded yet.
            try:
                err = exc.error
                if hasattr(err, "is_path") and err.is_path():
                    lookup = err.get_path()
                    if hasattr(lookup, "is_not_found") and lookup.is_not_found():
                        return None
            except Exception:
                pass
            # String fallback keeps compatibility across SDK minor versions.
            if "not_found" in str(exc).lower():
                return None
            raise

    def _ensure_event_folder(self, dbx, remote_folder: str) -> None:
        root_meta = self._remote_metadata(dbx, DROPBOX_DESTINATION)
        if root_meta is None:
            raise DropboxBackupError(
                f"Dropbox destination does not exist or is not accessible: {DROPBOX_DESTINATION}. "
                "The Dropbox app must use Full Dropbox access."
            )
        if not isinstance(root_meta, FolderMetadata):
            raise DropboxBackupError("Dropbox destination is not a folder")
        meta = self._remote_metadata(dbx, remote_folder)
        if meta is None:
            dbx.files_create_folder_v2(remote_folder, autorename=False)
        elif not isinstance(meta, FolderMetadata):
            raise DropboxBackupError(f"Dropbox event path is not a folder: {remote_folder}")

    def upload_job(
        self,
        job_id: str,
        progress: Callable[[int, int, str], None] | None = None,
        stop_event: Any | None = None,
    ) -> dict[str, Any]:
        manifest = self.storage.load_manifest(job_id)
        if not manifest:
            raise DropboxBackupError("Backup manifest not found")
        backups = manifest.get("backups", {})
        b1 = backups.get("backup1", {})
        b2 = backups.get("backup2", {})
        if b1.get("status") != "verified" or b2.get("status") != "verified":
            raise DropboxBackupError("Dropbox upload requires both network backups to be verified first")

        # Prefer the verified local safety cache so cloud upload does not add read
        # pressure to the shared network storage while other TPS PCs are importing.
        cache = backups.get("local_cache", {})
        has_safety_cache = cache.get("status") == "verified" and Path(cache.get("path", "")).exists()
        protected_status = "verified_safety_plus_2_network" if has_safety_cache else "verified_2_of_2"
        if has_safety_cache:
            source_folder = Path(cache.get("path", ""))
            cloud_source = "local_safety_cache"
        else:
            source_folder = Path(b1.get("path", ""))
            cloud_source = "backup1_fallback"
        if not source_folder.exists():
            raise DropboxBackupError("No verified source is reachable for Dropbox upload")

        dbx, _ = self._client()
        remote_folder = f"{DROPBOX_DESTINATION}/{manifest['folder_name']}"
        self._ensure_event_folder(dbx, remote_folder)
        cloud = backups.setdefault("dropbox", {"path": remote_folder, "status": "pending", "uploaded": []})
        cloud["path"] = remote_folder
        cloud["status"] = "uploading"
        cloud["source"] = cloud_source
        uploaded = set(cloud.get("uploaded", []))
        self._save_cloud_state(manifest)

        files = manifest.get("selected_files", [])
        total = len(files)
        for idx, item in enumerate(files, start=1):
            if stop_event is not None and stop_event.is_set():
                cloud["status"] = "pending"
                cloud["paused_at"] = datetime.now().isoformat()
                cloud["pause_reason"] = "Application closed before Dropbox upload completed"
                manifest["status"] = f"{protected_status}_dropbox_pending"
                self._save_cloud_state(manifest)
                raise DropboxUploadPaused("Dropbox upload paused and queued for next launch")

            if progress:
                progress(idx - 1, total, item["renamed"] + " — checking original")
            local_path = source_folder / item["renamed"]
            if not local_path.exists() or local_path.stat().st_size != item["size"]:
                raise DropboxBackupError(f"Verified local source missing or wrong size: {item['renamed']}")
            with local_path.open("rb") as verified_source:
                if hashlib.file_digest(verified_source, "sha256").hexdigest() != item["sha256"]:
                    raise DropboxBackupError(f"Local original changed since verification: {item['renamed']}")
            dbx_hash = dropbox_content_hash(local_path)
            remote_path = f"{remote_folder}/{item['renamed']}"
            meta = self._remote_metadata(dbx, remote_path)
            if isinstance(meta, FileMetadata) and meta.size == item["size"] and meta.content_hash == dbx_hash:
                uploaded.add(item["renamed"])
            else:
                meta = self._upload_file(dbx, local_path, remote_path, item, dbx_hash, manifest, stop_event,
                    (lambda sent: progress(idx - 1, total, f"{item['renamed']} — {sent * 100 // max(1, item['size'])}%")) if progress else None)
                if not isinstance(meta, FileMetadata) or meta.size != item["size"] or meta.content_hash != dbx_hash:
                    raise DropboxBackupError(f"Dropbox verification failed: {item['renamed']}")
                uploaded.add(item["renamed"])
            cloud.setdefault("sessions", {}).pop(item["renamed"], None)
            cloud["uploaded"] = sorted(uploaded)
            self._save_cloud_state(manifest)
            if progress:
                progress(idx, total, item["renamed"])

            if stop_event is not None and stop_event.is_set():
                cloud["status"] = "pending"
                cloud["paused_at"] = datetime.now().isoformat()
                cloud["pause_reason"] = "Application closed before Dropbox upload completed"
                manifest["status"] = f"{protected_status}_dropbox_pending"
                self._save_cloud_state(manifest)
                raise DropboxUploadPaused("Dropbox upload paused and queued for next launch")

        cloud["status"] = "verified"
        cloud["verified_at"] = datetime.now().isoformat()
        manifest["status"] = f"{protected_status}_dropbox_verified"
        self._save_cloud_state(manifest)
        return manifest

    def verify_cloud_originals(self, manifest):
        """Fresh server-side proof required before optional saved-folder expiry."""
        dbx, _ = self._client()
        original = Path(manifest["backups"]["backup1"]["path"])
        old = manifest["backups"]["dropbox"].get("retention_proof", {})
        proof = {}
        for item in manifest["selected_files"]:
            name = item["renamed"]
            local = original / name
            if local.is_file():
                with local.open("rb") as handle:
                    if hashlib.file_digest(handle, "sha256").hexdigest() != item["sha256"]:
                        raise DropboxBackupError("Original changed; automatic expiry blocked: " + name)
                expected = dropbox_content_hash(local)
            else:
                expected = old.get(name)
                if not expected:
                    raise DropboxBackupError("No independent original proof; automatic expiry blocked")
            remote = f"{DROPBOX_DESTINATION}/{manifest['folder_name']}/{name}"
            meta = self._remote_metadata(dbx, remote)
            if not isinstance(meta, FileMetadata) or meta.size != item["size"] or meta.content_hash != expected:
                raise DropboxBackupError("Dropbox original unavailable or changed; automatic expiry blocked: " + name)
            proof[name] = expected
        return proof

    def _upload_file(self, dbx, local_path, remote_path, item, content_hash, manifest, stop_event=None, chunk_progress=None):
        """Bounded-memory uploads, with a durable cursor after each video chunk."""
        if item["size"] <= SIMPLE_UPLOAD_LIMIT:
            with local_path.open("rb") as handle:
                payload = handle.read(SIMPLE_UPLOAD_LIMIT + 1)
            if len(payload) != item["size"]:
                raise DropboxBackupError("Upload source changed size")
            return dbx.files_upload(payload, remote_path, mode=WriteMode.overwrite,
                                    autorename=False, mute=True, strict_conflict=False)
        sessions = manifest["backups"]["dropbox"].setdefault("sessions", {})
        key = item["renamed"]
        state = sessions.get(key)
        if state and (state.get("content_hash") != content_hash or state.get("size") != item["size"]):
            state = None
        failures = 0
        with local_path.open("rb") as handle:
            while True:
                if stop_event is not None and stop_event.is_set():
                    self.pause_job(manifest["job_id"], "Video upload paused; progress saved for next launch")
                    raise DropboxUploadPaused("Video upload paused and queued for next launch")
                if state is None:
                    handle.seek(0)
                    chunk = handle.read(UPLOAD_CHUNK)
                    started = dbx.files_upload_session_start(chunk, close=False)
                    state = {"session_id": started.session_id, "offset": len(chunk),
                             "size": item["size"], "content_hash": content_hash}
                    sessions[key] = state
                    self._save_cloud_state(manifest)
                    if chunk_progress: chunk_progress(state["offset"])
                    continue
                offset = int(state["offset"])
                if not 0 <= offset <= item["size"]:
                    raise DropboxBackupError("Invalid saved video upload offset")
                handle.seek(offset)
                chunk = handle.read(min(UPLOAD_CHUNK, item["size"] - offset))
                if len(chunk) != min(UPLOAD_CHUNK, item["size"] - offset):
                    raise DropboxBackupError("Upload source changed during video upload")
                cursor = UploadSessionCursor(session_id=state["session_id"], offset=offset)
                try:
                    if offset + len(chunk) == item["size"]:
                        commit = CommitInfo(path=remote_path, mode=WriteMode.overwrite,
                                            autorename=False, mute=True, strict_conflict=False)
                        return dbx.files_upload_session_finish(chunk, cursor, commit)
                    dbx.files_upload_session_append_v2(chunk, cursor)
                    state["offset"] = offset + len(chunk)
                    self._save_cloud_state(manifest)
                    if chunk_progress: chunk_progress(state["offset"])
                except ApiError as exc:
                    failures += 1
                    if failures > 3:
                        raise
                    error = exc.error
                    if hasattr(error, "is_lookup_failed") and error.is_lookup_failed():
                        error = error.get_lookup_failed()
                    if hasattr(error, "is_incorrect_offset") and error.is_incorrect_offset():
                        # Previous request may have arrived even if its reply was lost.
                        state["offset"] = error.get_incorrect_offset().correct_offset
                        self._save_cloud_state(manifest)
                        continue
                    if ((hasattr(error, "is_not_found") and error.is_not_found()) or
                            (hasattr(error, "is_closed") and error.is_closed())):
                        # Expired sessions restart safely; completed remote files are
                        # checked by content hash before this method is called.
                        sessions.pop(key, None)
                        state = None
                        self._save_cloud_state(manifest)
                        continue
                    raise

    def _save_cloud_state(self, manifest: dict[str, Any], error: str | None = None) -> None:
        job_id = manifest["job_id"]
        self.storage.save_manifest(job_id, manifest)
        row = self.storage.get_job(job_id)
        if row:
            cloud = manifest.get("backups", {}).get("dropbox", {})
            row["backup3_status"] = cloud.get("status", "pending")
            row["status"] = manifest.get("status", row["status"])
            row["updated_at"] = datetime.now().isoformat()
            row["error_message"] = error
            self.storage.upsert_job(row)
        for key in ("backup1", "backup2"):
            info = manifest.get("backups", {}).get(key, {})
            folder = Path(info.get("path", ""))
            if info.get("status") == "verified" and folder.exists():
                try:
                    tmp = folder / "TPS-IMPORT-MANIFEST.json.tmp"
                    final = folder / "TPS-IMPORT-MANIFEST.json"
                    import json
                    tmp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
                    tmp.replace(final)
                except Exception:
                    pass

    def pause_job(self, job_id: str, reason: str = "Application closed") -> None:
        """Persist an in-progress cloud job as pending without treating it as a failure."""
        manifest = self.storage.load_manifest(job_id)
        if not manifest:
            return
        backups = manifest.setdefault("backups", {})
        cache = backups.get("local_cache", {})
        protected_status = "verified_safety_plus_2_network" if cache.get("status") == "verified" else "verified_2_of_2"
        cloud = backups.setdefault("dropbox", {"path": "", "status": "pending", "uploaded": []})
        if cloud.get("status") == "verified":
            return
        cloud["status"] = "pending"
        cloud["paused_at"] = datetime.now().isoformat()
        cloud["pause_reason"] = reason
        manifest["status"] = f"{protected_status}_dropbox_pending"
        self._save_cloud_state(manifest)

    def mark_error(self, job_id: str, error: str) -> None:
        manifest = self.storage.load_manifest(job_id)
        if not manifest:
            return
        backups = manifest.setdefault("backups", {})
        cache = backups.get("local_cache", {})
        protected_status = "verified_safety_plus_2_network" if cache.get("status") == "verified" else "verified_2_of_2"
        cloud = backups.setdefault("dropbox", {"path": "", "status": "pending", "uploaded": []})
        cloud["status"] = "pending"
        cloud["last_error"] = error
        manifest["status"] = f"{protected_status}_dropbox_pending"
        self._save_cloud_state(manifest, error)

    def pending_jobs(self, limit: int = 100) -> list[str]:
        pending = []
        for row in self.storage.list_jobs(limit=limit):
            if row.get("primary_status") == "verified" and row.get("backup2_status") == "verified" and row.get("backup3_status") != "verified":
                pending.append(row["id"])
        return pending