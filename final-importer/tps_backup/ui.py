from __future__ import annotations

import ctypes
import copy
import hashlib
import os
import queue
import subprocess
import time
import sys
import threading
from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

try:
    from PIL import Image, ImageTk, ImageOps
except Exception:  # pragma: no cover
    Image = None
    ImageTk = None
    ImageOps = None

from .completion import card_removal_ready, saved_folders, lightroom_source_folder
from .folder_reveal import reveal_folder_in_parent
from .media import PHOTO_SUFFIXES, VIDEO_SUFFIXES, MEDIA_SUFFIXES, MEMORIES_VIDEO_SUFFIXES, is_video, media_counts
from .backup_engine import (
    BackupEngine,
    BackupError,
    BackupJobSpec,
    ProgressEvent,
    SourcePhoto,
    date_code,
    discover_photos,
    safe_time_code,
)
from . import __version__ as APP_VERSION
from .storage import Storage
from .dropbox_client import DropboxBackupClient, DROPBOX_DESTINATION, DropboxBackupError, DropboxUploadPaused
from .reference_sync import ReferenceDataClient, ReferenceSyncError, ReferenceSyncConflict

BG = "#EEF3F4"
CARD = "#FFFFFF"
INK = "#17343B"
MUTED = "#637A80"
NAV = "#073F49"
NAV_2 = "#0A5865"
GOLD = "#0B7280"
GOLD_2 = "#1090A0"
GREEN = "#2F7D65"
RED = "#B44848"
ORANGE = "#B06A2B"
LINE = "#D4E0E3"
BLUE = "#0B7280"

ADMIN_CODE_SHA256 = hashlib.sha256(b"4115").hexdigest()


def human_bytes(value: int) -> str:
    n = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024
    return f"{value} B"


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "assets" / name


def windows_removable_drives() -> list[str]:
    """Return only Windows DRIVE_REMOVABLE volumes; never mapped/network/fixed disks."""
    if os.name != "nt":
        return []
    drives = []
    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(26):
        if bitmask & (1 << i):
            root = f"{chr(65+i)}:\\"
            dtype = ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(root))
            if dtype == 2:  # DRIVE_REMOVABLE
                drives.append(root)
    return drives


def windows_volume_serial(root: str) -> str:
    """Stable-enough card identity so a different SD card using the same drive letter is detected."""
    if os.name != "nt":
        return root
    serial = ctypes.c_uint32()
    max_component = ctypes.c_uint32()
    flags = ctypes.c_uint32()
    volume_name = ctypes.create_unicode_buffer(261)
    filesystem_name = ctypes.create_unicode_buffer(261)
    try:
        ok = ctypes.windll.kernel32.GetVolumeInformationW(
            ctypes.c_wchar_p(root),
            volume_name,
            len(volume_name),
            ctypes.byref(serial),
            ctypes.byref(max_component),
            ctypes.byref(flags),
            filesystem_name,
            len(filesystem_name),
        )
        if ok:
            return f"{root}|{serial.value:08X}"
    except Exception:
        pass
    return root


def windows_camera_sd_candidates() -> dict[str, str]:
    """Detect removable camera cards with photos or video in camera directories."""
    candidates: dict[str, str] = {}
    for root in windows_removable_drives():
        try:
            camera_roots = [Path(root) / name for name in ("DCIM", "PRIVATE", "MP_ROOT", "VIDEO", "MOVIE")]
            if not any(d.is_dir() and any(p.is_file() and p.suffix.lower() in MEDIA_SUFFIXES for p in d.rglob("*")) for d in camera_roots):
                continue
            candidates[windows_volume_serial(root)] = root
        except Exception:
            continue
    return candidates

def windows_eject_removable_drive(root: str) -> tuple[bool, str]:
    """Ask Windows Explorer to safely eject a removable volume and verify it disappears."""
    if os.name != "nt":
        return False, "Automatic eject is only available on Windows."
    root = (root or "").strip()
    if len(root) < 2 or root[1] != ":":
        return False, "Source is not a Windows drive letter."
    root = root[:2].upper() + "\\"

    try:
        dtype = ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(root))
        if dtype != 2:  # DRIVE_REMOVABLE only
            return False, "Windows does not identify this source as removable media."
    except Exception as exc:
        return False, f"Could not confirm removable media: {exc}"

    drive = root[:2]
    script = (
        "$ErrorActionPreference='Stop'; "
        f"$drive='{drive}'; "
        "$shell=New-Object -ComObject Shell.Application; "
        "$item=$shell.Namespace(17).ParseName($drive); "
        "if($null -eq $item){exit 2}; "
        "$item.InvokeVerb('Eject'); "
        "Start-Sleep -Milliseconds 500"
    )
    try:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", script],
            timeout=10,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )
    except Exception as exc:
        return False, f"Windows eject command failed: {exc}"

    # Eject is asynchronous. Only report success when the mounted card really disappears.
    for _ in range(24):
        if not Path(root).exists():
            return True, f"{drive} safely ejected"
        time.sleep(0.2)
    return False, "Windows did not confirm that the SD card was ejected."


def windows_keep_awake(enable: bool) -> None:
    if os.name != "nt":
        return
    try:
        ES_CONTINUOUS = 0x80000000
        ES_SYSTEM_REQUIRED = 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | ES_SYSTEM_REQUIRED if enable else ES_CONTINUOUS
        )
    except Exception:
        pass



from .update_ui import UpdateControls


