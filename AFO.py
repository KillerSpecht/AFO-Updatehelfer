"""Windows, Python 3.10+ standard library."""
import os,sys,re,json,hashlib,zipfile,io,stat,subprocess,datetime,threading,queue,tempfile,shutil
from pathlib import Path
from urllib import request,parse,error
home=Path(os.environ.get("LOCALAPPDATA",Path.home()))/"AFO-Updates"
downloads=home/"Downloads"
config=home/"addons.json"
vader="VadersForeverBag VadersForeverClassHelper VadersClassHelper_Data VadersClassHelper_Druid VadersClassHelper_Hunter VadersClassHelper_Mage".split()
def defaults():
 return dict(drive="",addons={"Questie":dict(cf="334372",version="12.22.1"),
 "ZygorGuidesViewerForever":dict(version="1.6.37927"),**{n:{} for n in vader}})
def save():
 tmp=config.with_suffix(".tmp")
 tmp.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding="utf8")
 tmp.replace(config)
def powershell(cmd,data=""):
 p=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command","$ErrorActionPreference='Stop';"+cmd],input=data,text=True,capture_output=True,creationflags=0x08000000)
 if p.returncode:raise ValueError("Windows konnte den Vorgang nicht ausführen")
 return p.stdout.strip()
def key():
 p=home/"api.dat"
 if not p.exists():return ""
 return powershell("$s=ConvertTo-SecureString ([Console]::ReadLine());[Net.NetworkCredential]::new('', $s).Password",p.read_text())
class Redirect(request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,url):
  if not url.startswith("https://") or req.has_header("X-api-key"):raise ValueError("Unerwartete Weiterleitung")
  return super().redirect_request(req,fp,code,msg,headers,url)
def get(url,k="",limit=8000000):
 req=request.Request(url,headers={"User-Agent":"AFO-Updatehelfer/1.0"})
 if k:req.add_unredirected_header("x-api-key",k)
 with request.build_opener(Redirect).open(req,timeout=40) as r:b=r.read(limit+1)
 if len(b)>limit:raise ValueError("Download zu groß")
 return b
def meta(data):
 return {a.strip().lower():b.strip() for a,b in re.findall(r"^##\s*([^:\r\n]+):([^\r\n]*)",data.decode("utf-8-sig","replace"),re.M)}
def check(b,name):
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  if len(z.filelist)>30000 or sum(i.file_size for i in z.filelist)>400000000:raise ValueError("ZIP-Limit")
  seen=set()
  for i in z.filelist:
   f=i.filename.casefold()
   if f in seen or f.startswith("/") or ":" in f or "\\" in f or ".." in f.split("/") or stat.S_ISLNK(i.external_attr>>16):raise ValueError("Unsicheres ZIP")
   seen.add(f)
  def toc(n):
   for t in (n+"_Forever.toc",n+".toc"):
    path=n+"/"+t
    if path in z.namelist():
     m=meta(z.read(path))
     if "16001" in re.findall(r'\d+',m.get("interface","")):return m.get("version","?")
   raise ValueError("Keine Forever-TOC für "+n)
  v=toc(name)
  if name=="Questie":toc("QuestieDB")
  if z.testzip():raise ValueError("ZIP defekt")
  return v
