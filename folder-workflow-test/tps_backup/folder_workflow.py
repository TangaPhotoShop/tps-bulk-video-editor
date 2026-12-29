"""Plugin-free, closed test workspace. Never opens Lightroom or a live service."""
from __future__ import annotations
import json, os, shutil, stat, subprocess, sys, time, uuid
from pathlib import Path
from urllib.request import Request, urlopen
from PIL import Image, ImageDraw
from .storage import Storage
from .three_copy import ThreeCopyEngine, publication
from .backup_engine import BackupError, sha256_file

OWNER = 'TPS-FOLDER-WORKFLOW-TEST-1'
PORT = 8898
EXE_NAME = 'TPS.Photo.Import.Backup.Folder.Test.exe'


def normal_folder(path):
    p = Path(path)
    for item in (p, *p.parents):
        if item.is_symlink() or (hasattr(item, 'is_junction') and item.is_junction()):
            raise BackupError('Test folders cannot be links or junctions.')
    return p.resolve()


def create_workspace(parent):
    parent = normal_folder(parent)
    if not parent.is_dir():
        raise BackupError('Choose an existing parent folder.')
    root = parent / 'TPS_FOLDER_WORKFLOW_TEST_1'
    if root.exists():
        require_workspace(root)
    else:
        root.mkdir()
        (root / '.TPS-FOLDER-TEST.json').write_text(json.dumps({'schema': OWNER, 'id': uuid.uuid4().hex}), encoding='utf-8')
    for name in ('Originals', 'Memories', 'Empty Videos', 'Sample Card'):
        (root / name).mkdir(exist_ok=True)
        normal_folder(root / name)
    return root


def require_workspace(root):
    root = normal_folder(root)
    if root.name != 'TPS_FOLDER_WORKFLOW_TEST_1':
        raise BackupError('Only the dedicated TPS_FOLDER_WORKFLOW_TEST_1 folder can be used by this test.')
    try:
        marker = json.loads((root / '.TPS-FOLDER-TEST.json').read_text(encoding='utf-8'))
        assert marker['schema'] == OWNER and len(marker['id']) == 32
    except Exception as exc:
        raise BackupError('This is not an owned folder-workflow test workspace. Existing files were left alone.') from exc
    return root


def configure(storage, root):
    root = require_workspace(root)
    # A pilot can never inherit credentials or a real-record switch from an old database.
    for key, value in {'folder_test_root': str(root), 'backup1_path': str(root/'Originals'), 'backup2_path': str(root/'Memories'),
                       'eventlog_enabled': False, 'eventlog_api_key': '', 'eventlog_record_mode': 'sample',
                       'dropbox_enabled': False, 'dropbox_refresh_token': '', 'lightroom_enabled': False,
                       'delete_after_verified_default': False}.items():
        storage.set_setting(key, value)
    return root


def sample_card(root):
    root = require_workspace(root)
    card = root/'Sample Card'
    (card/'.TPS-SAMPLE-SOURCE').write_text('Artificial sample card. Never uploaded.\n', encoding='utf-8')
    for n, color in [(123, '#1479a1'), (456, '#a65d29'), (789, '#287b58')]:
        p = card/f'DSC_{n:04}.JPG'
        if not p.exists():
            image = Image.new('RGB', (1800, 1200), color)
            draw = ImageDraw.Draw(image)
            draw.rectangle((150,150,1650,1050), outline='white', width=12)
            draw.text((250,250), f'TPS FOLDER TEST - PHOTO {n}\nEdit exposure / crop in Lightroom, then export to Memories.', fill='white', font_size=36)
            image.save(p, 'JPEG', quality=95)
    return card


