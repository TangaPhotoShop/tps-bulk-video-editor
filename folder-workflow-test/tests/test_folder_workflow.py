import json, os, shutil, subprocess, tempfile, time, unittest, urllib.request, urllib.error
from pathlib import Path
from datetime import date
from unittest.mock import patch
from PIL import Image
import tps_backup.storage as sm
from tps_backup.storage import Storage
from tps_backup.folder_workflow import create_workspace, configure, FolderEngine, EXE_NAME
from tps_backup.backup_engine import BackupJobSpec, discover_photos, sha256_file, BackupError

APP=Path(__file__).resolve().parents[1]
class FolderTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.base=Path(self.temp.name)
        self.root=create_workspace(self.base)
        self.manifests=self.base/'state/manifests';self.manifests.mkdir(parents=True)
        self.patcher=patch.object(sm,'MANIFEST_DIR',self.manifests);self.patcher.start()
        self.store=Storage(self.base/'state/test.db');configure(self.store,self.root)
        self.card=self.base/'card';self.card.mkdir()
        for n,c in [(123,'red'),(456,'blue'),(789,'green')]:Image.new('RGB',(180,120),c).save(self.card/f'DSC_{n:04}.JPG')
        self.engine=FolderEngine(self.store)
        self.spec=BackupJobSpec(date.today().isoformat(),'Steve','SW','ATV Quad Bikes','ATV','09:00',4,'No issues','Test',str(self.card),discover_photos(self.card),False)
        self.child=None
    def tearDown(self):
        if self.child:
            self.child.terminate()
            try:self.child.wait(timeout=5)
            except subprocess.TimeoutExpired:self.child.kill();self.child.wait()
            self.child.stdout.close()
        self.patcher.stop()
        for p in self.base.rglob('*'):
            if p.is_file():p.chmod(0o666)
        self.temp.cleanup()
    def import_job(self):
        self.m=self.engine.run_normal(self.spec);self.event=self.m['folder_name'];self.names=[x['renamed']for x in self.m['selected_files']];self.working=Path(self.m['backups']['backup2']['path']);self.original=Path(self.m['backups']['backup1']['path']);return self.m
    def start_server(self):
        import socket
        with socket.socket()as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        env={**os.environ,'TPS_FOLDER_TEST_ROOT':str(self.root),'TPS_MEMORIES_CONTROL_TOKEN':'a'*64,'TPS_MEMORIES_TEST_PIN':'1357'}
        data=self.base/'memories-data';data.mkdir()
        self.child=subprocess.Popen(['node',str(APP/'Memories/app/server/server.js'),'--test','--isolated-test','--port',str(self.port),'--data-dir',str(data)],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        for _ in range(100):
            try:self.call('status');return
            except Exception:
                if self.child.poll()is not None:raise RuntimeError(self.child.stdout.read().decode())
                time.sleep(.1)
        raise RuntimeError('Test server did not start')
    def call(self,op,data=None,headers=None,url=None):
        req=urllib.request.Request(f'http://127.0.0.1:{self.port}'+(url or'/local-folder/'+op),data=json.dumps(data or{}).encode(),headers={'Content-Type':'application/json','X-TPS-Control':'a'*64,**(headers or{})})
        try:
            with urllib.request.urlopen(req,timeout=20)as r:return json.load(r)
        except urllib.error.HTTPError as e:raise RuntimeError(e.read().decode())from e
    def index_rows(self):
        # Read-only inspection of the real Memories SQLite index.
        import sqlite3
        db=sqlite3.connect((self.base/'memories-data/published-index-v071.sqlite').as_uri()+'?mode=ro',uri=True)
        try:return db.execute('SELECT id,payload FROM media WHERE present=1 AND source_kind="photo"').fetchall()
        finally:db.close()
    def wait_index(self):
        for _ in range(60):
            if len(self.index_rows())==3:return
            time.sleep(.1)
        self.fail('Initial photos were not indexed')
    def test_import_has_only_two_retained_folders_no_live_calls_and_counts(self):
        with patch('urllib.request.urlopen',side_effect=AssertionError('Unexpected external request')):m=self.import_job()
        self.assertFalse(m['sd_deleted']);self.assertEqual(len(list(self.card.glob('*.JPG'))),3)
        self.assertEqual(len(list(self.original.glob('*.JPG'))),3);self.assertEqual(len(list(self.working.glob('*.JPG'))),3)
        self.assertEqual(len(list(self.root.rglob('*.JPG'))),6)
        manifest=json.loads((self.working/'TPS-PUBLISHED.json').read_text());self.assertEqual(len(manifest['files']),3)
        self.assertTrue(manifest['folderWorkflow']);self.assertFalse(list(self.root.rglob('*.tpspartial')))
        event=json.loads(self.store.get_event_record(m['job_id'])['payload']);self.assertEqual(event['number_of_bikes'],4);self.assertEqual(event['number_of_photos'],3);self.assertEqual(event['record_mode'],'sample')
        self.assertEqual(self.store.get_event_record(m['job_id'])['status'],'sample')
        self.assertEqual(m['backups']['dropbox']['status'],'pending')
    def test_root_rejects_live_folder_and_changed_settings(self):
        live=self.base/'live';live.mkdir();(live/'keep.txt').write_text('live')
        with self.assertRaises(BackupError):configure(self.store,live)
        self.store.set_setting('backup2_path',str(live))
        with self.assertRaises(BackupError):self.import_job()
        self.assertEqual((live/'keep.txt').read_text(),'live');self.assertEqual(len(list(live.iterdir())),1)
    def test_originals_read_only_and_collision_card_kept(self):
        self.import_job();before={p.name:sha256_file(p)for p in self.original.glob('*.JPG')}
        with self.assertRaises(BackupError):self.engine.run_normal(self.spec)
        self.assertEqual(before,{p.name:sha256_file(p)for p in self.original.glob('*.JPG')})
        with self.assertRaises(BackupError):self.engine.delete_verified_sources(self.m)
        with self.assertRaises(BackupError):self.engine.resume_import(self.m['job_id'])
        self.assertEqual(len(list(self.card.glob('*.JPG'))),3)
    def test_refresh_real_memories_index_same_ids_new_bytes_no_extra_copies(self):
        self.import_job();self.start_server();self.wait_index();old={json.loads(p)['filename']:i for i,p in self.index_rows()};original_hash=sha256_file(self.original/self.names[0])
        self.call('begin',{'event':self.event});Image.new('RGB',(120,180),'yellow').save(self.working/self.names[0])
        status=self.call('status')['events'][0];self.assertEqual(status['changed'],1);self.assertTrue(status['editing'])
        result=self.call('refresh',{'event':self.event});self.assertEqual(result['changed'],1)
        new={json.loads(p)['filename']:i for i,p in self.index_rows()};self.assertEqual(old,new)
        self.assertEqual(sha256_file(self.original/self.names[0]),original_hash)
        status=self.call('status')['events'][0];self.assertEqual(status['changed'],0);self.assertFalse(status['editing']);self.assertEqual(status['revision'],2)
        self.call('begin',{'event':self.event});Image.new('RGB',(180,120),'purple').save(self.working/self.names[1]);self.call('refresh',{'event':self.event})
        self.assertEqual(len(self.index_rows()),3);self.assertEqual(len(list(self.root.rglob('*.JPG'))),6)
        self.assertFalse(list(self.root.rglob('*.tpspartial')))
        self.assertEqual(self.store.get_event_record(self.m['job_id'])['status'],'sample')
    def test_guest_identification_blocks_editing_and_preserves_choices(self):
        self.import_job();self.start_server();self.wait_index()
        session=self.call('',url='/api/session')['session']
        def api(op,body,record='',version=None):
            return self.call('',{'path':op,'body':body,'recordId':record,'version':version},headers={'X-TPS-Session':session},url='/api')
        result=api('start',{'surname':'Test Guest','arrival':date.today().isoformat(),'departure':date.today().isoformat()})
        record=result['result']['token'];snapshot=result['snapshot'];version=snapshot['stays'][record]['version']
        id=self.index_rows()[0][0]
        result=api('change',{'id':id,'field':'identified','value':True},record,version)
        self.assertTrue(result['snapshot']['stays'][record]['choices'][str(id)]['identified'])
        with self.assertRaisesRegex(RuntimeError,'guest collection'):self.call('begin',{'event':self.event})
        self.assertFalse((self.working/'.TPS-REPLACING.json').exists())
        again=api('snapshot',{},record)
        self.assertTrue(again['snapshot']['stays'][record]['choices'][str(id)]['identified'])

    def test_bad_export_refused_and_event_stays_paused(self):
        self.import_job();self.start_server();self.call('begin',{'event':self.event});(self.working/self.names[0]).write_bytes(b'bad jpeg')
        with self.assertRaisesRegex(RuntimeError,'Incomplete JPEG'):self.call('refresh',{'event':self.event})
        self.assertTrue((self.working/'.TPS-REPLACING.json').exists())
        self.assertEqual(len(list(self.original.glob('*.JPG'))),3)
    def test_renamed_added_export_and_changed_original_refused(self):
        self.import_job();self.start_server();Image.new('RGB',(60,80),'black').save(self.working/'extra.JPG')
        with self.assertRaisesRegex(RuntimeError,'names/count'):self.call('begin',{'event':self.event})
        (self.working/'extra.JPG').unlink();p=self.original/self.names[0];p.chmod(0o666);p.write_bytes(b'bad original')
        with self.assertRaisesRegex(RuntimeError,'original changed'):self.call('refresh',{'event':self.event})
    def test_control_auth_and_live_root_reconfiguration_blocked(self):
        self.import_job();self.start_server()
        with self.assertRaisesRegex(RuntimeError,'Not authorised'):self.call('status',headers={'X-TPS-Control':'b'*64})
        with self.assertRaisesRegex(RuntimeError,'Invalid event'):self.call('refresh',{'event':'../live'})
        session=self.call('',url='/api/session')['session']
        self.call('',{'path':'staff-login','body':{'pin':'1357','adminOnly':True},'version':None,'recordId':''},headers={'X-TPS-Session':session},url='/api')
        with self.assertRaisesRegex(RuntimeError,'dedicated test workspace'):self.call('',{'path':'staff-media-settings','body':{},'recordId':'','version':None},headers={'X-TPS-Session':session},url='/api')
    def test_manual_notice_rejects_live_channel_and_does_not_install(self):
        from tps_backup.folder_updates import read_notice
        folder=self.base/'updates';folder.mkdir();p=folder/'TPS.Folder.Test.latest.json'
        p.write_text(json.dumps({'schema':'TPS-FOLDER-TEST-UPDATE-1','channel':'live','build':3}))
        with self.assertRaises(ValueError):read_notice(folder)
        p.write_text(json.dumps({'schema':'TPS-FOLDER-TEST-UPDATE-1','channel':'folder-test','build':1}))
        self.assertIn('No newer',read_notice(folder))

if __name__=='__main__':unittest.main()
