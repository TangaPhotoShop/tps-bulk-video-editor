"""Small, isolated pilot interface: Import, Tours, Setup. Two photo destinations only."""
import json,os,queue,re,sqlite3,subprocess,sys,threading,webbrowser
from pathlib import Path
from datetime import date
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from . import __version__
from .storage import Storage
from .three_copy import ThreeCopyEngine,connection,load_event
from .three_dropbox import ThreeCopyDropboxClient
from .three_setup import prepare_sample,connect_memories
from .backup_engine import BackupJobSpec,discover_photos
from .replacement_server import Controller
from .suite_components import install_component,component_target
from .setup_wizard import read_ack,memories_request
from .manual_updates import read_feed,stage_update,prepare_apply,lightroom_running

class TPSApp(tk.Tk):
    def __init__(self):
        super().__init__();self.storage=Storage();self.engine=ThreeCopyEngine(self.storage);self.cloud=ThreeCopyDropboxClient(self.storage)
        self.busy=False;self.messages=queue.Queue();self.memories_process=None;self.photos=[];self.notice=None;self.closing=False
        self.title('TPS Photo Import & Backup — THREE COPY TEST 5');self.geometry('1000x780');self.minsize(900,700)
        ttk.Style().configure('TButton',padding=(10,6));ttk.Style().configure('TLabel',font=('Segoe UI',10))
        self.status=tk.StringVar(value='TEST ONLY — SD cards are kept. '+__version__)
        ttk.Label(self,text='TPS Photo Import & Backup',font=('Segoe UI Semibold',20)).pack(anchor='w',padx=20,pady=(16,3))
        ttk.Label(self,text='1 Original • 2 Lightroom + Memories working files • 3 Dropbox original backup').pack(anchor='w',padx=20,pady=(0,12))
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill='both',expand=True,padx=18,pady=4);self.pages={}
        for name in ('Import','Tours','Setup'):
            frame=ttk.Frame(self.tabs,padding=16);self.pages[name]=frame;self.tabs.add(frame,text=name)
        self.build_import();self.build_tours();self.build_setup()
        ttk.Label(self,textvariable=self.status,wraplength=950).pack(fill='x',padx=20,pady=14)
        self.controller=Controller(self.storage);self.protocol('WM_DELETE_WINDOW',self.on_close);self.after(150,self.poll)
        if '--ui-self-test'not in sys.argv:
            self.after(6000,self.automatic_work);self.after(9000,lambda:self.check_updates(False))
        if not self.storage.get_setting('backup1_path'):self.tabs.select(self.pages['Setup'])
    def run(self,fn,done=None):
        if self.busy:return
        self.busy=True;self.status.set('Working…')
        def work():
            try:self.messages.put(('done',fn(),done))
            except Exception as exc:self.messages.put(('error',str(exc),None))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,value,done=self.messages.get_nowait()
                if kind=='progress':self.status.set(value);continue
                self.busy=False
                if kind=='error':self.status.set('Stopped safely: '+value);messagebox.showwarning('TPS — check this',value,parent=self)
                else:
                    self.status.set(str(value)if isinstance(value,str)else'Done. SD/source files kept.')
                    if done:done(value)
                self.refresh_tours()
        except queue.Empty:pass
        if not self.closing:self.after(150,self.poll)
    def progress(self,event):self.messages.put(('progress',event.message+' '+str(event.current)+'/'+str(event.total),None))
    def row(self,parent,label,var,browse=False):
        frame=ttk.Frame(parent);frame.pack(fill='x',pady=4);ttk.Label(frame,text=label,width=22).pack(side='left');ttk.Entry(frame,textvariable=var).pack(side='left',fill='x',expand=True)
        if browse:ttk.Button(frame,text='Browse',command=lambda:self.browse(var)).pack(side='left',padx=6)
    def browse(self,var):
        p=filedialog.askdirectory(parent=self)
        if p:var.set(p)
    def build_import(self):
        f=self.pages['Import'];self.source=tk.StringVar();self.row(f,'SD card / source',self.source,True)
        buttons=ttk.Frame(f);buttons.pack(fill='x',pady=4)
        ttk.Button(buttons,text='Detect SD card',command=self.detect_card).pack(side='left');ttk.Button(buttons,text='Read photos',command=self.scan).pack(side='left',padx=8)
        form=ttk.Frame(f);form.pack(fill='x',pady=8)
        self.date=tk.StringVar(value=date.today().isoformat());self.event=tk.StringVar(value=self.storage.get_setting('events')[0]['name']);self.time=tk.StringVar(value='09:15');self.person=tk.StringVar(value='Steve');self.initials=tk.StringVar(value='SW');self.guests=tk.StringVar();self.notes=tk.StringVar()
        for label,var,width in [('Date YYYY-MM-DD',self.date,14),('Initials',self.initials,6),('Guests / ATV bikes',self.guests,8)]:
            box=ttk.Frame(form);box.pack(side='left',padx=(0,14));ttk.Label(box,text=label).pack(anchor='w');ttk.Entry(box,textvariable=var,width=width).pack()
        line=ttk.Frame(f);line.pack(fill='x',pady=8)
        self.events=ttk.Combobox(line,textvariable=self.event,values=[e['name']for e in self.storage.get_setting('events')],state='readonly',width=24);self.events.pack(side='left');self.events.bind('<<ComboboxSelected>>',lambda e:self.event_changed())
        self.times=ttk.Combobox(line,textvariable=self.time,width=12);self.times.pack(side='left',padx=10)
        people=ttk.Combobox(line,textvariable=self.person,values=[p['name']for p in self.storage.get_setting('photographers')],width=17);people.pack(side='left');people.bind('<<ComboboxSelected>>',lambda e:self.person_changed());self.event_changed()
        self.row(f,'Notes',self.notes)
        ttk.Label(f,text='Select the photos to import below (Ctrl-click to skip test shots).').pack(anchor='w',pady=(10,4))
        self.list=tk.Listbox(f,selectmode='extended',height=10,exportselection=False);self.list.pack(fill='both',expand=True)
        action=ttk.Frame(f);action.pack(fill='x',pady=10);ttk.Button(action,text='Select all',command=lambda:self.list.selection_set(0,'end')).pack(side='left');ttk.Button(action,text='IMPORT & VERIFY',command=self.start_import).pack(side='right')
        ttk.Label(f,text='SD/source deletion is disabled for this pilot. Keep the card until every check passes.').pack(anchor='w')
    def detect_card(self):
        if os.name!='nt':return
        from .ui import windows_camera_sd_candidates
        cards=windows_camera_sd_candidates()
        if cards:self.source.set(next(iter(cards)));self.scan()
        else:messagebox.showinfo('SD card','No camera card detected. Use Browse.',parent=self)
    def event_changed(self):
        event=next(e for e in self.storage.get_setting('events')if e['name']==self.event.get());times=event.get('times',[]);self.times.configure(values=times);self.time.set(times[0]if times else'')
    def person_changed(self):
        p=next((p for p in self.storage.get_setting('photographers')if p['name']==self.person.get()),None)
        if p:self.initials.set(p['initials'])
    def scan(self):
        try:
            self.photos=discover_photos(self.source.get());self.list.delete(0,'end')
            for p in self.photos:self.list.insert('end',p.original_name+'   '+str(round(p.size/1024))+' KB')
            self.list.selection_set(0,'end');self.status.set(str(len(self.photos))+' JPEG photos found. Check selection before import.')
        except Exception as e:messagebox.showerror('Read photos',str(e),parent=self)
    def start_import(self):
        if self.busy:return
        try:
            date.fromisoformat(self.date.get());event=next(e for e in self.storage.get_setting('events')if e['name']==self.event.get());initials=self.initials.get().strip().upper()
            if not re.fullmatch('[A-Z]{1,8}',initials):raise ValueError('Enter photographer initials using letters.')
            count=int(self.guests.get())if self.guests.get().strip()else None
            if event.get('guests_required')and(count is None or count<0):raise ValueError('Enter the guest count, or number of bikes for ATV.')
            if self.time.get()not in event.get('times',[])and event.get('times'):raise ValueError('Choose an event time / Dolphin lane.')
            chosen=set(self.list.curselection())
            if not chosen:raise ValueError('Read the card and select photos first.')
            for i,p in enumerate(self.photos):p.selected=i in chosen
            spec=BackupJobSpec(self.date.get(),self.person.get().strip(),initials,event['name'],event['code'],self.time.get(),count,'No issues',self.notes.get(),self.source.get(),self.photos,False)
            folder,_=self.engine._build_names(spec)
            if not messagebox.askyesno('Import these photographs?',str(len(chosen))+' photos → '+folder+'\n\nOriginal and Working will be verified. Dropbox uploads originals when connected. SD card kept.',parent=self):return
            self.run(lambda:self.import_and_cloud(spec))
        except Exception as exc:messagebox.showwarning('Check details',str(exc),parent=self)
    def import_and_cloud(self,spec):
        m=self.engine.run_normal(spec,self.progress)
        if self.cloud.configured():
            try:self.cloud.upload_job(m['job_id'],stop_event=self.engine.cancel_event);self.engine.queue_eventlog_status(m['job_id']);self.engine.eventlog.try_send_job(m['job_id'])
            except Exception as exc:self.cloud.mark_error(m['job_id'],str(exc));return 'Local copies verified. Dropbox remains queued: '+str(exc)
        return 'Original and Working verified. Dropbox '+('verified.'if self.cloud.configured()else'NOT CONNECTED — backup pending.')+' Lightroom watches copy 2; SD kept.'
    def build_tours(self):
        f=self.pages['Tours'];self.tours=ttk.Treeview(f,columns=('event','original','working','cloud','ready'),show='headings',height=12)
        for key,title,width in [('event','Tour / date / time / initials',320),('original','Original',90),('working','Working',90),('cloud','Dropbox original',130),('ready','Memories approved',120)]:self.tours.heading(key,text=title);self.tours.column(key,width=width,minwidth=70)
        self.tours.pack(fill='both',expand=True);row=ttk.Frame(f);row.pack(fill='x',pady=12)
        for label,fn in [('Refresh',self.refresh_tours),('Resume import',self.resume),('Retry Dropbox + Event Log',self.retry),('Open Working folder',lambda:self.open_folder('backup2_path'))]:ttk.Button(row,text=label,command=fn).pack(side='left',padx=(0,8))
        ttk.Label(f,text='In Lightroom: File > Plug-in Extras > TPS: Photo tools (Export / Start again).\nInterrupted replacement: use TPS: Recover interrupted replacement in the same catalogue.',wraplength=850).pack(anchor='w',pady=8)
        self.refresh_tours()
    def refresh_tours(self):
        if not hasattr(self,'tours'):return
        self.tours.delete(*self.tours.get_children())
        for row in self.storage.list_jobs():
            try:m=load_event(self.storage,row['folder_name'])
            except Exception:m=self.storage.load_manifest(row['id'])or{}
            b=m.get('backups',{});pending=bool(m.get('transaction'))
            self.tours.insert('','end',iid=row['id'],values=(row['folder_name'],b.get('backup1',{}).get('status','?'),'RECOVER'if pending else b.get('backup2',{}).get('status','?'),b.get('dropbox',{}).get('status','pending'),str(len(m.get('approved',{})))+'/'+str(len(m.get('selected_files',[])))))
    def resume(self):
        selected=self.tours.selection()
        if selected:self.run(lambda:self.engine.resume_import(selected[0],self.progress))
    def retry(self):self.run(self.pending_work)
    def pending_work(self):
        if self.cloud.configured():
            for row in self.storage.list_jobs():
                m=load_event(self.storage,row['folder_name'])
                if m.get('transaction')or m['backups']['backup1']['status']!='verified'or m['backups']['backup2']['status']!='verified':continue
                if m['backups']['dropbox']['status']!='verified':
                    try:self.cloud.upload_job(m['job_id'],stop_event=self.engine.cancel_event);self.engine.queue_eventlog_status(m['job_id'])
                    except Exception as e:self.cloud.mark_error(m['job_id'],str(e));raise
        self.engine.eventlog.sync_all();return 'Pending backup/Event Log retries finished. Samples stay local.'
    def automatic_work(self):
        if not self.busy:self.run(self.pending_work)
        self.after(60000,self.automatic_work)
    def has_pending(self):
        root=self.storage.get_setting('backup2_path','')
        return bool(root and any(Path(root).glob('*/.TPS-TRANSACTION.json')))
    def build_setup(self):
        f=self.pages['Setup'];self.original=tk.StringVar(value=self.storage.get_setting('backup1_path',''));self.working=tk.StringVar(value=self.storage.get_setting('backup2_path',''));self.updates=tk.StringVar(value=self.storage.get_setting('updates_folder',''))
        self.row(f,'1 Protected originals',self.original,True);self.row(f,'2 Working + Memories',self.working,True)
        row=ttk.Frame(f);row.pack(fill='x',pady=6)
        for label,fn in [('Save folders',self.save_folders),('Prepare sample test',self.sample),('Simple setup wizard',self.wizard)]:ttk.Button(row,text=label,command=fn).pack(side='left',padx=(0,8))
        ttk.Separator(f).pack(fill='x',pady=8)
        for label,fn in [('Install Lightroom plug-in',self.install_plugin),('Open Memories THREE COPY test',self.open_memories),('Connect Memories test',self.connect_memories),('Copy existing Event Log + Dropbox connections',self.copy_connections),('Connect Dropbox manually',self.connect_dropbox),('Check connections',self.check_connections)]:ttk.Button(f,text=label,command=fn).pack(anchor='w',pady=3)
        self.real=tk.BooleanVar(value=self.storage.get_setting('eventlog_record_mode','sample')=='real');ttk.Checkbutton(f,text='Real imports: send guest/bike counts and photo statistics to TPS Event Log',variable=self.real,command=self.set_mode).pack(anchor='w',pady=7)
        self.row(f,'Shared update folder',self.updates,True);row=ttk.Frame(f);row.pack(fill='x',pady=6)
        ttk.Button(row,text='Save update folder',command=lambda:self.storage.set_setting('updates_folder',self.updates.get())).pack(side='left');ttk.Button(row,text='Check for updates',command=self.check_updates).pack(side='left',padx=8)
        self.apply_button=ttk.Button(row,text='Install found update',command=self.apply_update,state='disabled');self.apply_button.pack(side='left')
        ttk.Label(f,text='Updates notify only. Staff click to install. Lightroom and Memories must be closed for updates.').pack(anchor='w',pady=6)
    def save_folders(self):
        if self.busy or self.has_pending():return messagebox.showwarning('Finish work first','Finish imports/recover replacements before changing folders.',parent=self)
        old=[self.storage.get_setting(k,'')for k in('backup1_path','backup2_path')]
        try:
            for key,value in [('backup1_path',self.original.get()),('backup2_path',self.working.get())]:self.storage.set_setting(key,value)
            connection(self.storage);(self.storage.db_path.parent/'wizard-originals.txt').write_text(self.working.get(),encoding='utf-8');self.status.set('Two local folders saved. Lightroom imports Working (copy 2).')
        except Exception as e:
            for key,value in zip(('backup1_path','backup2_path'),old):self.storage.set_setting(key,value)
            messagebox.showwarning('Folders',str(e),parent=self)
    def sample(self):
        if self.busy:return
        try:
            source=prepare_sample(self.storage);self.original.set(self.storage.get_setting('backup1_path'));self.working.set(self.storage.get_setting('backup2_path'));self.source.set(str(source));self.real.set(False);self.scan();self.tabs.select(self.pages['Import']);self.status.set('Sample ready. Enter guest count and IMPORT & VERIFY. Samples never go to Event Log.')
        except Exception as e:messagebox.showwarning('Sample',str(e),parent=self)
    def install_plugin(self):
        def done(path):
            self.clipboard_clear();self.clipboard_append(str(path));messagebox.showinfo('Lightroom plug-in ready','Path copied to clipboard:\n'+str(path)+'\n\nOpen Lightroom > File > Plug-in Manager > Add. Choose this folder. Disable older TPS TEST plug-ins. Then File > Plug-in Extras > TPS: Guided setup.',parent=self)
        self.run(lambda:install_component(self.storage.db_path.parent,'lightroom'),done)
    def open_memories(self):
        if self.busy:return
        if self.memories_process and self.memories_process.poll()is None:return webbrowser.open('http://127.0.0.1:8878')
        try:
            component=install_component(self.storage.db_path.parent,'memories')
            self.memories_process=subprocess.Popen(['cmd.exe','/d','/c',str(component/'Start-Test.cmd')],cwd=component,creationflags=getattr(subprocess,'CREATE_NEW_CONSOLE',0));self.status.set('Follow the Memories test window. Create a separate test PIN; then Connect Memories test here.')
        except Exception as e:messagebox.showwarning('Memories',str(e),parent=self)
    def connect_memories(self):
        pin=simpledialog.askstring('Connect Memories','Enter the NEW Memories test administrator PIN:',show='*',parent=self)
        if pin:self.run(lambda:connect_memories(self.storage,pin))
    def copy_connections(self):
        if self.busy:return
        default=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TPSPhotoImportBackup'/'tps_photo_backup.db'
        file=str(default)if default.is_file()else filedialog.askopenfilename(title='Existing TPS importer settings database',filetypes=[('TPS settings','*.db')],parent=self)
        if not file:return
        try:
            keys=('eventlog_url','eventlog_api_key','dropbox_app_key','dropbox_refresh_token','dropbox_account_name','dropbox_account_email','dropbox_root_namespace_id')
            with sqlite3.connect(Path(file).resolve().as_uri()+'?mode=ro',uri=True)as db:
                for key,value in db.execute('SELECT key,value FROM settings'):
                    if key in keys:self.storage.set_setting(key,json.loads(value))
            self.storage.set_setting('eventlog_enabled',bool(self.storage.get_setting('eventlog_api_key')));self.status.set('Saved connections copied. Folders and old jobs were kept separate. Sample mode stays on until selected.')
        except Exception as e:messagebox.showwarning('Saved connections',str(e),parent=self)
    def connect_dropbox(self):
        if self.busy:return
        try:
            key=simpledialog.askstring('Dropbox','Dropbox app key:',initialvalue=self.storage.get_setting('dropbox_app_key',''),parent=self)
            if not key:return
            self.cloud.start_oauth(key);code=simpledialog.askstring('Dropbox','Complete Dropbox approval, then paste its authorisation code:',parent=self)
            if code:self.run(lambda:self.cloud.finish_oauth(code,key))
        except Exception as e:messagebox.showwarning('Dropbox',str(e),parent=self)
    def set_mode(self):
        if self.busy:self.real.set(self.storage.get_setting('eventlog_record_mode')=='real');return
        if self.real.get()and not self.storage.get_setting('eventlog_api_key'):self.real.set(False);return messagebox.showinfo('Event Log','Connect the existing Event Log first.',parent=self)
        self.storage.set_setting('eventlog_record_mode','real'if self.real.get()else'sample')
    def check_connections(self):
        def check():
            rows=[]
            for key,label in [('backup1_path','Original'),('backup2_path','Working')]:
                ok,msg,_=self.engine.preflight_path(self.storage.get_setting(key,''),0);rows.append(label+': '+('accessible'if ok else msg))
            ack=read_ack(self.storage.db_path.parent,'wizard-lrc.tsv');rows.append('Lightroom: '+('catalogue connected'if ack and ack.get('originals')==self.storage.get_setting('backup2_path')else'Guided setup still needed in Lightroom'))
            try:health=memories_request('/health');rows.append('Memories: '+('three-copy test running'if health.get('threeCopy')and self.storage.get_setting('three_memories_token')else'connect the bundled test'))
            except Exception:rows.append('Memories: start the bundled test')
            rows.append('Dropbox: '+(self.cloud.test_connection()[1]if self.cloud.configured()else'NOT CONNECTED — originals remain queued'))
            rows.append('Event Log: '+('API key connected; real delivery must still be checked in Event Log'if self.storage.get_setting('eventlog_api_key')else'NOT CONNECTED'))
            rows.append('Actual Lightroom edit/reset and kiosk appearance: requires your visual test.')
            return '\n\n'.join(rows)
        self.run(check,lambda s:messagebox.showinfo('Connection checks',s,parent=self))
    def open_folder(self,key):
        p=self.storage.get_setting(key,'')
        if p and os.name=='nt':os.startfile(p)
    def wizard(self):
        window=tk.Toplevel(self);window.title('TPS simple setup');window.geometry('780x550');step=tk.IntVar(value=0);heading=ttk.Label(window,font=('Segoe UI Semibold',18));heading.pack(anchor='w',padx=24,pady=18);text=ttk.Label(window,wraplength=720,justify='left');text.pack(fill='x',padx=24,pady=15);actions=ttk.Frame(window);actions.pack(fill='x',padx=24,pady=10)
        def show():
            for child in actions.winfo_children():child.destroy()
            pages=[('1 / 5 — Choose the two local folders','Click Prepare sample test for your first test. It creates Original and Working plus a disposable sample card. No cache or revision photo folders. Your old test files remain untouched.','Prepare sample test',self.sample),('2 / 5 — Connect Lightroom','Close Lightroom. Install the plug-in, reopen Lightroom with a NEW test catalogue, disable older TPS TEST plug-ins, then use File > Plug-in Manager > Add (paste the copied folder). Turn OFF automatic XMP writeback. File > Plug-in Extras > TPS: Guided setup.','Install Lightroom plug-in',self.install_plugin),('3 / 5 — Connect Memories','Open the bundled THREE COPY Memories test. Select your installed Memories SERVER 0.8.5 folder when asked. Create a NEW test administrator PIN. Then return here and click Connect Memories test. Existing Memories and Lightroom remain separately installed.','Open Memories test',self.open_memories),('4 / 5 — Edit, replace, start again','Import the sample card in the TPS Import tab. Lightroom imports Working copy 2 automatically. Edit a sample, select it, then File > Plug-in Extras > TPS: Photo tools. Export & replace publishes it to Memories. Try Start again from original before creating a guest selection.','Connect Memories test',self.connect_memories),('5 / 5 — Check and connect shop services','Check connections and visually compare the picture in Lightroom and Memories. Then copy your saved Dropbox/Event Log connections from the existing importer. Samples never enter Event Log. Test a real tour only after the sample works. SD cards remain unchanged in this pilot.','Check connections',self.check_connections)]
            title,body,label,fn=pages[step.get()];heading.configure(text=title);text.configure(text=body);ttk.Button(actions,text=label,command=fn).pack(anchor='w')
        nav=ttk.Frame(window);nav.pack(side='bottom',fill='x',padx=24,pady=20)
        ttk.Button(nav,text='Back',command=lambda:(step.set(max(0,step.get()-1)),show())).pack(side='left');ttk.Button(nav,text='Next',command=lambda:(step.set(min(4,step.get()+1)),show())).pack(side='right');show()
    def check_updates(self,manual=True):
        if not manual:
            self.after(1800000,lambda:self.check_updates(False))
            if self.busy or not Path(self.storage.get_setting('updates_folder','')).is_dir():return
        folder=self.storage.get_setting('updates_folder','')
        def done(notice):
            self.notice=notice if notice['available']else None;self.apply_button.configure(state='normal'if self.notice else'disabled');self.status.set('Update '+notice['version']+' available — click Install found update.'if self.notice else'No newer test update found.')
        self.run(lambda:read_feed(folder),done)
    def apply_update(self):
        if self.busy or not self.notice:return
        if self.has_pending()or lightroom_running()or(self.memories_process and self.memories_process.poll()is None):return messagebox.showinfo('Finish work first','Finish recovery and close Lightroom and the Memories test before updating.',parent=self)
        if not getattr(sys,'frozen',False):return
        if not messagebox.askyesno('Install update?',self.notice['version']+'\n\n'+self.notice.get('notes',''),parent=self):return
        def done(stage):
            helper,job=prepare_apply(stage,sys.executable);subprocess.Popen([str(helper),'--apply-update',str(job)],cwd=helper.parent,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));self.on_close()
        self.run(lambda:stage_update(self.notice,self.storage.db_path.parent),done)
    def on_close(self):
        if self.busy:return messagebox.showinfo('Please wait','Finish the current operation before closing TPS.',parent=self)
        self.closing=True;self.engine.cancel_event.set();self.controller.close();self.destroy()
