from pathlib import Path
import hashlib,json,zipfile
from tps_backup import __version__,BUILD_NUMBER,UPDATE_CHANNEL
from tps_backup.manual_updates import APP_EXE,FEED_NAME
root=Path(__file__).resolve().parent
exe=root/'dist'/APP_EXE
assert exe.is_file()
with zipfile.ZipFile(root/'Source_and_Tests.zip','w',zipfile.ZIP_DEFLATED)as z:
    for p in sorted(root.rglob('*')):
        if not p.is_file()or any(x in p.parts for x in ['__pycache__','dist','build','release','Update_Publishing']):continue
        if p.name=='Source_and_Tests.zip':continue
        if p.suffix in ['.spec']:continue
        z.write(p,p.relative_to(root).as_posix())
publication=root/'Update_Publishing';publication.mkdir(exist_ok=True)
release=publication/f'TPS.Photo.Import.Update.{__version__}.zip'
with zipfile.ZipFile(release,'w',zipfile.ZIP_DEFLATED)as z:
    z.write(exe,APP_EXE)
    z.writestr('RELEASE_NOTES.txt','v'+__version__+' — Small numbered file rows, compact text and balanced columns. Installer closes only idle cooperating TPS apps; busy work blocks installation. Older builds need one manual close. Backup, Event Log, Memories and SD retention preserved.\n')
notice={'schema':'TPS-PHOTO-IMPORT-UPDATE-1','channel':UPDATE_CHANNEL,'version':__version__,'build':BUILD_NUMBER,'file':release.name,'bytes':release.stat().st_size,'sha256':hashlib.sha256(release.read_bytes()).hexdigest(),'notes':'Numbered file rows, smaller text and improved column spacing. Installer closes idle v1.4.6+ apps only; active imports/uploads/syncs block installation. Earlier builds need a manual close once. Existing import, backup, Event Log and Memories workflow retained.'}
(publication/FEED_NAME).write_text(json.dumps(notice,indent=2),encoding='utf-8')
print('Source handover and current release publication files prepared.')
