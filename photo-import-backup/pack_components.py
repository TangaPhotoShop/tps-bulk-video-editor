from pathlib import Path
import zipfile
root=Path(__file__).resolve().parent
for folder,name in [('TPSPhotoImportConnect.lrplugin','lightroom-plugin.zip'),('memories_source','memories-test.zip')]:
    with zipfile.ZipFile(root/'suite_payload'/name,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted((root/folder).rglob('*')):
            if p.is_file()and'__pycache__'not in p.parts:z.write(p,p.relative_to(root/folder).as_posix())
print('Embedded components rebuilt from the current test source.')
