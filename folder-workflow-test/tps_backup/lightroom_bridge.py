"""Opt-in, file-only Lightroom handoff. Never changes photograph names or bytes."""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path

READY_NAME = "TPS-LRC-READY.tsv"
CONNECTION_NAME = "TPS-LRC-CONNECTION.tsv"


def _field(value: object) -> str:
    value = str(value)
    if not value or any(c in value for c in "\t\r\n\0"):
        raise ValueError("Invalid Lightroom handoff field")
    return value


def _inside(a: Path, b: Path) -> bool:
    return a == b or a in b.parents or b in a.parents


def validate_finished_root(storage, raw: str) -> Path:
    if not raw.strip() or not Path(raw).is_absolute():
        raise ValueError("Choose an absolute finished-photo folder")
    finished = Path(raw).resolve(strict=True)
    if not finished.is_dir() or finished.is_symlink():
        raise ValueError("The finished-photo folder must already exist")
    for key in ("backup1_path", "backup2_path", "safety_cache_path", "emergency_path"):
        protected = str(storage.get_setting(key, "") or "").strip()
        if protected and _inside(Path(protected).resolve(), finished):
            raise ValueError("Finished photographs must be separate from every original/backup folder")
    return finished


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".tps-lrc-", suffix=".partial", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def write_connection(storage) -> Path:
    finished = validate_finished_root(storage, str(storage.get_setting("lightroom_finished_root", "") or ""))
    original = Path(str(storage.get_setting("backup1_path", "") or ""))
    if not original.is_absolute() or not original.is_dir():
        raise ValueError("Configure an existing Backup 1 folder first")
    lines = ["TPS-LRC-CONNECTION-1", "ORIGINALS\t" + _field(original.absolute()), "FINISHED\t" + _field(finished)]
    for key in ("safety_cache_path", "backup1_path", "backup2_path", "emergency_path"):
        value = str(storage.get_setting(key, "") or "").strip()
        if value:
            lines.append("PROTECTED\t" + _field(Path(value).absolute()))
            if Path(value).resolve() != Path(value).absolute():
                lines.append("PROTECTED\t" + _field(Path(value).resolve()))
    lines.append("END")
    path = original / CONNECTION_NAME
    if path.is_symlink():
        raise ValueError("Connection marker cannot be a link")
    _atomic_write(path, "\n".join(lines) + "\n")
    return path


def publish_verified_event(manifest: dict) -> Path:
    """Called under the engine's event locks, only after its final three-copy gate."""
    if manifest.get("status") != "verified_safety_plus_2_network_dropbox_pending":
        raise ValueError("Lightroom waits for the complete three-copy verification")
    event = _field(manifest.get("folder_name", ""))
    if not re.fullmatch(r"[A-Za-z0-9-]+", event):
        raise ValueError("Unsafe event folder name")
    job = _field(manifest.get("job_id", ""))
    if not re.fullmatch(r"TPSIMP-[A-Za-z0-9-]+", job):
        raise ValueError("Unrecognised TPS import job")
    files = manifest.get("selected_files", [])
    if not 1 <= len(files) <= 9999:
        raise ValueError("Lightroom requires 1–9999 selected JPEGs")
    lines = ["TPS-IMPORT-LRC-1", "EVENT\t" + event, "JOB\t" + job,
             "CREATED\t" + _field(manifest["created_at"]), "COUNT\t" + str(len(files)), "SOURCE\t" + _field(Path(manifest["source_path"]).absolute())]
    seen = set()
    for item in files:
        name = _field(item["renamed"])
        if (Path(name).name != name or "\\" in name or ":" in name or
                not re.fullmatch(re.escape(event) + r"-\d+(?:-\d+)?\.[Jj][Pp][Ee]?[Gg]", name)
                or name.lower() in seen):
            raise ValueError("Invalid or duplicate TPS photograph name")
        seen.add(name.lower())
        size, sha = item["size"], item["sha256"]
        if not isinstance(size, int) or size < 1 or not re.fullmatch(r"[a-f0-9]{64}", sha):
            raise ValueError("Invalid verified photograph record")
        lines.append(f"FILE\t{name}\t{size}\t{sha}")
    # Validate actual bytes again at the handoff boundary. Lightroom never consumes
    # the cache or SD; it adds the verified Backup 1 files by reference.
    paths = []
    for key in ("local_cache", "backup1", "backup2"):
        info = manifest["backups"].get(key, {})
        if info.get("status") != "verified":
            raise ValueError(f"Lightroom blocked: {key} not verified")
        folder = Path(info.get("path", ""))
        if not folder.is_absolute() or not folder.is_dir() or folder.is_symlink():
            raise ValueError(f"Lightroom blocked: {key} unavailable")
        actual = {p.name.lower() for p in folder.iterdir() if p.suffix.lower() in {".jpg", ".jpeg"}}
        if actual != seen or any(p.name.lower().endswith(".tpspartial") for p in folder.iterdir()):
            raise ValueError(f"Lightroom blocked: {key} incomplete or unexpected JPEGs")
        for item in files:
            file = folder / item["renamed"]
            if file.is_symlink() or not file.is_file() or file.stat().st_size != item["size"]:
                raise ValueError(f"Lightroom blocked: {key} file missing or size mismatch")
            h = hashlib.sha256()
            with file.open("rb") as stream:
                for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                    h.update(chunk)
            if h.hexdigest() != item["sha256"]:
                raise ValueError(f"Lightroom blocked: {key} SHA-256 mismatch")
        paths.append(folder)
    if len({p.resolve() for p in paths}) != 3:
        raise ValueError("Lightroom blocked: three distinct verified copy folders required")
    lines.append("END\t" + str(len(files)))
    text = "\n".join(lines) + "\n"
    marker = paths[1] / READY_NAME
    if marker.is_symlink():
        raise ValueError("Ready marker cannot be a link")
    if marker.exists():
        if marker.read_text(encoding="utf-8") == text:
            return marker
        raise ValueError("A different Lightroom handoff already owns this event; no overwrite")
    _atomic_write(marker, text)
    return marker
