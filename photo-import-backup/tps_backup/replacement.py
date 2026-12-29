"""Journalled same-name replacement. Photo rollback bytes exist only while unfinished."""
from pathlib import Path
import copy,json,os,secrets,shutil,socket,threading,urllib.request,uuid
from PIL import Image
from .three_copy import load_event,save_ready,publication,ThreeCopyEngine,disjoint
from .backup_engine import BackupError,sha256_file
from .manual_updates import atomic_json

def process_exited(pid):
    if os.name=='nt':
        from .manual_updates import wait_for_parent
        try:wait_for_parent(pid,timeout=0);return True
        except Exception:return False
    try:os.kill(pid,0);return False
    except ProcessLookupError:return True
    except OSError:return False

class MemoriesGuard:
    def __init__(self,storage,base='http://127.0.0.1:8878'):self.storage=storage;self.base=base
    def call(self,action,**body):
        token=self.storage.get_setting('three_memories_token','')
        if len(token)!=64:raise BackupError('Connect the bundled Memories three-copy test in Setup first.')
        req=urllib.request.Request(self.base+'/local-three/'+action,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','X-TPS-Three-Token':token})
        try:
            with urllib.request.urlopen(req,timeout=30) as r:return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:message=json.loads(e.read())['error']
            except Exception:message='Memories could not authorise replacement.'
            raise BackupError(message) from None

class Replacement:
    def __init__(self,storage,guard=None):
        self.storage=storage;self.guard=guard or MemoriesGuard(storage);self.engine=ThreeCopyEngine(storage);self.lock=threading.RLock()
        self.owner=storage.get_setting('three_workstation_id')
        if not self.owner:self.owner=uuid.uuid4().hex;storage.set_setting('three_workstation_id',self.owner)
    def temp_root(self):
        root=Path(self.storage.get_setting('backup2_path','')).resolve(strict=True)/'.TPS-TEMP'
        if root.is_symlink():raise BackupError('Temporary folder cannot be a link.')
        root.mkdir(exist_ok=True);return root
    def cleanup_orphan_renders(self):
        raw=self.storage.get_setting('backup2_path','')
        if not raw or not Path(raw).is_dir():return 0
        root=self.temp_root();references={Path(json.loads(p.read_text(encoding='utf-8'))['stage']).resolve() for p in root.parent.glob('*/.TPS-TRANSACTION.json')};count=0
        for stage in root.iterdir():
            try:
                if stage.is_symlink()or not stage.is_dir()or stage.resolve() in references or any((stage/'old').iterdir()):continue
                owner=json.loads((stage/'owner.json').read_text())
                if owner['machine']!=socket.gethostname()or owner['pid']==os.getpid():continue
                if not process_exited(owner['pid']):continue
                shutil.rmtree(self.stage(str(stage)));count+=1
            except Exception:continue
        return count
    def allocate(self):
        stage=self.temp_root()/uuid.uuid4().hex;stage.mkdir();(stage/'new').mkdir();(stage/'old').mkdir();atomic_json(stage/'owner.json',{'machine':socket.gethostname(),'pid':os.getpid()});return {'stage':str(stage)}
    def stage(self,raw):
        p=Path(raw)
        if not p.is_absolute() or p.is_symlink() or p.parent.resolve()!=self.temp_root() or len(p.name)!=32 or any(c not in '0123456789abcdef' for c in p.name):raise BackupError('Invalid temporary export folder.')
        if not p.is_dir() or any((p/n).is_symlink() for n in ('new','old')):raise BackupError('Temporary export unavailable.')
        return p
    @staticmethod
    def verify(path,item,jpeg=False):
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=item['size'] or sha256_file(path)!=item['sha256']:raise BackupError('File verification failed: '+path.name)
        if jpeg:
            with Image.open(path) as im:
                if im.format!='JPEG':raise BackupError('Replacement must be a JPEG.')
                im.verify()
            with Image.open(path) as im:im.load()
    def _save(self,m):
        self.engine._persist(m)
        tx=m.get('transaction')
        if tx:atomic_json(Path(m['backups']['backup2']['path'])/'.TPS-TRANSACTION.json',tx)
    def clean(self,raw):
        stage=self.stage(raw)
        # Never discard rollback bytes or an allocated transaction.
        if any((stage/'old').iterdir()):raise BackupError('Recovery is required before temporary files can be cleared.')
        for row in self.storage.list_jobs():
            m=self.storage.load_manifest(row['id']) or {}
            if m.get('transaction',{}).get('stage')==str(stage):raise BackupError('Temporary export belongs to an unfinished replacement.')
        shutil.rmtree(stage);return {'state':'CLEANED'}
    def prepare(self,event,names,stage=None,restore=False):
        allocated=stage or self.allocate()['stage']
        try:return self._prepare(event,names,allocated,restore)
        except Exception:
            try:
                path=self.stage(allocated)
                referenced=any(path.resolve()==Path(json.loads(p.read_text(encoding='utf-8'))['stage']).resolve() for p in self.temp_root().parent.glob('*/.TPS-TRANSACTION.json'))
                if not referenced and not any((path/'old').iterdir()):shutil.rmtree(path)
            except Exception:pass
            raise
    def _prepare(self,event,names,stage=None,restore=False):
        with self.lock:
            m=load_event(self.storage,event)
            if m.get('transaction'):raise BackupError('Recover the interrupted replacement first.')
            working=Path(m['backups']['backup2']['path']);original=Path(m['backups']['backup1']['path'])
            if working.is_symlink() or original.is_symlink():raise BackupError('Photo folders cannot be links.')
            expected={x['renamed']:x for x in m['working_files']};originals={x['renamed']:x for x in m['selected_files']}
            if not names or len(names)>9999 or len(set(n.lower() for n in names))!=len(names) or any(n not in expected or Path(n).name!=n or '/' in n or '\\' in n for n in names):raise BackupError('Select verified photographs from one working event.')
            stage=self.stage(stage) if stage else Path(self.allocate()['stage'])
            for name in names:
                self.verify(original/name,originals[name],True);self.verify(working/name,expected[name],True)
                if restore:shutil.copyfile(original/name,stage/'new'/name)
            if {p.name for p in (stage/'new').iterdir()}!=set(names):raise BackupError('Temporary export count does not match the selected photographs.')
            new={}
            for name in names:
                p=stage/'new'/name;item={'size':p.stat().st_size,'sha256':sha256_file(p)};self.verify(p,item,True);new[name]=item
            lock=working/'.TPS-TRANSACTION.json'
            # Cross-workstation claim, kept through application restart until resolved.
            try:
                with lock.open('x',encoding='utf-8') as h:h.write(json.dumps({'state':'PREPARING','stage':str(stage)}));h.flush();os.fsync(h.fileno())
            except FileExistsError:raise BackupError('Another workstation owns this event replacement; use its recovery screen.') from None
            tx={'id':uuid.uuid4().hex,'owner':self.owner,'owner_machine':self.engine.machine_id,'stage':str(stage),'event':event,'names':names,'new':new,'old_working':copy.deepcopy(m['working_files']),'old_approved':copy.deepcopy(m.get('approved',{})),'restore':restore,'state':'PREPARED'}
            # Journal before obtaining the kiosk lease; the lease token is generated by this controller.
            tx['lease']=secrets.token_hex(32);m['transaction']=tx;self._save(m)
            try:self.guard.call('begin',event=event,names=names,lease=tx['lease'])
            except Exception:
                # A response may be lost after Memories claimed the lease. Keep recoverable state.
                tx['state']='WAITING_FOR_RECOVERY';self._save(m);raise
            return {'tx':tx['id'],'stage':str(stage),'state':'PREPARED'}
    def _load(self,event,txid):
        m=load_event(self.storage,event);tx=m.get('transaction')
        if not tx or tx['id']!=txid:
            last=m.get('last_transaction',{})
            if last.get('id')==txid:return m,None
            raise BackupError('Replacement identity does not match this event.')
        if tx.get('owner')!=self.owner:raise BackupError('Recover this replacement on its original workstation/profile: '+tx.get('owner_machine','unknown'))
        self.stage(tx['stage']);return m,tx
    def apply(self,event,txid):
        with self.lock:
            m,tx=self._load(event,txid)
            if not tx:return {'state':m['last_transaction']['state']}
            if tx['state']=='APPLIED':return {'state':'APPLIED'}
            if tx['state']!='PREPARED':raise BackupError('Recover the interrupted replacement before continuing.')
            stage=Path(tx['stage']);working=Path(m['backups']['backup2']['path']);old={x['renamed']:x for x in tx['old_working']}
            for name in tx['names']:self.verify(working/name,old[name]);self.verify(stage/'new'/name,tx['new'][name],True)
            tx['state']='APPLYING';self._save(m)
            for name in tx['names']:
                os.replace(working/name,stage/'old'/name);os.replace(stage/'new'/name,working/name);self.verify(working/name,tx['new'][name],True)
            tx['state']='APPLIED';self._save(m);return {'state':'APPLIED'}
    def commit(self,event,txid):
        with self.lock:
            m,tx=self._load(event,txid)
            if not tx:return {'state':m['last_transaction']['state']}
            if tx['state'] not in ('APPLIED','COMMITTING'):raise BackupError('Replacement has not completed; use Recover.')
            working=Path(m['backups']['backup2']['path']);updated=[]
            for x in tx['old_working']:
                x=dict(x)
                if x['renamed'] in tx['new']:x.update(tx['new'][x['renamed']]);self.verify(working/x['renamed'],x,True)
                updated.append(x)
            m['working_files']=updated;m['approved']=copy.deepcopy(tx['old_approved'])
            for name in tx['names']:
                if tx['restore']:m['approved'].pop(name,None)
                else:m['approved'][name]=tx['new'][name]
            tx['state']='COMMITTING';self._save(m);save_ready(m);publication(m)
            self.guard.call('finish',event=event,lease=tx['lease'])
            return self._complete(m,tx,'COMPLETE')
    def abort(self,event,txid):
        with self.lock:
            m,tx=self._load(event,txid)
            if not tx:return {'state':m['last_transaction']['state']}
            if tx['state']=='COMMITTING':raise BackupError('Publication commit started. Use Recover to finish the update safely.')
            stage=Path(tx['stage']);working=Path(m['backups']['backup2']['path']);old={x['renamed']:x for x in tx['old_working']}
            # Check every rollback source before moving any file. Never overwrite an unknown file.
            for name in tx['names']:
                backup=stage/'old'/name;dest=working/name
                if backup.exists():
                    self.verify(backup,old[name],True)
                    if dest.exists():self.verify(dest,tx['new'][name],True)
                else:self.verify(dest,old[name],True)
            tx['state']='ROLLING_BACK';self._save(m)
            for name in tx['names']:
                backup=stage/'old'/name
                if backup.exists():os.replace(backup,working/name)
            m['working_files']=tx['old_working'];m['approved']=tx['old_approved'];self._save(m);save_ready(m);publication(m)
            self.guard.call('abort',event=event,lease=tx['lease'])
            return self._complete(m,tx,'ROLLED_BACK')
    def _complete(self,m,tx,state):
        # Persist completion before deleting temporary rollback files; retry safely cleans them.
        stage=Path(tx['stage']);m['last_transaction']={'id':tx['id'],'state':state,'stage':str(stage)};m.pop('transaction',None);self._save(m)
        shutil.rmtree(stage);(Path(m['backups']['backup2']['path'])/'.TPS-TRANSACTION.json').unlink(missing_ok=True)
        self.engine.queue_eventlog_status(m['job_id']);return {'state':state}
    def status(self,event,txid):
        with self.lock:
            m,tx=self._load(event,txid)
            if tx:return {'state':tx['state'],'tx':tx['id']}
            last=m['last_transaction'];stage=Path(last['stage'])
            if stage.exists():shutil.rmtree(self.stage(str(stage)))
            (Path(m['backups']['backup2']['path'])/'.TPS-TRANSACTION.json').unlink(missing_ok=True)
            return {'state':last['state']}
    def pending(self,event):
        m=load_event(self.storage,event);tx=m.get('transaction')
        if tx and tx.get('owner')!=self.owner:raise BackupError('Use the original workstation/profile for this replacement: '+tx.get('owner_machine','unknown'))
        return {'tx':tx['id'],'state':tx['state']} if tx else {'state':'NONE'}
