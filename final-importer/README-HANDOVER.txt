TPS PHOTO IMPORT & BACKUP v1.4.3
Baseline: verified v1.4.0 source, commit a252c2738ba1823b2704cf056886b24de45386d8.
This is a new release using the familiar Import Event / Backup History / Admin UI.
It is not represented as a recovered exact dev.5 source snapshot.

Changes: visible version number, Admin development-chat link, periodic notification-only
update checks, explicit Install update control, verified shared-folder packages,
atomic EXE replacement with rollback, per-user installer with no broad file deletion.

Dropbox, Event Log and reference-sync modules are unchanged. Import verification
and naming are retained. SD-card deletion is permanently disabled in the engine,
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
