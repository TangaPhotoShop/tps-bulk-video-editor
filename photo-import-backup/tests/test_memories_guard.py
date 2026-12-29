import shutil,subprocess
from pathlib import Path
import unittest
import test_three_copy as fixture
class MemoriesIndexTests(unittest.TestCase):
    # Inherit the fixture only; not the test suite.
    setUp=fixture.ThreeTests.setUp
    tearDown=fixture.ThreeTests.tearDown
    job=fixture.ThreeTests.job
def test_real_index(self):
    self.job();node=shutil.which('node')
    if not node:raise RuntimeError('Node 24 is required for Memories integration checks')
    result=subprocess.run([node,str(Path(__file__).with_name('memories_guard_test.js')),str(self.root)],capture_output=True,text=True,timeout=30)
    self.assertEqual(result.returncode,0,result.stdout+result.stderr);print(result.stdout.strip())
MemoriesIndexTests.test_real_memories_index_and_guest_replacement_lease=test_real_index
