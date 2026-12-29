Version 1.4.1-lrc-test.5 — Three-copy controlled-replacement pilot
Entry: main.py -> tps_backup/simple_ui.py, NOT the retained legacy ui.py.
ThreeCopyEngine uses existing verified-copy, naming, event-lock and Event Log helpers.
replacement.py + replacement_server.py implement the journalled SDK control protocol.
three_dropbox.py merges cloud state under a cross-process metadata lock, preserving edit journals.
TPSPhotoImportConnect.lrplugin/Control.lua renders, persists Develop settings, resets before
swapping, commits, and recovers. COMMITTING must roll forward: never restore Develop settings
or rollback bytes after publication may have been served. Only COMPLETE clears the pending prefs.
memories_source contains the patched isolated Memories server/index/lease guard.
pack_components.py produces the two embedded suite_payload ZIPs from these checked-in sources.
Legacy modules/tests are retained to verify shared primitives and previous Event Log API safety;
the current EXE exposes only the two-local-plus-Dropbox three-copy path.
Run Python 3.12 unittest discovery, safety_smoke_test.py; Node 24.24.0 is required for real
Memories index/API tests. Lua tests simulate the SDK via Lua 5.1 in Windows CI, not actual Adobe.
Build workflow .github/workflows/photo-import-lrc-test.yml runs Windows unit, compile, GUI,
manual-update EXE helper checks and packs the downloadable portable test update.
Do not claim actual Adobe Develop reset/file refresh, live Dropbox, real Event Log or six-PC
rollout validated merely because these automated checks pass. START_HERE has field test steps.
No production merge/deployment and no old photo cleanup is included.
