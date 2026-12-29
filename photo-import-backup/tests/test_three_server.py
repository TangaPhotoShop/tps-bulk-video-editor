import json,os,shutil,socket,subprocess,time,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
import test_three_copy as fixture
from tps_backup.three_setup import connect_memories
from tps_backup.replacement import Replacement,MemoriesGuard
class ThreeServerTests(unittest.TestCase):
    setUp=fixture.ThreeTests.setUp
    tearDown=fixture.ThreeTests.tearDown
    job=fixture.ThreeTests.job
    def test_authenticated_setup_and_real_http_replacement_roundtrip(self):
        self.job();deploy=self.root/'deployment';shutil.copytree(Path(__file__).resolve().parents[1]/'memories_source'/'app',deploy);(deploy/'web'/'index.html').write_text('<html>Isolated API test</html>')
        with socket.socket()as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        base='http://127.0.0.1:'+str(port);env=dict(os.environ,TPS_MEMORIES_TEST_PIN='2468')
        process=subprocess.Popen([shutil.which('node'),str(deploy/'server'/'server.js'),'--test','--isolated-test','--port',str(port),'--data-dir',str(self.root/'memories-data')],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            for _ in range(100):
                if process.poll()is not None:self.fail('Isolated server stopped: '+process.communicate()[1])
                try:
                    with urllib.request.urlopen(base+'/health',timeout=1)as response:
                        health=json.load(response);break
                except OSError:time.sleep(.05)
            else:self.fail('Server did not start')
            self.assertTrue(health['threeCopy'])
            with patch('tps_backup.setup_wizard.BASE',base):
                with self.assertRaises(urllib.error.HTTPError):connect_memories(self.store,'9999')
                self.assertFalse(self.store.get_setting('three_memories_token'))
                connect_memories(self.store,'2468')
            token=self.store.get_setting('three_memories_token');self.assertEqual(len(token),64)
            with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(urllib.request.Request(base+'/local-three/begin',data=b'{}',headers={'Content-Type':'application/json','X-TPS-Three-Token':'a'*64}))
            # The backend and actual isolated server agree on lease, publication and reindex.
            engine=Replacement(self.store,MemoriesGuard(self.store,base));stage=Path(engine.allocate()['stage']);shutil.copyfile(Path(self.m['backups']['backup1']['path'])/self.name,stage/'new'/self.name)
            tx=engine.prepare(self.event,[self.name],str(stage));engine.apply(self.event,tx['tx']);engine.commit(self.event,tx['tx']);self.assertFalse(stage.exists());self.assertFalse((Path(self.m['backups']['backup2']['path'])/'.TPS-REPLACING.json').exists())
        finally:
            process.terminate()
            try:process.communicate(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.communicate()
