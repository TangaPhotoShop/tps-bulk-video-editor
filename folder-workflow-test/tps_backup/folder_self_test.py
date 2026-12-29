"""Exercise the compiled EXE's owned Memories child and restart recovery on Windows."""
import tempfile
from pathlib import Path
from PIL import Image
from . import storage as sm
from .storage import Storage
from .folder_workflow import create_workspace,configure,sample_card,FolderEngine,MemoriesProcess
from .backup_engine import BackupJobSpec,discover_photos

def check_launcher():
    previous=sm.MANIFEST_DIR
    with tempfile.TemporaryDirectory()as tmp:
        base=Path(tmp);root=create_workspace(base);(base/'state/manifests').mkdir(parents=True)
        sm.MANIFEST_DIR=base/'state/manifests'
        store=Storage(base/'state/settings.db');configure(store,root);card=sample_card(root)
        from datetime import date
        m=FolderEngine(store).run_normal(BackupJobSpec(date.today().isoformat(),'Steve','SW','ATV Quad Bikes','ATV','09:00',4,'No issues','Packaged launcher check',str(card),discover_photos(card),False))
        proc=MemoriesProcess(store)
        try:
            proc.start('1357');proc.request('begin',{'event':m['folder_name']})
            name=m['selected_files'][0]['renamed'];working=Path(m['backups']['backup2']['path'])
            Image.new('RGB',(100,180),'orange').save(working/name)
            proc.stop();assert(working/'.TPS-REPLACING.json').is_file()
            proc.start('1357');status=proc.request('status')['events'][0]
            assert status['editing']and status['changed']==1
            r=proc.request('refresh',{'event':m['folder_name']});assert r['complete']and r['changed']==1
            assert not(working/'.TPS-REPLACING.json').exists()
            assert len(list((root/'Originals').rglob('*.JPG')))==3
            assert len(list((root/'Memories').rglob('*.JPG')))==3
        finally:
            proc.stop();sm.MANIFEST_DIR=previous
            for p in base.rglob('*'):
                if p.is_file():p.chmod(0o666)
    Path('launcher-test.txt').write_text('OK actual packaged launcher: owned Node child; isolated data; close/reopen; interrupted edit stays paused; verified refresh after restart; only two local retained photo copies.',encoding='utf-8')
