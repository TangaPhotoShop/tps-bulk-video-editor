from pathlib import Path
from PIL import Image,ImageDraw
from .three_copy import connection
from .setup_wizard import memories_request

def prepare_sample(storage):
    root=Path.home()/'TPS THREE COPY TEST'
    for key,name in [('backup1_path','Originals'),('backup2_path','Working')]:
        current=storage.get_setting(key,'');target=root/name
        if current and Path(current).resolve()!=target.resolve():raise ValueError('Sample preparation will not change your chosen folders. Use your current folders and choose a sample source instead.')
        target.mkdir(parents=True,exist_ok=True);storage.set_setting(key,str(target))
    source=root/'Sample SD';source.mkdir(exist_ok=True)
    (source/'.TPS-SAMPLE-SOURCE').write_text('Disposable TPS sample source. Not sent to Event Log.\n')
    for i,color in [(123,'#246bad'),(876,'#ad5724'),(987,'#248a53')]:
        p=source/'DCIM'/'100TPS'/('DSC_'+str(i).zfill(4)+'.JPG');p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists():
            im=Image.new('RGB',(1800,1200),color);ImageDraw.Draw(im).text((80,80),'TPS SAMPLE '+str(i),fill='white');im.save(p,'JPEG',quality=94)
    storage.set_setting('eventlog_record_mode','sample');connection(storage)
    (storage.db_path.parent/'wizard-originals.txt').write_text(storage.get_setting('backup2_path'),encoding='utf-8')
    return source

def connect_memories(storage,pin):
    health=memories_request('/health')
    if health.get('wizardIsolated')is not True or health.get('threeCopy')is not True:raise ValueError('Start the bundled THREE COPY Memories test first. Other servers are never reconfigured.')
    session=memories_request('/api/session',{})['session']
    def call(op,b):return memories_request('/api',{'path':op,'body':b,'recordId':'','version':None},session)
    try:
        call('staff-login',{'pin':pin,'adminOnly':True})
        photos=connection(storage);videos=storage.db_path.parent/'Empty Videos';videos.mkdir(exist_ok=True)
        call('staff-media-settings',{'photos':str(photos),'videos':str(videos),'enabled':True,'allowManual':False,'confirmReadOnly':True,'days':7})
        token=call('staff-three-token',{})['result']['token']
        if len(token)!=64:raise ValueError('Memories did not supply a control connection.')
        storage.set_setting('three_memories_token',token);call('staff-media-scan',{})
        return 'Memories connected to copy 2. Only approved exports appear; guest selections block replacement.'
    finally:
        try:call('staff-lock',{})
        except Exception:pass
