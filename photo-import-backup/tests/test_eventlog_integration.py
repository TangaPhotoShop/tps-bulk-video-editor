import json
from pathlib import Path
from unittest.mock import patch
import test_lrc_bridge
from tps_backup.eventlog_connection import read_existing_connection


class EventLogIntegrationTests(test_lrc_bridge.unittest.TestCase):
    setUp=test_lrc_bridge.BridgeTests.setUp
    tearDown=test_lrc_bridge.BridgeTests.tearDown
    run_job=test_lrc_bridge.BridgeTests.run_job
    def response(self):
        class Response:
            status=200
            def read(self):return b'{"ok":true}'
            def __enter__(self):return self
            def __exit__(self,*args):pass
        return Response()
    def real_mode(self):
        self.store.set_setting('eventlog_record_mode','real');self.store.set_setting('eventlog_enabled',True);self.store.set_setting('eventlog_api_key','disposable-test-key')
    def test_actual_counts_and_metadata_reach_existing_contract(self):
        self.real_mode();requests=[]
        def capture(req,**kwargs):requests.append(req);return self.response()
        with patch('urllib.request.urlopen',side_effect=capture):m=self.run_job()
        self.assertEqual(len(requests),1);payload=json.loads(requests[0].data)
        self.assertEqual(payload['number_of_bikes'],3);self.assertIsNone(payload['number_of_guests'])
        self.assertEqual(payload['number_of_photos'],3);self.assertEqual(payload['excluded_photos'],0)
        self.assertEqual(payload['photographer_initials'],'SW');self.assertEqual(payload['event_time'],'09:00')
        self.assertNotIn('record_mode',payload);self.assertEqual(self.store.get_event_record(m['job_id'])['record_mode'],'real');self.assertIn('machine_id',payload);self.assertEqual(m['eventlog_status'],'sent')
    def test_desert_guest_count_and_exclusions_are_retained(self):
        self.real_mode();self.spec.event_code='SAND';self.spec.event_name='Desert Safari';self.spec.event_time='09:15';self.spec.guests=42;self.spec.photos[1].selected=False
        sent=[]
        with patch('urllib.request.urlopen',side_effect=lambda req,**k:(sent.append(json.loads(req.data)) or self.response())):self.run_job()
        self.assertEqual(sent[0]['number_of_guests'],42);self.assertIsNone(sent[0]['number_of_bikes']);self.assertEqual(sent[0]['number_of_photos'],2);self.assertEqual(sent[0]['excluded_photos'],1)
    def test_offline_queue_retries_same_import_without_changing_counts(self):
        self.real_mode()
        with patch('urllib.request.urlopen',side_effect=OSError('Offline')):m=self.run_job()
        self.assertEqual(m['eventlog_status'],'queued')
        sent=[]
        with patch('urllib.request.urlopen',side_effect=lambda req,**k:(sent.append(json.loads(req.data)) or self.response())):self.engine.eventlog.sync_all()
        self.assertEqual(sent[0]['import_id'],m['job_id']);self.assertEqual(sent[0]['number_of_bikes'],3)
        self.assertEqual(self.store.get_event_record(m['job_id'])['status'],'sent')
    def test_sample_records_can_never_be_flushed_after_switching_to_real(self):
        with patch('urllib.request.urlopen',side_effect=AssertionError('Samples must stay local')):m=self.run_job()
        self.assertEqual(m['eventlog_status'],'sample');self.real_mode()
        with patch('urllib.request.urlopen',side_effect=AssertionError('No sample flush')):self.assertEqual(self.engine.eventlog.sync_all(),[])
    def test_sample_marked_source_stays_local_even_in_real_mode(self):
        self.real_mode();(self.source/'.TPS-SAMPLE-SOURCE').write_text('sample')
        with patch('urllib.request.urlopen',side_effect=AssertionError('No sample post')):m=self.run_job()
        self.assertEqual(m['record_mode'],'sample')
    def test_existing_connection_read_only_no_history_copy(self):
        self.store.set_setting('eventlog_api_key','disposable-test-key')
        before=self.store.db_path.read_bytes();endpoint,key=read_existing_connection(self.store.db_path)
        self.assertEqual(key,'disposable-test-key');self.assertTrue(endpoint.startswith('https://'));self.assertEqual(before,self.store.db_path.read_bytes())

    def test_emergency_real_counts_are_queued_without_lightroom_handoff(self):
        self.real_mode();sent=[]
        with patch('urllib.request.urlopen',side_effect=lambda req,**k:(sent.append(json.loads(req.data)) or self.response())):
            m=self.engine.run_emergency(self.spec)
        self.assertEqual(sent[0]['number_of_photos'],3);self.assertEqual(sent[0]['number_of_bikes'],3)
        self.assertEqual(m['record_mode'],'real');self.assertNotIn('lightroom',m)
    def test_cloud_update_reuses_import_id_and_preserves_counts(self):
        self.real_mode();sent=[]
        with patch('urllib.request.urlopen',side_effect=lambda req,**k:(sent.append(json.loads(req.data)) or self.response())):
            m=self.run_job();m['backups']['dropbox']['status']='verified'
            self.store.save_manifest(m['job_id'],m);self.engine.queue_eventlog_status(m['job_id']);self.engine.eventlog.sync_all()
        self.assertEqual(len(sent),2);self.assertEqual(sent[0]['import_id'],sent[1]['import_id'])
        self.assertEqual(sent[1]['dropbox_status'],'verified');self.assertEqual(sent[1]['number_of_photos'],3)
