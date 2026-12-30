TPS PHOTO IMPORT & BACKUP v1.4.5
Baseline: verified v1.4.0 source, commit a252c2738ba1823b2704cf056886b24de45386d8.
This is a new release using the familiar Import Event / Backup History / Admin UI.
It is not represented as a recovered exact dev.5 source snapshot.

v1.4.5 adds a prominent file-count strip above the file list: Total, Selected and
Excluded. A separate line shows photo/video selected totals and selected bytes.
The strip wraps with the panel width rather than competing with the heading.
Counts refresh after scan, toggles, all/none, inversion, exclusions, ranges and reset.
Import engine, naming, Dropbox, Event Log, Memories routing and SD safety are unchanged
from the user-confirmed working v1.4.4. Windows UI checks exercise the counters using
the actual packaged selection controls, including the empty-screen reset.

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