def online(name,a,k):
 if k and a.get("cf"):
  pid=int(a["cf"])
  def api(end):return json.loads(get("https://api.curseforge.com/v1/mods/"+str(pid)+end,k))["data"]
  mod=api("")
  if mod["gameId"]!=1 or mod["id"]!=pid:raise ValueError("Kein WoW-Projekt")
  if mod.get("allowModDistribution") is False:raise ValueError("Download durch Drittprogramme gesperrt")
  files=sorted(api("/files?pageSize=50"),key=lambda x:x["fileDate"],reverse=True)
  for f in files:
   if f["releaseType"]!=1 or not f.get("isAvailable") or not f["fileName"].lower().endswith(".zip"):continue
   labels=" ".join(f.get("gameVersions",[])+[f["fileName"]]+[str(t.get("gameVersionTypeId","")) for t in f.get("sortableGameVersions",[])])
   if not re.search(r'forever|\b1\.60\.',labels,re.I):continue
   fid="cf-"+str(pid)+"-"+str(int(f["id"]))
   if fid==a.get("source") and (downloads/a.get("file","")).is_file():return
   url=f.get("downloadUrl") or api("/files/"+str(int(f["id"]))+"/download-url")
   if not url or parse.urlsplit(url).scheme!="https" or not (parse.urlsplit(url).hostname or "").endswith((".forgecdn.net",".curseforge.com")):raise ValueError("Kein freigegebener Download")
   b=get(url,limit=150000000)
   if not any(h["algo"]==1 and h["value"].lower()==hashlib.sha1(b).hexdigest() for h in f["hashes"]):raise ValueError("CurseForge-Prüfsumme fehlt oder falsch")
   try:check(b,name)
   except ValueError as ex:
    if str(ex).startswith("Keine Forever"):continue
    raise
   return fid,b
  raise ValueError("Kein kompatibles Forever-Release unter den letzten 50 Dateien")
 if name=="Questie" and a.get("cf")=="334372":
  r=json.loads(get("https://api.github.com/repos/Questie/Questie/releases/latest"))
  for f in r["assets"]:
   if not re.match("Questie.*[.]zip$",f["name"],re.I) or "nolib" in f["name"].lower():continue
   fid="gh-"+str(int(f["id"]))
   if fid==a.get("source") and (downloads/a.get("file","")).is_file():return
   url=f["browser_download_url"]
   if not url.startswith("https://github.com/Questie/Questie/releases/download/"):continue
   b=get(url,limit=150000000)
   if f.get("digest") and f["digest"]!="sha256:"+hashlib.sha256(b).hexdigest():raise ValueError("GitHub-Prüfsumme falsch")
   return fid,b
  raise ValueError("Kein Questie-ZIP")
 raise ValueError("API-Schlüssel fehlt")
def linked(p):
 st=p.lstat()
 return p.is_symlink() or getattr(st,"st_file_attributes",0)&1024
def local(p):
 if not p.is_dir() or linked(p):raise ValueError("Quellordner fehlt oder ist verknüpft")
 buf=io.BytesIO()
 total=0
 with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
  for root,dirs,files in os.walk(p,onerror=lambda e: (_ for _ in ()).throw(e)):
   dirs[:]=sorted(d for d in dirs if not d.startswith(".") and d.lower() not in ("wtf","savedvariables","cache","logs") and not linked(Path(root,d)))
   for f in sorted(files):
    q=Path(root,f)
    if linked(q) or f.startswith(".") or q.suffix.lower() not in ".lua .toc .xml .blp .tga .ogg .mp3 .wav .ttf .otf .txt .md .png .jpg .atlas".split() and f.lower()!="license":continue
    total+=q.stat().st_size
    if total>400000000:raise ValueError("Ordner zu groß")
    z.writestr(zipfile.ZipInfo(q.relative_to(p.parent).as_posix()),q.read_bytes(),zipfile.ZIP_DEFLATED)
 b=buf.getvalue()
 return "lokal-"+hashlib.sha256(b).hexdigest()[:16],b
def publish(path,dest):
 if not dest.is_dir():raise ValueError("Drive-Ordner nicht erreichbar")
 target=dest/path.name
 if target.exists():
  if target.read_bytes()!=path.read_bytes():raise ValueError("Dateikonflikt")
  return
 with tempfile.NamedTemporaryFile(dir=dest,suffix=".part",delete=False) as t:tmp=Path(t.name)
 try:
  shutil.copyfile(path,tmp)
  tmp.rename(target)
 finally:tmp.unlink(missing_ok=True)
def scan(name,a,k):
 if not a.get("cf") and not a.get("path"):return "Quelle fehlt – Ordner oder Projekt-ID wählen"
 pair=online(name,a,k) if a.get("cf") and (k or name=="Questie" or not a.get("path")) else local(Path(a["path"]))
 if pair:
  fid,b=pair
  v=check(b,name)
  old=a.get("version","")
  if all(re.fullmatch(r'[vV]?\d+(\.\d+)+',s) for s in (v,old)) and tuple(map(int,v.lstrip("vV").split(".")))<tuple(map(int,old.lstrip("vV").split("."))):return "Älter als vorhandene Version"
  filename="AFO-Quelle-"+name+"-"+fid+".zip"
  path=downloads/filename
  if not path.exists() or path.read_bytes()!=b:path.write_bytes(b)
  a.update(file=filename,source=fid,version=v)
 if a.get("share"):
  if not cfg["drive"]:return "Lokal bereit – Drive-Ziel fehlt"
  publish(downloads/a["file"],Path(cfg["drive"]))
  return "Im Sync-Ordner"
 return "Lokal bereit"
