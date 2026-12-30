"""Manual install controls alongside the existing importer Admin page."""
import os,sys,queue,threading,subprocess,webbrowser
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from . import __version__
from .manual_updates import read_feed,stage_update,prepare_apply

DEVELOPMENT_CHAT='https://chatgpt.com/c/6b334965-ccc4-83ec-9c5a-05940fd39483'

class UpdateControls:
    def build_update_controls(self,parent):
        for child in parent.grid_slaves():child.grid_configure(row=int(child.grid_info()['row'])+1)
        card=tk.Frame(parent,bg='#FFFFFF',highlightbackground='#D4E0E3',highlightthickness=1)
        card.grid(row=0,column=0,sticky='ew',pady=(0,12));card.grid_columnconfigure(1,weight=1)
        tk.Label(card,text='VERSION & UPDATES',bg='#FFFFFF',fg='#0B7280',font=('Segoe UI Semibold',10)).grid(row=0,column=0,sticky='w',padx=16,pady=(12,6))
        tk.Label(card,text='Installed: v'+__version__,bg='#FFFFFF',fg='#17343B',font=('Segoe UI Semibold',11)).grid(row=0,column=1,sticky='w')
        self.update_status=tk.StringVar(value='Updates notify only. You choose when to install.')
        tk.Label(card,textvariable=self.update_status,bg='#FFFFFF',fg='#637A80',anchor='w',wraplength=850).grid(row=1,column=0,columnspan=3,sticky='ew',padx=16,pady=5)
        tk.Label(card,text='Shared update folder',bg='#FFFFFF',fg='#17343B').grid(row=2,column=0,sticky='w',padx=16,pady=6)
        self.updates_folder=tk.StringVar(value=self.storage.get_setting('updates_folder',r'Z:\TPS PHOTO IMPORT UPDATES'))
        ttk.Entry(card,textvariable=self.updates_folder).grid(row=2,column=1,sticky='ew',padx=8,pady=6)
        ttk.Button(card,text='Browse',style='Secondary.TButton',command=self.browse_update_folder).grid(row=2,column=2,padx=(0,16),pady=6)
        row=tk.Frame(card,bg='#FFFFFF');row.grid(row=3,column=0,columnspan=3,sticky='ew',padx=16,pady=8)
        self.update_check_button=ttk.Button(row,text='Check for updates',style='Secondary.TButton',command=lambda:self.check_for_updates(True));self.update_check_button.pack(side='left')
        self.update_install_button=ttk.Button(row,text='Install update',style='Primary.TButton',state='disabled',command=self.install_found_update);self.update_install_button.pack(side='left',padx=8)
        self.update_publish_button=ttk.Button(row,text='Publish update',style='Secondary.TButton',command=self.prepare_publish_update);self.update_publish_button.pack(side='left',padx=(0,8))
        ttk.Button(row,text='Open development chat',style='Secondary.TButton',command=lambda:webbrowser.open(DEVELOPMENT_CHAT)).pack(side='right')
        ttk.Button(row,text='Copy chat link',style='Secondary.TButton',command=self.copy_development_chat).pack(side='right',padx=8)
        tk.Label(card,text='After the manager publishes a release in this shared folder, each PC will be notified. Nothing installs automatically.',bg='#FFFFFF',fg='#637A80',wraplength=900,justify='left').grid(row=4,column=0,columnspan=3,sticky='w',padx=16,pady=(0,12))
    def copy_development_chat(self):
        self.clipboard_clear();self.clipboard_append(DEVELOPMENT_CHAT)
        self.update_status.set('Development chat link copied.')
    def browse_update_folder(self):
        if self.update_busy or self.update_applying:return
        chosen=filedialog.askdirectory(title='Shared folder containing TPS.Photo.Import.latest.json',parent=self)
        if chosen:
            self.updates_folder.set(chosen);self.storage.set_setting('updates_folder',chosen)
            self.update_notice=None;self.update_install_button.state(['disabled'])
    def check_for_updates(self,manual=True):
        if self.closing:return
        if not manual:self.after(1800000,lambda:self.check_for_updates(False))
        if self.update_busy or self.update_applying or self.backup_in_progress:return
        folder=self.updates_folder.get().strip()
        self.storage.set_setting('updates_folder',folder)
        self.update_busy=True;self.update_check_button.state(['disabled'])
        self.update_status.set('Checking for updates…')
        def work():
            try:self.update_queue.put(('notice',read_feed(folder),manual))
            except Exception as exc:self.update_queue.put(('error',str(exc),manual))
        threading.Thread(target=work,daemon=True,name='TPSUpdateCheck').start()
    def poll_updates(self):
        if self.closing:return
        try:
            while True:
                kind,value,manual=self.update_queue.get_nowait()
                self.update_busy=False;self.update_check_button.state(['!disabled'])
                if kind=='notice':
                    self.update_notice=value if value['available']else None
                    self.update_install_button.state(['!disabled']if self.update_notice else['disabled'])
                    now=datetime.now().strftime('%d %b %Y %H:%M')
                    if self.update_notice:
                        text='Update available: v'+value['version']+' — installed v'+__version__+'. Click Install update when imports have finished.'
                        self.update_nav_notice.configure(text='UPDATE v'+value['version']+' AVAILABLE\nAdmin → Install update')
                    else:
                        text='Up to date: v'+__version__+' • Checked '+now
                        self.update_nav_notice.configure(text='')
                    self.update_status.set(text)
                    if manual:messagebox.showinfo('TPS software updates',text,parent=self)
                elif kind=='publish_ready':
                    self.update_busy=True
                    if messagebox.askyesno('Publish this update?', f"Publish v{value['version']} to:\n{self.updates_folder.get()}\n\nOther computers will be notified. They still choose when to install.", parent=self):
                        self.publish_prepared_update(value)
                    else:
                        self.update_busy=False
                        self.update_status.set('Publication cancelled. The shared notice is unchanged.')
                elif kind=='published':
                    self.publishing_busy=False
                    self.update_status.set(value)
                    if manual:messagebox.showinfo('Update published',value,parent=self)
                elif kind=='staged':self.finish_update_install(value)
                else:
                    self.publishing_busy=False
                    self.update_notice=None;self.update_install_button.state(['disabled'])
                    self.update_status.set('Update check/install unavailable: '+value)
                    if manual:messagebox.showwarning('TPS software updates',value,parent=self)
        except queue.Empty:pass
        if not self.closing:self.after(200,self.poll_updates)
    def prepare_publish_update(self):
        if self.update_busy or self.update_applying:return
        if not getattr(sys,'frozen',False):
            return messagebox.showinfo('Windows application','Publish from the installed Windows application.',parent=self)
        self.update_busy=True;self.update_check_button.state(['disabled'])
        self.update_status.set('Verifying this PC’s current release package…')
        def work():
            from .publishing import current_release
            try:self.update_queue.put(('publish_ready',current_release(sys.executable,self.storage.db_path.parent),True))
            except Exception as exc:self.update_queue.put(('error',str(exc),True))
        threading.Thread(target=work,daemon=True,name='TPSPublishPrepare').start()
    def publish_prepared_update(self,notice):
        target=self.updates_folder.get().strip()
        self.storage.set_setting('updates_folder',target)
        protected=[self.storage.get_setting(k,'')for k in ('backup1_path','backup2_path','memories_videos_path','safety_cache_path','emergency_path')]
        self.update_busy=True;self.update_check_button.state(['disabled'])
        self.publishing_busy=True
        self.update_status.set('Publishing and verifying the ZIP, then the update notice…')
        def work():
            from .publishing import publish_release
            try:self.update_queue.put(('published',publish_release(notice,target,protected),True))
            except Exception as exc:self.update_queue.put(('error',str(exc),True))
        threading.Thread(target=work,daemon=True,name='TPSPublishUpdate').start()
    def update_is_blocked(self):
        return self.backup_in_progress or self.reference_sync_busy or getattr(self, "cleanup_busy", False) or bool(self.dropbox_thread and self.dropbox_thread.is_alive())
    def install_found_update(self):
        if self.update_busy or self.update_applying or not self.update_notice:return
        if self.update_is_blocked():
            return messagebox.showinfo('Finish current work first','Finish the import and Dropbox upload before installing. No update was applied.',parent=self)
        if not getattr(sys,'frozen',False):
            return messagebox.showinfo('Source build','Install updates from the compiled Windows application.',parent=self)
        if not messagebox.askyesno('Install TPS update?',f"Installed: v{__version__}\nAvailable: v{self.update_notice['version']}\n\n{self.update_notice.get('notes','')}\n\nTPS will close, install the verified update and reopen. Your settings, jobs and photos are retained.",parent=self):return
        self.update_busy=True;self.update_check_button.state(['disabled']);self.update_install_button.state(['disabled'])
        self.update_status.set('Copying and verifying the update…')
        notice=dict(self.update_notice)
        def work():
            try:self.update_queue.put(('staged',stage_update(notice,self.storage.db_path.parent),True))
            except Exception as exc:self.update_queue.put(('error',str(exc),True))
        threading.Thread(target=work,daemon=True,name='TPSUpdateStage').start()
    def finish_update_install(self,stage):
        if self.update_is_blocked():
            self.update_install_button.state(['!disabled'])
            return messagebox.showinfo('Finish current work first','Work started while the update was being checked. Finish it, then click Install update again. The application is unchanged.',parent=self)
        try:
            helper,job=prepare_apply(stage,sys.executable)
            subprocess.Popen([str(helper),'--apply-update',str(job)],cwd=helper.parent,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.update_applying=True;self.closing=True;self.dropbox_stop_event.set();self.destroy()
        except Exception as exc:
            self.update_install_button.state(['!disabled'])
            messagebox.showwarning('Update not applied',str(exc),parent=self)
