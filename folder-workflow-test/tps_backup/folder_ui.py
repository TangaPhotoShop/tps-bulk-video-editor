"""Small interface for a separate, plugin-free Lightroom / Memories field test."""
import json, os, queue, threading, webbrowser
from pathlib import Path
from datetime import date
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from . import __version__
from .storage import Storage
from .backup_engine import BackupJobSpec, discover_photos
from .folder_workflow import FolderEngine, MemoriesProcess, create_workspace, configure, sample_card, PORT

class FolderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.storage=Storage();self.engine=FolderEngine(self.storage);self.memories=MemoriesProcess(self.storage)
        self.busy=False;self.messages=queue.Queue();self.closing=False;self.photos=[];self.folder_status={}
        raw=self.storage.get_setting('folder_test_root','')
        self.root_folder=configure(self.storage,Path(raw) if raw else create_workspace(Path.home()))
        self.title('TPS Photo Import & Backup — FOLDER TEST 1 — NO PLUG-IN')
        self.geometry(f'{min(1080,self.winfo_screenwidth()-70)}x{min(800,self.winfo_screenheight()-90)}');self.minsize(900,620)
        ttk.Style().configure('TButton',padding=(10,7))
        ttk.Label(self,text='TPS Photo Import & Backup — FOLDER TEST 1',font=('Segoe UI Semibold',20)).pack(anchor='w',padx=20,pady=(18,5))
        ttk.Label(self,text='Originals → normal Lightroom editing → Memories exports | No Lightroom plug-in',font=('Segoe UI',11)).pack(anchor='w',padx=20)
        ttk.Label(self,text='TEST ONLY: card kept · live Event Log and Dropbox disabled · separate settings',foreground='#9b4b00').pack(anchor='w',padx=20,pady=8)
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill='both',expand=True,padx=18,pady=6);self.pages={}
        for name in ['Import','Events & editing','Setup']:
            f=ttk.Frame(self.tabs,padding=16);self.tabs.add(f,text=name);self.pages[name]=f
        self.status=tk.StringVar(value='Ready — '+__version__)
        self.build_import();self.build_events();self.build_setup()
        ttk.Label(self,textvariable=self.status,wraplength=1000).pack(fill='x',padx=20,pady=14)
        self.protocol('WM_DELETE_WINDOW',self.close);self.after(150,self.poll)
        if '--ui-self-test' not in __import__('sys').argv:self.after(10000,lambda:self.check_updates(False))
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
                if kind=='error':self.status.set('Stopped safely: '+value);messagebox.showwarning('TPS test — check this',value,parent=self)
                else:
                    if isinstance(value,str):self.status.set(value)
                    if done:done(value)
                    self.refresh_events()
        except queue.Empty:pass
        if not self.closing:self.after(150,self.poll)
    def row(self,parent,label,var,browse=None):
        f=ttk.Frame(parent);f.pack(fill='x',pady=6);ttk.Label(f,text=label,width=22).pack(side='left');ttk.Entry(f,textvariable=var).pack(side='left',fill='x',expand=True)
        if browse:ttk.Button(f,text='Browse',command=browse).pack(side='left',padx=7)
    def build_import(self):
        f=self.pages['Import'];self.source=tk.StringVar(value=str(self.root_folder/'Sample Card'))
        self.row(f,'Card / source folder',self.source,self.browse_source)
        b=ttk.Frame(f);b.pack(fill='x',pady=6)
        ttk.Button(b,text='Use sample photos',command=self.sample).pack(side='left');ttk.Button(b,text='Read photos',command=self.scan).pack(side='left',padx=8)
        form=ttk.Frame(f);form.pack(fill='x',pady=8)
        self.date=tk.StringVar(value=date.today().isoformat());self.initials=tk.StringVar(value='SW');self.count=tk.StringVar(value='4');self.notes=tk.StringVar(value='Separate folder workflow test')
        for label,var,width in [('Date YYYY-MM-DD',self.date,14),('Photographer initials',self.initials,8),('Guests / ATV bikes',self.count,8)]:
            box=ttk.Frame(form);box.pack(side='left',padx=(0,18));ttk.Label(box,text=label).pack(anchor='w');ttk.Entry(box,textvariable=var,width=width).pack(anchor='w')
        line=ttk.Frame(f);line.pack(fill='x',pady=8);self.event=tk.StringVar(value='ATV Quad Bikes');self.time=tk.StringVar(value='09:00')
        choices=ttk.Combobox(line,textvariable=self.event,state='readonly',width=25,values=[e['name']for e in self.storage.get_setting('events')]);choices.pack(side='left');choices.bind('<<ComboboxSelected>>',lambda e:self.event_changed())
        self.times=ttk.Combobox(line,textvariable=self.time,width=12);self.times.pack(side='left',padx=10);self.event_changed()
        self.row(f,'Notes',self.notes)
        ttk.Label(f,text='Selected photographs will be renamed and checked in Originals and Memories.').pack(anchor='w',pady=5)
        self.list=tk.Listbox(f,selectmode='extended',height=12,exportselection=False);self.list.pack(fill='both',expand=True)
        ttk.Button(f,text='IMPORT & VERIFY — keep source card',command=self.import_photos).pack(side='bottom',anchor='e',pady=8)
        self.list.pack_forget();self.list.pack(fill='both',expand=True)
    def browse_source(self):
        p=filedialog.askdirectory(parent=self,title='Choose a test card / source folder (read only)')
        if p:self.source.set(p);self.scan()
    def event_changed(self):
        e=next(e for e in self.storage.get_setting('events')if e['name']==self.event.get());times=e.get('times',[]);self.times.configure(values=times);self.time.set(times[0]if times else'')
    def sample(self):
        if self.busy:return
        try:self.source.set(str(sample_card(self.root_folder)));self.scan();self.status.set('Three sample photos ready. Click IMPORT & VERIFY.')
        except Exception as e:messagebox.showwarning('Sample photos',str(e),parent=self)
    def scan(self):
        if self.busy:return
        try:
            self.photos=discover_photos(self.source.get());self.list.delete(0,'end')
            for p in self.photos:self.list.insert('end',p.original_name+'  '+str(round(p.size/1024))+' KB')
            self.list.selection_set(0,'end');self.status.set(str(len(self.photos))+' JPEG photos found. Ctrl-click to exclude test shots.')
        except Exception as e:messagebox.showwarning('Read photos',str(e),parent=self)
    def import_photos(self):
        if self.busy:return
        try:
            import re
            date.fromisoformat(self.date.get());initials=self.initials.get().strip().upper()
            if not re.fullmatch('[A-Z]{1,5}',initials):raise ValueError('Enter 1–5 letters for photographer initials.')
            e=next(e for e in self.storage.get_setting('events')if e['name']==self.event.get());count=int(self.count.get())if self.count.get().strip()else None
            if count is not None and count<0:raise ValueError('Guest/bike count cannot be negative.')
            if e.get('guests_required')and count is None:raise ValueError('Enter guest count, or number of ATV bikes.')
            if e.get('times')and self.time.get()not in e['times']:raise ValueError('Choose a listed event time / Dolphin lane.')
            chosen=set(self.list.curselection())
            if not chosen:raise ValueError('Read and select some JPEG photos first.')
            for i,p in enumerate(self.photos):p.selected=i in chosen
            people=self.storage.get_setting('photographers');person=next((p['name']for p in people if p['initials']==initials),initials)
            spec=BackupJobSpec(self.date.get(),person,initials,e['name'],e['code'],self.time.get(),count,'No issues',self.notes.get(),self.source.get(),self.photos,False)
            if not messagebox.askyesno('Import into separate TEST folders?',str(len(chosen))+' photos\n'+str(self.root_folder)+'\n\nSource card kept. No live Event Log or Dropbox writes.',parent=self):return
            def work():
                m=self.engine.run_normal(spec,lambda p:self.messages.put(('progress',p.message+' '+str(p.current)+'/'+str(p.total),None)))
                return m
            def done(m):
                self.tabs.select(self.pages['Events & editing']);self.refresh_events();self.tree.selection_set(m['job_id']);self.status.set('Originals and Memories verified. Dropbox is NOT CONNECTED in this test. Source kept.')
            self.run(work,done)
        except Exception as e:messagebox.showwarning('Check import details',str(e),parent=self)
    def build_events(self):
        f=self.pages['Events & editing'];self.tree=ttk.Treeview(f,columns=('event','copies','memories'),show='headings',height=10)
        for k,t,w in [('event','Event / date / time / initials',440),('copies','Original / Memories',180),('memories','Updated photos',280)]:self.tree.heading(k,text=t);self.tree.column(k,width=w)
        self.tree.pack(fill='both',expand=True)
        line=ttk.Frame(f);line.pack(fill='x',pady=10)
        for label,fn in [('Open Memories test',self.start_memories),('Check for updates to photos',self.check_photos),('Resume interrupted import',self.resume)]:ttk.Button(line,text=label,command=fn).pack(side='left',padx=(0,8))
        line=ttk.Frame(f);line.pack(fill='x',pady=5)
        for label,fn in [('1. Edit event',self.begin_edit),('Open Originals folder',lambda:self.open_event('backup1')),('Copy export folder',self.copy_export),('2. Refresh photos',self.publish)]:ttk.Button(line,text=label,command=fn).pack(side='left',padx=(0,8))
        ttk.Label(f,text='Lightroom: Import → Add the Originals event folder → Develop → Export JPEGs to the Memories event folder.\nKeep filenames unchanged. Use the separate test catalogue only. Refresh after Lightroom finishes exporting.',wraplength=980).pack(anchor='w',pady=12)
        ttk.Button(f,text='View Event Log test record',command=self.event_record).pack(anchor='w')
        self.tree.pack_forget();self.tree.pack(fill='both',expand=True,pady=6)
        self.refresh_events()
    def selected(self):
        rows=self.tree.selection()
        if not rows:raise ValueError('Select an event first.')
        m=self.storage.load_manifest(rows[0])
        if not m:raise ValueError('The event record is unavailable.')
        return m
    def refresh_events(self):
        if not hasattr(self,'tree'):return
        selected=self.tree.selection();self.tree.delete(*self.tree.get_children())
        for row in self.storage.list_jobs():
            m=self.storage.load_manifest(row['id'])or{};b=m.get('backups',{});s=self.folder_status.get(row['folder_name'],{})
            state=s.get('error')or(str(s['changed'])+' updated photos available'if s.get('changed')else'Editing — paused'if s.get('editing')else'Up to date'if s else'Open Memories test to check')
            self.tree.insert('','end',iid=row['id'],values=(row['folder_name'],b.get('backup1',{}).get('status','?')+' / '+b.get('backup2',{}).get('status','?'),state))
        if selected and self.tree.exists(selected[0]):self.tree.selection_set(selected[0])
    def start_memories(self):
        if self.busy:return
        pin=simpledialog.askstring('Separate Memories test','Enter a NEW four-digit test administrator PIN.\nUse the same test PIN when reopening this test.',show='*',parent=self)
        if pin is None:return
        if len(pin)!=4 or not pin.isdigit():return messagebox.showwarning('Test PIN','Enter four digits.',parent=self)
        def done(_):self.status.set('Separate Memories test running. Use its TEST PIN; live server unchanged.');webbrowser.open(f'http://127.0.0.1:{PORT}/folder-test')
        self.run(lambda:self.memories.start(pin),done)
    def update_status(self,s):self.folder_status={e['event']:e for e in s['events']};self.refresh_events();self.status.set('Memories test status checked. Live Event Log and Dropbox remain disconnected.')
    def check_photos(self):self.run(lambda:self.memories.request('status'),self.update_status)
    def begin_edit(self):
        if self.busy:return
        try:
            m=self.selected()
            def done(_):self.status.set('Event paused for editing. Add this Originals folder in the separate Lightroom test catalogue.');self.open_event('backup1')
            self.run(lambda:self.memories.request('begin',{'event':m['folder_name']}),done)
        except Exception as e:messagebox.showwarning('Edit event',str(e),parent=self)
    def publish(self):
        if self.busy:return
        try:
            m=self.selected()
            if not messagebox.askyesno('Refresh test Memories photos?','Has Lightroom finished exporting into this event’s Memories folder?\n\nTPS will verify the files before showing the updated pictures.',parent=self):return
            def done(r):self.status.set('Refresh complete: '+str(r['changed'])+' changed, '+str(r['photos'])+' total. Same filenames, no duplicates.');webbrowser.open(f'http://127.0.0.1:{PORT}/folder-test')
            self.run(lambda:self.memories.request('refresh',{'event':m['folder_name']}),done)
        except Exception as e:messagebox.showwarning('Refresh photos',str(e),parent=self)
    def open_event(self,key):
        try:
            p=Path(self.selected()['backups'][key]['path'])
            if os.name=='nt':os.startfile(p)
            else:self.status.set(str(p))
        except Exception as e:messagebox.showwarning('Event folder',str(e),parent=self)
    def copy_export(self):
        try:
            p=self.selected()['backups']['backup2']['path'];self.clipboard_clear();self.clipboard_append(p);self.status.set('Export folder copied: '+p)
        except Exception as e:messagebox.showwarning('Export folder',str(e),parent=self)
    def resume(self):
        if self.busy:return
        try:m=self.selected();self.run(lambda:self.engine.resume_import(m['job_id']),lambda _:self.status.set('Interrupted import resumed; source card kept.'))
        except Exception as e:messagebox.showwarning('Resume import',str(e),parent=self)
    def event_record(self):
        try:
            row=self.storage.get_event_record(self.selected()['job_id']);payload=json.loads(row['payload']);window=tk.Toplevel(self);window.title('Event Log TEST RECORD — not sent');window.geometry('780x620');text=tk.Text(window,wrap='word');text.pack(fill='both',expand=True);text.insert('1.0','LOCAL PREVIEW ONLY — no live Event Log record created.\n\n'+json.dumps(payload,indent=2));text.configure(state='disabled')
        except Exception as e:messagebox.showwarning('Test record',str(e),parent=self)
    def build_setup(self):
        f=self.pages['Setup'];self.path_label=ttk.Label(f,text='Test workspace:\n'+str(self.root_folder),wraplength=950);self.path_label.pack(anchor='w',pady=10)
        ttk.Label(f,text='Only two retained photo folders are created here: Originals and Memories.\nCopy 3 is the Dropbox original backup; it remains NOT CONNECTED for this isolated test.\nSample Card is disposable input for testing. Thumbnail previews are small, replaceable cache files.',wraplength=950).pack(anchor='w',pady=10)
        ttk.Button(f,text='Use a new test folder on another drive / network share',command=self.change_root).pack(anchor='w',pady=8)
        ttk.Button(f,text='Simple test instructions',command=self.help).pack(anchor='w',pady=8)
        ttk.Label(f,text='Live Lightroom catalogue: never opened or changed by this program.\nLive Memories: separate port and database. No existing settings are copied.\nEvent Log: local test record only. Dropbox: no login or uploads in this pilot.\nCard deletion: disabled.',wraplength=950).pack(anchor='w',pady=15)
        self.update_folder=tk.StringVar(value=self.storage.get_setting('folder_update_folder',''));self.row(f,'Test update folder',self.update_folder, self.browse_updates)
        ttk.Button(f,text='Check for software updates',command=self.check_updates).pack(anchor='w',pady=8)
        ttk.Label(f,text='Updates notify only. Open the supplied ZIP in a NEW folder and launch its EXE manually.\nThis pilot never replaces your installed live program.',wraplength=950).pack(anchor='w',pady=5)
    def change_root(self):
        if self.busy:return
        if self.storage.list_jobs()or(self.memories.process and self.memories.process.poll()is None):return messagebox.showinfo('Keep this test together','Choose the workspace before importing. Existing test events remain at the current location.',parent=self)
        parent=filedialog.askdirectory(parent=self,title='Choose parent for a NEW TPS_FOLDER_WORKFLOW_TEST_1 folder')
        if not parent:return
        try:self.root_folder=configure(self.storage,create_workspace(parent));self.path_label.configure(text='Test workspace:\n'+str(self.root_folder));self.source.set(str(self.root_folder/'Sample Card'));self.status.set('Separate test workspace ready.')
        except Exception as e:messagebox.showwarning('Test folder',str(e),parent=self)
    def help(self):
        base=Path(__import__('sys').executable).parent if getattr(__import__('sys'),'frozen',False)else Path(__file__).resolve().parents[1]
        if os.name=='nt':os.startfile(base/'START_HERE.txt')
    def browse_updates(self):
        p=filedialog.askdirectory(parent=self,title='Folder containing TPS.Folder.Test.latest.json')
        if p:self.update_folder.set(p);self.storage.set_setting('folder_update_folder',p)
    def check_updates(self,manual=True):
        from .folder_updates import read_notice
        if not manual:
            self.after(1800000,lambda:self.check_updates(False))
            if self.busy or not self.update_folder.get():return
        def done(text):
            if manual or text.startswith('Update available:'):messagebox.showinfo('Manual test updates',text,parent=self)
        self.run(lambda:read_notice(self.update_folder.get()),done)
    def close(self):
        if self.busy:return messagebox.showinfo('Please wait','Finish the current operation before closing.',parent=self)
        self.closing=True;self.memories.stop();self.destroy()
