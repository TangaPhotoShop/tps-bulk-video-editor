from __future__ import annotations
import hashlib
import os
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from . import __version__, BUILD_NUMBER
from .manual_updates import read_feed,stage_update,prepare_apply,lightroom_running,UpdateError
from .suite_components import install_component,component_target
from .eventlog_connection import read_existing_connection,validate_connection
from .eventlog import DEFAULT_EVENTLOG_ENDPOINT


class SuiteUI:
    def init_suite_state(self):
        self.suite_root=self.storage.db_path.parent
        self.updates_busy=False;self.update_applying=False;self.available_update=None
        self.lrc_retry_busy=False;self.memories_process=None;self.component_busy=False

    def build_suite_page(self):
        page=self.pages['suite'];page.grid_columnconfigure(0,weight=1)
        box=tk.Frame(page,bg='#EEF3F4');box.pack(fill='both',expand=True,padx=28,pady=24)
        ttk.Label(box,text='Lightroom, Memories & updates',font=('Segoe UI Semibold',20)).pack(anchor='w')
        ttk.Label(box,text='Version '+__version__+'  •  Updates notify only; staff choose when to apply.').pack(anchor='w',pady=8)
        steps='1  TPS copies and verifies → 2  Lightroom imports by reference → 3  Staff edit and export → 4  Memories picks up finished JPEGs.'
        tk.Label(box,text=steps,bg='#EEF3F4',fg='#17343B',wraplength=800,justify='left').pack(anchor='w',pady=(0,18))
        from .setup_wizard import open_wizard
        ttk.Button(box,text='SIMPLE SETUP WIZARD',command=lambda:open_wizard(self)).pack(anchor='w',pady=6)
        if not self.storage.get_setting('wizard_started',False) and '--ui-self-test' not in sys.argv:
            self.after(500,lambda:open_wizard(self))
        actions=tk.Frame(box,bg='#FFFFFF');actions.pack(fill='x',pady=6)
        ttk.Button(actions,text='Install / update Lightroom plug-in',command=self.install_suite_plugin).pack(anchor='w',padx=14,pady=(12,6))
        self.suite_plugin_label=tk.Label(actions,text='One-time registration in Lightroom Plug-in Manager.',bg='white',wraplength=780,justify='left')
        self.suite_plugin_label.pack(anchor='w',padx=14,pady=(0,8))
        ttk.Button(actions,text='Open TPS Memories test',command=self.open_suite_memories).pack(anchor='w',padx=14,pady=6)
        tk.Label(actions,text='Uses the existing trusted Memories SERVER 0.8.5 runtime. Lightroom Classic remains separately installed.',bg='white',wraplength=780,justify='left').pack(anchor='w',padx=14,pady=(0,12))
        ttk.Button(actions,text='Connect existing TPS Event Log',command=self.connect_suite_eventlog).pack(anchor='w',padx=14,pady=(0,6))
        self.suite_eventlog_label=tk.Label(actions,text='',bg='white',wraplength=780,justify='left');self.suite_eventlog_label.pack(anchor='w',padx=14,pady=(0,12))
        self.refresh_suite_eventlog_status()
        tk.Label(box,text='Shared update folder',bg='#EEF3F4').pack(anchor='w',pady=(12,4))
        row=tk.Frame(box,bg='#EEF3F4');row.pack(fill='x')
        self.updates_folder_var=tk.StringVar(value=self.storage.get_setting('updates_folder',''))
        ttk.Entry(row,textvariable=self.updates_folder_var).pack(side='left',fill='x',expand=True)
        ttk.Button(row,text='Browse',command=self.choose_updates_folder).pack(side='left',padx=6)
        ttk.Button(row,text='Save folder',command=self.save_updates_folder).pack(side='left')
        self.suite_update_status=tk.Label(box,text='Checks on startup and every 30 minutes. No automatic downloads or installation.',bg='#EEF3F4',wraplength=800,justify='left')
        self.suite_update_status.pack(anchor='w',pady=10)
        self.suite_update_notes=tk.Label(box,text='',bg='#EEF3F4',wraplength=800,justify='left');self.suite_update_notes.pack(anchor='w',pady=4)
        buttons=tk.Frame(box,bg='#EEF3F4');buttons.pack(anchor='w',pady=8)
        ttk.Button(buttons,text='Check for updates',command=self.check_suite_updates).pack(side='left')
        self.suite_apply_button=ttk.Button(buttons,text='Download & apply update',command=self.apply_suite_update,state='disabled');self.suite_apply_button.pack(side='left',padx=8)
        self.suite_auto_check_id=self.after(9000,lambda:self.check_suite_updates(manual=False))
        if '--after-update' in sys.argv:self.after(1800,self.update_installed_suite_plugin)

    def refresh_suite_eventlog_status(self):
        mode=self.storage.get_setting('eventlog_record_mode','sample')
        connected=bool(self.storage.get_setting('eventlog_api_key',''))
        text=('REAL imports: Event Log enabled; sample-marked sources are always excluded.' if mode=='real' and connected else
              'SAMPLE mode: new samples stay local. Previously queued real imports can still retry.' if mode!='real' else 'REAL mode: connect the Event Log to send queued real statistics.')
        if hasattr(self,'import_mode_label'):self.import_mode_label.configure(text=text)
        if hasattr(self,'suite_eventlog_label'):self.suite_eventlog_label.configure(text=text)
        if hasattr(self,'eventlog_mode_status'):self.eventlog_mode_status.configure(text=text)

    def set_suite_record_mode(self,mode):
        if self._suite_busy():return messagebox.showwarning('Finish current work','Finish active work before changing import mode.',parent=self)
        if mode=='real':
            if not self.storage.get_setting('eventlog_api_key',''):
                return messagebox.showinfo('Connect Event Log','Connect the existing TPS Event Log first, then enable real imports.',parent=self)
            if not messagebox.askyesno('Use real import statistics?', 'New REAL imports will send guest/bike counts, photo totals and backup status to your existing TPS Event Log. Sample-marked sources are excluded. Continue?',parent=self):return
        self.storage.set_setting('eventlog_record_mode',mode)
        self.storage.set_setting('eventlog_enabled',bool(self.storage.get_setting('eventlog_api_key','')))
        self.refresh_suite_eventlog_status()

    def connect_suite_eventlog(self):
        if self._suite_busy():return messagebox.showwarning('Finish current work','Finish active work first.',parent=self)
        self.show_page('admin')
        if not self.admin_unlocked or self.current_page!='admin':return
        original=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'TPSPhotoImportBackup'/'tps_photo_backup.db'
        file=str(original) if original.is_file() else filedialog.askopenfilename(title='Choose the existing TPS Import & Backup settings database',filetypes=[('TPS SQLite settings','*.db'),('All files','*')],parent=self)
        if not file:return
        try:
            endpoint,key=read_existing_connection(file)
        except Exception as exc:
            messagebox.showerror('Existing connection',str(exc),parent=self);return
        self.storage.set_setting('eventlog_url',endpoint);self.storage.set_setting('eventlog_api_key',key);self.storage.set_setting('eventlog_enabled',True)
        self.refresh_suite_eventlog_status();self.admin_test_eventlog()
        messagebox.showinfo('Event Log connection copied','Only the existing API connection was read. No old jobs were copied. In Admin choose USE REAL IMPORTS when you are ready to send real event statistics. Samples remain excluded.',parent=self)

    def _suite_busy(self):
        cloud=getattr(self,'dropbox_thread',None)
        memories=getattr(self,'memories_process',None)
        return bool(self.backup_in_progress or self.lrc_retry_busy or self.component_busy or (cloud and cloud.is_alive()) or (memories and memories.poll() is None))

    def choose_updates_folder(self):
        folder=filedialog.askdirectory(title='Select the manager-controlled TPS update folder',parent=self)
        if folder:self.updates_folder_var.set(folder)

    def save_updates_folder(self):
        folder=self.updates_folder_var.get().strip()
        if not folder or not Path(folder).is_absolute():return messagebox.showerror('Update folder','Choose an absolute local or shared folder.',parent=self)
        self.storage.set_setting('updates_folder',folder)
        self.suite_update_status.configure(text='Update folder saved. Click Check for updates.')

    def check_suite_updates(self,manual=True):
        if self.closing or self.updates_busy or self.update_applying:return
        self.updates_busy=True
        if manual:self.suite_update_status.configure(text='Checking shared update folder…')
        # Use saved configuration so partial edits in the text field cannot redirect checks.
        folder=self.storage.get_setting('updates_folder','')
        def worker():
            try:self.msg_queue.put(('suite_checked',(read_feed(folder),None,manual)))
            except Exception as exc:self.msg_queue.put(('suite_checked',(None,str(exc),manual)))
        threading.Thread(target=worker,daemon=True,name='TPSUpdateCheck').start()
        if not manual:self.suite_auto_check_id=self.after(30*60*1000,lambda:self.check_suite_updates(manual=False))

    def install_suite_plugin(self):
        if self._suite_busy() or self.update_applying:return messagebox.showwarning('Finish active work','Finish imports, uploads and the Memories test before updating components.',parent=self)
        self.component_busy=True
        def worker():
            try:self.msg_queue.put(('suite_plugin',(str(install_component(self.suite_root,'lightroom')),None)))
            except Exception as exc:self.msg_queue.put(('suite_plugin',(None,str(exc))))
        threading.Thread(target=worker,daemon=True,name='TPSPluginInstall').start()

    def update_installed_suite_plugin(self):
        if component_target(self.suite_root,'lightroom').exists():self.install_suite_plugin()

    def open_suite_memories(self):
        if self.update_applying:return
        if self.memories_process and self.memories_process.poll() is None:
            webbrowser.open('http://127.0.0.1:8878');return
        if os.name!='nt':return messagebox.showinfo('Windows test','The bundled Memories launcher runs on Windows.',parent=self)
        try:
            component=install_component(self.suite_root,'memories')
            script=component/'Start-Test.cmd'
            self.memories_process=subprocess.Popen(['cmd.exe','/d','/c',str(script)],cwd=component,creationflags=subprocess.CREATE_NEW_CONSOLE)
        except Exception as exc:messagebox.showerror('Memories test',str(exc),parent=self)

    def apply_suite_update(self):
        if not self.available_update:return
        if self._suite_busy() or self.update_applying:return messagebox.showwarning('Update deferred','Finish imports, uploads and the Memories test before applying an update.',parent=self)
        if not getattr(sys,'frozen',False):return messagebox.showinfo('Packaged app required','Apply updates from the packaged Windows EXE.',parent=self)
        try:
            if lightroom_running():raise UpdateError('Close Lightroom Classic before applying an update.')
        except Exception as exc:return messagebox.showwarning('Update deferred',str(exc),parent=self)
        if not messagebox.askyesno('Apply TPS update?', 'Download and verify '+self.available_update['version']+'? TPS will close, keep a rollback EXE, and restart. Your settings and photographs stay in place. Installation starts only because you clicked this button.',parent=self):return
        self.update_applying=True;self.suite_apply_button.configure(state='disabled')
        self.suite_update_status.configure(text='Copying update to this PC and verifying SHA-256…')
        notice=dict(self.available_update)
        def worker():
            try:self.msg_queue.put(('suite_staged',(str(stage_update(notice,self.suite_root)),None)))
            except Exception as exc:self.msg_queue.put(('suite_staged',(None,str(exc))))
        threading.Thread(target=worker,daemon=True,name='TPSUpdateDownload').start()

    def on_suite_message(self,kind,payload):
        if kind=='suite_checked':
            self.updates_busy=False;notice,error,manual=payload
            self.available_update=notice if notice and notice['available'] else None
            if error:
                self.suite_update_status.configure(text='Updates unavailable: '+error)
            elif notice['available']:
                self.suite_update_status.configure(text='Update available: '+notice['version']+' — waiting for your click.')
                self.suite_update_notes.configure(text=notice.get('notes',''))
                self.suite_update_button.configure(text='UPDATE AVAILABLE — click to review',fg='#FFD976')
            else:
                self.suite_update_status.configure(text='You have the latest published version: '+__version__)
                self.suite_update_button.configure(text='Check for updates',fg='white')
            self.suite_apply_button.configure(state='normal' if self.available_update else 'disabled')
            if manual:self.show_page('suite')
            return True
        if kind=='suite_plugin':
            self.component_busy=False
            path,error=payload
            if error:messagebox.showwarning('Lightroom plug-in',error,parent=self)
            else:
                self.suite_plugin_label.configure(text='Registered folder: '+path)
                self.clipboard_clear();self.clipboard_append(path)
                messagebox.showinfo('Lightroom plug-in ready','Reopen Lightroom > File > Plug-in Manager > Add this folder (copied to clipboard):\n\n'+path+'\n\nRegister it once. When updating an older TEST registration, remove that registration and add this stable folder. Future component updates use the same folder and toolkit settings.',parent=self)
            return True
        if kind=='suite_staged':
            stage,error=payload
            if error:
                self.update_applying=False;self.suite_apply_button.configure(state='normal')
                messagebox.showerror('Update not applied',error,parent=self);return True
            try:
                if self._suite_busy():raise UpdateError('New work started while the update was copied. Finish it and try again; the installed app is unchanged.')
                helper,job=prepare_apply(stage,sys.executable)
                subprocess.Popen([str(helper),'--apply-update',str(job)],cwd=helper.parent,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                self.closing=True;self.destroy()
            except Exception as exc:
                self.update_applying=False;self.suite_apply_button.configure(state='normal')
                messagebox.showerror('Update deferred',str(exc),parent=self)
            return True
        return False
