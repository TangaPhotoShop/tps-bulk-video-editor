import sys
import ctypes
from pathlib import Path


def packaged_self_test() -> int:
    """Validate that the compiled EXE actually contains the application package."""
    marker = Path.cwd() / "tps_photo_import_self_test.txt"
    try:
        import tps_backup
        import tps_backup.storage
        import tps_backup.eventlog
        import tps_backup.dropbox_client
        import tps_backup.backup_engine
        import tps_backup.manual_updates
        import tps_backup.suite_components
        import tps_backup.lightroom_bridge
        import tps_backup.test_data
        import tps_backup.reference_sync
        from tps_backup.ui import TPSApp

        required = [
            "on_close",
            "save_admin_settings",
            "admin_connect_dropbox",
            "start_pending_dropbox_sync",
            "admin_add_event",
            "start_thumbnail_generation",
            "apply_thumbnail",
            "auto_sync_eventlog_queue",
            "admin_test_eventlog",
            "confirm_backup_details",
            "auto_check_connections_on_load",
            "apply_startup_connection_results",
            "reset_import_screen",
            "auto_sync_reference_data",
            "schedule_reference_sync",
        ]
        missing = [name for name in required if not hasattr(TPSApp, name)]
        if missing:
            raise RuntimeError(f"Missing UI methods: {missing}")
        marker.write_text(f"OK {getattr(tps_backup, '__version__', 'unknown')}", encoding="utf-8")
        return 0
    except Exception as exc:
        marker.write_text(f"FAILED: {type(exc).__name__}: {exc}", encoding="utf-8")
        return 17


if __name__ == "__main__":
    if "--apply-update-test" in sys.argv:
        from tps_backup.manual_updates import apply_job
        job=sys.argv[sys.argv.index("--apply-update-test")+1]
        raise SystemExit(0 if apply_job(job,restart=False) else 19)
    if "--updater-self-test" in sys.argv:
        from tps_backup.update_self_test import start_executable_update_test
        start_executable_update_test()
        raise SystemExit(0)
    if "--apply-update" in sys.argv:
        from tps_backup.manual_updates import apply_job, notify_apply_failure
        job=sys.argv[sys.argv.index("--apply-update")+1]
        ok=apply_job(job)
        if not ok:notify_apply_failure(job)
        raise SystemExit(0 if ok else 19)

    if "--self-test" in sys.argv:
        raise SystemExit(packaged_self_test())
    if "--ui-self-test" in sys.argv:
        from tps_backup.ui import TPSApp
        app = TPSApp()
        app.withdraw()
        app.update_idletasks()
        assert hasattr(app, "lrc_finished_var") and hasattr(app, "retry_lightroom_handoffs")
        assert "LRCTest1" in str(app.storage.db_path)
        assert not app.delete_var.get()
        assert hasattr(app, "suite_update_button") and "suite" in app.pages
        from tps_backup.suite_components import payload_root
        assert (payload_root()/"lightroom-plugin.zip").is_file()
        assert (payload_root()/"memories-test.zip").is_file()
        from tps_backup.setup_wizard import SetupWizard
        wizard=SetupWizard(app)
        for step in range(5):wizard.show(step)
        wizard.destroy()
        app.destroy()
        Path("tps_ui_self_test.txt").write_text("OK isolated Lightroom test UI", encoding="utf-8")
        raise SystemExit(0)


    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "TangaloomaPhotoShop.TPSPhotoImportBackup.LRC_TEST1"
            )
        except Exception:
            pass

    from tps_backup.ui import TPSApp

    app = TPSApp()
    app.mainloop()
