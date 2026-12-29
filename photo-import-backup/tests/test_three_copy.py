import copy,json,os,tempfile,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from tps_backup.storage import Storage
import tps_backup.storage as sm
from tps_backup.three_copy import ThreeCopyEngine,load_event
from tps_backup.three_dropbox import ThreeCopyDropboxClient
from tps_backup.backup_engine import BackupJobSpec,discover_photos,BackupError,sha256_file
from tps_backup.replacement import Replacement
from tps_backup.replacement_server import Controller

class Guard:
    def __init__(self):self.calls=[];self.block=False;self.fail_finish=False
    def call(self,op,**args):
        self.calls.append((op,args))
        if self.block and op=='begin':raise BackupError('Guest collection already uses photo')
        if self.fail_finish and op=='finish':raise BackupError('Network lost during publication')
        return {'lease':args.get('lease'),'complete':True}

class ThreeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);(self.root/'manifests').mkdir();self.patch=patch.object(sm,'MANIFEST_DIR',self.root/'manifests');self.patch.start();self.store=Storage(self.root/'state'/'test.db')
        for key,name in [('backup1_path','Original'),('backup2_path','Working')]:
            p=self.root/name;p.mkdir();self.store.set_setting(key,str(p))
        self.source=self.root/'card';self.source.mkdir()
        for num,color in [(123,'red'),(876,'blue'),(987,'green')]:Image.new('RGB',(100,80),color).save(self.source/('DSC_'+str(num)+'.JPG'))
        self.engine=ThreeCopyEngine(self.store);self.spec=BackupJobSpec('2026-12-29','Steve','SW','ATV Quad Bikes','ATV','09:00',4,'No issues','test',str(self.source),discover_photos(self.source))
        self.guard=Guard();self.replacement=Replacement(self.store,self.guard)
    def tearDown(self):self.patch.stop();self.temp.cleanup()
    def job(self):
        self.m=self.engine.run_normal(self.spec);self.event=self.m['folder_name'];self.name=self.m['selected_files'][0]['renamed'];return self.m
    def prepare(self):
        stage=Path(self.replacement.allocate()['stage']);Image.new('RGB',(80,60),'yellow').save(stage/'new'/self.name)
        return self.replacement.prepare(self.event,[self.name],str(stage))
    def fresh(self):return load_event(self.store,self.event)
    def test_two_retained_local_copies_sample_never_sent_card_kept(self):
        m=self.job();self.assertEqual(set(m['backups']),{'backup1','backup2','dropbox','emergency'});self.assertFalse(m['sd_deleted']);self.assertEqual(len(list(self.root.rglob('*.JPG'))),9)
        self.assertEqual(len(list((self.root/'Original').rglob('*.JPG'))),3);self.assertEqual(len(list((self.root/'Working').rglob('*.JPG'))),3);self.assertEqual(json.loads((Path(m['backups']['backup2']['path'])/'TPS-PUBLISHED.json').read_text())['files'],[])
        with self.assertRaises(BackupError):self.engine.delete_verified_sources(m)
        self.assertEqual(self.store.get_event_record(m['job_id'])['record_mode'],'sample')
    def test_replacement_same_names_preserves_original_no_retained_temp(self):
        m=self.job();original=Path(m['backups']['backup1']['path'])/self.name;before=original.read_bytes();prep=self.prepare();self.replacement.apply(self.event,prep['tx']);self.replacement.commit(self.event,prep['tx'])
        m=self.fresh();self.assertEqual(original.read_bytes(),before);self.assertIn(self.name,m['approved']);self.assertFalse(Path(prep['stage']).exists());self.assertEqual(len(list((self.root/'Working').rglob('*.JPG'))),3);self.assertNotEqual(sha256_file(original),m['approved'][self.name]['sha256']);self.assertFalse(m.get('transaction'))
        prep=self.prepare();self.replacement.apply(self.event,prep['tx']);self.replacement.commit(self.event,prep['tx']);self.assertFalse(Path(prep['stage']).exists())
    def test_start_again_restores_exact_original_and_hides_until_reexport(self):
        self.job();prep=self.prepare();self.replacement.apply(self.event,prep['tx']);self.replacement.commit(self.event,prep['tx']);prep=self.replacement.prepare(self.event,[self.name],restore=True);self.replacement.apply(self.event,prep['tx']);self.replacement.commit(self.event,prep['tx']);m=self.fresh()
        self.assertNotIn(self.name,m['approved']);self.assertEqual(sha256_file(Path(m['backups']['backup1']['path'])/self.name),sha256_file(Path(m['backups']['backup2']['path'])/self.name));self.assertFalse(Path(prep['stage']).exists())
    def test_crash_after_old_rename_recover_restores_bytes(self):
        self.job();prep=self.prepare();stage=Path(prep['stage']);working=Path(self.m['backups']['backup2']['path']);os.replace(working/self.name,stage/'old'/self.name)
        recovered=Replacement(self.store,self.guard).abort(self.event,prep['tx']);self.assertEqual(recovered['state'],'ROLLED_BACK');self.assertEqual(sha256_file(working/self.name),self.m['selected_files'][0]['sha256']);self.assertFalse(stage.exists())
    def test_applied_but_not_committed_rolls_back(self):
        self.job();prep=self.prepare();self.replacement.apply(self.event,prep['tx']);self.replacement.abort(self.event,prep['tx']);self.assertEqual(self.fresh()['working_files'],self.m['working_files'])
    def test_guest_references_block_before_any_working_change(self):
        self.job();self.guard.block=True
        with self.assertRaisesRegex(BackupError,'Guest collection'):self.prepare()
        m=self.fresh();self.assertEqual(m['working_files'],self.m['working_files']);self.replacement.abort(self.event,m['transaction']['id']);self.assertFalse(self.fresh().get('transaction'))
    def test_corrupt_export_or_original_stops_before_replacement(self):
        self.job();stage=Path(self.replacement.allocate()['stage']);(stage/'new'/self.name).write_bytes(b'not JPEG')
        with self.assertRaises(Exception):self.replacement.prepare(self.event,[self.name],str(stage))
        self.assertFalse(self.fresh().get('transaction'));self.assertFalse(stage.exists())
        original=Path(self.m['backups']['backup1']['path'])/self.name;original.write_bytes(b'x'*original.stat().st_size)
        with self.assertRaises(BackupError):self.prepare()
    def test_tampering_after_prepare_blocks_apply(self):
        self.job();prep=self.prepare();p=Path(prep['stage'])/'new'/self.name;p.write_bytes(b'x'*p.stat().st_size)
        with self.assertRaises(BackupError):self.replacement.apply(self.event,prep['tx'])
        self.replacement.abort(self.event,prep['tx'])
    def test_commit_response_loss_rolls_forward_never_rolls_back(self):
        self.job();prep=self.prepare();self.replacement.apply(self.event,prep['tx']);self.guard.fail_finish=True
        with self.assertRaises(BackupError):self.replacement.commit(self.event,prep['tx'])
        with self.assertRaisesRegex(BackupError,'commit started'):self.replacement.abort(self.event,prep['tx'])
        self.guard.fail_finish=False;self.replacement.commit(self.event,prep['tx']);self.assertEqual(self.replacement.status(self.event,prep['tx'])['state'],'COMPLETE')
    def test_cloud_metadata_update_cannot_erase_pending_edit_journal(self):
        self.job();stale=copy.deepcopy(self.m);prep=self.prepare();stale['backups']['dropbox']['status']='verified';ThreeCopyDropboxClient(self.store)._save_cloud_state(stale)
        m=self.fresh();self.assertEqual(m['transaction']['id'],prep['tx']);self.assertEqual(m['backups']['dropbox']['status'],'verified');self.replacement.abort(self.event,prep['tx']);self.assertEqual(self.fresh()['backups']['dropbox']['status'],'verified')
    def test_interrupted_import_resumes_same_job_no_extra_photos(self):
        real=self.engine._copy_verified_file;calls=[]
        def fail(*args):
            calls.append(1)
            if len(calls)==2:raise BackupError('Network loss')
            return real(*args)
        with patch.object(self.engine,'_copy_verified_file',side_effect=fail):
            with self.assertRaises(BackupError):self.job()
        job=self.store.list_jobs()[0]['id'];m=self.engine.resume_import(job);self.assertEqual(job,m['job_id']);self.assertEqual(len(list((self.root/'Working').rglob('*.JPG'))),3)
    def test_resume_does_not_overwrite_edited_working_photos(self):
        self.job();prep=self.prepare();self.replacement.apply(self.event,prep['tx']);self.replacement.commit(self.event,prep['tx']);before=self.fresh();after=self.engine.resume_import(self.m['job_id']);self.assertEqual(before['working_files'],after['working_files']);self.assertEqual(before['approved'],after['approved'])
    def test_controller_rejects_wrong_token_origin_and_path_escape(self):
        self.job();controller=Controller(self.store,0)
        try:
            url='http://127.0.0.1:'+str(controller.server.server_port)+'/control'
            for headers in [{'X-TPS-Control':'wrong'},{'X-TPS-Control':controller.token,'Origin':'https://other.example'}]:
                with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(urllib.request.Request(url,data=b'ALLOCATE\n',headers=headers))
            req=urllib.request.Request(url,data=b'CLEAN\nSTAGE\t/tmp/not-owned\n',headers={'X-TPS-Control':controller.token});self.assertTrue(urllib.request.urlopen(req).read().startswith(b'ERROR'))
        finally:controller.close()
    def test_eventlog_real_counts_and_exclusions_preserved_no_live_http(self):
        self.store.set_setting('eventlog_record_mode','real');self.spec.photos[-1].selected=False
        with patch.object(self.engine.eventlog,'try_send_job',return_value=(False,'offline')):m=self.job()
        record=self.store.get_event_record(m['job_id']);p=json.loads(record['payload']);self.assertEqual(p['number_of_bikes'],4);self.assertEqual(p['number_of_photos'],2);self.assertEqual(p['excluded_photos'],1);self.assertEqual(record['record_mode'],'real')
    def test_dropbox_upload_reads_original_bytes_after_working_replacement(self):
        from types import SimpleNamespace
        import tps_backup.dropbox_client as dc
        self.job();prep=self.prepare();self.replacement.apply(self.event,prep['tx']);self.replacement.commit(self.event,prep['tx']);m=self.fresh();sent={}
        class Meta:
            def __init__(self,payload):
                import hashlib
                self.size=len(payload);self.content_hash=hashlib.sha256(hashlib.sha256(payload).digest()).hexdigest()
        class API:
            def files_upload(_,payload,path,**kw):self.assertEqual(kw['mode'],'add');self.assertTrue(kw['strict_conflict']);sent[Path(path).name]=payload;return Meta(payload)
        client=ThreeCopyDropboxClient(self.store)
        with patch.object(client,'_client',return_value=(API(),None)),patch.object(client,'_ensure_event_folder'),patch.object(client,'_remote_metadata',return_value=None),patch.object(dc,'FileMetadata',Meta),patch.object(dc,'WriteMode',SimpleNamespace(add='add')):
            client.upload_job(m['job_id'])
        self.assertEqual(sent[self.name],(Path(m['backups']['backup1']['path'])/self.name).read_bytes());self.assertNotEqual(sent[self.name],(Path(m['backups']['backup2']['path'])/self.name).read_bytes());self.assertEqual(self.fresh()['backups']['dropbox']['status'],'verified')
    def test_two_workstations_cannot_prepare_the_same_event(self):
        self.job();prep=self.prepare();other=Replacement(self.store,self.guard);stage=Path(other.allocate()['stage']);Image.new('RGB',(80,60),'white').save(stage/'new'/self.name)
        with self.assertRaises(BackupError):other.prepare(self.event,[self.name],str(stage))
        self.assertEqual(self.fresh()['transaction']['id'],prep['tx']);self.replacement.abort(self.event,prep['tx'])
    def test_orphan_cleanup_preserves_journalled_stage_with_native_paths(self):
        self.job();prep=self.prepare();stage=Path(prep['stage']);owner=json.loads((stage/'owner.json').read_text());owner['pid']=99887766;(stage/'owner.json').write_text(json.dumps(owner))
        with patch('tps_backup.replacement.process_exited',return_value=True):self.assertEqual(self.replacement.cleanup_orphan_renders(),0)
        self.assertTrue(stage.exists());self.replacement.abort(self.event,prep['tx'])
        orphan=Path(self.replacement.allocate()['stage']);(orphan/'owner.json').write_text(json.dumps(owner));Image.new('RGB',(40,40),'red').save(orphan/'new'/'unused.JPG')
        with patch('tps_backup.replacement.process_exited',return_value=True):self.assertEqual(self.replacement.cleanup_orphan_renders(),1)
        self.assertFalse(orphan.exists())
    def test_foreign_workstation_cannot_abort_or_claim_recovery(self):
        self.job();prep=self.prepare();other=Storage(self.root/'other-profile.db')
        for key in ['backup1_path','backup2_path']:other.set_setting(key,self.store.get_setting(key))
        foreign=Replacement(other,self.guard)
        with self.assertRaisesRegex(BackupError,'original workstation'):foreign.abort(self.event,prep['tx'])
        with self.assertRaisesRegex(BackupError,'original workstation'):foreign.pending(self.event)
        self.assertTrue(Path(prep['stage']).exists());self.replacement.abort(self.event,prep['tx'])
