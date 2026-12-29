"""Deploy only the explicitly requested bundled component to an owned local folder."""
from __future__ import annotations
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path
from . import __version__
from .manual_updates import UpdateError, atomic_json, lightroom_running


def payload_root():
    return Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parents[1]))/'suite_payload'


def component_target(state_root,kind):
    if kind=='lightroom':return Path(state_root)/'Lightroom'/'TPSPhotoImportConnect.lrplugin'
    if kind=='memories':return Path(state_root)/'Components'/'Memories-Test-0.8.8'
    raise UpdateError('Unknown TPS component.')


def install_component(state_root,kind,*,require_lightroom_closed=True):
    if kind=='lightroom' and require_lightroom_closed and lightroom_running():
        raise UpdateError('Close Lightroom Classic before installing/updating its plug-in, then reopen it.')
    target=component_target(state_root,kind)
    archive=payload_root()/('lightroom-plugin.zip' if kind=='lightroom' else 'memories-test.zip')
    if not archive.is_file():raise UpdateError('This TPS build is missing its bundled component.')
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.is_symlink():raise UpdateError('The component destination cannot be a link.')
    expected={}
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            if info.is_dir():continue
            path=Path(info.filename)
            if path.is_absolute() or any(p in ('..','.') for p in path.parts) or '\\' in info.filename or ':' in info.filename or stat.S_ISLNK(info.external_attr>>16) or info.file_size>8*1024*1024:
                raise UpdateError('Unsafe bundled component path.')
            if info.filename in expected:raise UpdateError('Duplicate bundled component file.')
            expected[info.filename]=hashlib.sha256(z.read(info.filename)).hexdigest()
        if target.exists():
            try:owner=json.loads((target/'.tps-component.json').read_text())
            except Exception as exc:raise UpdateError('Existing component folder is not owned by this TPS app; it was left untouched.') from exc
            if owner.get('component')!=kind:raise UpdateError('Component ownership mismatch.')
            previous=owner.get('files',{})
            actual={p.relative_to(target).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in target.rglob('*') if p.is_file() and p.name!='.tps-component.json'}
            if actual!=previous:raise UpdateError('Local component files were changed. They have been preserved; resolve this before updating.')
            if actual==expected:return target
        stage=Path(tempfile.mkdtemp(prefix='.tps-component-',dir=target.parent))
        old=None
        try:
            for info in z.infolist():
                if info.is_dir():continue
                dest=stage/info.filename;dest.parent.mkdir(parents=True,exist_ok=True)
                with z.open(info) as inp,dest.open('xb') as out:shutil.copyfileobj(inp,out)
                if hashlib.sha256(dest.read_bytes()).hexdigest()!=expected[info.filename]:raise UpdateError('Component verification failed.')
            atomic_json(stage/'.tps-component.json',{'component':kind,'version':__version__,'files':expected})
            if target.exists():
                old=target.parent/(target.name+'.previous-'+uuid.uuid4().hex[:8]);os.replace(target,old)
            try:os.replace(stage,target)
            except Exception:
                if old and not target.exists():os.replace(old,target)
                raise
            return target
        finally:
            if stage.exists():shutil.rmtree(stage,ignore_errors=True)
