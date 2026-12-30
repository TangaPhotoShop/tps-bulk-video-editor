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
    z.writestr('RELEASE_NOTES.txt','v'+__version__+' — Publish update button, per-PC daily status and Keep this event protection. Clear safe-to-remove SD pop-up after final verification; Dropbox continues from saved copies. Saved-folder buttons, explicit Lightroom source and working-copy roles, adjustable local-cache retention and opt-in originals/working expiry (off by default). Existing storage paths and video routing are retained.\n')
notice={'schema':'TPS-PHOTO-IMPORT-UPDATE-1','channel':UPDATE_CHANNEL,'version':__version__,'build':BUILD_NUMBER,'file':release.name,'bytes':release.stat().st_size,'sha256':hashlib.sha256(release.read_bytes()).hexdigest(),'notes':'Publish update from Admin; per-PC daily status; Keep this event switch. Safe-to-remove SD pop-up after final saved-copy checks; Dropbox uses verified saved copies. Open Lightroom source, working folder and video folder. Editable retention periods with originals/working expiry off by default and fresh cloud verification before optional saved-media deletion. Existing paths retained.'}
(publication/FEED_NAME).write_text(json.dumps(notice,indent=2),encoding='utf-8')
print('Source handover and current release publication files prepared.')
