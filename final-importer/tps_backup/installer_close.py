"""An installer can ask this app to exit, only after an idle check on the UI thread.

The private window class is the opt-in marker. Older applications have no marker
and cannot be closed through this protocol. There is no force-termination path.
"""
import os
import threading

WINDOW_CLASS = 'TPSPhotoImportBackup.SafeInstallerClose.v1'
WINDOW_TITLE = 'TPS importer safe close'
MESSAGE_NAME = 'TPSPhotoImportBackup.RequestIdleClose.v1'
REQUEST = 0x54505331
CLOSED = 0x54505332
BUSY = 0x54505333


def busy_reason(app):
    if app.backup_in_progress:
        return 'Import or backup is running'
    if app.dropbox_thread and app.dropbox_thread.is_alive():
        return 'Dropbox upload is running'
    if app.reference_sync_busy or app.update_busy or app.update_applying:
        return 'Sync or software update is running'
    if any(t.is_alive() and t is not threading.current_thread() for t in threading.enumerate()):
        return 'Background work is running'
    if app.grab_current() is not None:
        return 'A dialog is open'
    return ''


def close_if_idle(app):
    if app.closing or busy_reason(app):
        return BUSY
    # Checked and executed synchronously on Tk's UI thread. No queued import
    # can start between this check and destroying the application window.
    app.closing = True
    app.destroy()
    return CLOSED


class SafeCloseWindow:
    def __init__(self, app):
        if os.name != 'nt':
            self.hwnd = None
            return
        import ctypes
        from ctypes import wintypes as w
        self.ctypes = ctypes
        self.user = ctypes.WinDLL('user32', use_last_error=True)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        proc_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

        class WindowClass(ctypes.Structure):
            _fields_ = [('style', w.UINT), ('lpfnWndProc', proc_type),
                        ('cbClsExtra', ctypes.c_int), ('cbWndExtra', ctypes.c_int),
                        ('hInstance', w.HINSTANCE), ('hIcon', w.HICON),
                        ('hCursor', w.HANDLE), ('hbrBackground', w.HBRUSH),
                        ('lpszMenuName', w.LPCWSTR), ('lpszClassName', w.LPCWSTR)]

        self.user.RegisterWindowMessageW.argtypes = [w.LPCWSTR]
        self.user.RegisterWindowMessageW.restype = w.UINT
        message = self.user.RegisterWindowMessageW(MESSAGE_NAME)
        self.user.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        self.user.DefWindowProcW.restype = ctypes.c_ssize_t
        self.user.RegisterClassW.argtypes = [ctypes.POINTER(WindowClass)]
        self.user.RegisterClassW.restype = w.ATOM
        self.user.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
                                             ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                             w.HWND, w.HMENU, w.HINSTANCE, ctypes.c_void_p]
        self.user.CreateWindowExW.restype = w.HWND
        self.user.DestroyWindow.argtypes = [w.HWND]
        self.user.UnregisterClassW.argtypes = [w.LPCWSTR, w.HINSTANCE]
        kernel.GetModuleHandleW.argtypes = [w.LPCWSTR]
        kernel.GetModuleHandleW.restype = w.HMODULE
        self.instance = kernel.GetModuleHandleW(None)

        @proc_type
        def dispatch(hwnd, msg, wp, lp):
            if msg == message and wp == REQUEST:
                try:
                    return close_if_idle(app)
                except Exception:
                    return BUSY
            return self.user.DefWindowProcW(hwnd, msg, wp, lp)

        self.dispatch = dispatch  # Keep the native callback alive until process exit.
        cls = WindowClass()
        cls.lpfnWndProc = dispatch; cls.hInstance = self.instance
        cls.lpszClassName = WINDOW_CLASS
        if not message or not self.user.RegisterClassW(ctypes.byref(cls)):
            raise ctypes.WinError(ctypes.get_last_error())
        self.hwnd = self.user.CreateWindowExW(0, WINDOW_CLASS, WINDOW_TITLE, 0,
                                              0, 0, 0, 0, None, None, self.instance, None)
        if not self.hwnd:
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        if self.hwnd:
            self.user.DestroyWindow(self.hwnd)
            self.hwnd = None
            self.user.UnregisterClassW(WINDOW_CLASS, self.instance)


def run_fixture(config_file):
    """Windows CI only: isolated real EXE with idle/busy state, no external jobs."""
    import ctypes
    import json
    from pathlib import Path
    from types import SimpleNamespace
    config = json.loads(Path(config_file).read_text(encoding='utf-8-sig'))
    os.environ['LOCALAPPDATA'] = config['data']
    from .ui import TPSApp
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    mutex = kernel.CreateMutexW(None, False, 'TPSPhotoImportBackupAppMutex')
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    app = TPSApp(); app.withdraw()
    if config['mode'] == 'import': app.backup_in_progress = True
    if config['mode'] == 'upload': app.dropbox_thread = SimpleNamespace(is_alive=lambda: True)
    if config['mode'] == 'legacy': app.installer_close_window.close()
    if config['mode'] != 'legacy' and not app.installer_close_window.hwnd:
        raise RuntimeError('Safe-close endpoint was not created')
    Path(config['ready']).write_text('ready', encoding='utf-8')

    def stop_fixture():
        if Path(config['stop']).exists():
            app.closing = True; app.destroy()
        else:
            app.after(50, stop_fixture)
    app.after(50, stop_fixture)
    try:
        app.mainloop()
    finally:
        app.installer_close_window.close()
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle(mutex)
