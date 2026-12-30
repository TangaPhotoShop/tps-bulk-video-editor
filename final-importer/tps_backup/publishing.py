"""Publish a verified current release ZIP first, and its notice atomically last."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import uuid
import zipfile

from . import __version__, BUILD_NUMBER, UPDATE_CHANNEL
from .manual_updates import APP_EXE, FEED_NAME, UpdateError, atomic_json, digest, read_feed


def _archive_matches(archive, executable):
    if archive.is_symlink() or not archive.is_file(): return False
    with zipfile.ZipFile(archive) as z:
        if sorted(z.namelist()) not in ([APP_EXE], sorted([APP_EXE, 'RELEASE_NOTES.txt'])):
            return False
        if z.getinfo(APP_EXE).file_size != Path(executable).stat().st_size: return False
        h = hashlib.sha256()
        with z.open(APP_EXE) as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b''): h.update(chunk)
        return h.hexdigest() == digest(executable)


def current_release(executable, state_root):
    executable = Path(executable)
    source = executable.parent / 'Update_Publishing'
    try:
        if (source / FEED_NAME).is_file():
            notice = read_feed(source)
            archive = Path(notice['package'])
            if (notice['version'] == __version__ and notice['build'] == BUILD_NUMBER
                    and archive.stat().st_size == notice['bytes'] and digest(archive) == notice['sha256']
                    and _archive_matches(archive, executable)):
                return notice
    except (OSError, ValueError, UpdateError, zipfile.BadZipFile):
        pass
    # Admin updates retain the actual downloaded ZIP, even when the installed
    # publisher-support folder belongs to an older installer.
    for meta_path in sorted((Path(state_root) / 'updates').glob('stage-*/staged.json'), reverse=True):
        try:
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            archive = meta_path.parent / 'download.zip'
            if (meta.get('version') == __version__ and meta.get('build') == BUILD_NUMBER
                    and _archive_matches(archive, executable)):
                return dict(schema='TPS-PHOTO-IMPORT-UPDATE-1', channel=UPDATE_CHANNEL,
                    version=__version__, build=BUILD_NUMBER,
                    file=f'TPS.Photo.Import.Update.{__version__}.zip', bytes=archive.stat().st_size,
                    sha256=digest(archive), notes='Current installed TPS Photo Import release.',
                    package=str(archive))
        except (OSError, ValueError, zipfile.BadZipFile):
            continue
    raise UpdateError('This PC has no matching release package. Run the latest installer on this PC once, then Publish update.')


def publish_release(notice, target, protected_roots=()):
    if notice.get('version') != __version__ or notice.get('build') != BUILD_NUMBER:
        raise UpdateError('Only this verified installed version can be published.')
    if notice.get('file') != Path(notice.get('file', '')).name or any(c in notice.get('file', '') for c in '/\\:'):
        raise UpdateError('Invalid package filename.')
    root = Path(target)
    if not root.is_absolute() or root.parent == root:
        raise UpdateError('Choose a dedicated absolute shared update folder.')
    for raw in protected_roots:
        if raw:
            other = Path(raw).resolve(); resolved = root.resolve()
            if resolved == other or resolved.is_relative_to(other) or other.is_relative_to(resolved):
                raise UpdateError('The update folder must be separate from media and safety-cache folders.')
    if root.is_symlink() or (hasattr(root, 'is_junction') and root.is_junction()):
        raise UpdateError('The publication folder cannot be a filesystem link.')
    root.mkdir(parents=True, exist_ok=True)
    lock = root / '.TPS-UPDATE-PUBLISH.lock'; owned = False
    temporary = root / ('.TPS-publishing-' + uuid.uuid4().hex + '.tmp')
    try:
        with lock.open('x') as handle:
            owned = True; handle.write(str(os.getpid()))
        if (root / FEED_NAME).exists():
            existing = read_feed(root)
            if existing['build'] > notice['build']:
                raise UpdateError('A newer update is already published. No downgrade was published.')
            if existing['build'] == notice['build'] and existing['sha256'] != notice['sha256']:
                raise UpdateError('That version is already published with different bytes. No notice was replaced.')
        archive = Path(notice['package'])
        if archive.stat().st_size != notice['bytes'] or digest(archive) != notice['sha256']:
            raise UpdateError('The source package changed. Nothing was published.')
        with archive.open('rb') as source, temporary.open('xb') as output:
            shutil.copyfileobj(source, output, 1024 * 1024); output.flush(); os.fsync(output.fileno())
        if temporary.stat().st_size != notice['bytes'] or digest(temporary) != notice['sha256']:
            raise UpdateError('Shared-folder verification failed. The previous notice remains intact.')
        os.replace(temporary, root / notice['file'])
        fields = ('schema', 'channel', 'version', 'build', 'file', 'bytes', 'sha256', 'notes')
        atomic_json(root / FEED_NAME, {k: notice[k] for k in fields})
        return f"Published v{notice['version']} to {root}. Other PCs can Check for updates; installation remains manual."
    finally:
        temporary.unlink(missing_ok=True)
        if owned: lock.unlink(missing_ok=True)


def compiled_publishing_self_test(executable):
    import tempfile
    from .manual_updates import atomic_json
    with tempfile.TemporaryDirectory(prefix='tps-publish-check-') as temp:
        notice = current_release(executable, temp)
        target = Path(temp) / 'shared-updates'
        publish_release(notice, target)
        feed = read_feed(target)
        assert feed['version'] == __version__ and feed['build'] == BUILD_NUMBER
        assert digest(Path(feed['package'])) == notice['sha256']
        assert not feed['available']
        publish_release(notice, target)
    Path('tps_publishing_self_test.txt').write_text('OK actual installed EXE: matching release verified; ZIP published and hashed; notice published last; repeat publication safe; temporary share only', encoding='utf-8')
