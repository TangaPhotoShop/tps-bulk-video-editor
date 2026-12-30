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
    z.writestr('RELEASE_NOTES.txt','v'+__version__+' — Video files now show a generic film/play thumbnail immediately. Photo previews, numbered rows, file counts, idle-only installer close, backup verification, Event Log, Memories and SD retention are preserved.\n')
notice={'schema':'TPS-PHOTO-IMPORT-UPDATE-1','channel':UPDATE_CHANNEL,'version':__version__,'build':BUILD_NUMBER,'file':release.name,'bytes':release.stat().st_size,'sha256':hashlib.sha256(release.read_bytes()).hexdigest(),'notes':'Generic video thumbnail with a clear play symbol. Appears immediately for each video and stays visible through selection changes. Existing photo previews, row numbers, file counts, backup verification and idle-only installer close retained.'}
(publication/FEED_NAME).write_text(json.dumps(notice,indent=2),encoding='utf-8')
print('Source handover and current release publication files prepared.')
