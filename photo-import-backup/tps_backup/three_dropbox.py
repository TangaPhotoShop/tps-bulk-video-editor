"""Cloud state merges must not erase a concurrent Lightroom replacement journal."""
import copy,json
from pathlib import Path
from .dropbox_client import DropboxBackupClient
from .three_metadata import metadata_lock
from .three_copy import ThreeCopyEngine
class ThreeCopyDropboxClient(DropboxBackupClient):
    def upload_job(self,job_id,**kwargs):
        from .three_copy import load_event
        local=self.storage.load_manifest(job_id)
        if not local:raise RuntimeError('Import manifest unavailable')
        current=load_event(self.storage,local['folder_name'])
        self.storage.save_manifest(job_id,current)
        return super().upload_job(job_id,**kwargs)

    def _save_cloud_state(self,manifest,error=None):
        folder=Path(manifest['backups']['backup1']['path'])
        with metadata_lock(folder):
            latest=json.loads((folder/'TPS-IMPORT-MANIFEST.json').read_text(encoding='utf-8'))
            if latest['job_id']!=manifest['job_id']:raise RuntimeError('Cloud job identity mismatch')
            latest['backups']['dropbox']=copy.deepcopy(manifest['backups']['dropbox'])
            latest['status']='two_local_verified_cloud_'+latest['backups']['dropbox']['status']
            engine=ThreeCopyEngine(self.storage)
            p=self.storage.save_manifest(latest['job_id'],latest);self.storage.upsert_job(engine._job_row(latest,p,error));engine._write_manifest_copy(folder,latest)
