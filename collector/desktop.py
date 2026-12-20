"""Windows dashboard for the installed local collector."""
import datetime as dt
import json, os, sqlite3, subprocess, sys, webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from xml.etree import ElementTree as ET
import local

ROOT=local.base
STATE=local.state
SITES=local.collect.SITES
PREF=STATE/'disabled.json'
LOG=STATE/'last-run.log'
TASK='Arko local notice board'
NAVY='#14243b'
RED='#bd1936'
TEAL='#08705e'
SOFT='#f2f5fa'
MUTED='#52637a'
FLAGS=subprocess.CREATE_NO_WINDOW
def schedule(*args):
    return subprocess.run([os.path.join(os.environ['SystemRoot'],'System32','schtasks.exe'),*args],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,
        timeout=12,creationflags=FLAGS,check=True).stdout

def timing():
    raw=schedule('/Query','/TN',TASK,'/XML')
    doc=ET.fromstring(raw.decode('utf-16') if raw[:2] in (b'\xff\xfe',b'<\0') else raw.decode('mbcs').replace('encoding="UTF-16"',''))
    return doc.findtext('.//{*}StartBoundary')[11:16], doc.findtext('.//{*}Settings/{*}Enabled','true')!='false'

def figures():
    if not local.database.exists(): return {}
    now=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=45))).date()
    with sqlite3.connect(local.database.as_uri()+'?mode=ro',uri=True,timeout=1) as db:
        rows=db.execute('SELECT source_id,count(*) FROM arko_notices WHERE published BETWEEN ? AND ? GROUP BY source_id',
            ((now-dt.timedelta(days=6)).isoformat(),now.isoformat())).fetchall()
    db.close()
    return dict(rows)

def label(box,text,size=11,bold=False,color=NAVY):
    return tk.Label(box,text=text,bg=box['bg'],fg=color,font=('Segoe UI',size,'bold' if bold else 'normal'),anchor='w')
def button(box,text,fn,primary=False):
    return tk.Button(box,text=text,command=fn,font=('Segoe UI',10,'bold'),cursor='hand2',
        bg=RED if primary else '#e5ecf5',fg='white' if primary else NAVY,relief='flat',bd=0,padx=16,pady=10)
def section(box,col='white'):
    return tk.Frame(box,bg=col)

