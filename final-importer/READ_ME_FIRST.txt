TPS PHOTO IMPORT & BACKUP v1.4.3

1. Close the existing TPS Photo Import & Backup program.
2. Run this installer. Open TPS Photo Import & Backup normally.

Use the familiar Import Event, Backup History and Admin screens.
Admin shows the installed version and an Open development chat button.
No Lightroom plug-in or separate test-control program is installed.

NORMAL PHOTO WORK
Import and verify using TPS. Edit in Lightroom as usual. Export using the same
filenames into the finished/working folder configured for TPS Memories.
Memories must read that finished folder only, never the protected originals.
SD cards are never deleted or formatted by this app. Photographers clear cards
manually in the camera after import and backup.

The Memories application is maintained in its own project; it is not replaced
by this importer installer. This app retains its existing backup/naming rules,
Event Log reporting, Dropbox connection and temporary safety-cache management.

SOFTWARE UPDATES - MANUAL INSTALL ONLY
Admin > Shared update folder normally uses Z:\TPS PHOTO IMPORT UPDATES.
Choose the correct shared folder once if your shop uses another location.
The app checks at startup and every 30 minutes. Check for updates also works on demand.
It shows installed and available versions. Staff click Install update when ready.
Imports and Dropbox uploads must finish before installation. TPS closes and reopens.
Photos, import records and saved settings are not removed by the updater.

FOR THE MANAGER PUBLISHING AN UPDATE
The installed Update_Publishing folder contains:
  TPS.Photo.Import.latest.json
  TPS.Photo.Import.Update.1.4.3.zip
Copy the ZIP to the shared update folder first, then replace the JSON notice last.
The other PCs are notified when a genuinely newer version is published there.
A v1.4.3 PC correctly reports Up to date when the notice also says v1.4.3.
Future releases supply their own matching publication files. Never edit a release's
version number by hand to force installation; package checks must match.

The source and automated validation details are in the installed Support folder.
Existing development builds may have separate settings directories. This installer
preserves them; it does not guess which development database should become live.
