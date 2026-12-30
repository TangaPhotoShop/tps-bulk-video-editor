TPS PHOTO IMPORT & BACKUP v1.4.10
Baseline: verified v1.4.0 source, commit a252c2738ba1823b2704cf056886b24de45386d8.
This is a new release using the familiar Import Event / Backup History / Admin UI.
It is not represented as a recovered exact dev.5 source snapshot.

v1.4.10: Show Lightroom folder reveals the original/reference event folder in its
parent using Windows SHOpenFolderAndSelectItems with a full item PIDL and cidl=0.
The eligibility gate requires final_verified_at, completed job status, nonempty
matching file counts and verified Backup 1. It uses recorded paths, clears the
previous job when a new import starts, and refuses partial/emergency jobs. Cache
release and background Dropbox do not prevent access to verified originals.
History has the same gate. The button never creates folders, edits media or
changes Lightroom catalogues. Compiled UI checks cover readiness, parent reveal,
failed-job suppression and reset. A real Windows native-API smoke check uses a
Unicode/space/comma folder path and verifies media remains unchanged.

v1.4.9 replaces shared-folder Admin controls with online update checks.
A compiled-in HTTPS Railway origin uses separate read-only download access.
No GitHub/PAT/write credentials are distributed for updates. Metadata cannot
redirect downloads elsewhere. Bounded streams validate size/hash and reuse
strict ZIP/PE staging and Windows apply/rollback. Checks download metadata only;
Install update is manual. Offline/error differs from Up to date.

CI publishes after all Windows build/UI/helper/installer checks pass. The generated
photo-import-online-releases branch contains only the read-only server, one ZIP
and its notice. A short-lived Actions token publishes a leased generated snapshot.
Railway tracks that branch and health checks the new service. Event Log and other
services are untouched. Same-version changed bytes and downgrades are rejected.
Future releases must increment version/build together. Legacy shared-folder modules
remain for compatibility/testing, without visible controls. Older clients need
this installer once per PC. The normal installer includes app/source/instructions;
the online ZIP is not duplicated into each new installation.

A per-PC status header distinguishes imports saved today from all waiting local
Dropbox/Event Log jobs. Keep this event in History records a separate durable kept
job list (safe from cloud-manifest rewrites) and owned TPS-KEEP markers for shared
folders. Manual/other-job markers are never removed. Kept originals and working
media are excluded from expiry; temporary cache retention remains independent.

v1.4.8 adds a final-verification-gated safe-removal dialog, saved-folder links on
Import and History, clearer Lightroom source / working destination roles, and
opt-in saved-media retention. No configured roots or existing files are migrated.
Photo and video second-copy destinations retain the prior separate routing; a
single mixed working folder would require a matching Memories change.

Local cache cleanup now uses the current Admin minimum and checks hourly plus
on cloud completion. Saved original/working expiry defaults OFF (0). It requires
released temporary cache, matching job metadata under current configured roots,
no links/untracked files/keep markers, import locks, full retention since the newest
media edit, and fresh Dropbox original metadata/hash proof. It unlinks recorded
media only; history and manifest metadata are retained. Emergency storage and
Dropbox files are not expired. Admin explicitly confirms destructive policy changes.
The optional policy does not inspect Memories order databases; leave working
expiry off wherever older exports are still required for orders or editing.

Local tests cover eligibility, safe defaults, card removal during cloud upload,
verified-source fallback, cloud deletion/failure, keep markers, root changes and
recent edits. Windows compiled UI additionally checks completion-dialog wording,
ready/blocked states, folder buttons and retention controls. Existing actual
Windows installer/updater safety checks are retained.

v1.4.7 shows a shared 56x46 film/play graphic in each video thumbnail cell.
It uses native Tk PhotoImage drawing, works independently of Pillow or video
codecs, and is assigned synchronously during list rebuilds. The single image
reference lives for the app session and survives exclusions, selection changes
and rescans. Photo thumbnails retain their existing background generation.
The compiled UI check verifies the icon, size, play pixels and persistence.
No media files are read, modified, decoded or copied to create this icon.

v1.4.6 added a stable 1-based row index, 8-point file-list text, compact fixed
numeric columns and an expanding filename column. Camera numbers remain separate.
Totals, inclusion ticks and range selection retain their existing meanings.

Installer idle close is opt-in Windows IPC using a dedicated hidden window class
and a registered message. The running app checks progress flags, active Python
workers and modal grabs on its UI thread, then closes only if idle. Busy, timeout,
unresponsive and legacy apps block installation. No process is force-terminated.
Legacy pre-1.4.6 apps need manual closing for their first upgrade. The installer
checks the app mutex before writes; uninstall retains its running-app check.
Compiled Windows CI exercises row numbering through selection actions and the
real installer against idle, importing, uploading and legacy app fixtures. Fixtures
use disposable settings and no external connections. Installer tests verify that
busy fixtures keep running and existing photo/settings/executable sentinels survive.

Changes: visible version number, Admin development-chat link, periodic notification-only
update checks, explicit Install update control, verified shared-folder packages,
atomic EXE replacement with rollback, per-user installer with no broad file deletion.

Event Log transport and reference-sync modules are unchanged. Photo-only Event Log
payload compatibility is tested; media jobs count JPEGs as photos and report video
counts/publication in supported notes. Original naming for JPEGs is retained.
Video suffixes are preserved. Selected videos prompt once per import (default No).
The second video copy is routed either privately or to the configured Memories
video source, avoiding a fourth full-size copy. Approved MP4/MOV/M4V work with
Memories 0.8.9 direct pickup enabled; AVI/MTS/M2TS stay private. Group/Other
publication is blocked until Memories recognises their event folders.
Large Dropbox files use bounded-memory session uploads, durable offsets, pause/
resume and expired-session/uncertain-offset recovery, plus final content hashes.
Import verification is retained. SD-card deletion is permanently disabled in the engine,
and both deletion checkboxes have been removed. Legacy deletion settings are forced
off. Temporary caches can expire after verified backups without a software SD-clear
flag; cache paths and the original backup are checked before release. No Lightroom plug-in, source swapping, catalogue
editing or Memories server is included. Memories reads only the configured finished
folder; Lightroom normally exports there using matching filenames.

Data stays in the existing TPSPhotoImportBackup per-user data directory.
The updater replaces only the running importer EXE after that process exits.
It never writes to configured photo folders or the settings database.

Installer includes the application, resources, Source_and_Tests.zip and this release's
Update_Publishing files. A manager copies the notice JSON plus release ZIP into the
shared update folder. Each PC checks at startup and every 30 minutes. No auto-install.

Build: Python 3.12 on Windows, requirements.txt, PyInstaller, Inno Setup 6.
Run unittest discovery, safety_smoke_test.py, compiled module/UI self-tests and the
real Windows updater-helper test. Windows CI also installs into a temporary folder
and verifies existing sentinel photo/settings files remain unchanged.

Baseline validation from 1.4.4: all 37 Python unit checks passed locally; real Memories 0.8.9
MediaIndex accepted generated MP4/MOV from the approved destination, excluded
private/partial files, and left card bytes unchanged. compatibility_check.py can
repeat that source integration check on a developer machine with Node24/ffmpeg.
Windows CI additionally tests both answers of the actual compiled UI question,
then the Windows updater helper and installer preservation checks. No live card,
Lightroom catalogue, Event Log entry or Dropbox account is used by these checks.