class Dashboard:
    def __init__(self,root):
        self.root=root
        self.process=None
        root.title('Arko Update  |  Notice Collector')
        root.configure(bg=SOFT)
        root.minsize(810,640)
        top=section(root,NAVY);top.pack(fill='x')
        label(top,'Arko Update',17,True,'white').pack(side='left',padx=25,pady=18)
        label(top,'NOTICE COLLECTOR',10,True,'#c2d2e7').pack(side='left')
        button(top,'Settings',self.settings).pack(side='right',padx=24)
        panel=section(root,SOFT);panel.pack(fill='both',expand=True,padx=25,pady=18)
        cards=section(panel,SOFT);cards.pack(fill='x')
        self.values=[]
        for i,name in enumerate(['Websites enabled','Notices this week','Daily collection']):
            card=section(cards);card.grid(row=0,column=i,sticky='ew',padx=(0,10 if i<2 else 0))
            cards.columnconfigure(i,weight=1,uniform='stats')
            label(card,name,10,False,MUTED).pack(anchor='w',padx=16,pady=(10,0))
            v=label(card,'…',19,True,TEAL);v.pack(anchor='w',padx=16,pady=(0,10));self.values.append(v)
        scans=section(panel,SOFT);scans.pack(fill='x',pady=(15,0))
        self.scan_buttons={}
        for col,(scope,title) in enumerate(local.collect.SCOPES.items()):
            scans.columnconfigure(col,weight=1,uniform='scan')
            control=button(scans,title,lambda group=scope:self.collect(group),scope=='All')
            control.grid(column=col,row=0,sticky='ew',padx=(0,10 if col<2 else 0))
            self.scan_buttons[scope]=control
        bar=section(panel,SOFT);bar.pack(fill='x',pady=12)
        button(bar,'Open website',self.open).pack(side='left',padx=10)
        button(bar,'Manage websites',self.manage).pack(side='left')
        button(bar,'Export JSON',self.export_json).pack(side='left',padx=10)
        button(bar,'View log',self.log).pack(side='right')
        self.status=label(panel,'',11,True);self.status.pack(fill='x',pady=(0,10))
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('Treeview',font=('Segoe UI',10),rowheight=43,foreground=NAVY,background='white',borderwidth=0)
        style.configure('Treeview.Heading',font=('Segoe UI',10,'bold'),padding=9,background='#dfe8f2',foreground=NAVY)
        self.table=ttk.Treeview(panel,show='headings',columns=('site','status','active'),height=4)
        for k,name,width in [('site','Government office',370),('status','Latest scan',190),('active','Saved (7 days)',135)]:
            self.table.heading(k,text=name,anchor='w');self.table.column(k,width=width,anchor='w')
        self.table.pack(fill='both',expand=True)
        self.table.bind('<Double-1>',self.visit)
        label(panel,'Double-click an office to visit its website. Only notices from the last seven days appear on the board.',10,False,MUTED).pack(anchor='w',pady=(12,0))
        self.refresh_time()
        self.tick()

    def refresh_time(self):
        try:
            t,enabled=timing()
            self.values[2].config(text=t if enabled else 'Paused')
        except Exception:
            self.values[2].config(text='Unavailable')
    def disabled(self):
        return set(json.loads(PREF.read_text('utf8'))) if PREF.exists() else set()
    def refresh(self):
        counts=figures()
        disabled=self.disabled()
        for scope,control in self.scan_buttons.items():
            total=len(local.collect.selected_sources(scope,disabled))
            control.config(text=f'{local.collect.SCOPES[scope]} ({total})',
                           state='disabled' if self.process or not total else 'normal')
        self.values[0].config(text=str(len(SITES.keys()-disabled))+' / '+str(len(SITES)))
        self.values[1].config(text=sum(counts.values()))
        lines=LOG.read_text('utf8',errors='replace').splitlines() if LOG.exists() else []
        for k,s in SITES.items():
            record=next((l for l in lines if l.startswith(k+' ')),'')
            note='Paused' if k in disabled else 'Not selected' if 'excluded' in record else 'Check failed' if 'failed' in record else record.split('dated ')[1].split()[0]+' dated links' if 'dated ' in record else 'Waiting'
            vals=(s['office'],note,counts.get(k,0))
            if self.table.exists(k):self.table.item(k,values=vals)
            else:self.table.insert('','end',iid=k,values=vals)
        last=lines[-1] if lines else ''
        busy=self.process is not None
        if last.startswith('Finished'):
            msg=('Completed' if last.endswith('exit 0') else 'Some checks failed · View log')+'   '+last[9:25].replace('T',' ')
        elif last.startswith('Started') or busy:msg='Checking government websites…'
        elif last:msg='Check the collection log'
        else:msg='Ready to collect'
        self.status.config(text='Checking government websites…' if busy else msg)
    def tick(self):
        if self.process and self.process.poll() is not None:
            self.process=None
        try:self.refresh()
        except Exception as err:self.status.config(text=str(err))
        self.root.after(2500,self.tick)
    def export_json(self):
        if self.process:
            return messagebox.showinfo('Export', 'Wait for collection to finish.')
        source=STATE/'notices.json'
        if not source.exists():
            return messagebox.showinfo('Export', 'Run a collection first.')
        rows=json.loads(source.read_text('utf8'))
        target=filedialog.asksaveasfilename(title='Export official notices', initialfile='arko-notices.json',
            defaultextension='.json', filetypes=[('JSON','*.json')])
        if not target:return
        if STATE.resolve() in Path(target).resolve().parents:
            return messagebox.showerror('Export','Choose a folder outside the collector state folder.')
        compact=[{key:r[key] for key in ('source','date','title','url','topic')} for r in rows]
        Path(target).write_text(json.dumps(compact,ensure_ascii=False),'utf8')
        messagebox.showinfo('Export',f'Exported {len(rows)} notices to {target}')

    def collect(self,scope):
        if self.process:return
        self.process=subprocess.Popen([sys.executable,'-B',str(ROOT/'local.py'),'--scope',scope],cwd=ROOT,creationflags=FLAGS)
        for control in self.scan_buttons.values():control.config(state='disabled')
        self.status.config(text='Checking government websites…')
    def open(self):
        subprocess.Popen([sys.executable,'-B',str(ROOT/'local.py'),'--open'],cwd=ROOT,creationflags=FLAGS)
    def log(self):
        if LOG.exists():os.startfile(LOG)
        else:messagebox.showinfo('Collection log','Run the collector first.')
    def visit(self,event):
        k=self.table.identify_row(event.y)
        if k in SITES:webbrowser.open(SITES[k]['url'])
    def dialog(self,title):
        w=tk.Toplevel(self.root);w.title(title);w.transient(self.root);w.configure(bg='white',padx=24,pady=20)
        w.grab_set()
        label(w,title,16,True).pack(anchor='w',pady=(0,14))
        return w
    def manage(self):
        w=self.dialog('Manage websites')
        button(w,'Browse 753 municipal websites',lambda:webbrowser.open((ROOT/'php/public/municipalities.html').as_uri())).pack(anchor='w',pady=(0,10))
        flags={}
        disabled=self.disabled()
        for k,s in SITES.items():
            flags[k]=tk.BooleanVar(w,k not in disabled)
            tk.Checkbutton(w,text=s['office'],variable=flags[k],font=('Segoe UI',11),bg='white',pady=6).pack(anchor='w')
        label(w,'Pausing a source stops new checks. Existing links expire normally.',10,False,MUTED).pack(pady=12)
        def save():
            temp=PREF.with_suffix('.tmp')
            temp.write_text(json.dumps([k for k,v in flags.items() if not v.get()]),'utf8')
            temp.replace(PREF);w.destroy();self.refresh()
        button(w,'Save websites',save,True).pack(anchor='e')
        return w
    def settings(self):
        try:t,on=timing()
        except Exception:
            messagebox.showerror('Schedule','Windows task unavailable. You can still collect manually.');return
        w=self.dialog('Settings')
        enabled=tk.BooleanVar(w,on)
        tk.Checkbutton(w,text='Automatic daily collection',variable=enabled,bg='white',font=('Segoe UI',11)).pack(anchor='w')
        label(w,'Local time · 24-hour format (HH:MM)',10,False,MUTED).pack(anchor='w',pady=(12,4))
        field=ttk.Entry(w,font=('Segoe UI',14));field.insert(0,t);field.pack(fill='x')
        label(w,'Keep the computer on and your Windows account signed in.',10,False,MUTED).pack(pady=16)
        def save():
            try:
                new=dt.datetime.strptime(field.get().strip(),'%H:%M').strftime('%H:%M')
                if new!=t:schedule('/Change','/TN',TASK,'/ST',new)
                if enabled.get()!=on:schedule('/Change','/TN',TASK,'/ENABLE' if enabled.get() else '/DISABLE')
                if timing()!=(new,enabled.get()):raise ValueError()
            except Exception:
                messagebox.showerror('Schedule','Check the time and your Windows task permissions.',parent=w);return
            self.refresh_time();w.destroy()
        button(w,'Save settings',save,True).pack(anchor='e')
        return w

if __name__=='__main__':
    root=tk.Tk()
    root.report_callback_exception=lambda kind,error,tb: messagebox.showerror('Arko Update',str(error))
    dashboard=Dashboard(root)
    root.mainloop()
