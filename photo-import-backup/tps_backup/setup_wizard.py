"""Guided setup. Automated checks never imply a live record or visual review passed."""
import json,os,sqlite3,threading,queue,urllib.request,http.cookiejar
from contextlib import closing
from pathlib import Path
from datetime import date
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog,filedialog
from .storage import app_data_dir
from .test_data import prepare_test_data
from .lightroom_bridge import write_connection
from .suite_components import install_component,component_target
from .eventlog_connection import read_existing_connection
from .backup_engine import BackupJobSpec,discover_photos
from .manual_updates import digest,atomic_json

BASE='http://127.0.0.1:8878'

def memories_request(path,body=None,session=None):
    headers={'Content-Type':'application/json','Origin':BASE}
    if session:headers['X-TPS-Session']=session
    data=None if body is None else json.dumps(body).encode()
    req=urllib.request.Request(BASE+path,data=data,headers=headers)
    with urllib.request.urlopen(req,timeout=10) as r:return json.loads(r.read())

def configure_memories(storage,pin):
    health=memories_request('/health')
    if health.get('version')!='0.8.8' or health.get('wizardIsolated') is not True:
        raise ValueError('Start the bundled Memories TEST from this app first. An existing live/older server is never reconfigured by the wizard.')
    session=memories_request('/api/session',{})['session']
    def call(op,b):return memories_request('/api',{'path':op,'body':b,'recordId':'','version':None},session)
    try:
        call('staff-login',{'pin':pin,'adminOnly':True})
        photos=str(storage.get_setting('lightroom_finished_root',''))
        if not photos or not Path(photos).is_dir():raise ValueError('Prepare the folders first.')
        videos=app_data_dir()/'Wizard Empty Videos';videos.mkdir(exist_ok=True)
        result=call('staff-media-settings',{'photos':photos,'videos':str(videos),'enabled':True,'allowManual':True,'confirmReadOnly':True,'days':7})
        call('staff-media-scan',{})
        storage.set_setting('wizard_memories_root',photos)
        return 'Memories test authenticated; finished-photo folder connected and scan requested.'
    finally:
        try:call('staff-lock',{})
        except Exception:pass

def read_ack(root,name):
    p=Path(root)/name
    if not p.is_file() or p.stat().st_size>32768:return None
    lines=p.read_text(encoding='utf-8').splitlines()
    if not lines or lines[0]!='TPS-WIZARD-1':return None
    result={}
    for line in lines[1:]:
        k,_,v=line.partition('\t')
        if not k or not v or k in result:return None
        result[k]=v
    return result

