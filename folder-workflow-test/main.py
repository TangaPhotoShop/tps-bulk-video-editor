import sys
from pathlib import Path
if __name__=='__main__':
    if '--launcher-self-test' in sys.argv:
        from tps_backup.folder_self_test import check_launcher
        check_launcher()
    elif '--self-test' in sys.argv:
        from tps_backup.folder_workflow import FolderEngine, MemoriesProcess
        from tps_backup.folder_ui import FolderApp
        from tps_backup.storage import APP_NAME
        assert APP_NAME=='TPSPhotoImportFolderTEST1'
        Path('module-test.txt').write_text('OK plugin-free folder test modules')
    elif '--ui-self-test' in sys.argv:
        from tps_backup.folder_ui import FolderApp
        app=FolderApp();app.withdraw();app.update_idletasks()
        assert set(app.pages)=={'Import','Events & editing','Setup'}
        assert not app.storage.get_setting('eventlog_enabled')
        assert not app.storage.get_setting('dropbox_enabled')
        assert 'TPSPhotoImportFolderTEST1' in str(app.storage.db_path)
        app.close();Path('ui-test.txt').write_text('OK actual Windows UI and isolated settings')
    else:
        from tps_backup.folder_ui import FolderApp
        try:app=FolderApp();app.mainloop()
        except Exception as exc:
            import tkinter as tk
            from tkinter import messagebox
            root=tk.Tk();root.withdraw();messagebox.showerror('TPS separate test stopped',str(exc));root.destroy()
