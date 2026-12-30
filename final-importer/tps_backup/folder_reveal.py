"""Select an existing folder in its parent, without opening its contents."""
import ctypes
import os
from pathlib import Path


def reveal_folder_in_parent(path):
    folder = Path(path).absolute()
    if not folder.is_dir():
        raise OSError('Saved Lightroom folder is not currently reachable: ' + str(folder))
    if os.name != 'nt':
        raise OSError('Show this saved folder in Windows File Explorer: ' + str(folder))
    from ctypes import wintypes as w
    shell = ctypes.WinDLL('shell32', use_last_error=True)
    ole = ctypes.WinDLL('ole32', use_last_error=True)
    ole.CoInitializeEx.argtypes = [ctypes.c_void_p, w.DWORD]
    ole.CoInitializeEx.restype = ctypes.c_long
    ole.CoUninitialize.argtypes = []
    ole.CoUninitialize.restype = None
    ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole.CoTaskMemFree.restype = None
    shell.SHParseDisplayName.argtypes = [w.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), w.DWORD, ctypes.c_void_p]
    shell.SHParseDisplayName.restype = ctypes.c_long
    shell.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, w.UINT, ctypes.c_void_p, w.DWORD]
    shell.SHOpenFolderAndSelectItems.restype = ctypes.c_long
    hr = ole.CoInitializeEx(None, 2)
    if hr < 0:
        raise OSError('Windows folder selection could not initialise (0x%08X).' % (hr & 0xffffffff))
    pidl = ctypes.c_void_p()
    try:
        hr = shell.SHParseDisplayName(str(folder), None, ctypes.byref(pidl), 0, None)
        if hr < 0 or not pidl:
            raise OSError('Windows could not locate the saved Lightroom folder (0x%08X).' % (hr & 0xffffffff))
        # cidl=0: pidl describes the item to select; Explorer opens its PARENT.
        # No command-line quoting, folder contents, Lightroom launch or file writes.
        hr = shell.SHOpenFolderAndSelectItems(pidl, 0, None, 0)
        if hr < 0:
            raise OSError('Windows could not show the saved Lightroom folder (0x%08X).' % (hr & 0xffffffff))
    finally:
        if pidl:
            ole.CoTaskMemFree(pidl)
        ole.CoUninitialize()
