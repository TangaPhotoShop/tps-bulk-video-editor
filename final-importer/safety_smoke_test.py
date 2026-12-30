from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from tps_backup.backup_engine import BackupEngine, BackupError, BackupJobSpec, SourcePhoto, sha256_file
from tps_backup.storage import Storage, MANIFEST_DIR


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="tps-safety-") as td:
        root = Path(td)
        card = root / "card" / "DCIM"
        cache = root / "cache"
        backup1 = root / "backup1"
        backup2 = root / "backup2"
        card.mkdir(parents=True)
        cache.mkdir()
        backup1.mkdir()
        backup2.mkdir()

        source = card / "IMG_0123.JPG"
        payload = (b"TPS-SAFETY-TEST-" * 8192) + b"END"
        source.write_bytes(payload)

        storage = Storage(root / "test.db")
        storage.set_setting("safety_cache_path", str(cache))
        storage.set_setting("backup1_path", str(backup1))
        storage.set_setting("backup2_path", str(backup2))
        storage.set_setting("network_concurrency_limit", 2)
        storage.set_setting("dropbox_app_key", "")
        storage.set_setting("dropbox_refresh_token", "")

        engine = BackupEngine(storage)
        engine.eventlog.queue = lambda *args, **kwargs: None
        engine.eventlog.try_send_job = lambda *args, **kwargs: (True, "test")

        spec = BackupJobSpec(
            date_text="2026-10-27",
            photographer="Steve",
            initials="SW",
            event_name="ATV Quad Bikes",
            event_code="ATV",
            event_time="09:00",
            guests=4,
            issue_type="No issues",
            notes="",
            source_path=str(card.parent),
            photos=[
                SourcePhoto(
                    path=str(source),
                    original_name=source.name,
                    number="0123",
                    selected=True,
                    size=source.stat().st_size,
                )
            ],
        )

        manifest = engine.run_normal(spec)
        assert source.exists(), "run_normal must never delete the SD original"
        assert manifest["backups"]["local_cache"]["status"] == "verified"
        assert manifest["backups"]["backup1"]["status"] == "verified"
        assert manifest["backups"]["backup2"]["status"] == "verified"
        assert manifest["machine_id"]

        item = manifest["selected_files"][0]
        cache_file = Path(manifest["backups"]["local_cache"]["path"]) / item["renamed"]
        b1_file = Path(manifest["backups"]["backup1"]["path"]) / item["renamed"]
        b2_file = Path(manifest["backups"]["backup2"]["path"]) / item["renamed"]

        expected = item["sha256"]
        assert sha256_file(cache_file) == expected
        assert sha256_file(b1_file) == expected
        assert sha256_file(b2_file) == expected

        # Even a completely verified import can never remove the card original.
        before = source.read_bytes()
        for attempt in (manifest, {"selected_files": [], "sd_delete_state": "deleting"}):
            try:
                engine.delete_verified_sources(attempt)
            except BackupError as exc:
                assert "disabled" in str(exc)
            else:
                raise AssertionError("Software card deletion must always be disabled")
            assert source.read_bytes() == before
        assert not manifest["sd_deleted"]
        assert not any(x["stage"] == "sd_delete" for x in storage.get_stage_log(manifest["job_id"]))
        assert sha256_file(cache_file) == expected
        assert sha256_file(b1_file) == expected
        assert sha256_file(b2_file) == expected

        try:
            (MANIFEST_DIR / f"{manifest['job_id']}.json").unlink(missing_ok=True)
        except Exception:
            pass

        print("TPS safety smoke test OK: three saved copies verified; source card kept; deletion API blocked")


if __name__ == "__main__":
    main()
