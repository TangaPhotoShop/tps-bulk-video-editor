"""Two retained local copies plus the Dropbox original. No safety-cache/photo archives."""
from pathlib import Path
from dataclasses import asdict
from datetime import datetime
import os,uuid,json
from .backup_engine import BackupEngine,BackupError,BackupJobSpec,SourcePhoto,sha256_file
from .lightroom_bridge import _atomic_write
from .dropbox_client import DROPBOX_DESTINATION

READY='TPS-LRC-READY.tsv'

def disjoint(a,b):
    a,b=Path(a).resolve(),Path(b).resolve()
    return a!=b and a not in b.parents and b not in a.parents

def connection(storage):
    original=Path(storage.get_setting('backup1_path',''));working=Path(storage.get_setting('backup2_path',''))
    if not original.is_absolute() or not working.is_absolute() or not disjoint(original,working):raise BackupError('Choose two separate absolute folders: Original and Working.')
    if not original.is_dir() or not working.is_dir():raise BackupError('The Original and Working folders must already exist.')
    text='TPS-THREE-CONNECTION-1\nWORKING\t'+str(working.absolute())+'\nORIGINAL\t'+str(original.absolute())+'\nEND\n'
    _atomic_write(working/'TPS-THREE-CONNECTION.tsv',text)
    return working

def save_ready(m):
    working=Path(m['backups']['backup2']['path'])
    files=m.get('working_files',m['selected_files'])
    text='TPS-THREE-LRC-1\nEVENT\t'+m['folder_name']+'\nJOB\t'+m['job_id']+'\nCREATED\t'+m['created_at']+'\nCOUNT\t'+str(len(files))+'\nSOURCE\t'+str(Path(m['source_path']).absolute())+'\n'
    for item in files:text+='FILE\t'+item['renamed']+'\t'+str(item['size'])+'\t'+item['sha256']+'\n'
    text+='END\t'+str(len(files))+'\n';_atomic_write(working/READY,text)

def publication(m):
    from datetime import datetime
    working=Path(m['backups']['backup2']['path'])
    approved=m.get('approved',{})
    e=m['event'];code=e['event_code'].upper()
    data={'schema':'TPS-MEMORIES-PUBLISHED-1','event':m['folder_name'],'kind':'photo','date':datetime.strptime(e['date'],'%Y-%m-%d').date().isoformat(),'photographer':e['initials'].upper(),'private':code in ('PORT','POR'),'threeCopy':True,'files':[{'name':name,'size':x['size'],'sha256':x['sha256']} for name,x in sorted(approved.items())]}
    # An empty approval manifest must not fall back to unedited JPEG browsing.
    _atomic_write(working/'TPS-PUBLISHED.json',json.dumps(data))

