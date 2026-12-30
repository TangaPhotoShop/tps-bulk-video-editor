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
    z.writestr('RELEASE_NOTES.txt','v'+__version__+' — Familiar importer, visible versions, Admin chat link and manual software updates. Photo/video import with a per-import Memories Yes/No question. SD cards kept for manual in-camera clearing. Event Log and backup verification retained.\n')
notice={'schema':'TPS-PHOTO-IMPORT-UPDATE-1','channel':UPDATE_CHANNEL,'version':__version__,'build':BUILD_NUMBER,'file':release.name,'bytes':release.stat().st_size,'sha256':hashlib.sha256(release.read_bytes()).hexdigest(),'notes':'Import photos and camera videos. Each video import asks whether to show clips in TPS Memories. Three permanent copies per file, streaming/resumable Dropbox uploads, accurate Event Log photo counts, and SD cards always kept. Manual software installation only.'}
(publication/FEED_NAME).write_text(json.dumps(notice,indent=2),encoding='utf-8')
print('Source handover and current release publication files prepared.')