class FolderEngine(ThreeCopyEngine):
    def _check(self):
        root = require_workspace(self.storage.get_setting('folder_test_root', ''))
        for key, name in [('backup1_path','Originals'),('backup2_path','Memories')]:
            if normal_folder(self.storage.get_setting(key,'')) != normal_folder(root/name):
                raise BackupError('This test can write only to its own Originals and Memories folders.')
        configure(self.storage, root)
        return root

    def run_normal(self, spec, progress=None):
        root = self._check()
        source = normal_folder(spec.source_path)
        for p in (root/'Originals', root/'Memories'):
            if source == p or p in source.parents or source in p.parents:
                raise BackupError('Choose a card or a separate source folder, outside Originals and Memories.')
        return super().run_normal(spec, progress)

    def resume_import(self, job_id, progress=None):
        self._check()
        m = self.storage.load_manifest(job_id)
        if m and m.get('backups',{}).get('backup2',{}).get('status') == 'verified':
            raise BackupError('This import is already complete. Use Edit event and Refresh photos for Lightroom exports.')
        return super().resume_import(job_id, progress)

    def _continue(self, m, progress=None):
        result = super()._continue(m, progress)
        # Publish the initial straight copies; later publication is controlled by Memories.
        result['approved'] = {x['renamed']: {'size':x['size'], 'sha256':x['sha256']} for x in result['selected_files']}
        result['workflow'] = 'folder-test-1'
        result['backups']['dropbox']['status'] = 'pending'
        self._persist(result)
        publication(result)
        marker = Path(result['backups']['backup2']['path'])/'TPS-PUBLISHED.json'
        obj = json.loads(marker.read_text())
        obj.update(folderWorkflow=True, revision=1, publishedAt=result['created_at'])
        from .lightroom_bridge import _atomic_write
        _atomic_write(marker, json.dumps(obj))
        for x in result['selected_files']:
            p = Path(result['backups']['backup1']['path'])/x['renamed']
            p.chmod(stat.S_IREAD | (stat.S_IRGRP|stat.S_IROTH if os.name!='nt' else 0))
        (Path(result['backups']['backup2']['path'])/'TPS-LRC-READY.tsv').unlink(missing_ok=True)
        (Path(self.storage.get_setting('backup2_path'))/'TPS-THREE-CONNECTION.tsv').unlink(missing_ok=True)
        # Queue is local-only; source cards and live statistics are never modified.
        self.eventlog.queue(result['job_id'], self._event_payload(result))
        self.eventlog.try_send_job(result['job_id'])
        return result

    def _event_payload(self, m):
        p = super()._event_payload(m)
        p.update(record_mode='sample', workflow='folder-test-1')
        return p


class MemoriesProcess:
    def __init__(self, storage):
        self.storage=storage; self.process=None; self.token=None
    def location(self):
        return (Path(sys.executable).parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1])/'Memories'
    def request(self, action, body=None):
        if not self.token or not self.process or self.process.poll() is not None:
            raise BackupError('Open Memories test first.')
        req=Request(f'http://127.0.0.1:{PORT}/local-folder/{action}',
                    data=json.dumps(body or {}).encode(), method='POST',
                    headers={'Content-Type':'application/json','X-TPS-Control':self.token})
        try:
            with urlopen(req, timeout=120) as r: return json.load(r)
        except Exception as exc:
            if hasattr(exc,'read'):
                try: raise BackupError(json.loads(exc.read()).get('error','Memories could not complete the check.')) from exc
                except (ValueError,AttributeError): pass
            raise
    def start(self, pin):
        if self.process and self.process.poll() is None: return
        root=require_workspace(self.storage.get_setting('folder_test_root',''))
        app=self.location()
        # Hashes come from the package, and never from a live installation.
        inventory=json.loads((app/'payload-sha256.json').read_text())
        for rel, sha in inventory.items():
            p=app/rel
            if normal_folder(p.parent) != p.parent.resolve() or p.is_symlink() or not p.is_file() or sha256_file(p)!=sha:
                raise BackupError('Bundled Memories file failed verification: '+rel)
        import socket
        with socket.socket() as s:
            s.settimeout(1)
            if s.connect_ex(('127.0.0.1',PORT))==0:
                raise BackupError('The separate test port is in use. Close the other folder test; leave the live server alone.')
        data=self.storage.db_path.parent/'Memories Data';data.mkdir(exist_ok=True)
        normal_folder(data)
        self.token=uuid.uuid4().hex+uuid.uuid4().hex
        env={k:v for k,v in os.environ.items() if not k.startswith('TPS_MEMORIES_') and k!='TPS_FOLDER_TEST_ROOT'}
        env.update(TPS_MEMORIES_CONTROL_TOKEN=self.token, TPS_MEMORIES_TEST_PIN=pin, TPS_FOLDER_TEST_ROOT=str(root))
        exe=app/'runtime/node.exe' if os.name=='nt' else Path(shutil.which('node') or '')
        if not exe.is_file(): raise BackupError('The bundled test runtime is missing.')
        self.log=(data/'launcher.log').open('ab')
        self.process=subprocess.Popen([str(exe), str(app/'app/server/server.js'), '--test','--isolated-test','--port',str(PORT),'--data-dir',str(data)],
                                      cwd=app,env=env,stdout=self.log,stderr=self.log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        for _ in range(120):
            if self.process.poll() is not None:raise BackupError('Memories test stopped. See '+str(data/'launcher.log'))
            try:
                self.request('status');return
            except Exception:time.sleep(.1)
        raise BackupError('Memories did not start. See the test launcher.log.')
    def stop(self):
        if self.process and self.process.poll() is None:
            try:
                req=Request(f'http://127.0.0.1:{PORT}/local-control/stop', data=b'{}', method='POST', headers={'X-TPS-Control':self.token,'Content-Type':'application/json'})
                with urlopen(req,timeout=4): pass
                self.process.wait(timeout=6)
            except Exception:
                # Terminate only the process this instance created, never another server.
                self.process.terminate()
        if hasattr(self,'log'):self.log.close()
