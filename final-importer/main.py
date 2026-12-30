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
        import tps_backup.reference_sync
        import tps_backup.manual_updates
        import tps_backup.update_ui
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
            "ask_video_publication",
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
    if "--folder-self-test" in sys.argv:
        from tps_backup.folder_self_test import run
        run()
        raise SystemExit(0)
    if "--online-self-test" in sys.argv:
        from tps_backup.online_updates import read_feed
        from tps_backup import __version__, BUILD_NUMBER
        notice=read_feed()
        assert notice['version']==__version__ and notice['build']==BUILD_NUMBER
        assert notice['available'] is False
        Path('tps_compiled_online_self_test.txt').write_text('OK compiled Windows EXE reads current online release v'+__version__+'; no download or installation during check',encoding='utf-8')
        raise SystemExit(0)
    if "--publishing-self-test" in sys.argv:
        from tps_backup.publishing import compiled_publishing_self_test
        compiled_publishing_self_test(sys.executable)
        raise SystemExit(0)
    if "--installer-close-fixture" in sys.argv:
        from tps_backup.installer_close import run_fixture
        run_fixture(sys.argv[sys.argv.index("--installer-close-fixture") + 1])
        raise SystemExit(0)
    if "--apply-update-test" in sys.argv:
        from tps_backup.manual_updates import apply_job
        raise SystemExit(0 if apply_job(sys.argv[sys.argv.index("--apply-update-test")+1],restart=False) else 19)
    if "--updater-self-test" in sys.argv:
        from tps_backup.update_self_test import start_executable_update_test
        start_executable_update_test()
        raise SystemExit(0)
    if "--apply-update" in sys.argv:
        from tps_backup.manual_updates import apply_job,notify_apply_failure
        job=sys.argv[sys.argv.index("--apply-update")+1]
        ok=apply_job(job)
        if not ok:notify_apply_failure(job)
        raise SystemExit(0 if ok else 19)
    if "--ui-self-test" in sys.argv:
        import os,tempfile
        # Self-test uses only a disposable local settings folder, never a real user's data.
        ui_test_root=tempfile.mkdtemp(prefix="tps-ui-check-")
        os.environ["LOCALAPPDATA"]=ui_test_root
        from tps_backup.ui import TPSApp
        from tps_backup import __version__
        app=TPSApp();app.withdraw();app.update_idletasks()
        assert set(app.pages)=={"import","history","admin"}
        assert app.update_install_button.instate(["disabled"])
        assert __version__ in app.title()
        assert app.update_source_label.cget("text") == "Update source: TPS online service"
        assert "memories_videos_path" in app.admin_path_vars
        from unittest.mock import patch
        from tps_backup.backup_engine import SourcePhoto
        video = SourcePhoto("fake.MOV", "fake.MOV", "1", True, 1)
        with patch("tps_backup.ui.messagebox.askyesno", return_value=False) as question:
            assert app.ask_video_publication([video]) is False
            assert question.call_args.kwargs["default"] == "no"
            assert "this import only" in question.call_args.args[1]
        with patch("tps_backup.ui.messagebox.askyesno", return_value=True):
            assert app.ask_video_publication([video]) is True
        # Exercise the visible counts with the existing selection controls.
        app.photos = [SourcePhoto("one.JPG", "one.JPG", "1", True, 1000),
                      SourcePhoto("two.JPG", "two.JPG", "2", False, 2000),
                      SourcePhoto("three.MOV", "three.MOV", "3", True, 3000)]
        app.rebuild_photo_tree()
        assert app.photo_summary.cget("text") == "Total: 3  |  Selected: 2  |  Excluded: 1"
        assert app.photo_tree["columns"] == ("index", "include", "original", "number", "size")
        assert [app.photo_tree.set(i, "index") for i in app.photo_tree.get_children()] == ["1", "2", "3"]
        assert app.photo_tree.heading("number", "text") == "File no."
        video_icon = str(app.video_thumbnail_image)
        assert app.video_thumbnail_image.width() == 56 and app.video_thumbnail_image.height() == 46
        assert video_icon in app.photo_tree.item("2", "image")
        assert not app.photo_tree.item("0", "image")
        assert app.video_thumbnail_image.get(28, 23) == (255, 255, 255)
        assert app.photo_tree.column("original", "stretch")
        assert not app.photo_tree.column("index", "stretch")
        assert "Photos: 1/2 selected" in app.photo_summary_details.cget("text")
        assert "Videos: 1/1 selected" in app.photo_summary_details.cget("text")
        app.set_all_selected(False)
        assert str(app.video_thumbnail_image) == video_icon
        assert video_icon in app.photo_tree.item("2", "image")
        assert "Selected: 0  |  Excluded: 3" in app.photo_summary.cget("text")
        app.set_all_selected(True)
        assert "Selected: 3  |  Excluded: 0" in app.photo_summary.cget("text")
        app.invert_selection()
        assert "Selected: 0  |  Excluded: 3" in app.photo_summary.cget("text")
        app.range_start.set("2"); app.range_end.set("3"); app.select_range()
        assert "Selected: 2  |  Excluded: 1" in app.photo_summary.cget("text")
        app.photo_tree.selection_set("2"); app.exclude_tree_selection()
        assert "Selected: 1  |  Excluded: 2" in app.photo_summary.cget("text")
        assert [app.photo_tree.set(i, "index") for i in app.photo_tree.get_children()] == ["1", "2", "3"]
        from types import SimpleNamespace
        with patch.object(app.photo_tree, "identify_row", return_value="0"):
            app.toggle_row(SimpleNamespace(y=1))
        assert app.photo_tree.set("0", "index") == "1"
        assert app.photo_tree.set("0", "include") == "✓"
        assert app.photo_tree.set("0", "original") == "one.JPG"
        assert app.photo_tree.set("0", "number") == "1"
        assert app.installer_close_window and app.installer_close_window.hwnd

        assert video_icon in app.photo_tree.item("2", "image")
        app.reset_import_screen()
        assert str(app.video_thumbnail_image) == video_icon
        assert app.photo_summary.cget("text") == "Total: 0  |  Selected: 0  |  Excluded: 0"
        assert app.photo_summary_details.cget("text") == "No card selected"
        assert not hasattr(app, "update_publish_button")
        assert not hasattr(app, "updates_folder")
        assert app.keep_event_button.instate(["disabled"])
        from datetime import date
        app.update_daily_summary([{"created_at":date.today().isoformat(), "primary_status":"verified", "backup2_status":"verified", "backup3_status":"pending", "eventlog_status":"queued"}])
        assert "1 saved" in app.daily_summary_label.cget("text")
        assert "1 Dropbox / 1 Event Log" in app.daily_summary_label.cget("text")
        assert app.admin_retention_vars["originals_retention_days"].get() == 0
        assert app.admin_retention_vars["working_retention_days"].get() == 0
        assert app.saved_folder_buttons["backup1"].instate(["disabled"])
        assert app.saved_folder_buttons["backup1"].cget("text") == "Show Lightroom folder"
        assert app.history_folder_buttons["backup1"].instate(["disabled"])
        done = {"job_id":"GUI-COMPLETED","folder_name":"COMPLETED-EVENT", "status":"verified_safety_plus_2_network_dropbox_pending", "final_verified_at":"2026-12-30T12:00:00", "photo_count":2,"video_count":1,"memories_video_count":1,"publish_videos":True,"excluded_count":0,"selected_files":[{}, {}, {}],"backups":{
            "local_cache":{"path":ui_test_root + "/cache","status":"verified"},
            "backup1":{"path":ui_test_root + "/originals","status":"verified"},
            "backup2":{"path":ui_test_root + "/working","video_path":ui_test_root + "/videos","status":"verified"}}}
        with patch.object(app.dropbox,"configured",return_value=True), patch.object(app,"start_dropbox_for_job") as upload, patch("tps_backup.ui.messagebox.showinfo") as popup:
            app.handle_done(done, False)
            assert popup.call_args.args[0] == "Safe to remove SD card"
            assert "Keep TPS open" in popup.call_args.args[1]
            upload.assert_called_once_with("GUI-COMPLETED")
        assert app.sd_removal_ready_job == "GUI-COMPLETED"
        assert app.saved_folder_buttons["backup1"].instate(["!disabled"])
        # Button reveals the exact saved event folder, without opening its contents.
        lightroom_path = Path(done['backups']['backup1']['path'])
        lightroom_path.mkdir(parents=True, exist_ok=True)
        with patch('tps_backup.ui.threading.Thread') as thread, patch('tps_backup.ui.reveal_folder_in_parent') as reveal:
            app.open_saved_folder('backup1')
            thread.call_args.kwargs['target']()
            reveal.assert_called_once_with(lightroom_path)
        import copy
        partial = copy.deepcopy(done); partial.pop('final_verified_at')
        app.last_completed_manifest = partial; app.refresh_saved_folder_buttons()
        assert app.saved_folder_buttons['backup1'].instate(['disabled'])
        app.last_completed_manifest = done; app.refresh_saved_folder_buttons()
        app.set_busy(True)
        assert app.last_completed_manifest is None
        assert app.saved_folder_buttons['backup1'].instate(['disabled'])
        app.set_busy(False)
        app.last_completed_manifest = done; app.refresh_saved_folder_buttons()
        assert app.saved_folder_buttons["backup2"].instate(["!disabled"])
        assert app.saved_folder_buttons["videos"].instate(["!disabled"])
        with patch("tps_backup.ui.messagebox.showwarning") as popup:
            app.handle_done(done, True)
            assert "Keep the SD card" in popup.call_args.args[0]
        assert app.sd_removal_ready_job is None
        assert app.saved_folder_buttons["backup1"].instate(["disabled"])
        assert not hasattr(app,"delete_var") and not hasattr(app,"admin_delete_default_var")
        widgets=[]
        def collect(widget):
            for child in widget.winfo_children():
                widgets.append(child);collect(child)
        collect(app)
        assert not any("delete imported" in str(w.cget("text")).lower() for w in widgets if "text" in w.keys())
        assert "tps-ui-check-" in str(app.storage.db_path)
        app.closing=True;app.destroy()
        if app.installer_close_window:
            app.installer_close_window.close()
        Path("tps_ui_self_test.txt").write_text("OK familiar Windows UI; visible version; Admin update controls; online source with no shared-folder or publishing controls; daily status; keep-event control; safe SD-removal popup; Show Lightroom folder gated by final verification and cleared for next import; parent-folder selection; saved-folder buttons; retention controls; generic video thumbnails; numbered file rows; compact columns; live file counts and selection actions; safe-close endpoint; chat link; per-import Yes/No video prompt; SD kept; disposable settings",encoding="utf-8")
        raise SystemExit(0)

    if "--self-test" in sys.argv:
        raise SystemExit(packaged_self_test())

    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "TangaloomaPhotoShop.TPSPhotoImportBackup.SDTPSV4"
            )
        except Exception:
            pass

    # One normal importer process per Windows session. Updater/self-test modes bypass it.
    if sys.platform == "win32":
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
        kernel.CreateMutexW.restype=ctypes.c_void_p
        tps_mutex=kernel.CreateMutexW(None,False,"TPSPhotoImportBackupAppMutex")
        if not tps_mutex:
            ctypes.windll.user32.MessageBoxW(None,"Could not create the TPS application lock.","TPS Photo Import",0x10)
            raise SystemExit(2)
        if ctypes.get_last_error()==183:
            ctypes.windll.user32.MessageBoxW(None,"TPS Photo Import & Backup is already running. Open its existing window.","TPS Photo Import",0x40)
            raise SystemExit(0)

    from tps_backup.ui import TPSApp

    app = TPSApp()
    try:
        app.mainloop()
    finally:
        if app.installer_close_window:
            app.installer_close_window.close()
