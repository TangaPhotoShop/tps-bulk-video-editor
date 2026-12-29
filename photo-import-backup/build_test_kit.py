from pathlib import Path
import zipfile
import shutil
import hashlib
import json
from tps_backup import __version__,BUILD_NUMBER,UPDATE_CHANNEL
from tps_backup.manual_updates import APP_EXE,FEED_NAME

root=Path(__file__).resolve().parent
kit=root/'test-kit';kit.mkdir(exist_ok=True)
exe=root/'dist'/APP_EXE
shutil.copy2(exe,kit/exe.name)
shutil.copy2(root/'START_HERE.txt',kit/'START_HERE.txt')
for name in ['tps_photo_import_self_test.txt','tps_ui_self_test.txt','tps_updater_self_test.txt']:
    shutil.copy2(root/name,kit/name)
with zipfile.ZipFile(kit/'TPS_Source_and_Tests.zip','w',zipfile.ZIP_DEFLATED) as z:
    for name in ['main.py','requirements.txt','safety_smoke_test.py','START_HERE.txt','build_test_kit.py','pack_components.py','README-HANDOVER.txt']:
        z.write(root/name,name)
    for folder in ['tps_backup','tests','TPSPhotoImportConnect.lrplugin','assets','suite_payload','memories_source']:
        for p in sorted((root/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:z.write(p,p.relative_to(root).as_posix())
publication=kit/'Update_Publishing';publication.mkdir()
release=publication/('TPS_Photo_Import_LRC_Update_'+str(BUILD_NUMBER)+'.zip')
with zipfile.ZipFile(release,'w',zipfile.ZIP_DEFLATED) as z:
    z.write(exe,APP_EXE);z.writestr('RELEASE_NOTES.txt','Three retained photo copies. Controlled working replacement, Start again from original, guest selection guard, crash recovery, manual updates.\n')
manifest={'schema':'TPS-PHOTO-IMPORT-LRC-UPDATE-1','channel':UPDATE_CHANNEL,'version':__version__,'build':BUILD_NUMBER,'file':release.name,'bytes':release.stat().st_size,'sha256':hashlib.sha256(release.read_bytes()).hexdigest(),'notes':'THREE COPY TEST 5: controlled working replacement, Start again from original, guarded Memories approval, no permanent photo cache or revisions. Manual install only.'}
(publication/FEED_NAME).write_text(json.dumps(manifest,indent=2),encoding='utf-8')
(kit/'EXE_SHA256.txt').write_text(hashlib.sha256(exe.read_bytes()).hexdigest()+'  '+exe.name+'\n',encoding='utf-8')
print('Single-app suite packaged with update publication files and complete source')