class TPSApp(UpdateControls, tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TPS Photo Import & Backup v" + APP_VERSION)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = min(1480, max(1120, sw - 40))
        h = min(900, max(720, sh - 90))
        self.geometry(f"{w}x{h}")
        self.minsize(1120, 720)
        self.configure(bg=BG)
        self.storage = Storage()
        self.engine = BackupEngine(self.storage)
        self.dropbox = DropboxBackupClient(self.storage)
        self.reference_sync = ReferenceDataClient(self.storage)
        self.reference_sync_busy = False
        self.reference_sync_after_id = None
        self.dropbox_thread = None
        self.dropbox_stop_event = threading.Event()
        self.dropbox_current_job_id = None
        self.closing = False
        self.msg_queue: queue.Queue = queue.Queue()
        self.update_queue = queue.Queue()
        self.update_notice = None
        self.update_busy = False
        self.update_applying = False
        self.current_page = "import"
        self.photo_image = None
        self.preview_photo_path = None
        self.preview_resize_after = None
        self.thumbnail_images = {}
        self.video_thumbnail_image = None
        self.thumbnail_generation = 0
        self.admin_unlocked = False
        self.backup_in_progress = False
        self.last_completed_manifest = None
        self.sd_removal_ready_job = None
        self.cleanup_busy = False
        self.keep_busy = False
        self.publishing_busy = False
        self.cleanup_after = None
        self.known_sd_cards: set[str] = set()
        self.history_sort_column = "date"
        self.history_sort_reverse = True
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        ico = resource_path("tps_photo_backup.ico")
        png_icon = resource_path("tps_photo_backup.png")
        try:
            if ico.exists():
                self.iconbitmap(str(ico))
        except Exception:
            pass
        try:
            if Image and ImageTk and png_icon.exists():
                icon_im = Image.open(png_icon).convert("RGBA")
                self.window_icon_image = ImageTk.PhotoImage(icon_im)
                self.iconphoto(True, self.window_icon_image)
        except Exception:
            pass

        self._style()
        self._layout()
        self.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.installer_close_window = None
        if os.name == "nt":
            from .installer_close import SafeCloseWindow
            try:
                self.installer_close_window = SafeCloseWindow(self)
            except OSError:
                # Fallback is a manual close, never a forced exit.
                pass
        if "--installer-close-fixture" in sys.argv:
            return  # CI fixture never starts network checks, uploads or cleanup.
        self.after(60000, self.refresh_daily_status)
        self.after(300, self.poll_queue)
        self.after(700, lambda: self.monitor_sd_cards(initial=True))
        self.after(1000, self.auto_check_connections_on_load)
        self.after(1350, self.auto_sync_reference_data)
        self.after(1800, self.start_pending_dropbox_sync)
        self.after(2600, self.auto_sync_eventlog_queue)
        self.after(5000, self.start_safety_cache_cleanup)
        self.after(200, self.poll_updates)
        if "--ui-self-test" not in sys.argv:
            self.after(8000, lambda: self.check_for_updates(False))

    def _style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=INK, font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=CARD, foreground=INK, font=("Segoe UI", 10))
        style.configure("Muted.Card.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=BG, foreground=INK, font=("Segoe UI Semibold", 22))
        style.configure("Subtitle.TLabel", background=BG, foreground=MUTED, font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background=CARD, foreground=INK, font=("Segoe UI Semibold", 13))
        style.configure("Gold.TLabel", background=CARD, foreground=GOLD, font=("Segoe UI Semibold", 10))
        style.configure("TEntry", padding=8, fieldbackground="#FBFAF7", bordercolor=LINE)
        style.configure("TCombobox", padding=7, fieldbackground="#FBFAF7")
        style.configure("Primary.TButton", font=("Segoe UI Semibold", 11), padding=(18, 12), foreground="#FFFFFF", background=GOLD, borderwidth=0)
        style.map("Primary.TButton", background=[("active", GOLD_2), ("disabled", "#CABFAD")], foreground=[("disabled", "#EFE9DE")])
        style.configure("Secondary.TButton", font=("Segoe UI Semibold", 10), padding=(12, 9), foreground=INK, background="#E9E3D8", borderwidth=0)
        style.map("Secondary.TButton", background=[("active", "#DDD4C6")])
        style.configure("Danger.TButton", font=("Segoe UI Semibold", 10), padding=(12, 9), foreground="#FFFFFF", background=RED, borderwidth=0)
        style.map("Danger.TButton", background=[("active", "#983737")])
        style.configure("Treeview", background="#FFFFFF", fieldbackground="#FFFFFF", foreground=INK, rowheight=30, bordercolor=LINE, font=("Segoe UI", 9))
        style.configure("Photo.Treeview", background="#FFFFFF", fieldbackground="#FFFFFF", foreground=INK, rowheight=54, bordercolor=LINE, font=("Segoe UI", 8))
        style.configure("FolderLink.TButton", font=("Segoe UI", 8), padding=(6, 5))
        style.configure("Photo.Treeview.Heading", font=("Segoe UI Semibold", 8), padding=(3, 4))
        style.configure("Treeview.Heading", background="#EDE8DE", foreground=INK, font=("Segoe UI Semibold", 9), relief="flat")
        style.map("Treeview", background=[("selected", "#D7E6EA")], foreground=[("selected", INK)])
        style.configure("TCheckbutton", background=CARD, foreground=INK, font=("Segoe UI", 9))
        style.configure("Horizontal.TProgressbar", troughcolor="#E9E3D8", background=GOLD, borderwidth=0, thickness=14)

    def _layout(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.nav = tk.Frame(self, bg=NAV, width=235)
        self.nav.grid(row=0, column=0, sticky="nsw")
        self.nav.grid_propagate(False)
        self.content = tk.Frame(self, bg=BG)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        brand = tk.Frame(self.nav, bg=NAV)
        brand.pack(fill="x", padx=22, pady=(24, 34))
        try:
            if Image and ImageTk:
                mark = Image.open(resource_path("tps_photo_backup.png"))
                mark.thumbnail((54, 54))
                self.brand_image = ImageTk.PhotoImage(mark)
                tk.Label(brand, image=self.brand_image, bg=NAV).pack(side="left")
            else:
                tk.Label(brand, text="TPS", bg=GOLD, fg=NAV, font=("Segoe UI Black", 14), width=4, height=2).pack(side="left")
        except Exception:
            tk.Label(brand, text="TPS", bg=GOLD, fg=NAV, font=("Segoe UI Black", 14), width=4, height=2).pack(side="left")
        tk.Label(brand, text="PHOTO IMPORT\n& BACKUP", bg=NAV, fg="#FFFFFF", justify="left", font=("Segoe UI Semibold", 11)).pack(side="left", padx=12)

        self.nav_buttons = {}
        for key, label, glyph in [
            ("import", "Import Event", "▣"),
            ("history", "Backup History", "◷"),
            ("admin", "Admin", "⚙"),
        ]:
            b = tk.Button(
                self.nav, text=f"  {glyph}   {label}", anchor="w",
                bg=NAV, fg="#D8E2E4", activebackground=NAV_2, activeforeground="#FFFFFF",
                bd=0, font=("Segoe UI Semibold", 10), padx=18, pady=14,
                command=lambda k=key: self.show_page(k)
            )
            b.pack(fill="x", padx=10, pady=3)
            self.nav_buttons[key] = b

        tk.Frame(self.nav, bg=NAV).pack(expand=True, fill="both")
        tk.Label(self.nav, text=f"VERSION {APP_VERSION}\nWindows desktop edition\n2 local verified • Dropbox cloud • Offline-safe", bg=NAV, fg="#8FA6AD", justify="left", font=("Segoe UI", 8)).pack(anchor="w", padx=22, pady=20)

        self.pages = {}
        for key in ("import", "history", "admin"):
            frame = tk.Frame(self.content, bg=BG)
            frame.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = frame
        self.build_import_page()
        self.build_history_page()
        self.build_admin_page()
        self.update_nav_notice = tk.Label(self.nav, text="", bg=NAV, fg="#FFD170", wraplength=195, justify="left", font=("Segoe UI Semibold", 9))
        self.update_nav_notice.pack(side="bottom", anchor="w", padx=22, pady=8)
        self.show_page("import")

    def _on_mousewheel(self, event):
        """Scroll the pane under the pointer and bubble to Admin when a list hits its edge."""
        try:
            widget = self.winfo_containing(self.winfo_pointerx(), self.winfo_pointery())
            if widget is None:
                return
            units = -1 if event.delta > 0 else 1

            # Prefer the list/table directly under the pointer, but only if it can
            # actually move in the requested direction.
            current = widget
            while current is not None:
                if isinstance(current, ttk.Treeview):
                    first, last = current.yview()
                    can_move = (units < 0 and first > 0.0) or (units > 0 and last < 1.0)
                    if can_move:
                        current.yview_scroll(units * 3, "units")
                        return "break"
                    break
                current = getattr(current, "master", None)

            # Admin is a vertically scrolling page. Wheel anywhere over Admin
            # content scrolls the page when an inner list cannot move further.
            if self.current_page == "admin" and hasattr(self, "admin_canvas"):
                current = widget
                while current is not None:
                    if current is getattr(self, "admin_canvas", None) or current is getattr(self, "admin_inner", None):
                        self.admin_canvas.yview_scroll(units * 3, "units")
                        return "break"
                    current = getattr(current, "master", None)
        except Exception:
            return

    def show_page(self, key: str):
        # Admin access is deliberately session-scoped to the Admin page only.
        # Leaving Admin immediately locks it again, so the 4115 code is required
        # every time someone comes back to Admin.
        if self.current_page == "admin" and key != "admin":
            self.admin_unlocked = False

        if key == "admin" and not self.admin_unlocked:
            code = simpledialog.askstring("Admin access", "Enter admin code", show="•", parent=self)
            if not code or hashlib.sha256(code.encode()).hexdigest() != ADMIN_CODE_SHA256:
                if code:
                    messagebox.showerror("Access denied", "Incorrect admin code.", parent=self)
                return
            self.admin_unlocked = True
            self.load_admin_settings()

        self.current_page = key
        self.pages[key].tkraise()
        for k, b in self.nav_buttons.items():
            b.configure(bg=NAV_2 if k == key else NAV, fg="#FFFFFF" if k == key else "#D8E2E4")
        if key == "history":
            self.refresh_history()

    # ---------------- Import page ----------------
    def build_import_page(self):
        page = self.pages["import"]
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(2, weight=1)

        head = tk.Frame(page, bg=BG)
        head.grid(row=0, column=0, sticky="ew", padx=34, pady=(25, 14))
        ttk.Label(head, text="Import Event", style="Title.TLabel").pack(anchor="w")
        version_row = tk.Frame(head, bg=BG); version_row.pack(fill="x", pady=(1,0))
        tk.Label(version_row, text=f"Version {APP_VERSION}", bg=BG, fg="#7D9299", font=("Segoe UI Semibold", 8)).pack(side="left")
        self.daily_summary_label = tk.Label(version_row, text="This PC: checking saved jobs…", bg=BG, fg=MUTED, font=("Segoe UI", 8))
        self.daily_summary_label.pack(side="right")
        ttk.Label(head, text="Select the event, verify a local safety copy, then create two exact network backups. Dropbox continues in the background.", style="Subtitle.TLabel").pack(anchor="w", pady=(3, 0))

        self.status_banner = tk.Frame(page, bg="#E7EEE9", highlightbackground="#C5D7CE", highlightthickness=1)
        self.status_banner.grid(row=1, column=0, sticky="ew", padx=34, pady=(0, 14))
        self.status_dot = tk.Label(self.status_banner, text="●", bg="#E7EEE9", fg=GREEN, font=("Segoe UI", 11))
        self.status_dot.pack(side="left", padx=(14, 8), pady=10)
        self.status_text = tk.Label(self.status_banner, text="Ready — insert an SD card or choose a source folder.", bg="#E7EEE9", fg=INK, font=("Segoe UI Semibold", 9))
        self.status_text.pack(side="left", pady=10)

        body = tk.Frame(page, bg=BG)
        body.grid(row=2, column=0, sticky="nsew", padx=34, pady=(0, 20))
        body.grid_columnconfigure(0, weight=4)
        body.grid_columnconfigure(1, weight=3)
        body.grid_rowconfigure(1, weight=1)

        # Event card
        event = tk.Frame(body, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        event.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        event.grid_columnconfigure(7, weight=1)
        tk.Label(event, text="EVENT DETAILS", bg=CARD, fg=GOLD, font=("Segoe UI Semibold", 9)).grid(row=0, column=0, columnspan=8, sticky="w", padx=18, pady=(14, 6))

        self.date_var = tk.StringVar(value=date.today().isoformat())
        self.photographer_var = tk.StringVar()
        self.initials_var = tk.StringVar()
        self.event_var = tk.StringVar()
        self.time_var = tk.StringVar()
        self.guests_var = tk.StringVar()
        self.issue_var = tk.StringVar(value="No issues")
        self.notes_var = tk.StringVar()

        fields = [
            ("Date", self.date_var, 0),
            ("Photographer", self.photographer_var, 2),
            ("Initials", self.initials_var, 4),
            ("Event", self.event_var, 6),
        ]
        for label, var, col in fields:
            tk.Label(event, text=label, bg=CARD, fg=MUTED, font=("Segoe UI", 8)).grid(row=1, column=col, sticky="w", padx=(18 if col == 0 else 8, 4))
            if label == "Photographer":
                self.photographer_combo = ttk.Combobox(event, textvariable=var, state="readonly", width=18)
                self.photographer_combo.grid(row=2, column=col, columnspan=2, sticky="ew", padx=(18 if col == 0 else 8, 8), pady=(2, 12))
                self.photographer_combo.bind("<<ComboboxSelected>>", lambda e: self.on_photographer_change())
            elif label == "Event":
                self.event_combo = ttk.Combobox(event, textvariable=var, state="readonly", width=20)
                self.event_combo.grid(row=2, column=col, columnspan=2, sticky="ew", padx=(8, 18), pady=(2, 12))
                self.event_combo.bind("<<ComboboxSelected>>", lambda e: self.on_event_change())
            else:
                ent = ttk.Entry(event, textvariable=var, width=16, state="readonly" if label == "Initials" else "normal")
                ent.grid(row=2, column=col, columnspan=2, sticky="ew", padx=(18 if col == 0 else 8, 8), pady=(2, 12))

        self.time_label = tk.Label(event, text="Event time", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
        self.time_label.grid(row=3, column=0, sticky="w", padx=18)
        self.time_combo = ttk.Combobox(event, textvariable=self.time_var, state="normal", width=16)
        self.time_combo.grid(row=4, column=0, columnspan=2, sticky="ew", padx=(18, 8), pady=(2, 14))
        self.quantity_label = tk.Label(event, text="Number of guests", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
        self.quantity_label.grid(row=3, column=2, sticky="w", padx=8)
        ttk.Entry(event, textvariable=self.guests_var, width=14).grid(row=4, column=2, columnspan=2, sticky="ew", padx=8, pady=(2, 14))
        tk.Label(event, text="Anything to report?", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).grid(row=3, column=4, sticky="w", padx=8)
        self.issue_combo = ttk.Combobox(
            event,
            textvariable=self.issue_var,
            state="readonly",
            values=[
                "No issues",
                "Camera issue",
                "Lens issue",
                "Flash issue",
                "Battery issue",
                "Memory card issue",
                "Radio / communications issue",
                "Other issue",
            ],
            width=24,
        )
        self.issue_combo.grid(row=4, column=4, columnspan=2, sticky="ew", padx=8, pady=(2, 14))
        self.issue_combo.bind("<<ComboboxSelected>>", lambda e: self.on_issue_change())
        self.notes_label = tk.Label(event, text="Notes (optional)", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
        self.notes_label.grid(row=3, column=6, sticky="w", padx=8)
        self.notes_entry = ttk.Entry(event, textvariable=self.notes_var)
        self.notes_entry.grid(row=4, column=6, columnspan=2, sticky="ew", padx=(8, 18), pady=(2, 14))

        self.load_reference_data()
        self.on_issue_change()

        # Photo card left
        photos_card = tk.Frame(body, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        photos_card.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        photos_card.grid_columnconfigure(0, weight=1)
        photos_card.grid_rowconfigure(3, weight=1)

        top = tk.Frame(photos_card, bg=CARD)
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        top.grid_columnconfigure(0, weight=1)
        tk.Label(top, text="PHOTO & VIDEO SELECTION", bg=CARD, fg=GOLD, font=("Segoe UI Semibold", 9)).grid(row=0, column=0, sticky="w")
        self.photo_summary = tk.Label(top, text="Total: 0  |  Selected: 0  |  Excluded: 0", bg=CARD, fg=INK, font=("Segoe UI Semibold", 11), anchor="w", justify="left", wraplength=400)
        self.photo_summary.grid(row=1, column=0, sticky="ew", pady=(6, 2))
        self.photo_summary_details = tk.Label(top, text="No card selected", bg=CARD, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=400)
        self.photo_summary_details.grid(row=2, column=0, sticky="ew")
        def fit_summary(event):
            for label in (self.photo_summary, self.photo_summary_details):
                label.configure(wraplength=max(160, event.width))
        top.bind("<Configure>", fit_summary)

        sourcebar = tk.Frame(photos_card, bg=CARD)
        sourcebar.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))
        sourcebar.grid_columnconfigure(0, weight=1)
        self.source_var = tk.StringVar()
        ttk.Entry(sourcebar, textvariable=self.source_var).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(sourcebar, text="Browse", style="Secondary.TButton", command=self.browse_source).grid(row=0, column=1)
        ttk.Button(sourcebar, text="Scan", style="Secondary.TButton", command=self.scan_source).grid(row=0, column=2, padx=(6, 0))

        actions = tk.Frame(photos_card, bg=CARD)
        actions.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))
        ttk.Button(actions, text="Select all", style="Secondary.TButton", command=lambda: self.set_all_selected(True)).pack(side="left")
        ttk.Button(actions, text="Deselect all", style="Secondary.TButton", command=lambda: self.set_all_selected(False)).pack(side="left", padx=6)
        ttk.Button(actions, text="Invert", style="Secondary.TButton", command=self.invert_selection).pack(side="left")
        ttk.Button(actions, text="Exclude selected", style="Secondary.TButton", command=self.exclude_tree_selection).pack(side="left", padx=6)

        tree_wrap = tk.Frame(photos_card, bg=CARD)
        tree_wrap.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0, 10))
        tree_wrap.grid_columnconfigure(0, weight=1)
        tree_wrap.grid_rowconfigure(0, weight=1)
        self.photo_tree = ttk.Treeview(
            tree_wrap,
            columns=("index", "include", "original", "number", "size"),
            show=("tree", "headings"),
            selectmode="extended",
            style="Photo.Treeview",
        )
        self.photo_tree.heading("#0", text="Preview")
        self.photo_tree.column("#0", width=64, minwidth=64, stretch=False, anchor="center")
        for col, text, width in [("index", "#", 38), ("include", "Import", 44), ("original", "Original filename", 210), ("number", "File no.", 58), ("size", "Size", 66)]:
            self.photo_tree.heading(col, text=text)
            self.photo_tree.column(col, width=width, minwidth=width if col != "original" else 90,
                                   stretch=(col == "original"), anchor="w" if col == "original" else "center")
        self.photo_tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.photo_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.photo_tree.configure(yscrollcommand=sb.set)
        self.photo_tree.bind("<Double-1>", self.toggle_row)
        self.photo_tree.bind("<<TreeviewSelect>>", self.preview_selected)

        rangebar = tk.Frame(photos_card, bg=CARD)
        rangebar.grid(row=4, column=0, sticky="ew", padx=16, pady=(0, 14))
        tk.Label(rangebar, text="Quick range", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).pack(side="left")
        self.range_start = tk.StringVar()
        self.range_end = tk.StringVar()
        ttk.Entry(rangebar, textvariable=self.range_start, width=8).pack(side="left", padx=(8, 4))
        tk.Label(rangebar, text="to", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).pack(side="left")
        ttk.Entry(rangebar, textvariable=self.range_end, width=8).pack(side="left", padx=4)
        ttk.Button(rangebar, text="Select range", style="Secondary.TButton", command=self.select_range).pack(side="left", padx=6)

        saved = tk.Frame(photos_card, bg=CARD)
        saved.grid(row=5, column=0, sticky="ew", padx=16, pady=(0, 10))
        for col in range(3): saved.grid_columnconfigure(col, weight=2 if col == 0 else 1)
        self.saved_job_label = tk.Label(saved, text="Show Lightroom folder becomes available after all files are copied and verified.", bg=CARD, fg=MUTED, font=("Segoe UI", 8), anchor="w", justify="left", wraplength=430)
        self.saved_job_label.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 4))
        self.saved_folder_buttons = {}
        for col, (key, label) in enumerate((("backup1", "Show Lightroom folder"), ("backup2", "Working / Memories"), ("videos", "Open videos"))):
            button = ttk.Button(saved, text=label, style="FolderLink.TButton", command=lambda k=key: self.open_saved_folder(k))
            button.grid(row=1, column=col, sticky="ew", padx=(0 if col == 0 else 4, 0))
            button.state(["disabled"])
            self.saved_folder_buttons[key] = button

        # Right: preview + backup readiness.
        # The preview is the flexible area. Backup controls and final action buttons
        # keep their requested height so BACK UP & COMPLETE is never clipped on
        # shorter screens or with Windows display scaling above 100%.
        right = tk.Frame(body, bg=BG)
        right.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(0, weight=1, minsize=150)
        right.grid_rowconfigure(1, weight=0)

        preview = tk.Frame(right, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        preview.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        preview.grid_columnconfigure(0, weight=1)
        preview.grid_rowconfigure(1, weight=1)
        tk.Label(preview, text="PREVIEW", bg=CARD, fg=GOLD, font=("Segoe UI Semibold", 9)).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 5))
        self.preview_canvas = tk.Canvas(preview, bg="#1C252A", highlightthickness=0, height=145)
        self.preview_canvas.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 6))
        self.preview_canvas.bind("<Configure>", self._on_preview_resize)
        self.preview_canvas.create_text(10, 10, anchor="nw", text="Select a photo to preview", fill="#9AA7AC", font=("Segoe UI", 10))
        self.preview_name = tk.Label(preview, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
        self.preview_name.grid(row=2, column=0, sticky="w", padx=14, pady=(0, 7))

        backup = tk.Frame(right, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        backup.grid(row=1, column=0, sticky="ew")
        backup.grid_columnconfigure(0, weight=1)
        readiness_header = tk.Frame(backup, bg=CARD)
        readiness_header.grid(row=0, column=0, sticky="ew", padx=14, pady=(9, 5))
        tk.Label(readiness_header, text="BACKUP READINESS", bg=CARD, fg=GOLD, font=("Segoe UI Semibold", 9)).pack(side="left")
        self.safety_cache_status = tk.Label(readiness_header, text="Safety cache • checking…", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
        self.safety_cache_status.pack(side="right")
        self.backup_status_labels = {}
        self.backup_name_labels = {}
        for i, label in enumerate(("Backup 1", "Backup 2", "Dropbox"), start=1):
            row = tk.Frame(backup, bg=CARD)
            row.grid(row=i, column=0, sticky="ew", padx=14, pady=1)
            name_label = tk.Label(row, text=label, bg=CARD, fg=INK, font=("Segoe UI Semibold", 9))
            name_label.pack(side="left")
            status = tk.Label(row, text="Not checked", bg=CARD, fg=MUTED, font=("Segoe UI", 9))
            status.pack(side="right")
            self.backup_name_labels[i] = name_label
            self.backup_status_labels[i] = status
        ttk.Button(backup, text="Check network now", style="Secondary.TButton", command=self.check_network).grid(row=4, column=0, sticky="ew", padx=14, pady=(6, 7))

        tk.Label(backup, text="SD card kept — clear it manually in the camera.", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).grid(row=5, column=0, sticky="w", padx=14, pady=(0, 5))

        self.folder_preview = tk.Label(backup, text="Folder preview: —", bg=CARD, fg=MUTED, anchor="w", justify="left", font=("Consolas", 8))
        self.folder_preview.grid(row=6, column=0, sticky="ew", padx=14, pady=(0, 5))

        self.progress = ttk.Progressbar(backup, mode="determinate", style="Horizontal.TProgressbar")
        self.progress.grid(row=7, column=0, sticky="ew", padx=14, pady=(0, 3))
        self.progress_text = tk.Label(backup, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
        self.progress_text.grid(row=8, column=0, sticky="w", padx=14)

        # Fixed action row: always remains inside the visible backup card.
        btns = tk.Frame(backup, bg=CARD)
        btns.grid(row=9, column=0, sticky="ew", padx=14, pady=(7, 10))
        btns.grid_columnconfigure(0, weight=1)
        btns.grid_columnconfigure(1, weight=1)
        self.emergency_btn = ttk.Button(btns, text="EMERGENCY BACKUP", style="Secondary.TButton", command=lambda: self.start_backup(emergency=True))
        self.emergency_btn.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self.backup_btn = ttk.Button(btns, text="BACK UP & COMPLETE", style="Primary.TButton", command=lambda: self.start_backup(emergency=False))
        self.backup_btn.grid(row=0, column=1, sticky="ew", padx=(5, 0))
        self.emergency_btn.state(["disabled"])

        for var in (self.date_var, self.initials_var, self.event_var, self.time_var):
            var.trace_add("write", lambda *_: self.update_folder_preview())
        self.update_folder_preview()
        self.refresh_backup_destination_labels()

    def _folder_display_name(self, raw_path: str, fallback: str) -> str:
        raw = (raw_path or "").strip().rstrip("\\/")
        if not raw:
            return fallback
        # Handle Windows drive/UNC paths without exposing the whole path.
        parts = [part for part in raw.replace("/", "\\").split("\\") if part]
        return parts[-1] if parts else fallback

    def refresh_backup_destination_labels(self):
        """Show only configured destination folder names in Backup Readiness."""
        if not hasattr(self, "backup_name_labels"):
            return
        b1_name = self._folder_display_name(self.storage.get_setting("backup1_path", ""), "Not configured")
        b2_name = self._folder_display_name(self.storage.get_setting("backup2_path", ""), "Not configured")
        db_name = self._folder_display_name(DROPBOX_DESTINATION, "Dropbox")
        self.backup_name_labels[1].configure(text=f"Backup 1 — {b1_name}")
        self.backup_name_labels[2].configure(text=f"Backup 2 — {b2_name}")
        self.backup_name_labels[3].configure(text=f"Dropbox — {db_name}")

    def load_reference_data(self):
        """Refresh shared dropdown choices without auto-filling a new event form."""
        photographers = self.storage.get_setting("photographers", [])
        events = self.storage.get_setting("events", [])
        photographer_names = [p["name"] for p in photographers]
        event_names = [e["name"] for e in events]
        self.photographer_combo["values"] = photographer_names
        self.event_combo["values"] = event_names

        # Keep a current selection only while it still exists in the shared list.
        # Never choose the first person/event automatically: after an import reset
        # the next photographer must intentionally select their own details.
        if self.photographer_var.get() and self.photographer_var.get() not in photographer_names:
            self.photographer_var.set("")
            self.initials_var.set("")
        if self.event_var.get() and self.event_var.get() not in event_names:
            self.event_var.set("")
            self.time_var.set("")
            self.on_event_change()

    def on_photographer_change(self):
        name = self.photographer_var.get()
        for p in self.storage.get_setting("photographers", []):
            if p["name"] == name:
                self.initials_var.set(p["initials"])
                break

    def on_event_change(self):
        name = self.event_var.get()
        matched = False
        for e in self.storage.get_setting("events", []):
            if e["name"] == name:
                matched = True
                code = e.get("code", "").upper()

                if code == "DOL":
                    # Dolphin Feed is grouped by feeding lanes, not by clock time.
                    # Require staff to deliberately choose the correct group.
                    self.time_combo["values"] = ["L12", "L34", "L56"]
                    self.time_combo.configure(state="readonly")
                    self.time_var.set("")
                    if hasattr(self, "time_label"):
                        self.time_label.configure(text="Dolphin feed group")
                else:
                    self.time_combo["values"] = e.get("times", [])
                    self.time_combo.configure(state="normal")
                    if e.get("times"):
                        self.time_var.set(e["times"][0])
                    else:
                        self.time_var.set("")
                    if hasattr(self, "time_label"):
                        self.time_label.configure(text="Event time")

                if hasattr(self, "quantity_label"):
                    self.quantity_label.configure(text="Number of bikes" if code == "ATV" else "Number of guests")
                break

        if not matched:
            self.time_combo["values"] = []
            self.time_combo.configure(state="normal")
            self.time_var.set("")
            if hasattr(self, "time_label"):
                self.time_label.configure(text="Event time")
            if hasattr(self, "quantity_label"):
                self.quantity_label.configure(text="Number of guests")

    def on_issue_change(self):
        has_issue = self.issue_var.get().strip() != "No issues"
        if hasattr(self, "notes_label"):
            self.notes_label.configure(
                text="Issue details (required)" if has_issue else "Notes (optional)",
                fg=RED if has_issue else MUTED,
            )
        if has_issue and hasattr(self, "notes_entry"):
            self.notes_entry.focus_set()

    def update_folder_preview(self):
        try:
            event_code = self.current_event().get("code", "EVENT")
            folder = f"{date_code(self.date_var.get())}-{event_code}-{safe_time_code(self.time_var.get(), event_code)}-{self.initials_var.get().upper()}"
            self.folder_preview.configure(text=f"Folder preview: {folder}\nExample: {folder}-4821.JPG")
        except Exception:
            self.folder_preview.configure(text="Folder preview: —")

    def current_event(self) -> dict:
        name = self.event_var.get()
        for e in self.storage.get_setting("events", []):
            if e["name"] == name:
                return e
        return {"name": name, "code": "OTHER", "times": [], "guests_required": False}

    def monitor_sd_cards(self, initial: bool = False):
        """Watch for genuine camera-card candidates without ever considering network/fixed drives."""
        try:
            candidates = windows_camera_sd_candidates()
            current_ids = set(candidates.keys())

            if initial:
                new_ids = current_ids
            else:
                new_ids = current_ids - self.known_sd_cards

            self.known_sd_cards = current_ids

            if not self.backup_in_progress and new_ids:
                roots = [candidates[i] for i in new_ids if i in candidates]
                if len(roots) == 1:
                    root = roots[0]
                    self.source_var.set(root)
                    self.scan_source()
                    if getattr(self, "photos", None):
                        self.set_banner(f"SD card detected automatically on {root} — {len(self.photos)} photos/videos found.", GREEN)
                elif len(roots) > 1:
                    self.set_banner("Multiple new camera SD cards detected — choose the source card manually.", ORANGE)
        except Exception:
            # Auto-detection must never interfere with manual import or backups.
            pass
        finally:
            self.after(1200, self.monitor_sd_cards)

    def browse_source(self):
        p = filedialog.askdirectory(title="Select SD card or source folder", parent=self)
        if p:
            self.source_var.set(p)
            self.scan_source()

    def scan_source(self):
        src = self.source_var.get().strip()
        if not src:
            return
        self.sd_removal_ready_job = None
        self.set_banner("Scanning source for photos and videos…", BLUE)
        try:
            photos = discover_photos(src)
            self.photos: list[SourcePhoto] = photos
            self.thumbnail_generation += 1
            self.thumbnail_images.clear()
            self.rebuild_photo_tree()
            self.start_thumbnail_generation()
            if photos:
                self.set_banner(f"{sum(not is_video(p.original_name) for p in photos)} photos and {sum(is_video(p.original_name) for p in photos)} videos found. Review selections before backup.", GREEN)
            else:
                self.set_banner("No supported photos or videos found in this source.", ORANGE)
        except Exception as exc:
            messagebox.showerror("Scan failed", str(exc), parent=self)
            self.set_banner("Could not scan the selected source.", RED)

    def video_thumbnail(self):
        """One shared play/film icon, rendered in memory without reading a clip."""
        if self.video_thumbnail_image is None:
            icon = tk.PhotoImage(master=self, width=56, height=46)
            icon.put("#1C252A", to=(0, 0, 56, 46))
            icon.put("#0D7885", to=(4, 4, 52, 42))
            for x in (7, 45):
                for y in (8, 17, 26, 35):
                    icon.put("#1C252A", to=(x, y, x + 4, y + 4))
            for dy in range(-10, 11):
                width = 14 * (10 - abs(dy)) // 10 + 1
                icon.put("#FFFFFF", to=(22, 23 + dy, 22 + width, 24 + dy))
            self.video_thumbnail_image = icon
        return self.video_thumbnail_image

    def rebuild_photo_tree(self):
        self.photo_tree.delete(*self.photo_tree.get_children())
        for i, photo in enumerate(getattr(self, "photos", [])):
            thumb = self.video_thumbnail() if is_video(photo.original_name) else self.thumbnail_images.get(photo.path, "")
            self.photo_tree.insert(
                "",
                "end",
                iid=str(i),
                image=thumb,
                text="",
                values=(i + 1, "✓" if photo.selected else "—", photo.original_name, photo.number or "?", human_bytes(photo.size)),
            )
        self.update_photo_summary()

    def start_thumbnail_generation(self):
        if not Image or not ImageTk:
            return
        generation = self.thumbnail_generation
        photos = list(getattr(self, "photos", []))
        missing = [(i, p.path) for i, p in enumerate(photos) if not is_video(p.original_name) and p.path not in self.thumbnail_images]
        if not missing:
            return

        def worker():
            for idx, path in missing:
                if generation != self.thumbnail_generation:
                    return
                try:
                    with Image.open(path) as source:
                        try:
                            source.draft("RGB", (112, 112))
                        except Exception:
                            pass
                        oriented = ImageOps.exif_transpose(source) if ImageOps else source.copy()
                        thumb = oriented.convert("RGB")
                        thumb.thumbnail((54, 44), Image.Resampling.LANCZOS)
                    tile = Image.new("RGB", (56, 46), "#1C252A")
                    x = (56 - thumb.width) // 2
                    y = (46 - thumb.height) // 2
                    tile.paste(thumb, (x, y))
                    self.msg_queue.put(("thumbnail_ready", (generation, idx, path, tile)))
                except Exception:
                    self.msg_queue.put(("thumbnail_ready", (generation, idx, path, None)))

        threading.Thread(target=worker, daemon=True, name="TPSPhotoThumbnails").start()

    def apply_thumbnail(self, payload):
        generation, idx, path, pil_image = payload
        if generation != self.thumbnail_generation:
            return
        if not pil_image or not ImageTk:
            return
        try:
            tk_image = ImageTk.PhotoImage(pil_image)
            self.thumbnail_images[path] = tk_image
            iid = str(idx)
            if self.photo_tree.exists(iid):
                self.photo_tree.item(iid, image=tk_image)
        except Exception:
            pass

    def update_photo_summary(self):
        photos = getattr(self, "photos", [])
        selected = [p for p in photos if p.selected]
        b = sum(p.size for p in selected)
        photo_total = sum(not is_video(p.original_name) for p in photos)
        photo_selected = sum(not is_video(p.original_name) for p in selected)
        video_total = len(photos) - photo_total
        video_selected = len(selected) - photo_selected
        self.photo_summary.configure(text=f"Total: {len(photos):,}  |  Selected: {len(selected):,}  |  Excluded: {len(photos)-len(selected):,}")
        details = (f"Photos: {photo_selected:,}/{photo_total:,} selected  •  "
                   f"Videos: {video_selected:,}/{video_total:,} selected  •  Size: {human_bytes(b)}")
        if not photos and not self.source_var.get().strip():
            details = "No card selected"
        self.photo_summary_details.configure(text=details)

    def toggle_row(self, event=None):
        item = self.photo_tree.identify_row(event.y) if event else ""
        if not item:
            return
        idx = int(item)
        self.photos[idx].selected = not self.photos[idx].selected
        self.photo_tree.item(item, values=(idx + 1, "✓" if self.photos[idx].selected else "—", self.photos[idx].original_name, self.photos[idx].number or "?", human_bytes(self.photos[idx].size)))
        self.update_photo_summary()

    def set_all_selected(self, selected: bool):
        for p in getattr(self, "photos", []):
            p.selected = selected
        self.rebuild_photo_tree()

    def invert_selection(self):
        for p in getattr(self, "photos", []):
            p.selected = not p.selected
        self.rebuild_photo_tree()

    def exclude_tree_selection(self):
        for iid in self.photo_tree.selection():
            self.photos[int(iid)].selected = False
        self.rebuild_photo_tree()

    def select_range(self):
        start = self.range_start.get().strip()
        end = self.range_end.get().strip()
        if not start or not end:
            return
        try:
            a, b = int(start), int(end)
        except ValueError:
            messagebox.showwarning("Invalid range", "Enter numeric camera file numbers.", parent=self)
            return
        if a > b:
            a, b = b, a
        for p in getattr(self, "photos", []):
            try:
                p.selected = a <= int(p.number) <= b
            except Exception:
                p.selected = False
        self.rebuild_photo_tree()

    def preview_selected(self, event=None):
        selected = self.photo_tree.selection()
        if not selected:
            return
        p = self.photos[int(selected[0])]
        self.preview_photo_path = p.path
        self.preview_name.configure(text=f"{p.original_name}  •  {human_bytes(p.size)}  •  {'Included' if p.selected else 'Excluded'}")
        self._render_preview()

    def _on_preview_resize(self, event=None):
        if self.preview_resize_after:
            try:
                self.after_cancel(self.preview_resize_after)
            except Exception:
                pass
        self.preview_resize_after = self.after(80, self._render_preview)

    def _render_preview(self):
        if not hasattr(self, "preview_canvas"):
            return
        canvas = self.preview_canvas
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())

        if not self.preview_photo_path:
            canvas.create_text(width // 2, height // 2, text="Select a photo to preview", fill="#9AA7AC", font=("Segoe UI", 10))
            return
        if is_video(self.preview_photo_path):
            canvas.create_text(width // 2, height // 2, text="VIDEO\n" + Path(self.preview_photo_path).name + "\nCopied and verified without conversion", fill="#9AA7AC", font=("Segoe UI", 12), justify="center", width=max(100, width - 30))
            return
        if not Image or not ImageTk:
            canvas.create_text(width // 2, height // 2, text="Preview requires Pillow", fill="#9AA7AC", font=("Segoe UI", 10))
            return

        try:
            with Image.open(self.preview_photo_path) as source:
                oriented = ImageOps.exif_transpose(source) if ImageOps else source.copy()
                im = oriented.copy()
            max_width = max(32, width - 8)
            max_height = max(32, height - 8)
            im.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
            self.photo_image = ImageTk.PhotoImage(im)
            canvas.create_image(width // 2, height // 2, image=self.photo_image, anchor="center")
        except Exception:
            canvas.create_text(width // 2, height // 2, text="Preview unavailable", fill="#9AA7AC", font=("Segoe UI", 10))

    def selected_bytes(self) -> int:
        return sum(p.size for p in getattr(self, "photos", []) if p.selected)

    def check_network(self):
        """Run connection checks in the background so a stalled network share cannot freeze the UI."""
        self.auto_check_connections_on_load()

    def validate_event_form(self) -> str | None:
        if not getattr(self, "photos", None):
            return "Select and scan an SD card/source first."
        if not any(p.selected for p in self.photos):
            return "Select at least one photo or video to import."
        if not self.photographer_var.get() or not self.initials_var.get():
            return "Choose a photographer."
        if not self.event_var.get():
            return "Choose an event."
        ev = self.current_event()
        if ev.get("code", "").upper() == "DOL":
            if self.time_var.get().strip().upper() not in {"L12", "L34", "L56"}:
                return "Choose the Dolphin feed group: L12, L34 or L56."
        elif not self.time_var.get().strip():
            return "Enter an event time."
        if ev.get("guests_required") and not self.guests_var.get().strip():
            return "Number of bikes is required for ATV Quad Bikes." if ev.get("code", "").upper() == "ATV" else "Number of guests is required for this event."
        if self.guests_var.get().strip():
            try:
                if int(self.guests_var.get()) < 0:
                    raise ValueError
            except ValueError:
                return "Number of bikes must be a whole number." if ev.get("code", "").upper() == "ATV" else "Number of guests must be a whole number."
        if self.issue_var.get().strip() != "No issues" and not self.notes_var.get().strip():
            return f"Please enter details for the selected issue: {self.issue_var.get().strip()}."
        return None

    def build_spec(self) -> BackupJobSpec:
        ev = self.current_event()
        guests = int(self.guests_var.get()) if self.guests_var.get().strip() else None
        return BackupJobSpec(
            date_text=self.date_var.get().strip(), photographer=self.photographer_var.get().strip(),
            initials=self.initials_var.get().strip(), event_name=ev["name"], event_code=ev["code"],
            event_time=self.time_var.get().strip(), guests=guests, issue_type=self.issue_var.get().strip(), notes=self.notes_var.get().strip(),
            source_path=self.source_var.get().strip(), photos=self.photos,
            delete_after_verified=False,  # Cards are cleared manually in the camera only.
        )

    def confirm_backup_details(self) -> bool:
        """Final human check of all manually entered event details before copying starts."""
        ev = self.current_event()
        selected = [p for p in getattr(self, "photos", []) if p.selected]
        excluded = len(getattr(self, "photos", [])) - len(selected)
        event_code = str(ev.get("code", "")).upper()
        is_atv = event_code == "ATV"
        is_dolphin = event_code == "DOL"
        quantity_label = "Number of bikes" if is_atv else "Number of guests"
        event_slot_label = "Dolphin feed group" if is_dolphin else "Event time"
        quantity_value = self.guests_var.get().strip() or "Not entered"
        notes = self.notes_var.get().strip() or "None"
        issue = self.issue_var.get().strip() or "No issues"

        summary = (
            "Please confirm all manual details before BACK UP & COMPLETE starts:\n\n"
            f"Date: {self.date_var.get().strip()}\n"
            f"Photographer: {self.photographer_var.get().strip()} ({self.initials_var.get().strip()})\n"
            f"Event: {self.event_var.get().strip()}\n"
            f"{event_slot_label}: {self.time_var.get().strip()}\n"
            f"{quantity_label}: {quantity_value}\n"
            f"Issue: {issue}\n"
            f"Issue / notes: {notes}\n\n"
            f"Photos selected: {sum(not is_video(p.original_name) for p in selected)}\n"
            f"Videos selected: {sum(is_video(p.original_name) for p in selected)}\n"
            f"Files excluded: {excluded}\n"
            "SD card: kept unchanged. Clear manually in the camera.\n\n"
            "Proceed with BACK UP & COMPLETE using these details?"
        )
        return messagebox.askyesno("Confirm BACK UP & COMPLETE", summary, parent=self, icon="question")

    def auto_check_connections_on_load(self):
        """Check local backups, Dropbox and Event Log on startup without freezing the UI."""
        self.refresh_backup_destination_labels()
        if self.backup_in_progress:
            return

        if hasattr(self, "backup_status_labels"):
            self.backup_status_labels[1].configure(text="Checking…", fg=BLUE)
            self.backup_status_labels[2].configure(text="Checking…", fg=BLUE)
            self.backup_status_labels[3].configure(text="Checking Dropbox…", fg=BLUE)
        if hasattr(self, "eventlog_admin_status"):
            self.eventlog_admin_status.configure(text="Checking…", fg=BLUE)

        def worker():
            required = max(self.selected_bytes(), 1)
            try:
                safety = self.engine.preflight_safety_cache(required)
            except Exception as exc:
                safety = (False, str(exc), 0)

            try:
                checks = self.engine.preflight_all(required)
            except Exception as exc:
                checks = {
                    "backup1": (False, str(exc), 0),
                    "backup2": (False, str(exc), 0),
                }

            if self.dropbox.configured():
                try:
                    dropbox_ok, dropbox_msg = self.dropbox.test_connection()
                except Exception as exc:
                    dropbox_ok, dropbox_msg = False, str(exc)
            else:
                dropbox_ok, dropbox_msg = False, "Not connected"

            try:
                eventlog_ok, eventlog_msg = self.engine.eventlog.test_connection()
            except Exception as exc:
                eventlog_ok, eventlog_msg = False, str(exc)

            self.msg_queue.put((
                "startup_connections",
                (safety, checks, dropbox_ok, dropbox_msg, eventlog_ok, eventlog_msg),
            ))

        threading.Thread(target=worker, daemon=True, name="TPSStartupConnectionCheck").start()

    def apply_startup_connection_results(self, payload):
        safety, checks, dropbox_ok, dropbox_msg, eventlog_ok, eventlog_msg = payload
        safety_ok, safety_msg, safety_free = safety
        if hasattr(self, "safety_cache_status"):
            self.safety_cache_status.configure(
                text=(f"Safety cache ✓ • {human_bytes(safety_free)} free" if safety_ok else f"Safety cache issue • {safety_msg}"),
                fg=(GREEN if safety_ok else RED),
            )
        local_ok = bool(safety_ok)
        for i, key in enumerate(("backup1", "backup2"), start=1):
            ok, msg, free = checks.get(key, (False, "Not available", 0))
            local_ok = local_ok and bool(ok)
            if hasattr(self, "backup_status_labels"):
                self.backup_status_labels[i].configure(
                    text=(f"Ready • {human_bytes(free)} free" if ok else msg),
                    fg=(GREEN if ok else RED),
                )

        if hasattr(self, "backup_status_labels"):
            if dropbox_ok:
                self.backup_status_labels[3].configure(
                    text="Connected ✓ • uploads after safety cache + 2 network verifications",
                    fg=GREEN,
                )
            elif self.dropbox.configured():
                self.backup_status_labels[3].configure(
                    text=f"Dropbox issue • {dropbox_msg}",
                    fg=ORANGE,
                )
            else:
                self.backup_status_labels[3].configure(
                    text="Not connected • cloud backups remain pending",
                    fg=ORANGE,
                )

        if hasattr(self, "eventlog_admin_status"):
            self.eventlog_admin_status.configure(
                text=("Connected and authorised ✓" if eventlog_ok else f"Connection issue • {eventlog_msg}"),
                fg=(GREEN if eventlog_ok else RED),
            )

        if hasattr(self, "emergency_btn"):
            self.emergency_btn.state(["disabled"] if local_ok else ["!disabled"])

        # Do not overwrite an SD-card detection/result message if the user has already inserted a card.
        if not self.source_var.get().strip():
            if local_ok:
                cloud_note = "Dropbox connected" if dropbox_ok else "Dropbox pending/not connected"
                event_note = "Event Log connected" if eventlog_ok else "Event Log will retry"
                self.set_banner(f"Connections checked ✓ — safety cache + network backups ready • {cloud_note} • {event_note}. Insert an SD card.", GREEN)
            else:
                self.set_banner("Connection check found a local backup problem — Emergency Local Backup is available.", RED)

    def start_backup(self, emergency: bool):
        err = self.validate_event_form()
        if err:
            messagebox.showwarning("Check event", err, parent=self)
            return
        if emergency:
            if not messagebox.askyesno("Emergency local backup", "Use the admin-configured emergency local backup?\n\nThe SD card will NOT be deleted and the job will remain Network Backup Pending.", parent=self):
                return
        else:
            if not self.confirm_backup_details():
                return
            # The worker now creates and verifies the local safety cache first,
            # then checks/queues for shared network storage without blocking the UI.

        spec = self.build_spec()
        if any(p.selected and is_video(p.original_name) for p in spec.photos):
            spec.publish_videos = self.ask_video_publication(spec.photos)
            if spec.publish_videos:
                try:
                    folder_name, named = self.engine._build_names(spec)
                    self.engine._video_destination(folder_name, True, [p for p in named if p.selected], spec.source_path)
                except BackupError as exc:
                    messagebox.showwarning("Memories video folder", str(exc), parent=self)
                    return
        self.set_busy(True)
        self.progress["value"] = 0
        self.progress_text.configure(text="Starting…")

        def progress_cb(ev: ProgressEvent):
            self.msg_queue.put(("progress", ev))

        def worker():
            windows_keep_awake(True)
            try:
                manifest = self.engine.run_emergency(spec, progress_cb) if emergency else self.engine.run_normal(spec, progress_cb)
                self.msg_queue.put(("done", (manifest, emergency)))
            except Exception as exc:
                self.msg_queue.put(("error", str(exc)))
            finally:
                windows_keep_awake(False)

        threading.Thread(target=worker, daemon=True).start()

    def ask_video_publication(self, photos):
        selected = [p for p in photos if p.selected and is_video(p.original_name)]
        unsupported = sum(Path(p.original_name).suffix.lower() not in MEMORIES_VIDEO_SUFFIXES for p in selected)
        extra = (f"\n\n{unsupported} clip(s) are AVI/MTS/M2TS. These are backed up only; Memories needs MP4, MOV or M4V." if unsupported else "")
        return messagebox.askyesno(
            "Show videos in TPS Memories?",
            f"{len(selected)} video clip(s) selected.\n\nShow these videos in TPS Memories?\n\n"
            "Yes — back up and make MP4/MOV/M4V clips available in Memories.\n"
            "No — back up privately; keep videos out of Memories.\n\n"
            "This choice applies to this import only. The SD card is always kept." + extra,
            parent=self, icon="question", default="no")

    def set_busy(self, busy: bool):
        if busy:
            self.sd_removal_ready_job = None
            self.last_completed_manifest = None
            self.refresh_saved_folder_buttons()
        self.backup_in_progress = busy
        if busy:
            self.backup_btn.state(["disabled"])
            self.emergency_btn.state(["disabled"])
        else:
            self.backup_btn.state(["!disabled"])
            self.after(150, self.auto_check_connections_on_load)

    def poll_queue(self):
        try:
            while True:
                kind, payload = self.msg_queue.get_nowait()
                if kind == "thumbnail_ready":
                    self.apply_thumbnail(payload)
                elif kind == "startup_connections":
                    self.apply_startup_connection_results(payload)
                elif kind == "progress":
                    self.handle_progress(payload)
                elif kind == "done":
                    self.handle_done(*payload)
                elif kind == "error":
                    self.set_busy(False)
                    self.set_banner("Backup interrupted — originals remain on the SD card.", RED)
                    messagebox.showerror("Backup stopped safely", f"{payload}\n\nNo original SD files were deleted.", parent=self)
                elif kind == "history_done":
                    self.set_banner(payload, GREEN)
                    self.refresh_history()
                    self.start_pending_dropbox_sync()
                elif kind in ("keep_event_done", "keep_event_error"):
                    self.keep_busy = False; self.refresh_keep_event()
                    if kind == "keep_event_error": messagebox.showwarning("Event protection kept", payload, parent=self)
                elif kind == "cleanup_done":
                    self.refresh_keep_event()
                    if hasattr(self, "retention_status"): self.retention_status.configure(text=payload)
                elif kind == "retention_preview":
                    messagebox.showinfo("Cleanup preview — nothing deleted", payload + "\n\nDropbox originals are freshly checked before any automatic saved-folder deletion.", parent=self)
                elif kind == "open_folder_error":
                    messagebox.showwarning("Cannot open saved folder", payload, parent=self)
                elif kind == "history_error":
                    messagebox.showerror("Could not complete backup", payload, parent=self)
                elif kind == "dropbox_progress":
                    job_id, done, total, name = payload
                    if hasattr(self, "backup_status_labels"):
                        self.backup_status_labels[3].configure(text=f"Uploading • {done}/{total} • {name}", fg=BLUE)
                    self.refresh_history()
                elif kind == "dropbox_done":
                    if hasattr(self, "backup_status_labels"):
                        self.backup_status_labels[3].configure(text="Cloud backup verified ✓", fg=GREEN)
                    self.refresh_history()
                    if job_id == self.sd_removal_ready_job and not self.backup_in_progress:
                        self.set_banner("ALL BACKUPS VERIFIED ✓ — safe to eject and remove the SD card.", GREEN)
                    # If another completed job was queued while this one uploaded,
                    # pick it up automatically after the worker has fully exited.
                    self.after(500, self.start_pending_dropbox_sync)
                    self.after(1500, self.start_safety_cache_cleanup)
                elif kind == "dropbox_error":
                    job_id, err = payload
                    if hasattr(self, "backup_status_labels"):
                        self.backup_status_labels[3].configure(text="Pending • will retry later", fg=ORANGE)
                    self.refresh_history()
                elif kind == "reference_sync_done":
                    data, show_result = payload
                    self.reference_sync_busy = False
                    self.load_reference_data()
                    if hasattr(self, "people_tree"):
                        self.refresh_admin_people()
                        self.refresh_admin_events()
                    self.refresh_reference_sync_status()
                    self.schedule_reference_sync()
                    if show_result:
                        messagebox.showinfo(
                            "Shared lists synced",
                            f"Photographers and Events are synced across devices.\n\nRevision: {int(data.get('revision') or 0)}",
                            parent=self,
                        )
                elif kind == "reference_sync_error":
                    err, show_result = payload
                    self.reference_sync_busy = False
                    self.refresh_reference_sync_status(
                        "Photographers + Events • offline • using local cache",
                        ORANGE,
                    )
                    self.schedule_reference_sync(120000)
                    if show_result:
                        messagebox.showwarning(
                            "Shared lists offline",
                            f"Could not reach the central Photographers / Events list.\n\n{err}\n\n"
                            "This computer will keep using its last synced local copy.",
                            parent=self,
                        )
                elif kind == "reference_save_done":
                    data = payload
                    self.reference_sync_busy = False
                    self.load_reference_data()
                    self.refresh_admin_people()
                    self.refresh_admin_events()
                    self.refresh_reference_sync_status()
                    self.schedule_reference_sync()
                    self.set_banner("Shared Photographers and Events updated across devices ✓", GREEN)
                elif kind == "reference_save_conflict":
                    self.reference_sync_busy = False
                    try:
                        self.reference_sync.apply_server_copy(payload)
                    except Exception:
                        pass
                    self.load_reference_data()
                    self.refresh_admin_people()
                    self.refresh_admin_events()
                    self.refresh_reference_sync_status(
                        "Photographers + Events • refreshed after another computer changed them",
                        ORANGE,
                    )
                    self.schedule_reference_sync()
                    messagebox.showwarning(
                        "Shared list changed on another computer",
                        "Another TPS computer updated the Photographers / Events list first.\n\n"
                        "This computer has refreshed to the latest shared version. Please make your change again if it is still required.",
                        parent=self,
                    )
                elif kind == "reference_save_error":
                    err, old_people, old_events = payload
                    self.reference_sync_busy = False
                    self.storage.set_setting("photographers", old_people)
                    self.storage.set_setting("events", old_events)
                    self.load_reference_data()
                    self.refresh_admin_people()
                    self.refresh_admin_events()
                    self.refresh_reference_sync_status(
                        "Photographers + Events • save failed • shared list unchanged",
                        RED,
                    )
                    self.schedule_reference_sync(120000)
                    messagebox.showerror(
                        "Shared list not saved",
                        f"The change was not saved centrally and has been rolled back on this computer.\n\n{err}",
                        parent=self,
                    )
                elif kind == "eventlog_test":
                    ok, msg = payload
                    if hasattr(self, "eventlog_admin_status"):
                        self.eventlog_admin_status.configure(text=msg, fg=(GREEN if ok else RED))
                    if not ok and self.current_page == "admin":
                        messagebox.showerror("Event Log connection", msg, parent=self)
                elif kind == "eventlog_manual_sync_done":
                    results = payload
                    ok_count = sum(1 for _, success, _ in results if success)
                    failed = len(results) - ok_count
                    self.refresh_history()
                    messagebox.showinfo("Event Log sync", f"{ok_count} record(s) sent successfully.\n{failed} remain queued.", parent=self)
                elif kind == "eventlog_auto_sync_done":
                    results = payload
                    if results:
                        self.refresh_history()
                        if any(success for _, success, _ in results):
                            self.set_banner("Event Log queue synced successfully.", GREEN)
                elif kind == "eventlog_sync_error":
                    self.refresh_history()
        except queue.Empty:
            pass
        self.after(250, self.poll_queue)

    def handle_progress(self, ev: ProgressEvent):
        if ev.bytes_total and ev.bytes_total > 1000:
            pct = max(0, min(100, ev.bytes_done * 100 / ev.bytes_total))
            self.progress["value"] = pct
            rate = f" • {human_bytes(int(ev.rate_bps))}/s" if ev.rate_bps > 0 else ""
            self.progress_text.configure(text=f"{ev.message} • {pct:.0f}%{rate}")
        elif ev.total:
            pct = max(0, min(100, ev.current * 100 / ev.total))
            self.progress["value"] = pct
            self.progress_text.configure(text=f"{ev.message} • {ev.current}/{ev.total}")
        else:
            self.progress_text.configure(text=ev.message)
        if ev.stage == "local_cache_ready":
            self.set_banner("LOCAL SAFETY COPY VERIFIED ✓ — waiting for shared network backups. Keep the SD card inserted.", GREEN)
        elif ev.stage == "waiting_network":
            self.set_banner("LOCAL SAFETY COPY VERIFIED ✓ — waiting for an available TPS network slot. Keep the SD card inserted.", ORANGE)
        elif ev.stage == "final_verify":
            self.set_banner("FINAL THREE-COPY SAFETY CHECK — verifying saved photographs. SD card kept.", BLUE)

    def reset_import_screen(self, banner_text: str = "Ready — insert an SD card."):
        """Clear only the per-event/import state; keep Admin, Dropbox and system configuration."""
        self.sd_removal_ready_job = None
        self.thumbnail_generation += 1
        self.thumbnail_images.clear()
        self.photos = []
        self.preview_photo_path = None
        self.photo_image = None

        if hasattr(self, "source_var"):
            self.source_var.set("")
        if hasattr(self, "photo_tree"):
            self.photo_tree.delete(*self.photo_tree.get_children())
        if hasattr(self, "photo_summary"):
            self.update_photo_summary()
        if hasattr(self, "preview_canvas"):
            self.preview_canvas.delete("all")
            w = max(1, self.preview_canvas.winfo_width())
            h = max(1, self.preview_canvas.winfo_height())
            self.preview_canvas.create_text(
                w // 2, h // 2,
                text="Insert an SD card to begin",
                fill="#9AA7AC",
                font=("Segoe UI", 10),
            )
        if hasattr(self, "preview_name"):
            self.preview_name.configure(text="")

        self.date_var.set(date.today().isoformat())
        self.photographer_var.set("")
        self.initials_var.set("")
        self.event_var.set("")
        self.time_var.set("")
        self.guests_var.set("")
        self.issue_var.set("No issues")
        self.notes_var.set("")

        # Clear the visible widget state as well as the StringVars. This prevents
        # the previous event's ATV bike count/time/selection from surviving visually.
        if hasattr(self, "photographer_combo"):
            self.photographer_combo.set("")
        if hasattr(self, "event_combo"):
            self.event_combo.set("")
        if hasattr(self, "time_combo"):
            self.time_combo.configure(state="normal")
            self.time_combo.set("")
            self.time_combo["values"] = []
        if hasattr(self, "time_label"):
            self.time_label.configure(text="Event time")
        if hasattr(self, "quantity_label"):
            self.quantity_label.configure(text="Number of guests")
        if hasattr(self, "issue_combo"):
            self.issue_combo.set("No issues")
        self.on_issue_change()

        self.range_start.set("")
        self.range_end.set("")
        self.progress["value"] = 0
        self.progress_text.configure(text="")
        self.folder_preview.configure(text="Folder preview: —")
        for label in getattr(self, "backup_status_labels", {}).values():
            label.configure(text="Not checked", fg=MUTED)
        self.set_banner(banner_text, GREEN)

    def handle_done(self, manifest: dict, emergency: bool):
        self.set_busy(False)
        self.sd_removal_ready_job = None
        self.last_completed_manifest = None if emergency else manifest
        self.refresh_saved_folder_buttons()
        if emergency:
            self.progress["value"] = 100
            self.set_banner("Emergency copy only — DO NOT remove or clear the SD card. Main backups are still required.", ORANGE)
            messagebox.showwarning("Keep the SD card inserted",
                f"{len(manifest.get('selected_files', []))} files were saved to emergency storage.\n\n"
                "The two main backups are still required. Do not remove or clear the SD card yet.", parent=self)
            return
        if not card_removal_ready(manifest):
            self.sd_removal_ready_job = None
            self.set_banner("Verification is incomplete — keep the SD card inserted.", RED)
            messagebox.showwarning("Keep the SD card inserted",
                "The final verification record is incomplete. Do not remove or clear the card. Check Backup History before continuing.", parent=self)
            return
        self.sd_removal_ready_job = manifest["job_id"]
        self.thumbnail_generation += 1  # Stop starting further thumbnail reads from the card.
        self.progress["value"] = 100
        selected_n = len(manifest["selected_files"])
        excluded_n = manifest["excluded_count"]
        self.set_banner("MAIN BACKUPS VERIFIED ✓ — safe to eject and remove the SD card. Dropbox uses saved copies.", GREEN)
        if self.dropbox.configured():
            self.start_dropbox_for_job(manifest["job_id"])
            cloud_note = "Dropbox is uploading or queued from saved copies. It does not need the SD card.\nKeep TPS open while uploads finish."
        else:
            cloud_note = "Dropbox is not connected; cloud backup is pending. Connect it in Admin to finish. The saved copies do not need the SD card."
        video_note = ""
        if manifest.get("video_count"):
            path = saved_folders(manifest).get("videos", "")
            video_note = "\n\nVideos: " + (f"{manifest.get('memories_video_count', 0)} approved clips use the separate Memories video folder; other video formats stay in working storage." if manifest.get("publish_videos") else "backup only, in the working folder.")
            if path: video_note += " Use Open videos to find them."
        messagebox.showinfo("Safe to remove SD card",
            "BACKUP COMPLETE — SAFE TO REMOVE THE SD CARD\n\n"
            f"{selected_n} selected files are verified in Backup 1, Backup 2 and the local safety copy.\n"
            "Safely eject the card in Windows, then remove it.\n\n"
            f"{cloud_note}\n\n"
            f"{excluded_n} excluded file(s) were not backed up and remain on the card.\n"
            "The software has not deleted or formatted anything on the card.\n\n"
            "Show Lightroom folder highlights the new event folder in its parent folder.\n"
            "Import those originals into Lightroom using Add.\n"
            "Export finished edits to Working / Memories (Copy 2), replacing previous exports."
            + video_note, parent=self)

    def refresh_saved_folder_buttons(self):
        locations = saved_folders(self.last_completed_manifest)
        locations["backup1"] = lightroom_source_folder(self.last_completed_manifest)
        for key, button in getattr(self, "saved_folder_buttons", {}).items():
            button.state(["!disabled"] if locations.get(key) else ["disabled"])
        if self.last_completed_manifest:
            prefix = "Ready for Lightroom: " if locations.get("backup1") else "Verification incomplete: "
            self.saved_job_label.configure(text=prefix + self.last_completed_manifest.get("folder_name", ""))
        else:
            self.saved_job_label.configure(text="Show Lightroom folder becomes available after all files are copied and verified.")

    def open_saved_folder(self, key, manifest=None):
        manifest = self.last_completed_manifest if manifest is None else manifest
        path = lightroom_source_folder(manifest) if key == "backup1" else saved_folders(manifest).get(key)
        if not path:
            messagebox.showinfo("Saved folder", "No verified saved folder is available for this choice yet.", parent=self)
            return
        def worker():
            try:
                folder = Path(path)
                if not folder.is_dir():
                    raise OSError("Saved folder is not currently reachable: " + str(folder))
                if key == "backup1": reveal_folder_in_parent(folder)
                elif os.name == "nt": os.startfile(str(folder))
                else: raise OSError("Open this saved folder in your file manager: " + str(folder))
            except Exception as exc:
                self.msg_queue.put(("open_folder_error", str(exc)))
        threading.Thread(target=worker, daemon=True, name="TPSOpenSavedFolder").start()

    def set_banner(self, text: str, color: str):
        bg = "#E7EEE9" if color == GREEN else "#F4EBDD" if color == ORANGE else "#F3E3E3" if color == RED else "#E3ECF0"
        self.status_banner.configure(bg=bg, highlightbackground=bg)
        self.status_dot.configure(bg=bg, fg=color)
        self.status_text.configure(bg=bg, text=text)

    # ---------------- History ----------------
    def build_history_page(self):
        page = self.pages["history"]
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)

        head = tk.Frame(page, bg=BG)
        head.grid(row=0, column=0, sticky="ew", padx=34, pady=(25, 14))
        ttk.Label(head, text="Backup History", style="Title.TLabel").pack(anchor="w")
        tk.Label(head, text=f"Version {APP_VERSION}", bg=BG, fg="#7D9299", font=("Segoe UI Semibold", 8)).pack(anchor="w", pady=(1, 0))
        ttk.Label(
            head,
            text="Filter and sort verified safety/network backups, Dropbox uploads, emergency jobs and Event Log sync status.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        card = tk.Frame(page, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        card.grid(row=1, column=0, sticky="nsew", padx=34, pady=(0, 24))
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(2, weight=1)

        actions = tk.Frame(card, bg=CARD)
        actions.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        ttk.Button(actions, text="Refresh", style="Secondary.TButton", command=self.refresh_history).pack(side="left")
        ttk.Button(
            actions,
            text="Complete selected emergency backup",
            style="Primary.TButton",
            command=self.complete_selected_emergency,
        ).pack(side="left", padx=8)
        ttk.Button(actions, text="Sync Event Log queue", style="Secondary.TButton", command=self.sync_eventlog_queue).pack(side="left")

        filters = tk.Frame(card, bg="#F6F8F8", highlightbackground=LINE, highlightthickness=1)
        filters.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 10))
        filters.grid_columnconfigure(7, weight=1)

        tk.Label(filters, text="Event", bg="#F6F8F8", fg=MUTED, font=("Segoe UI", 8)).grid(row=0, column=0, sticky="w", padx=(12, 4), pady=(8, 2))
        self.history_event_filter = tk.StringVar(value="All events")
        self.history_event_combo = ttk.Combobox(filters, textvariable=self.history_event_filter, state="readonly", width=18)
        self.history_event_combo.grid(row=1, column=0, sticky="ew", padx=(12, 8), pady=(0, 9))
        self.history_event_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_history())

        tk.Label(filters, text="Photographer", bg="#F6F8F8", fg=MUTED, font=("Segoe UI", 8)).grid(row=0, column=1, sticky="w", padx=4, pady=(8, 2))
        self.history_photographer_filter = tk.StringVar(value="All photographers")
        self.history_photographer_combo = ttk.Combobox(filters, textvariable=self.history_photographer_filter, state="readonly", width=18)
        self.history_photographer_combo.grid(row=1, column=1, sticky="ew", padx=4, pady=(0, 9))
        self.history_photographer_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_history())

        tk.Label(filters, text="Backup status", bg="#F6F8F8", fg=MUTED, font=("Segoe UI", 8)).grid(row=0, column=2, sticky="w", padx=4, pady=(8, 2))
        self.history_status_filter = tk.StringVar(value="All statuses")
        self.history_status_combo = ttk.Combobox(
            filters,
            textvariable=self.history_status_filter,
            state="readonly",
            width=20,
            values=[
                "All statuses",
                "Safety + 2 network verified",
                "Dropbox verified",
                "Dropbox pending",
                "Emergency backup",
                "Interrupted / failed",
            ],
        )
        self.history_status_combo.grid(row=1, column=2, sticky="ew", padx=4, pady=(0, 9))
        self.history_status_combo.bind("<<ComboboxSelected>>", lambda e: self.refresh_history())

        tk.Label(filters, text="Search", bg="#F6F8F8", fg=MUTED, font=("Segoe UI", 8)).grid(row=0, column=3, sticky="w", padx=4, pady=(8, 2))
        self.history_search_var = tk.StringVar()
        history_search = ttk.Entry(filters, textvariable=self.history_search_var, width=24)
        history_search.grid(row=1, column=3, sticky="ew", padx=4, pady=(0, 9))
        self.history_search_var.trace_add("write", lambda *_: self.refresh_history())

        ttk.Button(filters, text="Clear filters", style="Secondary.TButton", command=self.clear_history_filters).grid(
            row=1, column=4, sticky="w", padx=(8, 4), pady=(0, 9)
        )
        self.history_result_label = tk.Label(filters, text="", bg="#F6F8F8", fg=MUTED, font=("Segoe UI Semibold", 8))
        self.history_result_label.grid(row=1, column=7, sticky="e", padx=(8, 12), pady=(0, 9))

        cols = ("date", "event", "photographer", "photos", "status", "dropbox", "eventlog", "sd")
        self.history_tree = ttk.Treeview(card, columns=cols, show="headings")
        self.history_headings = {
            "date": ("Date / time", 150),
            "event": ("Event", 180),
            "photographer": ("Photographer", 150),
            "photos": ("Files", 80),
            "status": ("Verified backups", 190),
            "dropbox": ("Dropbox", 125),
            "eventlog": ("Event Log", 120),
            "sd": ("SD cleared", 90),
        }
        for c in cols:
            label, width = self.history_headings[c]
            self.history_tree.heading(c, text=label, command=lambda col=c: self.sort_history_by(col))
            self.history_tree.column(c, width=width, anchor="w")
        history_wrap = tk.Frame(card, bg=CARD)
        history_wrap.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 16))
        history_wrap.grid_rowconfigure(0, weight=1)
        history_wrap.grid_columnconfigure(0, weight=1)
        self.history_tree.grid(in_=history_wrap, row=0, column=0, sticky="nsew", padx=0, pady=0)
        history_scroll = ttk.Scrollbar(history_wrap, orient="vertical", command=self.history_tree.yview)
        history_scroll.grid(row=0, column=1, sticky="ns")
        self.history_tree.configure(yscrollcommand=history_scroll.set)
        links = tk.Frame(card, bg=CARD)
        links.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 12))
        self.history_folder_buttons = {}
        for key, label in (("backup1", "Show Lightroom folder"), ("backup2", "Working / Memories"), ("videos", "Open videos")):
            button = ttk.Button(links, text=label, style="FolderLink.TButton", command=lambda k=key: self.open_selected_saved_folder(k))
            button.pack(side="left", padx=(0,6))
            self.history_folder_buttons[key] = button
            if key == "backup1": button.state(["disabled"])

        self.keep_event_var = tk.BooleanVar(value=False)
        self.keep_event_button = ttk.Checkbutton(links, text="Keep this event", variable=self.keep_event_var, command=self.toggle_keep_event)
        self.keep_event_button.pack(side="right")
        self.keep_event_button.state(["disabled"])
        self.history_tree.bind("<<TreeviewSelect>>", lambda e: self.refresh_keep_event())
        self.refresh_history()

    def _history_status_matches(self, row: dict, selected: str) -> bool:
        if selected == "All statuses":
            return True
        local_ok = row.get("primary_status") == "verified" and row.get("backup2_status") == "verified"
        dropbox_ok = row.get("backup3_status") == "verified"
        status_text = str(row.get("status", "")).lower()
        if selected == "Safety + 2 network verified":
            return local_ok and "verified_safety" in status_text
        if selected == "Dropbox verified":
            return dropbox_ok
        if selected == "Dropbox pending":
            return local_ok and not dropbox_ok
        if selected == "Emergency backup":
            return row.get("emergency_status") == "verified" or "emergency" in status_text
        if selected == "Interrupted / failed":
            return "interrupt" in status_text or "fail" in status_text or bool(row.get("error_message"))
        return True

    def clear_history_filters(self):
        if hasattr(self, "history_event_filter"):
            self.history_event_filter.set("All events")
            self.history_photographer_filter.set("All photographers")
            self.history_status_filter.set("All statuses")
            self.history_search_var.set("")
        self.refresh_history()

    def sort_history_by(self, column: str):
        if self.history_sort_column == column:
            self.history_sort_reverse = not self.history_sort_reverse
        else:
            self.history_sort_column = column
            self.history_sort_reverse = column == "date"
        self.refresh_history()

    def _history_sort_value(self, row: dict):
        col = self.history_sort_column
        if col == "date":
            return str(row.get("created_at", ""))
        if col == "event":
            return (str(row.get("event_name", "")).lower(), str(row.get("event_time", "")))
        if col == "photographer":
            return str(row.get("photographer", "")).lower()
        if col == "photos":
            return int(row.get("selected_count") or 0)
        if col == "status":
            return str(row.get("status", "")).lower()
        if col == "dropbox":
            return str(row.get("backup3_status", "")).lower()
        if col == "eventlog":
            return str(row.get("eventlog_status", "")).lower()
        if col == "sd":
            return int(row.get("sd_deleted") or 0)
        return str(row.get("created_at", ""))

    def refresh_daily_status(self):
        if self.closing: return
        self.update_daily_summary(self.storage.list_jobs(limit=2000))
        self.after(60000, self.refresh_daily_status)

    def update_daily_summary(self, rows):
        from .status_summary import daily_status
        totals = daily_status(rows)
        self.daily_summary_label.configure(text=f"This PC today: {totals['saved_today']} saved  •  All waiting: {totals['dropbox_waiting']} Dropbox / {totals['eventlog_waiting']} Event Log")

    def refresh_history(self):
        if not hasattr(self, "history_tree"):
            return

        rows = self.storage.list_jobs()
        self.update_daily_summary(rows)

        event_names = sorted({str(r.get("event_name", "")) for r in rows if r.get("event_name")})
        photographer_names = sorted({str(r.get("photographer", "")) for r in rows if r.get("photographer")})

        if hasattr(self, "history_event_combo"):
            self.history_event_combo["values"] = ["All events"] + event_names
            if self.history_event_filter.get() not in self.history_event_combo["values"]:
                self.history_event_filter.set("All events")
        if hasattr(self, "history_photographer_combo"):
            self.history_photographer_combo["values"] = ["All photographers"] + photographer_names
            if self.history_photographer_filter.get() not in self.history_photographer_combo["values"]:
                self.history_photographer_filter.set("All photographers")

        event_filter = self.history_event_filter.get() if hasattr(self, "history_event_filter") else "All events"
        photographer_filter = self.history_photographer_filter.get() if hasattr(self, "history_photographer_filter") else "All photographers"
        status_filter = self.history_status_filter.get() if hasattr(self, "history_status_filter") else "All statuses"
        search = self.history_search_var.get().strip().lower() if hasattr(self, "history_search_var") else ""

        filtered = []
        for row in rows:
            if event_filter != "All events" and row.get("event_name") != event_filter:
                continue
            if photographer_filter != "All photographers" and row.get("photographer") != photographer_filter:
                continue
            if not self._history_status_matches(row, status_filter):
                continue
            if search:
                haystack = " ".join(
                    str(row.get(k, ""))
                    for k in ("created_at", "event_name", "event_code", "event_time", "photographer", "initials", "folder_name", "notes", "status")
                ).lower()
                if search not in haystack:
                    continue
            filtered.append(row)

        filtered.sort(key=self._history_sort_value, reverse=self.history_sort_reverse)

        selected_ids = self.history_tree.selection()
        self.history_tree.delete(*self.history_tree.get_children())
        for row in filtered:
            status = str(row["status"]).replace("_", " ").title()
            dropbox = str(row["backup3_status"]).replace("_", " ").title()
            self.history_tree.insert(
                "",
                "end",
                iid=row["id"],
                values=(
                    row["created_at"][:16].replace("T", " "),
                    f"{row['event_name']} {row['event_time']}",
                    row["photographer"],
                    row["selected_count"],
                    status,
                    dropbox,
                    row["eventlog_status"],
                    "Yes" if row["sd_deleted"] else "No",
                ),
            )

        keep = [job for job in selected_ids if self.history_tree.exists(job)]
        if keep: self.history_tree.selection_set(keep)
        self.refresh_keep_event()
        if hasattr(self, "history_result_label"):
            self.history_result_label.configure(text=f"{len(filtered)} of {len(rows)} records")

        if hasattr(self, "history_headings"):
            for col, (label, _) in self.history_headings.items():
                arrow = ""
                if col == self.history_sort_column:
                    arrow = " ▼" if self.history_sort_reverse else " ▲"
                self.history_tree.heading(col, text=label + arrow, command=lambda c=col: self.sort_history_by(c))

    def refresh_keep_event(self):
        if not hasattr(self, "keep_event_button"): return
        selected = self.history_tree.selection()
        self.keep_event_button.state(["!disabled"] if selected and not self.keep_busy and not self.cleanup_busy else ["disabled"])
        self.keep_event_var.set(bool(selected and selected[0] in self.storage.get_setting("kept_jobs", [])))
        if hasattr(self, "history_folder_buttons"):
            manifest = self.storage.load_manifest(selected[0]) if selected else None
            self.history_folder_buttons["backup1"].state(["!disabled"] if lightroom_source_folder(manifest) else ["disabled"])

    def toggle_keep_event(self):
        selected = self.history_tree.selection()
        if not selected or self.keep_busy or self.cleanup_busy:
            self.refresh_keep_event(); return
        keep = bool(self.keep_event_var.get())
        if not keep and not messagebox.askyesno("Allow event expiry again?", "Allow automatic cleanup for this event again? The Admin retention periods will apply.", parent=self, default="no"):
            self.keep_event_var.set(True); return
        manifest = self.storage.load_manifest(selected[0])
        if not manifest: return
        self.keep_busy = True; self.keep_event_button.state(["disabled"])
        def worker():
            from .event_keep import set_event_keep
            try:
                set_event_keep(self.storage, manifest, keep)
                self.msg_queue.put(("keep_event_done", "Event kept from expiry." if keep else "Event follows Admin retention again."))
            except Exception as exc:
                self.msg_queue.put(("keep_event_error", str(exc)))
        threading.Thread(target=worker, daemon=True, name="TPSKeepEvent").start()

    def open_selected_saved_folder(self, key):
        selected = self.history_tree.selection()
        if not selected:
            messagebox.showinfo("Choose a saved job", "Select a job in Backup History first.", parent=self)
            return
        manifest = self.storage.load_manifest(selected[0])
        if manifest: self.open_saved_folder(key, manifest)

    def complete_selected_emergency(self):
        sel = self.history_tree.selection()
        if not sel:
            messagebox.showwarning("Select a job", "Choose an emergency/pending backup first.", parent=self)
            return
        job_id = sel[0]
        row = self.storage.get_job(job_id)
        if not row or row["emergency_status"] != "verified":
            messagebox.showwarning("Not an emergency job", "The selected job does not have a verified emergency backup.", parent=self)
            return
        if not messagebox.askyesno("Complete network backup", "Copy this verified emergency backup to both configured normal backup locations now?", parent=self):
            return

        def cb(ev):
            self.msg_queue.put(("progress", ev))

        def worker():
            windows_keep_awake(True)
            try:
                self.engine.complete_emergency_to_network(job_id, cb)
                self.msg_queue.put(("history_done", "Emergency backup completed to both normal backup locations. Dropbox can now upload in the background."))
            except Exception as exc:
                self.msg_queue.put(("history_error", str(exc)))
            finally:
                windows_keep_awake(False)
        threading.Thread(target=worker, daemon=True).start()

    def sync_eventlog_queue(self):
        def worker():
            try:
                results = self.engine.eventlog.sync_all()
                self.msg_queue.put(("eventlog_manual_sync_done", results))
            except Exception as exc:
                self.msg_queue.put(("eventlog_sync_error", str(exc)))
        threading.Thread(target=worker, daemon=True, name="TPSEventLogManualSync").start()

    def auto_sync_eventlog_queue(self):
        def worker():
            try:
                results = self.engine.eventlog.sync_all()
                self.msg_queue.put(("eventlog_auto_sync_done", results))
            except Exception as exc:
                self.msg_queue.put(("eventlog_sync_error", str(exc)))
        threading.Thread(target=worker, daemon=True, name="TPSEventLogAutoSync").start()

    def start_safety_cache_cleanup(self):
        """Check periodically and after uploads; skip while other work is running."""
        if self.closing: return
        if self.cleanup_after:
            try: self.after_cancel(self.cleanup_after)
            except Exception: pass
        self.cleanup_after = self.after(3600000, self.start_safety_cache_cleanup)
        if self.cleanup_busy or self.keep_busy or self.backup_in_progress or (self.dropbox_thread and self.dropbox_thread.is_alive()): return
        self.cleanup_busy = True
        self.refresh_keep_event()
        def worker():
            try:
                from .retention import cleanup_saved_copies
                caches = self.engine.cleanup_expired_safety_cache()
                files = cleanup_saved_copies(self.engine, self.dropbox)
                self.msg_queue.put(("cleanup_done", f"Checked: {caches} expired local cache(s), {files} saved file(s) cleared under Admin policy."))
            except Exception as exc:
                self.msg_queue.put(("cleanup_done", "Cleanup kept files: " + str(exc)))
            finally:
                self.cleanup_busy = False
        threading.Thread(target=worker, daemon=True, name="TPSSafetyCacheCleanup").start()

    def preview_retention(self):
        try:
            values = {key: int(var.get()) for key, var in self.admin_retention_vars.items()}
            if any(not 0 <= n <= 3650 for n in values.values()): raise ValueError()
        except (ValueError, tk.TclError):
            messagebox.showwarning("Retention days", "Enter 0–3650 days. Zero means keep indefinitely.", parent=self)
            return
        storage = self.storage
        class PreviewSettings:
            def get_setting(self, key, default=None): return values.get(key, storage.get_setting(key, default))
        def worker():
            from .retention import expired_plan
            lines = []
            for row in storage.list_jobs(limit=2000):
                manifest = storage.load_manifest(row['id'])
                if manifest:
                    for plan in expired_plan(PreviewSettings(), manifest):
                        lines.append(f"{manifest['folder_name']} — {plan['role']}: {len(plan['files'])} files, {human_bytes(plan['bytes'])}")
            self.msg_queue.put(("retention_preview", "\n".join(lines[:50]) if lines else "No saved media is currently eligible. Pending cloud backups, keep markers, changed locations and untracked files are kept."))
        threading.Thread(target=worker, daemon=True, name="TPSRetentionPreview").start()

    def admin_test_eventlog(self):
        if hasattr(self, "eventlog_admin_status"):
            self.eventlog_admin_status.configure(text="Testing…", fg=BLUE)

        def worker():
            try:
                ok, msg = self.engine.eventlog.test_connection()
                self.msg_queue.put(("eventlog_test", (ok, msg)))
            except Exception as exc:
                self.msg_queue.put(("eventlog_test", (False, str(exc))))
        threading.Thread(target=worker, daemon=True, name="TPSEventLogTest").start()

    def refresh_eventlog_admin_status(self):
        if hasattr(self, "eventlog_admin_status"):
            self.eventlog_admin_status.configure(text="Connected automatically", fg=GREEN)

    # ---------------- Admin ----------------
    def build_admin_page(self):
        page = self.pages["admin"]
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)
        head = tk.Frame(page, bg=BG)
        head.grid(row=0, column=0, sticky="ew", padx=34, pady=(25, 14))
        ttk.Label(head, text="Admin", style="Title.TLabel").pack(anchor="w")
        tk.Label(head, text=f"Version {APP_VERSION}", bg=BG, fg="#7D9299", font=("Segoe UI Semibold", 8)).pack(anchor="w", pady=(1, 0))
        ttk.Label(head, text="Locked safety-cache and network backup settings, Dropbox cloud backup, emergency storage and system configuration.", style="Subtitle.TLabel").pack(anchor="w", pady=(3, 0))

        canvas = tk.Canvas(page, bg=BG, highlightthickness=0)
        self.admin_canvas = canvas
        canvas.grid(row=1, column=0, sticky="nsew", padx=34, pady=(0, 24))
        sb = ttk.Scrollbar(page, orient="vertical", command=canvas.yview)
        sb.grid(row=1, column=1, sticky="ns", pady=(0,24))
        canvas.configure(yscrollcommand=sb.set)
        inner = tk.Frame(canvas, bg=BG)
        self.admin_inner = inner
        win = canvas.create_window((0,0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
        inner.grid_columnconfigure(0, weight=1)
        self.admin_inner = inner

        paths = tk.Frame(inner, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        paths.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        paths.grid_columnconfigure(1, weight=1)
        tk.Label(paths, text="BACKUP LOCATIONS", bg=CARD, fg=GOLD, font=("Segoe UI Semibold", 9)).grid(row=0, column=0, columnspan=3, sticky="w", padx=16, pady=(14,8))
        self.admin_path_vars = {}
        for r, (key, label) in enumerate([
            ("safety_cache_path", "Local Safety Cache — fixed drive on THIS computer"),
            ("backup1_path", "Main originals / Lightroom source (Copy 1)"),
            ("backup2_path", "Working / finished photos — LRC export (Copy 2)"),
            ("memories_videos_path", "TPS Memories — finished videos (Yes imports only)"),
            ("emergency_path", "Emergency local backup"),
        ], start=1):
            tk.Label(paths, text=label, bg=CARD, fg=INK, font=("Segoe UI Semibold", 9)).grid(row=r, column=0, sticky="w", padx=16, pady=7)
            var = tk.StringVar()
            self.admin_path_vars[key] = var
            ttk.Entry(paths, textvariable=var).grid(row=r, column=1, sticky="ew", padx=8, pady=7)
            ttk.Button(paths, text="Browse", style="Secondary.TButton", command=lambda v=var: self.admin_browse(v)).grid(row=r, column=2, padx=(0,16), pady=7)

        tk.Label(paths, text="Set the same video source in Memories Admin and enable finished-file pickup once. No = private backup only. No Lightroom plug-in.", bg=CARD, fg=MUTED, font=("Segoe UI", 8), wraplength=760, justify="left").grid(row=6, column=0, columnspan=3, sticky="w", padx=16, pady=(3,12))

        cloud = tk.Frame(inner, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        cloud.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        cloud.grid_columnconfigure(1, weight=1)
        tk.Label(cloud, text="DROPBOX CLOUD BACKUP", bg=CARD, fg=GOLD, font=("Segoe UI Semibold", 9)).grid(row=0, column=0, columnspan=3, sticky="w", padx=16, pady=(14,8))
        tk.Label(cloud, text="Destination", bg=CARD, fg=INK, font=("Segoe UI Semibold", 9)).grid(row=1, column=0, sticky="w", padx=16, pady=7)
        tk.Label(cloud, text=DROPBOX_DESTINATION, bg=CARD, fg=INK, font=("Segoe UI", 9)).grid(row=1, column=1, columnspan=2, sticky="w", padx=(8,16), pady=7)
        tk.Label(cloud, text="Fixed in this app — staff cannot change the cloud destination.", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).grid(row=2, column=1, columnspan=2, sticky="w", padx=(8,16), pady=(0,7))
        tk.Label(cloud, text="Dropbox App key", bg=CARD, fg=INK, font=("Segoe UI Semibold", 9)).grid(row=3, column=0, sticky="w", padx=16, pady=7)
        self.dropbox_app_key_var = tk.StringVar()
        ttk.Entry(cloud, textvariable=self.dropbox_app_key_var).grid(row=3, column=1, columnspan=2, sticky="ew", padx=(8,16), pady=7)
        tk.Label(cloud, text="One-time setup: create a Full Dropbox API app with account_info.read, files.metadata.read and files.content.write permissions.", bg=CARD, fg=MUTED, font=("Segoe UI", 8), wraplength=760, justify="left").grid(row=4, column=1, columnspan=2, sticky="w", padx=(8,16), pady=(0,7))
        tk.Label(cloud, text="Status", bg=CARD, fg=INK, font=("Segoe UI Semibold", 9)).grid(row=5, column=0, sticky="w", padx=16, pady=7)
        self.dropbox_admin_status = tk.Label(cloud, text="Not connected", bg=CARD, fg=ORANGE, font=("Segoe UI Semibold", 9))
        self.dropbox_admin_status.grid(row=5, column=1, sticky="w", padx=8, pady=7)
        dbbtns = tk.Frame(cloud, bg=CARD)
        dbbtns.grid(row=6, column=0, columnspan=3, sticky="w", padx=16, pady=(5,14))
        ttk.Button(dbbtns, text="CONNECT DROPBOX", style="Primary.TButton", command=self.admin_connect_dropbox).pack(side="left")
        ttk.Button(dbbtns, text="Test Dropbox", style="Secondary.TButton", command=self.admin_test_dropbox).pack(side="left", padx=8)
        ttk.Button(dbbtns, text="Disconnect", style="Secondary.TButton", command=self.admin_disconnect_dropbox).pack(side="left")

        syscard = tk.Frame(inner, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        syscard.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        syscard.grid_columnconfigure(1, weight=1)
        tk.Label(syscard, text="EVENT LOG & CARD CLEARING", bg=CARD, fg=GOLD, font=("Segoe UI Semibold", 9)).grid(row=0, column=0, columnspan=3, sticky="w", padx=16, pady=(14,6))
        tk.Label(syscard, text="TPS Event Log integration", bg=CARD, fg=INK, font=("Segoe UI Semibold", 9)).grid(row=1, column=0, sticky="w", padx=16, pady=7)
        self.eventlog_admin_status = tk.Label(syscard, text="Checking…", bg=CARD, fg=MUTED, font=("Segoe UI Semibold", 9))
        self.eventlog_admin_status.grid(row=1, column=1, sticky="w", padx=8, pady=7)
        ttk.Button(syscard, text="Test Event Log", style="Secondary.TButton", command=self.admin_test_eventlog).grid(row=1, column=2, sticky="e", padx=(8,16), pady=7)
        tk.Label(
            syscard,
            text="Completed photo imports are sent automatically to the central Event Log import database. If the connection is unavailable, records stay queued locally and retry later.",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 8),
            wraplength=900,
            justify="left",
        ).grid(row=2, column=0, columnspan=3, sticky="w", padx=16, pady=(0,10))
        self.admin_network_limit_var = tk.IntVar(value=2)
        self.admin_cache_retention_var = tk.IntVar(value=7)
        tk.Label(syscard, text="Max simultaneous network imports", bg=CARD, fg=INK, font=("Segoe UI Semibold", 9)).grid(row=3, column=0, sticky="w", padx=16, pady=7)
        ttk.Spinbox(syscard, from_=1, to=6, textvariable=self.admin_network_limit_var, width=6, state="readonly").grid(row=3, column=1, sticky="w", padx=8, pady=7)
        tk.Label(syscard, text="Default 2. Other PCs can finish their local safety copy while waiting for a network slot.", bg=CARD, fg=MUTED, font=("Segoe UI", 8), wraplength=650, justify="left").grid(row=3, column=2, sticky="w", padx=(8,16), pady=7)

        tk.Label(syscard, text="Local safety cache retention", bg=CARD, fg=INK, font=("Segoe UI Semibold", 9)).grid(row=4, column=0, sticky="w", padx=16, pady=7)
        ttk.Spinbox(syscard, from_=0, to=3650, textvariable=self.admin_cache_retention_var, width=6).grid(row=4, column=1, sticky="w", padx=8, pady=7)
        tk.Label(syscard, text="days; 0 = keep indefinitely. Requires verified saved copies and Dropbox.", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).grid(row=4, column=2, sticky="w", padx=(8,16), pady=7)

        self.admin_retention_vars = {}
        for row, (key, label) in enumerate((("originals_retention_days", "Main originals retention"), ("working_retention_days", "Working / Memories retention")), start=5):
            var = tk.IntVar(value=0); self.admin_retention_vars[key] = var
            tk.Label(syscard, text=label, bg=CARD, fg=INK, font=("Segoe UI Semibold", 9)).grid(row=row, column=0, sticky="w", padx=16, pady=7)
            ttk.Spinbox(syscard, from_=0, to=3650, textvariable=var, width=6).grid(row=row, column=1, sticky="w", padx=8, pady=7)
            tk.Label(syscard, text="days; 0 = keep indefinitely (default).", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).grid(row=row, column=2, sticky="w", padx=(8,16), pady=7)
        ttk.Button(syscard, text="Preview expired saved files", style="Secondary.TButton", command=self.preview_retention).grid(row=7, column=0, columnspan=2, sticky="w", padx=16, pady=7)
        self.retention_status = tk.Label(syscard, text="Checks at startup, hourly and after cloud uploads. Only recorded TPS jobs are eligible.", bg=CARD, fg=MUTED, font=("Segoe UI", 8), wraplength=650, justify="left")
        self.retention_status.grid(row=7, column=2, sticky="w", padx=(8,16), pady=7)
        tk.Label(syscard, text="Dropbox holds originals, not finished edits. Working expiry deletes those exports. Put a TPS-KEEP file in an event folder to keep it. SD cards and untracked files are never cleared.", bg=CARD, fg=MUTED, font=("Segoe UI", 8), wraplength=900, justify="left").grid(row=8, column=0, columnspan=3, sticky="w", padx=16, pady=(7,14))

        people = tk.Frame(inner, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        people.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        people.grid_columnconfigure(0, weight=1)
        people_header = tk.Frame(people, bg=CARD)
        people_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(14,8))
        tk.Label(people_header, text="PHOTOGRAPHERS", bg=CARD, fg=GOLD, font=("Segoe UI Semibold", 9)).pack(side="left")
        self.reference_sync_status = tk.Label(
            people_header,
            text="Photographers + Events • local cache",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 8),
        )
        self.reference_sync_status.pack(side="right")
        self.people_tree = ttk.Treeview(people, columns=("name","initials"), show="headings", height=7)
        self.people_tree.heading("name", text="Name")
        self.people_tree.heading("initials", text="Initials")
        self.people_tree.column("name", width=260)
        self.people_tree.column("initials", width=100)
        self.people_tree.grid(row=1, column=0, sticky="ew", padx=16)
        pb = tk.Frame(people, bg=CARD)
        pb.grid(row=2, column=0, sticky="w", padx=16, pady=12)
        ttk.Button(pb, text="Add", style="Secondary.TButton", command=self.admin_add_person).pack(side="left")
        ttk.Button(pb, text="Edit", style="Secondary.TButton", command=self.admin_edit_person).pack(side="left", padx=6)
        ttk.Button(pb, text="Remove", style="Secondary.TButton", command=self.admin_remove_person).pack(side="left")
        ttk.Button(pb, text="Sync shared lists now", style="Secondary.TButton", command=lambda: self.auto_sync_reference_data(show_result=True)).pack(side="left", padx=(14,0))

        events = tk.Frame(inner, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        events.grid(row=4, column=0, sticky="ew", pady=(0, 12))
        events.grid_columnconfigure(0, weight=1)
        events_header = tk.Frame(events, bg=CARD)
        events_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(14,8))
        tk.Label(events_header, text="EVENT TYPES", bg=CARD, fg=GOLD, font=("Segoe UI Semibold", 9)).pack(side="left")
        tk.Label(events_header, text="Shared across all Photo Import computers", bg=CARD, fg=MUTED, font=("Segoe UI", 8)).pack(side="right")
        self.events_tree = ttk.Treeview(events, columns=("name","code","times","guests"), show="headings", height=7)
        for c, text, w in [("name","Event",220),("code","Code",80),("times","Standard times",340),("guests","Guests required",120)]:
            self.events_tree.heading(c, text=text); self.events_tree.column(c, width=w)
        self.events_tree.grid(row=1, column=0, sticky="ew", padx=16)
        eb = tk.Frame(events, bg=CARD)
        eb.grid(row=2, column=0, sticky="w", padx=16, pady=12)
        ttk.Button(eb, text="Add", style="Secondary.TButton", command=self.admin_add_event).pack(side="left")
        ttk.Button(eb, text="Edit", style="Secondary.TButton", command=self.admin_edit_event).pack(side="left", padx=6)
        ttk.Button(eb, text="Remove", style="Secondary.TButton", command=self.admin_remove_event).pack(side="left")

        savebar = tk.Frame(inner, bg=BG)
        savebar.grid(row=5, column=0, sticky="ew", pady=(2, 20))
        ttk.Button(savebar, text="Test connections", style="Secondary.TButton", command=self.admin_test_locations).pack(side="left")
        ttk.Button(savebar, text="Run speed test", style="Secondary.TButton", command=self.admin_speed_test).pack(side="left", padx=8)
        ttk.Button(savebar, text="SAVE ADMIN SETTINGS", style="Primary.TButton", command=self.save_admin_settings).pack(side="right")
        self.build_update_controls(inner)

    def admin_browse(self, var: tk.StringVar):
        p = filedialog.askdirectory(title="Select folder", parent=self)
        if p:
            var.set(p)

    def load_admin_settings(self):
        for key, var in getattr(self, "admin_path_vars", {}).items():
            var.set(self.storage.get_setting(key, ""))
        self.dropbox_app_key_var.set(self.storage.get_setting("dropbox_app_key", ""))
        if hasattr(self, "admin_network_limit_var"):
            self.admin_network_limit_var.set(int(self.storage.get_setting("network_concurrency_limit", 2) or 2))
        if hasattr(self, "admin_cache_retention_var"):
            self.admin_cache_retention_var.set(int(self.storage.get_setting("safety_cache_retention_days", 7)))
        for key, var in getattr(self, "admin_retention_vars", {}).items():
            var.set(int(self.storage.get_setting(key, 0) or 0))
            self.refresh_dropbox_admin_status()
            self.refresh_eventlog_admin_status()
            self.refresh_reference_sync_status()
            self.refresh_admin_people()
            self.refresh_admin_events()

    def refresh_reference_sync_status(self, text: str | None = None, color: str | None = None):
        if not hasattr(self, "reference_sync_status"):
            return
        if text is not None:
            self.reference_sync_status.configure(text=text, fg=(color or MUTED))
            return
        revision = int(self.storage.get_setting("reference_revision", 0) or 0)
        if revision > 0:
            self.reference_sync_status.configure(
                text=f"Photographers + Events • shared ✓ • revision {revision}",
                fg=GREEN,
            )
        else:
            self.reference_sync_status.configure(
                text="Photographers + Events • local cache • awaiting first sync",
                fg=ORANGE,
            )

    def schedule_reference_sync(self, delay_ms: int = 300000):
        """Refresh shared Photographers/Events periodically while the app stays open."""
        if self.closing:
            return
        if self.reference_sync_after_id is not None:
            try:
                self.after_cancel(self.reference_sync_after_id)
            except Exception:
                pass
        self.reference_sync_after_id = self.after(delay_ms, self.auto_sync_reference_data)

    def auto_sync_reference_data(self, show_result: bool = False):
        if self.closing:
            return
        if self.reference_sync_busy:
            if show_result:
                messagebox.showinfo("Shared lists", "Photographers and Events are already syncing.", parent=self)
            return

        self.reference_sync_busy = True
        self.refresh_reference_sync_status("Photographers + Events • syncing…", BLUE)

        def worker():
            try:
                data = self.reference_sync.sync()
                self.msg_queue.put(("reference_sync_done", (data, show_result)))
            except Exception as exc:
                self.msg_queue.put(("reference_sync_error", (str(exc), show_result)))

        threading.Thread(target=worker, daemon=True, name="TPSReferenceSync").start()

    def _can_edit_shared_reference(self) -> bool:
        if self.reference_sync_busy:
            messagebox.showinfo(
                "Shared lists syncing",
                "Please wait for the current Photographers / Events sync to finish, then try again.",
                parent=self,
            )
            return False
        return True

    def _commit_shared_reference_change(
        self,
        photographers: list[dict],
        events: list[dict],
        old_photographers: list[dict],
        old_events: list[dict],
    ):
        self.storage.set_setting("photographers", photographers)
        self.storage.set_setting("events", events)
        self.load_reference_data()
        self.refresh_admin_people()
        self.refresh_admin_events()

        self.reference_sync_busy = True
        self.refresh_reference_sync_status("Photographers + Events • saving centrally…", BLUE)

        def worker():
            try:
                data = self.reference_sync.push(photographers, events)
                self.msg_queue.put(("reference_save_done", data))
            except ReferenceSyncConflict as exc:
                self.msg_queue.put(("reference_save_conflict", exc.current))
            except Exception as exc:
                self.msg_queue.put((
                    "reference_save_error",
                    (str(exc), old_photographers, old_events),
                ))

        threading.Thread(target=worker, daemon=True, name="TPSReferenceSave").start()

    def refresh_admin_people(self):
        self.people_tree.delete(*self.people_tree.get_children())
        for i, p in enumerate(self.storage.get_setting("photographers", [])):
            self.people_tree.insert("", "end", iid=str(i), values=(p["name"], p["initials"]))

    def admin_add_person(self):
        if not self._can_edit_shared_reference():
            return
        name = simpledialog.askstring("Add photographer", "Name", parent=self)
        if not name: return
        initials = simpledialog.askstring("Add photographer", "Initials", parent=self)
        if not initials: return
        old_people = copy.deepcopy(self.storage.get_setting("photographers", []))
        old_events = copy.deepcopy(self.storage.get_setting("events", []))
        people = copy.deepcopy(old_people)
        people.append({"name": name.strip(), "initials": initials.strip().upper()})
        self._commit_shared_reference_change(people, old_events, old_people, old_events)

    def admin_edit_person(self):
        if not self._can_edit_shared_reference():
            return
        sel = self.people_tree.selection()
        if not sel: return
        idx = int(sel[0])
        old_people = copy.deepcopy(self.storage.get_setting("photographers", []))
        old_events = copy.deepcopy(self.storage.get_setting("events", []))
        people = copy.deepcopy(old_people)
        p = people[idx]
        name = simpledialog.askstring("Edit photographer", "Name", initialvalue=p["name"], parent=self)
        if not name: return
        initials = simpledialog.askstring("Edit photographer", "Initials", initialvalue=p["initials"], parent=self)
        if not initials: return
        people[idx] = {"name": name.strip(), "initials": initials.strip().upper()}
        self._commit_shared_reference_change(people, old_events, old_people, old_events)

    def admin_remove_person(self):
        if not self._can_edit_shared_reference():
            return
        sel = self.people_tree.selection()
        if not sel: return
        old_people = copy.deepcopy(self.storage.get_setting("photographers", []))
        old_events = copy.deepcopy(self.storage.get_setting("events", []))
        people = copy.deepcopy(old_people)
        del people[int(sel[0])]
        if not people:
            messagebox.showwarning("Photographers", "At least one photographer must remain in the shared list.", parent=self)
            return
        self._commit_shared_reference_change(people, old_events, old_people, old_events)

    def refresh_admin_events(self):
        self.events_tree.delete(*self.events_tree.get_children())
        for i, e in enumerate(self.storage.get_setting("events", [])):
            code = str(e.get("code", "")).upper()
            slots = ["L12", "L34", "L56"] if code == "DOL" else e.get("times", [])
            self.events_tree.insert("", "end", iid=str(i), values=(e["name"], e["code"], ", ".join(slots), "Yes" if e.get("guests_required") else "No"))

    def _event_dialog(self, existing=None):
        existing = existing or {"name":"", "code":"", "times":[], "guests_required":False}
        name = simpledialog.askstring("Event", "Event name", initialvalue=existing["name"], parent=self)
        if not name: return None
        code = simpledialog.askstring("Event", "Filename code (e.g. SAND)", initialvalue=existing["code"], parent=self)
        if not code: return None
        code = code.strip().upper()
        if code == "DOL":
            # Dolphin Feed group IDs are fixed because they form part of the archive filename.
            times_list = ["L12", "L34", "L56"]
        else:
            times = simpledialog.askstring("Event", "Standard times, comma separated (optional)", initialvalue=", ".join(existing.get("times", [])), parent=self) or ""
            times_list = [x.strip() for x in times.split(",") if x.strip()]
        guests = messagebox.askyesno("Number of guests", "Require Number of Guests for this event?", parent=self)
        return {"name": name.strip(), "code": code, "times": times_list, "guests_required": guests}

    def admin_add_event(self):
        if not self._can_edit_shared_reference():
            return
        e = self._event_dialog()
        if not e: return
        old_people = copy.deepcopy(self.storage.get_setting("photographers", []))
        old_events = copy.deepcopy(self.storage.get_setting("events", []))
        events = copy.deepcopy(old_events)
        events.append(e)
        self._commit_shared_reference_change(old_people, events, old_people, old_events)

    def admin_edit_event(self):
        if not self._can_edit_shared_reference():
            return
        sel = self.events_tree.selection()
        if not sel: return
        idx = int(sel[0])
        old_people = copy.deepcopy(self.storage.get_setting("photographers", []))
        old_events = copy.deepcopy(self.storage.get_setting("events", []))
        events = copy.deepcopy(old_events)
        e = self._event_dialog(events[idx])
        if not e: return
        events[idx] = e
        self._commit_shared_reference_change(old_people, events, old_people, old_events)

    def admin_remove_event(self):
        if not self._can_edit_shared_reference():
            return
        sel = self.events_tree.selection()
        if not sel: return
        old_people = copy.deepcopy(self.storage.get_setting("photographers", []))
        old_events = copy.deepcopy(self.storage.get_setting("events", []))
        events = copy.deepcopy(old_events)
        del events[int(sel[0])]
        if not events:
            messagebox.showwarning("Event Types", "At least one event type must remain in the shared list.", parent=self)
            return
        self._commit_shared_reference_change(old_people, events, old_people, old_events)

    def save_admin_settings(self, show_message: bool = True):
        try:
            retention = {key: int(var.get()) for key, var in self.admin_retention_vars.items()}
            cache_days = int(self.admin_cache_retention_var.get())
            if any(not 0 <= n <= 3650 for n in list(retention.values()) + [cache_days]): raise ValueError()
        except (ValueError, tk.TclError):
            messagebox.showwarning("Retention days", "Enter 0–3650 days. Zero means keep indefinitely.", parent=self)
            return
        changed = [(key, n) for key, n in retention.items() if n > 0 and n != int(self.storage.get_setting(key, 0) or 0)]
        if changed and not messagebox.askyesno("Enable saved-file expiry?",
            "This enables permanent deletion of expired, recorded TPS media after fresh Dropbox verification.\n\n"
            + "\n".join(("Main originals" if k == "originals_retention_days" else "Working / Memories") + f": {n} days" for k, n in changed)
            + "\n\nDeleting originals makes Lightroom source files unavailable. Working expiry removes finished exports; Dropbox stores originals only.\nUntracked files, kept jobs and SD cards are excluded. Enable these retention periods?", parent=self, default="no"):
            return
        settings = dict(retention)
        settings.update({key: var.get().strip() for key, var in self.admin_path_vars.items()})
        if hasattr(self, "updates_folder"): settings["updates_folder"] = self.updates_folder.get().strip()
        settings["dropbox_app_key"] = self.dropbox_app_key_var.get().strip()
        settings["network_concurrency_limit"] = max(1, min(6, int(self.admin_network_limit_var.get() or 2)))
        settings["safety_cache_retention_days"] = cache_days
        settings["delete_after_verified_default"] = False
        self.storage.set_settings(settings)
        self.load_reference_data()
        self.refresh_backup_destination_labels()
        if show_message:
            messagebox.showinfo("Admin settings", "Settings saved. Staff cannot edit the configured backup locations from the Import screen.", parent=self)

    def admin_test_locations(self):
        self.save_admin_settings(show_message=False)
        checks = self.engine.preflight_all(1024 * 1024)
        lines = []
        for key in ("backup1","backup2"):
            ok, msg, free = checks[key]
            lines.append(f"{key.upper()}: {'READY' if ok else 'FAILED'} — {msg}" + (f" — {human_bytes(free)} free" if ok else ""))
        epath = self.storage.get_setting("emergency_path", "")
        ok, msg, free = self.engine.preflight_path(epath, 1024 * 1024)
        lines.append(f"EMERGENCY: {'READY' if ok else 'FAILED'} — {msg}" + (f" — {human_bytes(free)} free" if ok else ""))
        messagebox.showinfo("Backup location test", "\n".join(lines), parent=self)

    def admin_speed_test(self):
        self.save_admin_settings(show_message=False)
        if not messagebox.askyesno("Backup speed test", "Write and read a temporary 32 MB test file on each configured location?\n\nNo photo files are changed.", parent=self):
            return
        lines = []
        for label, key in [("Backup 1", "backup1_path"), ("Backup 2", "backup2_path"), ("Emergency", "emergency_path")]:
            raw = self.storage.get_setting(key, "")
            ok, msg, write_mbps, read_mbps = self.engine.benchmark_path(raw, 32)
            if ok:
                lines.append(f"{label}: write {write_mbps:.1f} MB/s • read {read_mbps:.1f} MB/s")
            else:
                lines.append(f"{label}: FAILED — {msg}")
        messagebox.showinfo("Backup speed test", "\n".join(lines), parent=self)

    def refresh_dropbox_admin_status(self):
        if not hasattr(self, "dropbox_admin_status"):
            return
        label = self.dropbox.connection_label()
        self.dropbox_admin_status.configure(text=label, fg=(GREEN if self.dropbox.configured() else ORANGE))

    def admin_connect_dropbox(self):
        app_key = self.dropbox_app_key_var.get().strip()
        if not app_key:
            messagebox.showwarning("Dropbox App key", "Enter the Dropbox App key first. The Dropbox API app must use Full Dropbox access.", parent=self)
            return
        self.storage.set_setting("dropbox_app_key", app_key)
        try:
            self.dropbox.start_oauth(app_key)
            code = simpledialog.askstring(
                "Connect Dropbox",
                "A Dropbox authorization page has opened in your browser.\n\nApprove the TPS Photo Import & Backup app, copy the authorization code shown by Dropbox, then paste it here:",
                parent=self,
            )
            if not code:
                return
            name, email = self.dropbox.finish_oauth(code, app_key)
            self.refresh_dropbox_admin_status()
            ok, msg = self.dropbox.test_connection()
            if ok:
                messagebox.showinfo("Dropbox connected", f"Connected as {name} ({email}).\n\nCloud backups will upload to:\n{DROPBOX_DESTINATION}", parent=self)
                self.start_pending_dropbox_sync()
            else:
                messagebox.showwarning("Dropbox connected but destination unavailable", f"The account connection succeeded, but the destination could not be accessed.\n\n{msg}\n\nConfirm the Dropbox app uses Full Dropbox access and your account can edit the TPS folder.", parent=self)
        except Exception as exc:
            messagebox.showerror("Dropbox connection failed", str(exc), parent=self)

    def admin_test_dropbox(self):
        self.storage.set_setting("dropbox_app_key", self.dropbox_app_key_var.get().strip())
        ok, msg = self.dropbox.test_connection()
        self.refresh_dropbox_admin_status()
        if ok:
            messagebox.showinfo("Dropbox test", f"{msg}\n\nDestination:\n{DROPBOX_DESTINATION}", parent=self)
        else:
            messagebox.showerror("Dropbox test failed", msg, parent=self)

    def admin_disconnect_dropbox(self):
        if not messagebox.askyesno("Disconnect Dropbox", "Disconnect this computer from Dropbox? Pending cloud backups will remain queued and local backups are unaffected.", parent=self):
            return
        self.dropbox.disconnect()
        self.refresh_dropbox_admin_status()
        if hasattr(self, "backup_status_labels"):
            self.backup_status_labels[3].configure(text="Not connected • cloud backups remain pending", fg=ORANGE)

    def start_dropbox_for_job(self, job_id: str):
        if not self.dropbox.configured() or self.closing:
            return
        if self.dropbox_thread and self.dropbox_thread.is_alive():
            return

        self.dropbox_stop_event.clear()
        self.dropbox_current_job_id = job_id

        def progress(done, total, name):
            if not self.closing:
                self.msg_queue.put(("dropbox_progress", (job_id, done, total, name)))

        def worker():
            try:
                self.dropbox.upload_job(job_id, progress, self.dropbox_stop_event)
                if not self.closing:
                    self.msg_queue.put(("dropbox_done", job_id))
            except DropboxUploadPaused:
                # Normal shutdown path: the manifest is already persisted as pending.
                pass
            except Exception as exc:
                self.dropbox.mark_error(job_id, str(exc))
                if not self.closing:
                    self.msg_queue.put(("dropbox_error", (job_id, str(exc))))
            finally:
                if self.dropbox_current_job_id == job_id:
                    self.dropbox_current_job_id = None

        self.dropbox_thread = threading.Thread(target=worker, daemon=True, name="TPSDropboxUpload")
        self.dropbox_thread.start()

    def start_pending_dropbox_sync(self):
        if not self.dropbox.configured() or self.closing:
            return
        if self.dropbox_thread and self.dropbox_thread.is_alive():
            return
        pending = self.dropbox.pending_jobs(limit=100)
        if not pending:
            return

        self.dropbox_stop_event.clear()

        def worker():
            for job_id in pending:
                if self.dropbox_stop_event.is_set() or self.closing:
                    break
                self.dropbox_current_job_id = job_id

                def progress(done, total, name, current_job=job_id):
                    if not self.closing:
                        self.msg_queue.put(("dropbox_progress", (current_job, done, total, name)))

                try:
                    self.dropbox.upload_job(job_id, progress, self.dropbox_stop_event)
                    if not self.closing:
                        self.msg_queue.put(("dropbox_done", job_id))
                except DropboxUploadPaused:
                    break
                except Exception as exc:
                    self.dropbox.mark_error(job_id, str(exc))
                    if not self.closing:
                        self.msg_queue.put(("dropbox_error", (job_id, str(exc))))
                    # Connectivity/auth issues are retried next launch/manual test.
                    break
                finally:
                    if self.dropbox_current_job_id == job_id:
                        self.dropbox_current_job_id = None

        self.dropbox_thread = threading.Thread(target=worker, daemon=True, name="TPSDropboxPending")
        self.dropbox_thread.start()

    def on_close(self):
        if self.publishing_busy or self.cleanup_busy or self.keep_busy:
            messagebox.showinfo("Background work running", "Wait for update publishing, cleanup or event protection to finish before closing TPS.", parent=self)
            return
        # Never allow the application to close while the safety cache/network copies or final SD verification are running.
        if self.backup_in_progress:
            messagebox.showwarning(
                "Local backup still running",
                "Please wait until the local safety cache, Backup 1 and Backup 2 have finished and verified before closing the application.\n\n"
                "Dropbox uploads may be paused safely after the protected copies are complete.",
                parent=self,
            )
            return

        cloud_running = bool(self.dropbox_thread and self.dropbox_thread.is_alive())
        if cloud_running:
            yes = messagebox.askyesno(
                "Pause Dropbox upload and exit?",
                "Dropbox is still uploading files.\n\n"
                "You can exit safely now. The uploaded-file checkpoint and remaining job will be saved, "
                "and Dropbox will resume automatically the next time this program opens.\n\n"
                "Exit now?",
                parent=self,
            )
            if not yes:
                return

            self.closing = True
            current_job = self.dropbox_current_job_id
            if current_job:
                try:
                    self.dropbox.pause_job(current_job, "Application closed by user")
                except Exception:
                    pass
            self.dropbox_stop_event.set()
            self.destroy()
            return

        if messagebox.askokcancel("Exit TPS Photo Import", "Exit the application?", parent=self):
            self.closing = True
            self.destroy()
