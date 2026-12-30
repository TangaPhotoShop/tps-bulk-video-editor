TPS PHOTO IMPORT & BACKUP v1.4.7

1. Finish any imports and uploads before installing.
2. Run this installer. Idle TPS v1.4.6+ windows close automatically.
   Busy windows stay running and installation is blocked until their work finishes.
   Earlier builds need a manual close for this first upgrade, because they cannot
   confirm idle status to the installer. There is no forced termination.
3. Launch TPS when installation finishes.

Use the familiar Import Event, Backup History and Admin screens.
Admin shows the installed version and an Open development chat button.
No Lightroom plug-in or separate test-control program is installed.

FILE LIST
Video rows show a generic film/play icon immediately. Photo thumbnails stay as usual.
The icon is shared in memory; no video decoding or extra media copies are needed.
Each file now has a small row number (#): 1, 2, 3 and so on, including excluded rows.
File no. remains the camera file number. Smaller text and compact fixed columns
leave the filename column more room; only the filename column expands.

FILE COUNTS
Above the file list, Total / Selected / Excluded stay visible while choosing files.
A second line shows selected and total photos, selected and total videos, and the
selected size. Counts follow the import ticks and update with all selection actions.

NORMAL PHOTO WORK
Import and verify using TPS. Edit in Lightroom as usual. Export using the same
filenames into the finished/working folder configured for TPS Memories.
Memories must read that finished folder only, never the protected originals.
SD cards are never deleted or formatted by this app. Photographers clear cards
manually in the camera after import and backup.

The Memories application is maintained in its own project; it is not replaced
by this importer installer. This app retains its existing backup/naming rules,
Event Log reporting, Dropbox connection and temporary safety-cache management.

VIDEO IMPORT - ASK ON EACH IMPORT
Camera MP4, MOV, M4V, AVI, MTS and M2TS files appear beside JPEGs in the card list.
Select what to import. When selected videos are present, TPS asks:
  Show these videos in TPS Memories?
  Yes: back up; the second copy of MP4/MOV/M4V goes to the finished-video folder.
  No: back up privately; no videos go into the Memories source.
The answer is only for that import; the next import asks again (default No).
AVI/MTS/M2TS are backed up privately without conversion. Their format is retained.
Memories 0.8.9 recognises ATV, Desert, Dolphin, Sunset and Whale event folders;
Group/Other video imports currently need No until Memories supports those folders.

ONE-TIME VIDEO FOLDER CONNECTION
In TPS Importer Admin choose the existing TPS Memories finished-video folder
(default Z:\TPS MEMORIES READY\VIDEOS). It must be separate from original,
working-photo and private-video backup locations. In Memories Admin set the video
source to that SAME folder. Tick: Automatically include finished videos without
a publication marker. This is off by default in Memories 0.8.9.
This installer does not change Memories settings on another computer.
Memories picks up approved clips after its normal file-stability check (about a
minute); its own FFmpeg preview tools must be installed. No routine reimport step.

Each imported media file has three retained destinations: protected original,
second copy (private OR finished-video, never both), and Dropbox original backup.
Temporary safety-cache retention remains in Admin. Dropbox videos use chunked,
resumable uploads with content-hash verification, including files above 150 MB.
Event Log guest/bike fields and photo counts stay accurate. Video counts and the
Memories choice are sent in Event Log notes; no new server-side video chart is added.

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
  TPS.Photo.Import.Update.1.4.7.zip
Copy the ZIP to the shared update folder first, then replace the JSON notice last.
The other PCs are notified when a genuinely newer version is published there.
A v1.4.7 PC correctly reports Up to date when the notice also says v1.4.7.
Future releases supply their own matching publication files. Never edit a release's
version number by hand to force installation; package checks must match.

The source and automated validation details are in the installed Support folder.
Existing development builds may have separate settings directories. This installer
preserves them; it does not guess which development database should become live.