def check_connections(storage):
    root=storage.db_path.parent;results=[]
    for key,label in [('safety_cache_path','Safety cache'),('backup1_path','Backup 1'),('backup2_path','Backup 2'),('lightroom_finished_root','Finished photos')]:
        raw=storage.get_setting(key,'');results.append(label+(': found' if raw and Path(raw).is_dir() else ': NEEDS SETUP'))
    lrc=read_ack(root,'wizard-lrc.tsv');imported=read_ack(root,'wizard-import.tsv');exported=read_ack(root,'wizard-export.tsv')
    expected=Path(str(storage.get_setting('backup1_path',''))).resolve()
    results.append('Lightroom plugin: '+('confirmed by Lightroom' if lrc and Path(lrc.get('originals','')).resolve()==expected else 'waiting for TPS: Guided setup inside Lightroom'))
    m=storage.load_manifest(storage.get_setting('wizard_job_id','')) if storage.get_setting('wizard_job_id','') else None
    event=m.get('folder_name') if m else None
    results.append('Three-copy sample import: '+('VERIFIED' if m and all(m['backups'].get(k,{}).get('status')=='verified' for k in ['local_cache','backup1','backup2']) else 'run the sample import'))
    actual_import=bool(imported and event and imported.get('event')==event and Path(imported.get('folder','')).resolve()==expected/event)
    results.append('Sample appeared in Lightroom: '+('CONFIRMED by plugin' if actual_import else 'waiting for automatic Lightroom import'))
    output=Path(str(storage.get_setting('lightroom_finished_root',''))).resolve()
    valid_export=bool(exported and event and exported.get('event')==event and Path(exported.get('folder','')).resolve()==output/event and any((output/event).glob('*.JPG')))
    results.append('Lightroom finished export: '+('CONFIRMED on disk' if valid_export else 'edit/select a sample, then Export to Memories'))
    seen=False
    db=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TPS Memories Guest Editor TEST 0.8.8'/'test-data'/'published-index-v071.sqlite'
    if valid_export and db.is_file():
        with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as conn:
            for record_root,raw in conn.execute('SELECT root,payload FROM media WHERE present=1 AND stable=1'):
                meta=json.loads(raw)
                f=output/event/meta.get('filename','')
                if Path(record_root).resolve()==output and meta.get('folder')==event and f.is_file() and meta.get('sha')==digest(f):seen=True
    results.append('Memories indexed this export: '+('CONFIRMED (visual review still required)' if seen else 'waiting for stable scans; allow 60+ seconds'))
    sent=[r for r in storage.list_jobs() if r.get('eventlog_status')=='sent' and (storage.load_manifest(r['id']) or {}).get('record_mode')=='real']
    results.append('Real Event Log delivery: '+('acknowledged for '+str(len(sent))+' real import(s); verify in Event Log' if sent else 'NOT YET VERIFIED — samples never sent'))
    results.append('Visual Lightroom edit / guest kiosk check: '+('staff confirmed' if storage.get_setting('wizard_visual_confirmed',False) else 'needs your visual check'))
    return '\n\n'.join(results)