class ThreeCopyEngine(BackupEngine):
    def _persist(self,m,error=None):
        from .three_metadata import metadata_lock
        original=Path(m['backups']['backup1']['path'])
        with metadata_lock(original):
            previous=original/'TPS-IMPORT-MANIFEST.json'
            if previous.is_file():
                latest=json.loads(previous.read_text(encoding='utf-8'))
                if latest.get('job_id')!=m['job_id']:raise BackupError('Another import already owns this event. Existing files were kept.')
                m['backups']['dropbox']=latest['backups']['dropbox']
            path=self.storage.save_manifest(m['job_id'],m);self.storage.upsert_job(self._job_row(m,path,error))
            self._write_manifest_copy(original,m)
    def run_normal(self,spec,progress=None):
        connection(self.storage)
        folder,photos=self._build_names(spec);selected=[p for p in photos if p.selected]
        if not selected:raise BackupError('No photographs selected.')
        root1=Path(self.storage.get_setting('backup1_path'));root2=Path(self.storage.get_setting('backup2_path'))
        if not disjoint(root1,spec.source_path) or not disjoint(root2,spec.source_path):raise BackupError('Source card and destination folders must be separate.')
        original=root1/folder;working=root2/folder
        if (original/'TPS-IMPORT-MANIFEST.json').exists() or (working/READY).exists():raise BackupError('This event already exists. Use Resume for an interrupted job; existing photographs were kept.')
        job=self._make_job_id(spec)
        m={'schema':5,'job_id':job,'created_at':datetime.now().isoformat(),'machine_id':self.machine_id,'source_path':spec.source_path,'folder_name':folder,
           'record_mode':'real' if self.storage.get_setting('eventlog_record_mode','sample')=='real' and not __import__('tps_backup.eventlog_connection',fromlist=['is_sample_source']).is_sample_source(spec.source_path) else 'sample',
           'event':{'date':spec.date_text,'photographer':spec.photographer,'initials':spec.initials,'event_name':spec.event_name,'event_code':spec.event_code,'event_time':spec.event_time,'guests':spec.guests,'issue_type':spec.issue_type,'notes':spec.notes},
           'planned_files':[{**asdict(p),'mtime_ns':Path(p.path).stat().st_mtime_ns} for p in selected],
           'selected_files':[],'working_files':[],'approved':{},'excluded_count':sum(not p.selected for p in photos),'sd_deleted':False,'status':'running','eventlog_status':'queued',
           'backups':{'backup1':{'path':str(original),'status':'pending'},'backup2':{'path':str(working),'status':'pending'},'dropbox':{'path':DROPBOX_DESTINATION+'/'+folder,'status':'pending','uploaded':[]},'emergency':{'path':'','status':'not_used'}}}
        self._persist(m);return self._continue(m,progress)
    def resume_import(self,job_id,progress=None):
        m=self.storage.load_manifest(job_id)
        if not m or m.get('schema')!=5:raise BackupError('This is not a three-copy job. Earlier test files were left untouched.')
        if m.get('transaction'):raise BackupError('Use Lightroom > TPS: Recover interrupted replacement before continuing.')
        m=load_event(self.storage,m['folder_name'])
        return self._continue(m,progress)
    def _continue(self,m,progress=None):
        self.reset_cancel();slot=None;locks=[];job=m['job_id'];plan=m['planned_files']
        original=Path(m['backups']['backup1']['path']);working=Path(m['backups']['backup2']['path'])
        if original.parent.resolve()!=Path(self.storage.get_setting('backup1_path')).resolve() or working.parent.resolve()!=Path(self.storage.get_setting('backup2_path')).resolve():raise BackupError('Restore the job’s original folder settings before resuming.')
        try:
            checks=self.preflight_all(sum(p['size'] for p in plan))
            if any(not c[0] for c in checks.values()):raise BackupError('Original or Working folder unavailable; the card is unchanged. Reconnect and Resume.')
            slot=self._acquire_network_slot(job,progress)
            for folder in [original,working]:locks.append(self._acquire_folder_lock(folder,job))
            known={x['renamed']:x for x in m['selected_files']}
            for i,p in enumerate(plan):
                if self.cancel_event.is_set():raise BackupError('Import paused. Resume this job to continue.')
                dest=original/p['renamed'];prior=known.get(p['renamed'])
                if prior:
                    self._verify_manifest_files(original,[prior])
                else:
                    source=Path(p['path'])
                    if not source.is_file() or source.stat().st_size!=p['size'] or source.stat().st_mtime_ns!=p['mtime_ns']:raise BackupError('Reconnect the unchanged card/source: '+str(source))
                    sha=self._copy_source_to_primary(source,dest,p['size'])
                    known[p['renamed']]={'source':p['path'],'original_name':p['original_name'],'number':p['number'],'renamed':p['renamed'],'size':p['size'],'sha256':sha}
                    m['selected_files']=[known[x['renamed']] for x in plan if x['renamed'] in known];self._persist(m)
                self._emit(progress,stage='original',message='Verifying Original copy',current=i+1,total=len(plan))
            m['selected_files']=[known[p['renamed']] for p in plan]
            self._verify_folder_count(original,len(plan));self._verify_manifest_files(original,m['selected_files']);m['backups']['backup1']['status']='verified';self._persist(m)
            # Resume never rewrites a working file already edited/published.
            if m.get('working_files') and m['backups']['backup2'].get('status')=='verified':
                self._verify_manifest_files(working,m['working_files'])
            else:
                for i,x in enumerate(m['selected_files']):
                    self._copy_verified_file(original/x['renamed'],working/x['renamed'],x['size'],x['sha256'])
                    self._emit(progress,stage='working',message='Verifying Working copy',current=i+1,total=len(plan))
                self._verify_folder_count(working,len(plan));self._verify_manifest_files(working,m['selected_files']);m['working_files']=[dict(x) for x in m['selected_files']]
            m['backups']['backup2']['status']='verified';m['status']='verified_2_of_2_dropbox_'+m['backups']['dropbox']['status'];m.pop('error',None)
            self._persist(m);save_ready(m);publication(m)
            self.eventlog.queue(job,self._event_payload(m));ok,_=self.eventlog.try_send_job(job);m['eventlog_status']='sample' if m['record_mode']=='sample' else 'sent' if ok else 'queued';self._persist(m)
            return m
        except Exception as exc:
            m['status']='interrupted';m['error']=str(exc);self._persist(m,str(exc));raise
        finally:
            for lock in reversed(locks):self._release_lock(lock)
            self._release_lock(slot)
    def delete_verified_sources(self,*args,**kwargs):raise BackupError('SD deletion is disabled in this test. Keep the card until the original and Dropbox are verified.')
    def run_emergency(self,*args,**kwargs):raise BackupError('No extra emergency photo copy is created in three-copy mode.')
    def cleanup_expired_safety_cache(self):return 0
    def queue_eventlog_status(self,job_id):
        m=self.storage.load_manifest(job_id)
        if m and m.get('record_mode')=='real':self.eventlog.queue(job_id,self._event_payload(m))
    def _event_payload(self,m):
        payload=super()._event_payload(m);payload['safety_cache_status']='not_used_three_copy_mode';return payload

def load_event(storage,event):
    if not event or any(c not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-' for c in event):raise BackupError('Invalid event name.')
    path=Path(storage.get_setting('backup1_path'))/event/'TPS-IMPORT-MANIFEST.json'
    if not path.is_file() or path.is_symlink():raise BackupError('Original import manifest is missing.')
    m=json.loads(path.read_text(encoding='utf-8'))
    if m.get('schema')!=5 or m.get('folder_name')!=event:raise BackupError('Not a three-copy event.')
    if Path(m['backups']['backup1']['path']).resolve()!=path.parent.resolve() or Path(m['backups']['backup2']['path']).resolve()!=(Path(storage.get_setting('backup2_path'))/event).resolve():raise BackupError('Event paths do not match this workstation’s configured copies.')
    return m
