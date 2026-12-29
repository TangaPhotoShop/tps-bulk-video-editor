"""Exercise the actual Windows EXE helper against a disposable application copy."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from . import BUILD_NUMBER
from .manual_updates import APP_EXE,FEED_NAME,digest,atomic_json,read_feed,stage_update,prepare_apply


def start_executable_update_test():
    root=Path(tempfile.mkdtemp(prefix='tps-update-smoke-'))
    app=root/'app';share=root/'share';state=root/'state'
    for p in [app,share,state]:p.mkdir()
    target=app/APP_EXE;shutil.copyfile(sys.executable,target)
    release=share/'self-test.zip'
    with zipfile.ZipFile(release,'w',zipfile.ZIP_DEFLATED) as z:z.write(sys.executable,APP_EXE)
    atomic_json(share/FEED_NAME,{'schema':'TPS-PHOTO-IMPORT-LRC-UPDATE-1','channel':'lrc-test','version':'1.4.1-lrc-test.'+str(BUILD_NUMBER+1),'build':BUILD_NUMBER+1,'file':release.name,'bytes':release.stat().st_size,'sha256':digest(release),'notes':'Disposable helper smoke test'})
    stage=stage_update(read_feed(share),state)
    helper,job=prepare_apply(stage,target,parent_pid=os.getpid())
    atomic_json(Path.cwd()/'tps_update_self_test.json',{'result':str(stage/'result.json'),'target':str(target),'expected':digest(sys.executable)})
    subprocess.Popen([str(helper),'--apply-update-test',str(job)],cwd=stage,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
