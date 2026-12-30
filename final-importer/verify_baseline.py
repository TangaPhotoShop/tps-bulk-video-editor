from pathlib import Path
import hashlib,json
for name,sha in json.loads(Path('BASELINE_SHA256.json').read_text()).items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==sha,name+' changed unexpectedly'
print('Event Log transport/reference hashes unchanged; media routing, Dropbox streaming and manual card policy are tested separately.')
