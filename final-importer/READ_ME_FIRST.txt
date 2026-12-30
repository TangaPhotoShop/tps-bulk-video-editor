TPS PHOTO IMPORT & BACKUP v1.4.10

1. Finish any imports and uploads before installing.
2. Run this installer. Idle TPS v1.4.6+ windows close automatically.
   Busy windows stay running and installation is blocked until their work finishes.
   Earlier builds need a manual close for this first upgrade, because they cannot
   confirm idle status to the installer. There is no forced termination.
3. Launch TPS when installation finishes.

Use the familiar Import Event, Backup History and Admin screens.
Admin shows the installed version and an Open development chat button.
No Lightroom plug-in or separate test-control program is installed.

AFTER IMPORT
After final local-cache + Backup 1 + Backup 2 verification, a pop-up says it is
safe to eject and remove the SD card. Dropbox reads saved copies, not the card.
Keep TPS open until uploads finish. Emergency/incomplete jobs do not get this notice.

SAVED FOLDER BUTTONS
Show Lightroom folder opens the PARENT and selects the recorded Backup 1 event
folder. It does not open its files or launch Lightroom. Import that folder with
Lightroom Add. The button enables only after final verified import completion,
without waiting for Dropbox. It clears when the next import starts. Interrupted,
failed and emergency-only jobs cannot enable it. The same button in Backup History
works for a selected fully verified job. No storage paths or filenames change.
Working / Memories opens the recorded Backup 2 photo folder: export finished JPEGs
here with matching filenames, replacing prior working exports. Open videos finds
the recorded second video copy. Approved videos currently use the separate Memories
video source; backup-only videos stay private in Backup 2. Folder buttons also work
for the selected job in Backup History. Existing paths and media are not rearranged.
Your configured Memories photo source must match the finished working destination.
Some older originals-named folders are blocked by Memories; choose a dedicated
finished destination in both apps. This installer does not change Memories settings.

DAILY STATUS AND KEEP EVENT
The header shows imports saved today on THIS PC and all local jobs waiting for
Dropbox or Event Log. This is not a combined report from every shop computer.
In Backup History, select a job and tick Keep this event. It protects its originals
and working media from expiry, while the temporary cache can still clear safely.
Unticking asks before allowing the current Admin retention policy to apply again.

AUTOMATIC CLEANUP
Admin has editable retention days. Zero means keep indefinitely.
Local safety cache defaults to 7 days and requires verified saved copies + Dropbox.
Checks run at startup, hourly and after uploads, while other work is idle.
Main originals and working/finished media default to 0: no saved-media deletion.
Enabling their expiry requires an explicit Admin confirmation. Preview shows
currently eligible recorded jobs without deleting anything. The temporary cache
must be safely released first. Recent Lightroom exports get a full retention period.
Before saved-media expiry, Dropbox originals are freshly checked for matching size
and content hash. If unavailable, changed or missing, local files are kept.
Only recorded files under the current configured roots can be removed. Unknown files,
changed/linked locations, active import locks and TPS-KEEP markers prevent cleanup.
Original expiry makes Lightroom sources unavailable; working expiry removes edited
exports, which are not the originals backed up in Dropbox. Keep history/manifest
metadata for audit. SD cards, Dropbox files and emergency storage are not auto-cleared.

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

SOFTWARE UPDATES - ONLINE, MANUAL INSTALL ONLY
Checks the TPS update service on Railway at startup and every 30 minutes.
Admin > Check for updates checks immediately. No shared update folder, network
drive or GitHub sign-in is needed on any workstation. GitHub builds/tests each
release and publishes the verified package automatically.
Staff see installed/available versions, then click Install update when ready.
No package downloads or installs happen before that click and confirmation.
Imports, Dropbox uploads and other current work must finish before installation.
The download is checked for size, SHA-256, archive contents and Windows EXE format.
TPS closes, installs the verified update and reopens. The previous EXE is retained
for rollback. Photos, import records and settings are kept. Offline checks say
unavailable; they do not claim Up to date. Normal importing works offline.

FIRST ONLINE UPGRADE
Install the current installer once on PCs older than v1.4.9; those old apps only
know shared folders. PCs on v1.4.9 or later can use Admin > Install update.
No uninstall is needed. Finish work before running the installer. After this one
upgrade, each PC finds future releases online. An idle supported app can close
safely for installation; busy apps are never forcibly terminated.
A PC running v1.4.10 says Up to date while 1.4.10 is the latest release.

Source and automated validation details are in the installed Support folder.
Existing development builds may have separate settings directories. This installer
preserves them; it does not guess which development database should become live.