def run():
 try:k=key()
 except Exception:k=None
 for name,a in cfg["addons"].items():
  try:
   if k is None and a.get("cf"):raise ValueError("Schlüssel neu speichern")
   a["status"]=scan(name,a,k or "")
  except error.HTTPError as e:a["status"]="HTTP "+str(e.code)+" – Quelle oder Schlüssel prüfen"
  except Exception as e:a["status"]=str(e)[:120]
  a["time"]=datetime.datetime.now().strftime("%d.%m. %H:%M")
  save()
def addfolder(p):
 n=p.name
 if not re.fullmatch(r'[\w!+ .-]{1,90}',n) or n.lower() in ("allforeverone","questiedb") or any(t.lower() in ("wtf","savedvariables","embedded") for t in p.parts) or linked(p):return False
 for f in (p/(n+"_Forever.toc"),p/(n+".toc")):
  if not f.is_file() or linked(f):continue
  m=meta(f.read_bytes())
  if "16001" not in re.findall(r'\d+',m.get("interface","")):continue
  a=cfg["addons"].setdefault(n,{})
  pid=m.get("x-curse-project-id","")
  if pid.isdigit() and "cf" not in a:a["cf"]=pid
  if a.get("path")!=str(p):a.update(path=str(p),share=False,status="Importiert")
  a.setdefault("version",m.get("version","?"))
  return True
 return False
