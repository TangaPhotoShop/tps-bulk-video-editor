from pathlib import Path
import hashlib,json
for name,sha in json.loads(Path('BASELINE_SHA256.json').read_text()).items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==sha,name+' changed unexpectedly'
print('Dropbox/Event Log/reference module hashes unchanged; manual card policy is tested separately.')