class SetupWizard(tk.Toplevel):
    def __init__(self,app):
        super().__init__(app);self.app=app;self.storage=app.storage;self.results=queue.Queue();self.busy=False;self.step=0
        self.title('TPS — simple setup');self.geometry('850x680');self.minsize(740,620)
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.heading=ttk.Label(self,font=('Segoe UI Semibold',18));self.heading.pack(anchor='w',padx=24,pady=(20,8))
        self.body=tk.Text(self,wrap='word',height=13,font=('Segoe UI',11));self.body.pack(fill='both',expand=True,padx=24,pady=8)
        self.actions=ttk.Frame(self);self.actions.pack(fill='x',padx=24,pady=8)
        self.status=ttk.Label(self,text='',wraplength=780);self.status.pack(fill='x',padx=24,pady=8)
        nav=ttk.Frame(self);nav.pack(fill='x',padx=24,pady=(4,20))
        ttk.Button(nav,text='Back',command=lambda:self.show(max(0,self.step-1))).pack(side='left')
        ttk.Button(nav,text='Next',command=lambda:self.show(min(4,self.step+1))).pack(side='right')
        self.show(0);self.after(200,self.poll)
    def close(self):
        if self.busy:return messagebox.showinfo('Setup running','Please wait for this check to finish.',parent=self)
        self.destroy()
    def run(self,fn):
        if self.busy or self.app._suite_busy() or self.app.update_applying:return
        self.busy=True;self.app.set_busy(True);self.status.configure(text='Working…')
        def worker():
            try:self.results.put((True,fn()))
            except Exception as exc:self.results.put((False,str(exc)))
        threading.Thread(target=worker,daemon=True,name='TPSSetupWizard').start()
    def poll(self):
        try:
            ok,text=self.results.get_nowait();self.busy=False;self.app.set_busy(False);self.status.configure(text=str(text))
            self.app.refresh_suite_eventlog_status();self.app.load_admin_settings();self.app.refresh_backup_destination_labels()
            self.app.lrc_finished_var.set(self.storage.get_setting('lightroom_finished_root',''))
            if ok and self.step==4:self.set_text(str(text))
        except queue.Empty:pass
        self.after(200,self.poll)
    def set_text(self,text):
        self.body.configure(state='normal');self.body.delete('1.0','end');self.body.insert('1.0',text);self.body.configure(state='disabled')
    def button(self,title,command):ttk.Button(self.actions,text=title,command=command).pack(anchor='w',pady=3)
    def show(self,n):
        if self.busy:return
        self.step=n
        for w in self.actions.winfo_children():w.destroy()
        pages=[('1 of 5 — Prepare this computer','Start here on the central Lightroom editing PC.\n\nPrepare creates sample photos and safe local test folders when unconfigured. Existing configured paths are preserved. It saves the Lightroom connection and finds the existing Event Log settings.\n\nSamples never reach live reporting. SD deletion stays disabled. Updates remain manual.'),
        ('2 of 5 — Connect Lightroom','Close Lightroom, then click Install plug-in. The path is copied to your clipboard.\n\nReopen Lightroom with a disposable test catalogue. File > Plug-in Manager > Add: paste the path (one-time Adobe registration).\n\nTurn OFF automatic XMP writeback in Catalogue Settings > Metadata. Then Library > Plug-in Extras > TPS: Guided setup. That single command reads the prepared folders, binds the catalogue and starts automatic import. It uses Import as shot for unmapped activities; existing preset choices are kept.'),
        ('3 of 5 — Connect Memories','Click Open Memories test. If this is the first run, create a NEW test administrator PIN in its console. Keep the console open. The existing trusted Memories SERVER 0.8.5 runtime is required.\n\nClick Connect finished photos, enter that test PIN once, and the wizard configures the finished photo/video paths through the authenticated Memories test API. Your PIN is not saved. Live or older servers are refused.'),
        ('4 of 5 — Try the whole photo journey','Click Run sample import. The wizard makes and verifies three copies and leaves your source photos intact.\n\nLightroom should add the event automatically. Use TPS: Select latest imported event. Brighten a sample, select it, then TPS: Export edited photographs to Memories.\n\nAllow 60+ seconds for Memories previews. Open a test guest with dates covering today and visually check the edit. The wizard detects plugin import/export receipts and whether Memories indexed that same output.'),
        ('5 of 5 — Check the results','Click Check everything. Each link is reported separately; pending steps stay pending.\n\nThe Event Log connection test is read-only. To test actual reporting later, connect the existing Event Log and choose Admin > USE REAL IMPORTS. Use one genuine, not-yet-logged tour and correct guest/bike counts. Samples can never create a live test record.\n\nLocal test folders are not a production backup arrangement. Physical Lightroom, guest-display and six-PC/NAS checks are still needed.')]
        title,text=pages[n];self.heading.configure(text=title);self.set_text(text);self.status.configure(text='')
        if n==0:
            self.button('Prepare automatically',lambda:self.run(self.prepare))
            self.button('Find Event Log database manually…',self.browse_eventlog)
        if n==1:
            self.button('Install / update plug-in',self.install_plugin)
            self.button('Copy Lightroom plug-in path',self.copy_path)
        if n==2:
            self.button('Open Memories test',self.app.open_suite_memories)
            self.button('Connect finished photos',self.memories)
        if n==3:self.button('Run sample import',lambda:self.run(self.sample_import))
        if n==4:
            self.button('Check everything',lambda:self.run(lambda:check_connections(self.storage)))
            self.button('Test Event Log connection (no record sent)',lambda:self.run(lambda:str(self.app.engine.eventlog.test_connection())))
            self.button('I visually checked the Lightroom edit in the guest kiosk',self.confirm_visual)
            self.button('Finish / close',self.close)
    def prepare(self):
        from PIL import Image
        from .eventlog import EventLogClient
        # Never redirect an already configured computer.
        if not self.storage.get_setting('backup1_path',''):
            root,source=prepare_test_data(self.storage)
        else:
            root=Path.home()/'TPS LRC TEST 1';source=root/'Sample SD';source.mkdir(parents=True,exist_ok=True)
            (source/'.TPS-SAMPLE-SOURCE').write_text('TPS sample source\n')
            f=source/'DSC_0123.JPG'
            if not f.exists():Image.new('RGB',(1800,1200),(40,100,160)).save(f,'JPEG')
            if not self.storage.get_setting('lightroom_finished_root',''):
                finished=root/'Finished Photos';finished.mkdir(parents=True,exist_ok=True);self.storage.set_setting('lightroom_finished_root',str(finished))
            write_connection(self.storage)
        self.storage.set_setting('wizard_source',str(source))
        from .lightroom_bridge import _atomic_write
        _atomic_write(self.storage.db_path.parent/'wizard-originals.txt',str(self.storage.get_setting('backup1_path'))+'\n')
        report=['Folders and Lightroom connection prepared. Existing destinations preserved.']
        original=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TPSPhotoImportBackup'/'tps_photo_backup.db'
        if original.is_file():
            endpoint,key=read_existing_connection(original);self.storage.set_setting('eventlog_url',endpoint);self.storage.set_setting('eventlog_api_key',key)
            ok,msg=EventLogClient(self.storage).test_connection();report.append('Event Log: '+msg)
        else:report.append('Event Log settings not found: use Find database manually. No live record sent.')
        self.storage.set_setting('wizard_started',True)
        return '\n'.join(report)
    def browse_eventlog(self):
        file=filedialog.askopenfilename(parent=self,title='Existing TPS importer settings database',filetypes=[('SQLite database','*.db')])
        if not file:return
        def work():
            endpoint,key=read_existing_connection(file);self.storage.set_setting('eventlog_url',endpoint);self.storage.set_setting('eventlog_api_key',key)
            return str(self.app.engine.eventlog.test_connection())
        self.run(work)
    def install_plugin(self):
        def work():return 'Plug-in ready: '+str(install_component(self.storage.db_path.parent,'lightroom'))
        self.copy_path();self.run(work)
    def copy_path(self):
        self.clipboard_clear();self.clipboard_append(str(component_target(self.storage.db_path.parent,'lightroom')))
        self.status.configure(text='Plug-in path copied. Paste it in Lightroom Plug-in Manager > Add.')
    def memories(self):
        pin=simpledialog.askstring('Memories test PIN','Enter the Memories TEST administrator PIN (not saved):',show='•',parent=self)
        if pin:self.run(lambda:configure_memories(self.storage,pin))
    def sample_import(self):
        source=self.storage.get_setting('wizard_source','')
        if not source:raise ValueError('Prepare this computer first.')
        today=date.today().isoformat();initials='SW'
        from .backup_engine import date_code
        for hour in range(9,18):
            folder=f'{date_code(today)}-ATV-{hour if hour<=12 else hour-12}-SW'
            if not (Path(self.storage.get_setting('backup1_path'))/folder).exists():break
        else:raise ValueError('All test tour slots are used today. Keep existing files; try another day.')
        spec=BackupJobSpec(today,'Steve',initials,'ATV Quad Bikes','ATV',f'{hour:02}:00',3,'No issues','Setup wizard sample only',source,discover_photos(source))
        manifest=self.app.engine.run_normal(spec)
        self.storage.set_setting('wizard_job_id',manifest['job_id']);self.storage.set_setting('wizard_visual_confirmed',False)
        return 'Three copies verified. Now wait for Lightroom, edit a sample and export. Event: '+manifest['folder_name']
    def confirm_visual(self):
        if messagebox.askyesno('Confirm your visual check','Have you actually seen the Lightroom adjustment on that sample in the Memories guest view?',parent=self):
            self.storage.set_setting('wizard_visual_confirmed',True);self.status.configure(text='Visual check recorded separately from automatic checks.')

def open_wizard(app):
    old=getattr(app,'setup_wizard_window',None)
    if old and old.winfo_exists():old.lift();return
    if app._suite_busy() or app.update_applying:return
    code=simpledialog.askstring('Setup wizard','Manager code:',show='•',parent=app)
    if code!='4115':return
    app.setup_wizard_window=SetupWizard(app)
