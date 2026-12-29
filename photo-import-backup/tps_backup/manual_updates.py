"""Shared-folder notifications and explicitly requested, staged Windows updates."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile
from pathlib import Path

from . import BUILD_NUMBER, UPDATE_CHANNEL

APP_EXE = 'TPS.Photo.Import.Backup.LRC.Test.exe'
FEED_NAME = 'TPS.Photo.Import.LRC.latest.json'
MAX_PACKAGE = 250 * 1024 * 1024
MAX_EXE = 220 * 1024 * 1024


class UpdateError(RuntimeError):
    pass


def digest(file):
    h = hashlib.sha256()
    with Path(file).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def atomic_json(path, obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.tps-state-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as out:
            json.dump(obj,out,indent=2);out.flush();os.fsync(out.fileno())
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def read_feed(folder):
    root=Path(folder)
    if not str(folder).strip() or not root.is_absolute():
        raise UpdateError('Choose an absolute shared update folder first.')
    feed=root/FEED_NAME
    try:
        if feed.stat().st_size>32768:raise UpdateError('Update notice is too large.')
        obj=json.loads(feed.read_text(encoding='utf-8-sig'))
    except FileNotFoundError as exc:
        raise UpdateError('No update notice found in this folder. The shop manager publishes the update ZIP and notice here.') from exc
    except (OSError,ValueError) as exc:
        raise UpdateError('Update folder unavailable or notice unreadable: '+str(exc)) from exc
    if not isinstance(obj,dict) or obj.get('schema')!='TPS-PHOTO-IMPORT-LRC-UPDATE-1' or obj.get('channel')!=UPDATE_CHANNEL:
        raise UpdateError('This is not a TPS Lightroom TEST update notice.')
    number=obj.get('build');version=obj.get('version');name=obj.get('file');size=obj.get('bytes');sha=obj.get('sha256')
    if (type(number) is not int or number<1 or number>1000000 or
        not isinstance(version,str) or len(version)>80 or not version.startswith('1.4.1-lrc-test.') or
        not isinstance(name,str) or not name.lower().endswith('.zip') or name!=Path(name).name or
        any(c in name for c in '/\\:\r\n\0') or len(name)>180 or
        type(size) is not int or size<1 or size>MAX_PACKAGE or
        not isinstance(sha,str) or len(sha)!=64 or any(c not in '0123456789abcdef' for c in sha)):
        raise UpdateError('Invalid TPS update notice fields.')
    notes=obj.get('notes','')
    if not isinstance(notes,str) or len(notes)>8000:raise UpdateError('Invalid update notes.')
    return {**obj,'available':number>BUILD_NUMBER,'folder':str(root),'package':str(root/name)}


def verify_pe(file):
    file=Path(file)
    with file.open('rb') as f:
        header=f.read(64)
        if len(header)<64 or header[:2]!=b'MZ':raise UpdateError('The update does not contain a Windows application.')
        offset=struct.unpack_from('<I',header,60)[0]
        if offset<64 or offset>file.stat().st_size-6:raise UpdateError('Invalid Windows application header.')
        f.seek(offset)
        if f.read(4)!=b'PE\0\0':raise UpdateError('Invalid Windows application signature.')


def stage_update(notice,state_root):
    # Re-read before copying. A changed feed requires a new staff review.
    current=read_feed(notice['folder'])
    for field in ('build','file','sha256','bytes','version','channel'):
        if current.get(field)!=notice.get(field):raise UpdateError('The available update changed. Check for updates and review it again.')
    if not current['available']:raise UpdateError('This version is already current; no downgrade or repeated install.')
    source=Path(current['package'])
    if source.is_symlink() or not source.is_file() or source.stat().st_size!=current['bytes']:
        raise UpdateError('Update package is missing, incomplete, or has the wrong size.')
    parent=Path(state_root)/'updates';parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='stage-',dir=parent))
    try:
        local=stage/'download.zip'
        shutil.copyfile(source,local)
        if local.stat().st_size!=current['bytes'] or digest(local)!=current['sha256']:
            raise UpdateError('Update verification failed. The installed application is unchanged.')
        with zipfile.ZipFile(local) as z:
            seen=set()
            for entry in z.infolist():
                if entry.filename in seen or entry.filename not in {APP_EXE,'RELEASE_NOTES.txt'} or entry.is_dir():
                    raise UpdateError('Unexpected, duplicate or unsafe file in update ZIP.')
                seen.add(entry.filename)
                if stat.S_ISLNK(entry.external_attr>>16) or entry.flag_bits&1:
                    raise UpdateError('Update ZIP contains a link or encrypted file.')
                if entry.file_size>(MAX_EXE if entry.filename==APP_EXE else 32768):
                    raise UpdateError('Unpacked update file is too large.')
            if APP_EXE not in seen:raise UpdateError('Update ZIP has no TPS application.')
            payload=stage/APP_EXE
            with z.open(APP_EXE) as inp,payload.open('xb') as out:
                shutil.copyfileobj(inp,out);out.flush();os.fsync(out.fileno())
        verify_pe(payload)
        atomic_json(stage/'staged.json',{'schema':'TPS-STAGED-UPDATE-1','build':current['build'],
                    'version':current['version'],'sha256':digest(payload),'payload':str(payload)})
        return stage
    except Exception:
        shutil.rmtree(stage,ignore_errors=True)
        raise


def lightroom_running():
    if os.name!='nt':return False
    try:
        done=subprocess.run(['tasklist.exe','/FI','IMAGENAME eq Lightroom.exe','/FO','CSV','/NH'],
                            capture_output=True,text=True,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
        if done.returncode:raise UpdateError('Could not check Lightroom. Close Lightroom and retry.')
        return any(line.lstrip().lower().startswith('"lightroom.exe"') for line in done.stdout.splitlines())
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise UpdateError('Could not check whether Lightroom has closed.') from exc


def prepare_apply(stage,target,parent_pid=None):
    if lightroom_running():raise UpdateError('Close Lightroom Classic before applying an update. Finished edits remain in its catalogue.')
    stage=Path(stage).resolve();target=Path(target)
    meta=json.loads((stage/'staged.json').read_text(encoding='utf-8'))
    payload=Path(meta['payload'])
    if payload.is_symlink():raise UpdateError('The staged application cannot be a link.')
    payload=payload.resolve()
    if payload.parent!=stage or payload.name!=APP_EXE or digest(payload)!=meta['sha256']:
        raise UpdateError('The staged update changed; check for updates again.')
    if target.is_symlink() or not target.is_file() or target.suffix.lower()!='.exe':
        raise UpdateError('The installed application path is not valid.')
    # This copy runs outside the app directory so Windows can release the old EXE.
    helper=stage/'TPS.Update.Helper.exe';shutil.copyfile(payload,helper)
    job={'schema':'TPS-APPLY-UPDATE-1','parent_pid':int(parent_pid or os.getpid()),
         'target':str(target.absolute()),'old_sha256':digest(target),
         'payload':str(payload),'sha256':meta['sha256'],'build':meta['build']}
    job_path=stage/'apply.json';atomic_json(job_path,job)
    return helper,job_path


def wait_for_parent(pid,timeout=60):
    if os.name!='nt':raise UpdateError('Applying this Windows update requires Windows.')
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];kernel.WaitForSingleObject.restype=wintypes.DWORD
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x00100000,False,pid)
    if not handle:
        if ctypes.get_last_error()==87:return
        raise UpdateError('Could not confirm that the previous TPS process exited.')
    try:
        if kernel.WaitForSingleObject(handle,int(timeout*1000))!=0:raise UpdateError('TPS is still running; update deferred. No installed files changed.')
    finally:kernel.CloseHandle(handle)


def apply_job(job_path,*,wait=True,restart=True):
    job_path=Path(job_path).resolve();stage=job_path.parent
    result={'status':'failed'};lock=None;candidate=None;rollback=None;target=None
    try:
        job=json.loads(job_path.read_text(encoding='utf-8'))
        if job.get('schema')!='TPS-APPLY-UPDATE-1':raise UpdateError('Invalid update job.')
        payload=Path(job['payload']);target=Path(job['target'])
        if payload.is_symlink():raise UpdateError('The staged application cannot be a link.')
        payload=payload.resolve()
        if payload.parent!=stage or payload.name!=APP_EXE or target.suffix.lower()!='.exe' or target.is_symlink():
            raise UpdateError('Unsafe update path.')
        if wait:wait_for_parent(int(job['parent_pid']))
        if lightroom_running():raise UpdateError('Lightroom reopened. Update deferred; application unchanged.')
        if digest(payload)!=job['sha256'] or digest(target)!=job['old_sha256']:
            raise UpdateError('Installed or staged application changed. No replacement made.')
        verify_pe(payload)
        lock=target.parent/'.tps-lrc-update.lock'
        try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
        except FileExistsError:
            lock=None;raise UpdateError('Another update is already applying.')
        os.close(fd)
        # Copy onto the target volume FIRST, so a local cache can update a portable
        # app on another disk/share without a cross-volume rename or partial EXE.
        candidate=target.parent/('.tps-update-'+uuid.uuid4().hex+'.tmp')
        with payload.open('rb') as inp,candidate.open('xb') as out:
            shutil.copyfileobj(inp,out);out.flush();os.fsync(out.fileno())
        if digest(candidate)!=job['sha256']:raise UpdateError('Final application copy verification failed.')
        rollback=target.parent/(target.stem+'.rollback-'+uuid.uuid4().hex[:8]+'.exe')
        os.replace(target,rollback)
        try:os.replace(candidate,target)
        except Exception:
            if not target.exists():os.replace(rollback,target)
            raise
        result={'status':'applied','build':job['build'],'rollback':str(rollback),'target':str(target)}
        atomic_json(stage/'result.json',result)
        if restart:subprocess.Popen([str(target),'--after-update'],cwd=target.parent)
        return True
    except Exception as exc:
        result={'status':'failed','error':str(exc),'target':str(target or '')}
        atomic_json(stage/'result.json',result)
        return False
    finally:
        if candidate:candidate.unlink(missing_ok=True)
        if lock:lock.unlink(missing_ok=True)


def notify_apply_failure(job_path):
    if os.name=='nt':
        import ctypes
        try:reason=json.loads((Path(job_path).parent/'result.json').read_text())['error']
        except Exception:reason='Update was not applied. Your previous application remains available.'
        ctypes.windll.user32.MessageBoxW(None,reason,'TPS manual update',0x10)
