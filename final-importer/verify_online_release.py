"""CI proof: current release is reachable via HTTPS and every download byte matches."""
import hashlib,json,time
from pathlib import Path
from tps_backup import __version__,BUILD_NUMBER
from tps_backup import online_updates as online
from tps_backup.manual_updates import FEED_NAME,UpdateError


def verify():
    expected=json.loads((Path(__file__).resolve().parent/'Update_Publishing'/FEED_NAME).read_text())
    deadline=time.monotonic()+300
    last='Waiting for Railway deployment'
    while time.monotonic()<deadline:
        try:
            notice=online.read_feed()
            if all(notice.get(k)==expected.get(k) for k in online.FIELDS):break
            last='Railway is still serving a different release.'
        except UpdateError as exc:last=str(exc)
        time.sleep(5)
    else:raise RuntimeError('Online release was not verified: '+last)
    digest=hashlib.sha256();total=0
    with online.response('/download/'+notice['file']) as response:
        for block in online.chunks(response,notice['bytes'],900):digest.update(block);total+=len(block)
    if total!=notice['bytes'] or digest.hexdigest()!=notice['sha256']:
        raise RuntimeError('Live download differs from tested build.')
    proof='OK HTTPS release v'+__version__+' build '+str(BUILD_NUMBER)+'; downloaded size/SHA-256 match the tested Windows package; manual install only'
    Path('tps_online_self_test.txt').write_text(proof,encoding='utf-8');print(proof)

if __name__=='__main__':verify()
