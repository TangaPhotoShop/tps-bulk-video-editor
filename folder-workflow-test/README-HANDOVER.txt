Entry: main.py -> tps_backup/folder_ui.py. Version 1.4.2-folder-test.1.
FolderEngine subclasses the prior verified two-destination engine. Test workspace
ownership and fixed subdirectories are checked before writes. Source deletion is
unconditionally disabled. No credentials are inherited; records are sample only.
The actual Memories 0.8.8 code is patched with folder-workflow.js. Standard LRC
Add uses copy 1; normal Export overwrites copy 2. No Lua or .lrplugin is shipped.
Folder publication verifies original hashes, complete/decodable JPEGs, two stable
observations, exact filename set, and a guest-reference lease. ID remains tied
to root/path; content SHA changes preview tokens/cache filenames and index revision.
A publication crash retains its event pause until a successful repeat Refresh.
There are no permanent full-photo revisions, rollback photos, or safety caches.
Root and publication metadata persist; the Lightroom catalogue is never accessed.
All cloud and live Event Log writes are disabled for this separate field test.
Run: python -m unittest discover -s tests -v (Node 24.24.0 also required).
Windows build: python -m PyInstaller --clean --onefile --windowed --name
TPS.Photo.Import.Backup.Folder.Test --collect-all dropbox main.py
Keep final EXE next to the complete Memories folder. Runtime/tools and their
licences are reused from the user's saved Memories 0.8.5 distribution.