def gui():
 import tkinter as tk
 from tkinter import ttk,messagebox as msg,filedialog as fd,simpledialog as sd
 import webbrowser
 w=tk.Tk();w.title("AllForeverOne   /   Updatehelfer 1.0");w.geometry("1140x540")
 bar=ttk.Frame(w,padding=10);bar.pack(fill="x")
 tree=ttk.Treeview(w,columns=("name","src","version","share","time","status"),show="headings",selectmode="extended")
 for c,h,width in zip(tree["columns"],["Addon","Quelle","Version","Drive","Prüfung","Status"],[220,130,100,60,100,340]):
  tree.heading(c,text=h);tree.column(c,width=width)
 scroll=ttk.Scrollbar(w,command=tree.yview);scroll.pack(side="right",fill="y");tree.configure(yscrollcommand=scroll.set)
 tree.pack(fill="both",expand=True,padx=10)
 foot=ttk.Frame(w,padding=10);foot.pack(fill="x")
 info=tk.StringVar()
 ttk.Label(w,textvariable=info,padding=10,wraplength=1050).pack(anchor="w")
 def refresh():
  tree.delete(*tree.get_children())
  for n,a in cfg["addons"].items():
   src="CF "+a["cf"] if a.get("cf") else ("Ordner" if a.get("path") else "Offen")
   if n=="Questie" and a.get("cf")=="334372" and not (home/"api.dat").exists():src="GitHub"
   tree.insert("","end",iid=n,values=(n,src,a.get("version","–"),"Ja" if a.get("share") else "–",a.get("time","–"),a.get("status","Bereit" if src!="Offen" else "Quelle fehlt")))
  info.set("Drive-Ziel  "+(cfg["drive"] or "noch nicht gewählt")+"     •     Mehrfachauswahl mit Strg oder Umschalt. Nur freigegebene ZIPs werden synchronisiert.")
 def folder():
  d=fd.askdirectory(title="AddOns oder einzelnen Original-Addonordner wählen")
  if not d:return
  p=Path(d)
  if p.name.lower() in ("wtf","savedvariables","embedded","allforeverone"):return
  count=1 if addfolder(p) else sum(addfolder(x) for x in p.iterdir() if x.is_dir())
  msg.showinfo("Import",f"{count} kompatible Ordner erkannt. QuestieDB gehört zu Questie. Neue Quellen bleiben lokal.")
 def project():
  sel=tree.selection()
  n=sel[0] if len(sel)==1 else sd.askstring("Neues Addon","Exakter Addon-Ordnername im ZIP")
  if not n:return
  if not re.fullmatch(r'[\w!+ .-]{1,90}',n) or n.lower() in ("allforeverone","questiedb",".",".."):raise ValueError("Ungültiger Ordnername")
  pid=sd.askstring(n,"CurseForge-Projekt-ID (leer für lokalen Ordner)",initialvalue=cfg["addons"].get(n,{}).get("cf",""))
  if pid is None:return
  if pid and not re.fullmatch('[0-9]{1,12}',pid):raise ValueError("Numerische Projekt-ID erforderlich")
  cfg["addons"][n]=dict(path=cfg["addons"].get(n,{}).get("path",""),cf=pid,share=False)
 def new():
  tree.selection_remove(*tree.selection());project()
 def api():
  s=sd.askstring("CurseForge","API-Key lokal speichern (leer zum Löschen)",show="*")
  if s is None:return
  p=home/"api.dat"
  if not s:p.unlink(missing_ok=True);return
  p.write_text(powershell("ConvertFrom-SecureString (ConvertTo-SecureString ([Console]::ReadLine()) -AsPlainText -Force)",s.strip()))
 def target():
  d=fd.askdirectory(title="Synchronisierten AFO-Ordner Zip in Google Drive wählen")
  if d:
   if Path(d).name.lower()!="zip" or "addons" in [s.lower() for s in Path(d).parts]:raise ValueError("Bitte den Drive-Ordner Zip wählen")
   if cfg["drive"]!=d:
    for a in cfg["addons"].values():a["share"]=False
   cfg["drive"]=d
 def selection(mode):
  names=tree.selection()
  if not names:raise ValueError("Erst Addons markieren")
  if mode=="yes" and not msg.askyesno("Drive-Freigabe","Originaldateien dieser Addons in den ggf. geteilten Drive-Ordner übertragen und für die Gilden-Beta bereitstellen? Nur bei erlaubter Weitergabe.\n"+", ".join(names)):return
  for n in names:
   if mode=="remove":del cfg["addons"][n]
   else:cfg["addons"][n]["share"]=mode=="yes"
 def daily(enable):
  if enable:
   exe=Path(sys.executable).with_name("pythonw.exe")
   if not exe.exists():raise ValueError("pythonw.exe fehlt")
   action=subprocess.list2cmdline([str(exe),str(Path(__file__).resolve()),"--check"])
   args=["/Create","/SC","DAILY","/ST","19:00","/TR",action,"/RL","LIMITED","/IT","/F"]
  else:args=["/Delete","/F"]
  p=subprocess.run(["schtasks",args[0],"/TN","AFO-Updatehelfer",*args[1:]],capture_output=True,creationflags=0x08000000)
  if p.returncode:raise ValueError(p.stderr.decode("oem","replace") or "Aufgabenplanung prüfen")
  msg.showinfo("Windows","Tägliche Prüfung um 19 Uhr eingerichtet." if enable else "Zeitplan entfernt.")
 def invoke(f):
  try:f();save();refresh()
  except Exception as e:msg.showerror("AFO",str(e))
 def start():
  for b in bar.winfo_children()+foot.winfo_children():b.state(["disabled"])
  info.set("Prüfe alle Quellen …")
  errors=queue.Queue()
  def worker():
   try:run()
   except Exception as e:errors.put(str(e))
  t=threading.Thread(target=worker);t.start()
  def done():
   if t.is_alive():w.after(200,done);return
   for b in bar.winfo_children()+foot.winfo_children():b.state(["!disabled"])
   refresh()
   if not errors.empty():msg.showerror("Prüfung",errors.get())
  done()
 for parent,entries in [(bar,[("Ordner importieren",folder),("+ CurseForge",new),("ID ändern",project),("API-Key",api),("Key beantragen",lambda:webbrowser.open("https://support.curseforge.com/support/solutions/articles/9000208346-about-the-curseforge-api-and-how-to-apply-for-a-key")),("Drive-Ziel",target),("Downloads",lambda:os.startfile(downloads))]),(foot,[("Für Drive freigeben",lambda:selection("yes")),("Nur lokal",lambda:selection("no")),("Aus Liste entfernen",lambda:selection("remove")),("Täglich 19 Uhr",lambda:daily(True)),("Zeitplan aus",lambda:daily(False))])]:
  for label,fn in entries:ttk.Button(parent,text=label,command=lambda f=fn:invoke(f)).pack(side="left",padx=2)
 ttk.Button(foot,text="Alle prüfen",command=start).pack(side="right")
 refresh();w.mainloop()
if __name__=="__main__":
 downloads.mkdir(parents=True,exist_ok=True)
 if os.name=="nt":
  import msvcrt
  lock=open(home/"run.lock","a+b")
  try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  except OSError:sys.exit("AFO läuft bereits. Fenster nach der Einrichtung schließen.")
 cfg=json.loads(config.read_text(encoding="utf8")) if config.exists() else defaults()
 if "--check" in sys.argv:run()
 else:gui()
