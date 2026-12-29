import tempfile,sqlite3,json,os
from pathlib import Path
from unittest.mock import patch
import test_lrc_bridge
from tps_backup.setup_wizard import configure_memories,check_connections,read_ack

class WizardTests(test_lrc_bridge.unittest.TestCase):
    setUp=test_lrc_bridge.BridgeTests.setUp
    tearDown=test_lrc_bridge.BridgeTests.tearDown
    run_job=test_lrc_bridge.BridgeTests.run_job
    def test_unperformed_steps_stay_pending(self):
        text=check_connections(self.store)
        self.assertIn('waiting for automatic Lightroom import',text)
        self.assertIn('NOT YET VERIFIED',text)
        self.assertNotIn('CONFIRMED by plugin',text)
    def test_live_or_older_memories_never_reconfigured(self):
        with patch('tps_backup.setup_wizard.memories_request',return_value={'version':'0.8.8','wizardIsolated':False}) as req:
            with self.assertRaises(ValueError):configure_memories(self.store,'1234')
        self.assertEqual(req.call_count,1)
    def test_authenticated_test_configuration_and_logout(self):
        calls=[]
        def request(path,body=None,session=None):
            calls.append((path,body,session))
            if path=='/health':return {'version':'0.8.8','wizardIsolated':True}
            if path=='/api/session':return {'session':'test-token'}
            return {'result':{}}
        with patch('tps_backup.setup_wizard.memories_request',side_effect=request):result=configure_memories(self.store,'1234')
        self.assertIn('authenticated',result)
        setting=next(x[1]['body'] for x in calls if x[1] and x[1].get('path')=='staff-media-settings')
        self.assertEqual(setting['photos'],self.store.get_setting('lightroom_finished_root'))
        self.assertTrue(setting['allowManual']);self.assertEqual(calls[-1][1]['path'],'staff-lock')
        self.assertNotIn('1234',json.dumps(self.store.all_settings()))
    def test_wrong_pin_never_changes_paths(self):
        def request(path,body=None,session=None):
            if path=='/health':return {'version':'0.8.8','wizardIsolated':True}
            if path=='/api/session':return {'session':'token'}
            if body['path']=='staff-login':raise ValueError('Wrong PIN')
            return {}
        with patch('tps_backup.setup_wizard.memories_request',side_effect=request):
            with self.assertRaises(ValueError):configure_memories(self.store,'9999')
        self.assertIsNone(self.store.get_setting('wizard_memories_root'))
    def test_malformed_ack_is_not_success(self):
        p=self.root/'wizard-lrc.tsv';p.write_text('other\noriginals\tx\n')
        self.assertIsNone(read_ack(self.root,p.name))
    def test_only_matching_sample_receipts_pass(self):
        m=self.run_job();self.store.set_setting('wizard_job_id',m['job_id'])
        state=self.store.db_path.parent
        (state/'wizard-import.tsv').write_text('TPS-WIZARD-1\nevent\tWRONG\nfolder\t'+m['backups']['backup1']['path']+'\n')
        self.assertIn('waiting for automatic Lightroom import',check_connections(self.store))
        (state/'wizard-import.tsv').write_text('TPS-WIZARD-1\nevent\t'+m['folder_name']+'\nfolder\t'+m['backups']['backup1']['path']+'\n')
        self.assertIn('CONFIRMED by plugin',check_connections(self.store))
