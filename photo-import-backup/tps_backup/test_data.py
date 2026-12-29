"""Repeatable local-only first test; never edits an existing photograph."""
from pathlib import Path
from PIL import Image, ImageDraw
from .lightroom_bridge import write_connection


def prepare_test_data(storage):
    root = Path.home() / 'TPS LRC TEST 1'
    # Only initialise empty pilot settings. Do not redirect a configured workstation.
    expected = {'backup1_path': root/'Backup 1', 'backup2_path': root/'Backup 2',
                'safety_cache_path': root/'Safety Cache', 'emergency_path': root/'Emergency',
                'lightroom_finished_root': root/'Finished Photos'}
    for key, value in expected.items():
        current = str(storage.get_setting(key, '') or '').strip()
        if current and Path(current).resolve() != value.resolve():
            raise ValueError('Local sample setup will not replace configured paths. Use a fresh test settings folder.')
    for key, value in expected.items():
        value.mkdir(parents=True, exist_ok=True)
        storage.set_setting(key, str(value))
    storage.set_setting('eventlog_record_mode','sample')
    source = root/'Sample SD'
    for sub, name, colour in [('100TPS','DSC_0123.JPG',(35,110,170)),('100TPS','DSC_0876.JPG',(170,80,40)),('101TPS','DSC_0123.JPG',(40,135,75))]:
        folder=source/'DCIM'/sub;folder.mkdir(parents=True,exist_ok=True)
        target=folder/name
        if not target.exists():
            im=Image.new('RGB',(1800,1200),colour)
            ImageDraw.Draw(im).text((80,80),'TPS LIGHTROOM TEST — '+sub+' / '+name,fill='white')
            im.save(target,'JPEG',quality=94)
    (source/'.TPS-SAMPLE-SOURCE').write_text('TPS disposable sample photographs\n',encoding='utf-8')
    storage.set_setting('lightroom_enabled',True)
    write_connection(storage)
    return root, source
