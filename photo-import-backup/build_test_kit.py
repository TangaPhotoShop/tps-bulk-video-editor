from pathlib import Path
import zipfile
import shutil
import hashlib

root=Path(__file__).resolve().parent
kit=root/'test-kit';kit.mkdir(exist_ok=True)
exe=root/'dist'/'TPS.Photo.Import.Backup.LRC.Test.1.exe'
shutil.copy2(exe,kit/exe.name)
shutil.copytree(root/'TPSPhotoImportConnect.lrplugin',kit/'TPSPhotoImportConnect.lrplugin',dirs_exist_ok=True)
for name in ['TEST_THIS_FIRST.txt','tps_photo_import_self_test.txt','tps_ui_self_test.txt']:
    shutil.copy2(root/name,kit/name)
with zipfile.ZipFile(kit/'TPS_Photo_Import_LRC_Test_Source.zip','w',zipfile.ZIP_DEFLATED) as z:
    for name in ['main.py','requirements.txt','safety_smoke_test.py','TEST_THIS_FIRST.txt','build_test_kit.py']:
        z.write(root/name,name)
    for folder in ['tps_backup','tests','TPSPhotoImportConnect.lrplugin','assets']:
        for p in sorted((root/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:
                z.write(p,p.relative_to(root).as_posix())
(kit/'EXE_SHA256.txt').write_text(hashlib.sha256(exe.read_bytes()).hexdigest()+'  '+exe.name+'\n',encoding='utf-8')
print('Portable test kit packaged with full source folder structure')
