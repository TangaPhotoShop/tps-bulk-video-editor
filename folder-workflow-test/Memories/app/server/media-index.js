'use strict';
// Reads source trees only. Every write is to the independent local index/cache.
// Never give this process write permissions on original NAS shares.
const fs=require('node:fs'), fsp=fs.promises, path=require('node:path'), crypto=require('node:crypto'), {spawn}=require('node:child_process'), {DatabaseSync}=require('node:sqlite');
const REAL_ID=1000001, DEFAULTS={photos:'Z:\\TPS MEMORIES READY\\PHOTOS',videos:'Z:\\TPS MEMORIES READY\\VIDEOS',enabled:false,days:7,allowManual:false};
const MONTHS=['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'];
const EVENTS={ATV:'ATV Quad Bikes',SAND:'Desert Safari',DESERT:'Desert Safari',SUN:'Sunset Photos',SUNSET:'Sunset Photos',DOL:'Dolphin Feeding',DOLPHIN:'Dolphin Feeding',WHALE:'Whale Watching',PORT:'Family Portraits',POR:'Family Portraits',GROUP:'Group Photos',OTHER:'Other'};
const ALIASES=new Set(['EDIT','EDITED','EXPORT','EXPORTS','JPEG','JPG','VIDEO','VIDEOS','PHOTOS','PHOTO','ORIGINALS','FINAL']);
const clean=(v)=>String(v||'').trim().normalize('NFKC');
function dateFrom(day,mon,year){let m=MONTHS.indexOf(mon.toUpperCase())+1,n=Number(day),y=Number(year);if(!m||y<2000||y>2100||n<1||n>31)return '';let t=new Date(Date.UTC(y,m-1,n)),iso=t.toISOString().slice(0,10);return t.getUTCMonth()===m-1&&t.getUTCDate()===n?iso:''}
function parseTime(v,event){v=clean(v).toUpperCase().replace(/\s/g,'');if(!v)return '';
 let match=v.match(/^(\d{1,2})(?:[.:](\d{2}))?(AM|PM)?$/),h,m=0;
 if(match){h=+match[1];m=+(match[2]||0);if(match[3]){if(h<1||h>12)return null;h=h%12+(match[3]==='PM'?12:0)}else if(h>=1&&h<=7&&['ATV Quad Bikes','Desert Safari','Sunset Photos'].includes(event))h+=12;}
 else if(/^\d{3,4}$/.test(v)){h=+v.slice(0,-2);m=+v.slice(-2);if(h>=1&&h<=7&&['ATV Quad Bikes','Desert Safari','Sunset Photos'].includes(event))h+=12;}
 else return null;
 if(h>23||m>59)return null;return String(h).padStart(2,'0')+String(m).padStart(2,'0');
}
// Strict recognition of TPS's stated conventions. Never infer a date from mtime.
function parseFolder(name,kind){const s=clean(name).toUpperCase();let m=s.match(/^(\d{1,2})-([A-Z]{3})-(\d{4})-([A-Z]+)(?:-(.+))$/);
 if(!m)return null;let date=dateFrom(m[1],m[2],m[3]),event=EVENTS[m[4]];if(!date||!event)return null;
 let bits=m[5].split('-').map(clean).filter(Boolean);while(bits.length&&ALIASES.has(bits.at(-1)))bits.pop();
 let photographer=bits.pop()||'';if(!/^[A-Z]{1,5}$/.test(photographer)||ALIASES.has(photographer))return null;
 let surname='',lane='',session='';
 if(event==='Family Portraits'){if(!bits.length)return null;surname=bits.join(' ').replace(/\s+/g,' ').trim();if(!/^[\p{L}0-9][\p{L}0-9 .’' -]{0,79}$/u.test(surname))return null;}
 else if(event==='Dolphin Feeding'){session='EVENING';if(bits.length){if(bits.length!==1||!/^L(?:12|34|56|\d{1,2})$/.test(bits[0]))return null;lane=bits[0];}}
 else if(bits.length===1&&bits[0]==='NA'&&['Group Photos','Other'].includes(event)){session='';}
 else if(bits.length){if(bits.length!==1)return null;session=parseTime(bits[0],event);if(session===null)return null;}
 else if(['ATV Quad Bikes','Desert Safari'].includes(event)&&kind==='photo')return null;
 return {date,event,session,photographer,lane,surname,folder:name};
}
const validExt=(kind,ext)=>kind==='photo'?['.jpg','.jpeg'].includes(ext):['.mp4','.mov','.m4v'].includes(ext);
const keypath=(p)=>process.platform==='win32'?p.toLowerCase():p;
function isInside(parent,target){let rel=path.relative(keypath(parent),keypath(target));return rel===''||(!rel.startsWith('..'+path.sep)&&rel!=='..'&&!path.isAbsolute(rel))}
function validSource(p,test=false){p=clean(p);if(!p)return '';if(test&&path.isAbsolute(p)&&process.platform!=='win32')return p;
 if(p.length>240||p.includes('/')||p.startsWith('\\\\?\\')||p.startsWith('\\\\.\\')||!(/^[A-Za-z]:\\[^\\]+/.test(p)||/^\\\\[^\\]+\\[^\\]+\\[^\\]+/.test(p)))throw Error('Use a specific mapped drive folder (Z:\\folder) or UNC subfolder (\\\\NAS\\share\\folder).');
 let parts=p.replace(/^[A-Za-z]:\\|^\\\\/,'').split('\\').filter(Boolean);if(parts.some(v=>v==='.'||v==='..'||/[<>:"|?*\x00-\x1f]/.test(v)||/[. ]$/.test(v)))throw Error('Invalid source folder.');
 return p.replace(/\\+$/,'');
}
function validateSettings(input,settings,test=false){const next={photos:validSource(input.photos,test),videos:validSource(input.videos,test),enabled:input.enabled===true,days:Number(input.days),allowManual:input.allowManual===true};
 if(!Number.isInteger(next.days)||next.days<1||next.days>31)throw Error('Choose 1–31 browsing days.');
 if(next.enabled&&(!next.photos||!next.videos||input.confirmReadOnly!==true))throw Error('Confirm both source locations and read-only source permissions before indexing.');
 if(next.allowManual&&next.enabled&&input.confirmReadOnly!==true)throw Error('Confirm finished media only before direct indexing.');
 const normalize=x=>String(x).replace(/[/]/g,'\\').toLowerCase().replace(/\\+$/,'');
 let sources=[next.photos,next.videos].filter(Boolean).map(normalize);
 if(sources.length===2&&(sources[0]===sources[1]||sources[0].startsWith(sources[1]+'\\')||sources[1].startsWith(sources[0]+'\\')))throw Error('Photo and video locations must be separate.');
 for(const src of sources)for(const output of ['orderRoot','printRoot','updateRoot','backupRoot'].map(k=>settings?.[k]).filter(Boolean).map(normalize))if(src===output||src.startsWith(output+'\\')||output.startsWith(src+'\\'))throw Error('Source and output locations must remain completely separate.');
 if(next.enabled){
  const original=normalize(settings?.mediaRoot||'');
  for(const src of sources){
   if(/(?:^|\\)(?:7 day tour photos for lrc import|7 day tour videos for lrc import|hi res tour photos|hi res tour videos)(?:\\|$)/i.test(src))throw Error('Direct import must use finished media, not original, import or backup folders.');
   if(original&&(src===original||src.startsWith(original+'\\')||original.startsWith(src+'\\')))throw Error('Direct import must not overlap configured original media.');
  }
 }

 return next;
}
const digest=(s)=>crypto.createHash('sha256').update(s).digest('hex');
function today(){const p=Object.fromEntries(new Intl.DateTimeFormat('en-AU',{timeZone:'Australia/Brisbane',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).map(x=>[x.type,x.value]));return p.year+'-'+p.month+'-'+p.day}
function dayBefore(d,n){return new Date(Date.parse(d+'T12:00:00Z')-n*86400000).toISOString().slice(0,10)}
function emptyStats(){return {status:'Not scanned',folders:0,files:0,unknown:[],pending:0,error:'',lastScan:''}}
const PLACEHOLDER=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="320" viewBox="0 0 480 320"><rect width="480" height="320" fill="#17242e"/><path d="M189 130h102v62H189z" fill="none" stroke="#648493" stroke-width="3"/><circle cx="210" cy="148" r="8" fill="#648493"/><path d="m190 184 29-25 19 20 19-13 31 22" fill="none" stroke="#648493" stroke-width="3"/><text x="240" y="222" fill="#d6e6eb" text-anchor="middle" font-family="sans-serif" font-size="17">Preview not available yet</text></svg>');
const PENDING=Buffer.from(PLACEHOLDER.toString().replace('width="480" height="320" viewBox','width="482" height="322" viewBox').replace('Preview not available yet','Preparing preview…'));
const FAILED=Buffer.from(PLACEHOLDER.toString().replace('width="480" height="320" viewBox','width="483" height="323" viewBox').replace('Preview not available yet','Preview unavailable · retrying'));
class MediaIndex{
 constructor({dataDir,appRoot,secret,test=false,stabilityMs=20000,minAgeMs=60000}) {
  this.dir=path.resolve(dataDir);this.appRoot=appRoot;this.test=test;this.stabilityMs=stabilityMs;this.minAgeMs=minAgeMs;this.secret=secret;this.settings={...DEFAULTS};this.generation=0;this.revision=0;this.running=false;this.statuses={photo:emptyStats(),video:emptyStats()};this.jobs=new Map();this.queue=[];this.inFlight=0;this.lanes={photo:0,video:0};this.failures=new Map();this.warmTimer=null;this.closed=false;this.enabled=false;this.scanProgress=null;this.scanStartedAt='';this.scanEndedAt='';
  // Local-only database and cache. Sources are never used as output destinations.
  this.cache=path.join(this.dir,'published-previews-v077');fs.mkdirSync(this.cache,{recursive:true});
  this.db=new DatabaseSync(path.join(this.dir,'published-index-v071.sqlite'));this.db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; CREATE TABLE IF NOT EXISTS media(id INTEGER PRIMARY KEY, fingerprint TEXT UNIQUE NOT NULL, source_kind TEXT NOT NULL, root TEXT NOT NULL, rel TEXT NOT NULL, size INTEGER NOT NULL, mtime INTEGER NOT NULL, payload TEXT NOT NULL, first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL, stable INTEGER NOT NULL DEFAULT 0, present INTEGER NOT NULL DEFAULT 0); CREATE INDEX IF NOT EXISTS media_by_root ON media(source_kind,root,present);');
  this.catalog=new Map();this.observations=new Map();this.reload();this.lastSignature='';this.updateRenderer();
 }
 updateRenderer(){this.photoExe=path.join(this.appRoot,'tools','PhotoPreview.exe');this.ffmpeg=path.join(this.appRoot,'tools','ffmpeg.exe');if(this.test&&process.platform!=='win32'){this.ffmpeg='/usr/bin/ffmpeg';this.photoExe='';}this.watermark=path.join(this.appRoot,'tools','watermark.png');const marked=fs.existsSync(this.watermark);this.photoReady=marked&&(!!(this.photoExe&&fs.existsSync(this.photoExe))||!!(this.test&&fs.existsSync(this.ffmpeg)));this.videoReady=marked&&fs.existsSync(this.ffmpeg);}
 reload(){this.catalog=new Map(this.db.prepare('SELECT * FROM media').all().map(x=>[x.id,{...x,meta:JSON.parse(x.payload)}]));}
 configure(next){const cur={...DEFAULTS,...next};if(JSON.stringify(cur)===JSON.stringify(this.settings))return;this.settings=cur;this.enabled=cur.enabled;this.observations.clear();this.generation++;this.revision++;this.statuses={photo:emptyStats(),video:emptyStats()};
  if(this.enabled)this.requestScan();else {this.statuses={photo:emptyStats(),video:emptyStats()};}
 }
 beginScan(){this.running=true;this.scanStartedAt=new Date().toISOString();this.scanProgress=null;}
 endScan(){this.running=false;this.scanEndedAt=new Date().toISOString();this.scanProgress=null;}
 activity(g,field){if(g!==this.generation||!this.scanProgress)return;if(field)this.scanProgress[field]++;this.scanProgress.lastActivityAt=new Date().toISOString();}
 requestScan(){if(!this.enabled||this.running)return false;this.beginScan();let g=this.generation;setImmediate(()=>this.scan(g).catch(e=>{console.error('Memories media index scan incomplete:',e.message)}).finally(()=>{this.endScan();if(g!==this.generation&&this.enabled)this.requestScan()}));return true}
 async scanNow(){if(this.running||!this.enabled)return false;this.beginScan();let g=this.generation;try{await this.scan(g);return true}finally{this.endScan()}}
 async safeRoot(configured){const root=await fsp.realpath(configured);const stat=await fsp.lstat(configured);if(!stat.isDirectory()||stat.isSymbolicLink())throw Error('Source is not a normal directory.');let local=await fsp.realpath(this.dir),app=await fsp.realpath(this.appRoot);if(isInside(root,local)||isInside(local,root)||isInside(root,app)||isInside(app,root))throw Error('Source must not overlap the local Memories data or application folder.');return root}
 async collectManual(root,dir,meta,kind,g,oldPaths){
  // No files or markers are written to the source. Only stable, regular immediate children
  // of an explicitly approved finished folder are eligible. A malformed existing marker
  // is never treated as an unmarked folder.
  const records=[],seenPaths=new Set();let pending=0,invalid=0,entries=0;
  for await(const item of await fsp.opendir(dir)){
   if(g!==this.generation)throw Error('Settings changed during scan.');
   if(++entries>12000)throw Error('Too many files in an event folder');
   if(!item.isFile()||item.isSymbolicLink()||!validExt(kind,path.extname(item.name).toLowerCase()))continue;
   if(item.name.length>180||/[\\/:*?"<>|\x00-\x1f]/.test(item.name)||/[. ]$/.test(item.name)){invalid++;this.activity(g,'filesChecked');continue;}
   const file=path.join(dir,item.name);
   try{
    const st=await fsp.lstat(file),actual=await fsp.realpath(file);
    if(!st.isFile()||st.isSymbolicLink()||!isInside(dir,actual)||keypath(actual)!==keypath(file)||st.size<=0)throw Error('Unsafe or empty file');
    const rel=path.relative(root,actual),mtime=Math.trunc(st.mtimeMs),ctime=Math.trunc(st.ctimeMs),size=st.size,sourceKey=[kind,keypath(root),keypath(rel)].join('\0');
    if(seenPaths.has(sourceKey))throw Error('Duplicate source name');seenPaths.add(sourceKey);
    const now=Date.now(),signature=[size,mtime,ctime].join(':');
    let observation=this.observations.get(sourceKey);
    if(!observation||observation.signature!==signature){observation={signature,since:now,last:now};this.observations.set(sourceKey,observation);}else observation.last=now;
    const previous=oldPaths.get(sourceKey);
    // Reuse a verified identity only for the same manually indexed file with unchanged
    // size, mtime and ctime; other bytes must complete two stable observations and a hash.
    const known=previous?.meta.manual===true&&previous.size===size&&previous.mtime===mtime&&previous.meta.ctime===ctime;
    if(!known&&(now-observation.since<this.stabilityMs||now-mtime<this.minAgeMs)){pending++;this.activity(g,'filesSettling');continue;}
    let sha,orientation=kind==='video'?'video':'landscape',fingerprint;
    if(known){sha=previous.meta.sha;orientation=previous.meta.orientation||orientation;fingerprint=previous.fingerprint;}
    else{
     sha=await hashFile(actual);
     if(kind==='photo'){
      await validateJpegEnd(actual,size);
      orientation=await jpegOrientation(actual);
     }else await validateVideoHeader(actual);
     const after=await fsp.lstat(actual);if(!after.isFile()||after.isSymbolicLink()||after.size!==size||Math.trunc(after.mtimeMs)!==mtime||Math.trunc(after.ctimeMs)!==ctime)throw Error('File changed during verification');
     fingerprint=digest([kind,keypath(root),keypath(rel),size,mtime,sha,'manual-finished-v1'].join('\0'));
    }
    records.push({fingerprint,root,rel,mtime,size,meta:{...meta,filename:item.name,kind,sha,manifestHash:'',manual:true,ctime,orientation}});
   }catch(e){if(g!==this.generation)throw e;invalid++;}finally{this.activity(g,'filesChecked');}
  }
  // A publisher might have completed the folder mid-scan. Re-evaluate it on the next
  // scan and do not admit a manual record ahead of a newly written manifest.
  try{await fsp.lstat(path.join(dir,'TPS-PUBLISHED.json'));throw Error('Publication appeared while scanning');}catch(e){if(e.code!=='ENOENT')throw e;}
  return {records,pending,invalid};
 }
 async collect(configured,kind,g){
  const root=await this.safeRoot(configured),records=[],unknown=[],folders=new Set(),seen=new Set();let pendingCount=0,manualFiles=0;
  const first=dayBefore(today(),this.settings.days-1);
  const old=new Map([...this.catalog.values()].map(x=>[x.fingerprint,x])),knownFolders=new Set([...this.catalog.values()].filter(x=>x.source_kind===kind&&keypath(x.root)===keypath(root)).map(x=>x.meta.folder));
  const oldPaths=new Map();
  for(const r of this.catalog.values())if(r.source_kind===kind&&keypath(r.root)===keypath(root)){
   const k=[kind,keypath(root),keypath(r.rel)].join('\0');const prior=oldPaths.get(k);if(!prior||r.id>prior.id)oldPaths.set(k,r);
  }
  const publishedFolders=new Set([...this.catalog.values()].filter(x=>x.source_kind===kind&&keypath(x.root)===keypath(root)&&x.meta.manifestHash).map(x=>x.meta.folder));
  const rejectFolder=(name,error)=>{if(unknown.length<50)unknown.push(name+' — '+error)};
  let count=0;
  for await(const entry of await fsp.opendir(root)){
   if(g!==this.generation)throw Error('Settings changed during scan.');
   if(++count>10000)throw Error('Too many source folders; scan not committed.');
   if(!entry.isDirectory()||entry.isSymbolicLink())continue;
   const meta=parseFolder(entry.name,kind);if(!meta){rejectFolder(entry.name,'Unrecognised event name');continue;}
   if(meta.date<first&&!knownFolders.has(entry.name))continue;
   this.activity(g,'foldersSeen');
   const dir=path.join(root,entry.name);
   try{
    const d=await fsp.lstat(dir),real=await fsp.realpath(dir);if(!d.isDirectory()||d.isSymbolicLink()||!isInside(root,real)||keypath(path.dirname(real))!==keypath(root))throw Error('Unsafe folder');
    if(this.isReplacing?.(root,entry.name)&&this.scanLease!==entry.name){for(const row of this.catalog.values())if(row.source_kind===kind&&keypath(row.root)===keypath(root)&&row.meta.folder===entry.name&&row.present){records.push({fingerprint:row.fingerprint,root:row.root,rel:row.rel,mtime:row.mtime,size:row.size,meta:row.meta});seen.add(row.fingerprint)}continue;}
    const marker=path.join(real,'TPS-PUBLISHED.json');let ms;try{ms=await fsp.lstat(marker)}catch(e){if(e.code==='ENOENT'){
     if(!this.settings.allowManual){rejectFolder(entry.name,'Awaiting publication');continue;}
     if(publishedFolders.has(entry.name)){rejectFolder(entry.name,'Previously published folder has lost its manifest; use a new Lightroom finished event folder or restore the verified manifest');continue;}
     const manual=await this.collectManual(root,real,meta,kind,g,oldPaths);
     for(const r of manual.records){if(!seen.has(r.fingerprint)){records.push(r);seen.add(r.fingerprint);manualFiles++;}}
     if(manual.records.length)folders.add(entry.name);
     pendingCount+=manual.pending;
     if(manual.pending||manual.invalid||!manual.records.length)rejectFolder(entry.name,manual.pending?('Waiting for '+manual.pending+' finished file(s) to settle'+(manual.invalid?' · '+manual.invalid+' invalid':'') ):manual.invalid?('Skipped '+manual.invalid+' unsupported/invalid file(s)'):'No supported finished files');
     continue;
    }throw e}
    if(!ms.isFile()||ms.isSymbolicLink()||ms.size<2||ms.size>5000000)throw Error('Invalid publication manifest');
    const markerReal=await fsp.realpath(marker);if(keypath(markerReal)!==keypath(marker))throw Error('Unsafe publication manifest');
    const raw=await fsp.readFile(marker,'utf8'),manifest=JSON.parse(raw);
    const privateMedia=meta.event==='Family Portraits';
    if(manifest.schema!=='TPS-MEMORIES-PUBLISHED-1'||manifest.event!==entry.name||manifest.kind!==kind||manifest.date!==meta.date||manifest.photographer!==meta.photographer||manifest.private!==privateMedia||!Array.isArray(manifest.files)||(manifest.files.length<1&&manifest.threeCopy!==true)||manifest.files.length>9999)throw Error('Manifest metadata does not match the event');
    const pending=[],names=new Set(),mf=digest(raw);
    for(const x of manifest.files){
     if(g!==this.generation)throw Error('Settings changed during scan.');
     if(!x||typeof x.name!=='string'||x.name.length>180||/[\\/:*?"<>|\x00-\x1f]/.test(x.name)||/[. ]$/.test(x.name)||!validExt(kind,path.extname(x.name).toLowerCase())||kind==='video'&&path.extname(x.name).toLowerCase()!=='.mp4'||!Number.isSafeInteger(x.size)||x.size<=0||!(/^[a-f0-9]{64}$/i).test(x.sha256)||names.has(x.name.toLowerCase()))throw Error('Invalid or duplicate manifest file');
     names.add(x.name.toLowerCase());
     const file=path.join(real,x.name),st=await fsp.lstat(file),actual=await fsp.realpath(file);
     if(!st.isFile()||st.isSymbolicLink()||keypath(actual)!==keypath(file)||!isInside(real,actual)||st.size!==x.size)throw Error('Published file missing or changed');
     const rel=path.relative(root,actual),mtime=Math.trunc(st.mtimeMs),size=st.size,sha=x.sha256.toLowerCase();
     const prior=oldPaths.get([kind,keypath(root),keypath(rel)].join('\0'));
     let fingerprint=manifest.folderWorkflow===true?digest([kind,keypath(root),keypath(rel),'folder-workflow-identity-v1'].join('\0')):digest([kind,keypath(root),keypath(rel),size,mtime,sha,mf].join('\0'));
     if(!manifest.folderWorkflow&&prior&&prior.size===size&&prior.mtime===mtime&&prior.meta.sha===sha)fingerprint=prior.fingerprint;
     let orientation=kind==='video'?'video':'landscape';
     if(old.has(fingerprint)&&prior?.meta.sha===sha&&prior.size===size&&prior.mtime===mtime&&!prior?.meta.manual){orientation=old.get(fingerprint).meta.orientation||orientation;}
     else{
      if(await hashFile(actual)!==sha)throw Error('Published file SHA-256 check failed');
      const after=await fsp.lstat(actual);if(after.size!==size||Math.trunc(after.mtimeMs)!==mtime)throw Error('Published file changed during verification');
      if(kind==='photo')orientation=await jpegOrientation(actual);
     }
     if(seen.has(fingerprint))throw Error('Duplicate published file');
     pending.push({fingerprint,root,rel,mtime,size,meta:{...meta,filename:path.basename(actual),kind,sha,manifestHash:mf,manual:false,manualOrigin:!!(prior?.meta.manual||prior?.meta.manualOrigin),folderWorkflow:manifest.folderWorkflow===true,orientation}});this.activity(g,'filesChecked');
    }
    const ms2=await fsp.lstat(marker);if(ms2.size!==ms.size||ms2.mtimeMs!==ms.mtimeMs)throw Error('Manifest changed during scan');
    for(const r of pending){seen.add(r.fingerprint);records.push(r)}
    folders.add(entry.name);
   }catch(e){if(g!==this.generation)throw e;rejectFolder(entry.name,'Publication not ready or verification failed');}
  }
  return {root,records,unknown,folders:folders.size,pendingCount,manualFiles};
 }
 commit(kind,c){let now=Date.now(),max=this.db.prepare('SELECT MAX(id) as m FROM media').get().m||REAL_ID-1;
  const existing=this.db.prepare('SELECT id,first_seen,stable FROM media WHERE fingerprint=?'),insert=this.db.prepare('INSERT INTO media(id,fingerprint,source_kind,root,rel,size,mtime,payload,first_seen,last_seen,stable,present) VALUES (?,?,?,?,?,?,?,?,?,?,1,1)'),update=this.db.prepare('UPDATE media SET last_seen=?,stable=?,present=1,payload=?,size=?,mtime=? WHERE id=?'),missing=this.db.prepare('UPDATE media SET present=0 WHERE source_kind=? AND present=1');
  this.db.exec('BEGIN IMMEDIATE');let pending=0;
  try{missing.run(kind);for(const r of c.records){let old=existing.get(r.fingerprint);if(!old){insert.run(++max,r.fingerprint,kind,r.root,r.rel,r.size,r.mtime,JSON.stringify(r.meta),now,now);}else{update.run(now,1,JSON.stringify(r.meta),r.size,r.mtime,old.id);}}this.db.exec('COMMIT');}catch(e){this.db.exec('ROLLBACK');throw e;}
  this.statuses[kind]={status:'Connected',folders:c.folders,files:c.records.length,unknown:c.unknown,pending:c.pendingCount||0,manualFiles:c.manualFiles||0,error:'',lastScan:new Date().toISOString(),resolvedRoot:c.root};
 }
 async scan(g){if(!this.enabled)return;this.updateRenderer();for(const [kind,configured] of [['photo',this.settings.photos],['video',this.settings.videos]]){
   if(g!==this.generation||!this.enabled)return;
   this.scanProgress={kind,foldersSeen:0,filesChecked:0,filesSettling:0,lastActivityAt:new Date().toISOString()};
   try{const collected=await this.collect(configured,kind,g);if(g===this.generation&&this.enabled)this.commit(kind,collected);}
   catch(e){if(g===this.generation){this.statuses[kind]={...this.statuses[kind],status:'Unavailable',error:'Unable to complete the read-only scan. Previous index retained.',lastScan:new Date().toISOString()};console.error('Memories '+kind+' source unavailable: '+e.message);}}
   this.refreshIndex();
  }for(const [key,obs] of this.observations)if(Date.now()-obs.last>300000)this.observations.delete(key);
  this.warm();
 }
 refreshIndex(){this.reload();let signature=digest(JSON.stringify([this.settings,this.statuses.photo.status,this.statuses.video.status,this.photoReady,this.videoReady,[...this.catalog.values()].filter(x=>x.stable&&x.present).map(x=>[x.id,x.meta.sha])]));if(signature!==this.lastSignature){this.revision++;this.lastSignature=signature}}
 active(r){return !!(!this.isReplacing?.(r.root,r.meta.folder)&&this.enabled&&r.present&&r.stable&&(!r.meta.manual||this.settings.allowManual)&&this.statuses[r.source_kind]?.status==='Connected'&&keypath(this.statuses[r.source_kind].resolvedRoot||'')===keypath(r.root));}
 token(r,bucket=Math.floor(Date.now()/300000)){return crypto.createHmac('sha256',this.secret).update('preview-v071:'+r.id+':'+r.fingerprint+':'+r.meta.sha+(r.meta.event==='Family Portraits'?':private':':public')).digest('hex')}
 row(id,authorizedPortrait=false){const r=this.catalog.get(Number(id));if(!r)return null;const m=r.meta,privateMedia=m.event==='Family Portraits';
  const eligible=this.active(r),permitPreview=eligible&&(!privateMedia||authorizedPortrait);
  const base='/media-preview/'+r.id+'/'+this.token(r);
  return {id:r.id,real:true,available:eligible,kind:m.kind,event:m.event,date:m.date,session:m.session,photographer:m.photographer,lane:m.lane,filename:m.filename,orientation:m.orientation|| (m.kind==='video'?'video':'landscape'),private:privateMedia,...(privateMedia&&authorizedPortrait?{portraitKey:this.portraitKey(r)}:{}),preview:permitPreview&&(m.kind==='photo'?this.photoReady:this.videoReady)?base+'/thumb':'',largePreview:permitPreview&&(m.kind==='photo'?this.photoReady:this.videoReady)?base+'/large':'',videoPreview:permitPreview&&m.kind==='video'&&this.videoReady?base+'/video':'',previewReady:m.kind==='photo'?this.photoReady:this.videoReady};
 }
 ids(){return [...this.catalog.values()].filter(x=>this.active(x)&&(x.source_kind==='photo'?this.photoReady:this.videoReady)).map(x=>x.id)}
 // Only admin snapshot contains original folder names and private surnames.
 admin(){let photos=0,videos=0,privateSessions=new Map(),photographers=new Set();for(const r of this.catalog.values()){if(this.active(r)){if(r.source_kind==='photo')photos++;else videos++;photographers.add(r.meta.photographer);if(r.meta.event==='Family Portraits'){let k=this.portraitKey(r);if(!privateSessions.has(k))privateSessions.set(k,{key:k,date:r.meta.date,surname:r.meta.surname,photographer:r.meta.photographer,folder:r.meta.folder,photos:0});privateSessions.get(k).photos++;}}}
 return {enabled:this.enabled,scanning:this.running,scanStartedAt:this.scanStartedAt,scanEndedAt:this.scanEndedAt,progress:this.scanProgress?{...this.scanProgress}:null,photos,videos,ready:this.ids().length,photoSource:{...this.statuses.photo},videoSource:{...this.statuses.video},photoRenderer:this.photoReady,videoRenderer:this.videoReady,photographers:[...photographers].sort(),portraits:[...privateSessions.values()].slice(0,200),revision:this.revision};
 }
 publicState(){return {enabled:this.enabled,days:this.settings.days,revision:this.revision,scanning:this.running,ready:this.ids().filter(id=>this.catalog.get(id)?.meta.event!=='Family Portraits').length,connected:this.statuses.photo.status==='Connected'||this.statuses.video.status==='Connected',photoRenderer:this.photoReady,videoRenderer:this.videoReady}}
 portraitKey(r){return digest([r.root,r.meta.folder,r.meta.date,r.meta.surname,r.meta.photographer].join('\0')).slice(0,32)}
 portraitId(id){let r=this.catalog.get(Number(id));return r&&r.meta.event==='Family Portraits'?this.portraitKey(r):''}
 portraitMatch(key,surname){for(const r of this.catalog.values())if(this.active(r)&&r.meta.event==='Family Portraits'&&this.portraitKey(r)===key&&r.meta.surname===clean(surname).toUpperCase())return true;return false}
 portraitKeyFor(id){return this.portraitId(id)}
 filters(stay){
  let from=dayBefore(today(),this.settings.days-1),m={},byDate={};const initials=new Set(),dates=new Set();
  for(const r of this.catalog.values()){if(!this.active(r)||!(r.source_kind==='photo'?this.photoReady:this.videoReady)||r.meta.event==='Family Portraits'&&!stay.portraitKeys?.includes(this.portraitKey(r))||r.meta.date<from||r.meta.date<stay.arrival||r.meta.date>stay.departure)continue;let s=m[r.meta.event]||(m[r.meta.event]=new Set());if(r.meta.session){s.add(r.meta.session);let day=byDate[r.meta.date]||(byDate[r.meta.date]={}),sessions=day[r.meta.event]||(day[r.meta.event]=new Set());sessions.add(r.meta.session)}initials.add(r.meta.photographer);dates.add(r.meta.date)}
  return {sessions:Object.fromEntries(Object.entries(m).map(([k,v])=>[k,[...v].sort()])),sessionsByDate:Object.fromEntries(Object.entries(byDate).map(([day,events])=>[day,Object.fromEntries(Object.entries(events).map(([event,times])=>[event,[...times].sort()]))])),photographers:[...initials].sort(),dates:[...dates].sort().reverse()};
 }
 async sourceFile(r){
  if(!this.active(r))throw Error('Source is not currently available.');
  const configured=this.settings[r.source_kind==='photo'?'photos':'videos'],root=await this.safeRoot(configured);if(keypath(root)!==keypath(r.root))throw Error('Media source changed.');
  let file=path.resolve(root,r.rel);if(!isInside(root,file))throw Error('Invalid indexed media path.');let real=await fsp.realpath(file),st=await fsp.lstat(file);
  if(!isInside(root,real)||!st.isFile()||st.isSymbolicLink()||st.size!==r.size||Math.trunc(st.mtimeMs)!==r.mtime)throw Error('Original changed; wait for the read-only index to rescan.');
  if(r.meta.manual&&Math.trunc(st.ctimeMs)!==r.meta.ctime)throw Error('Finished file changed; wait for rescan.');
  if(r.meta.manual){try{await fsp.lstat(path.join(path.dirname(real),'TPS-PUBLISHED.json'));throw Error('Publication pending verification');}catch(e){if(e.code!=='ENOENT')throw e;}}
  if(await hashFile(real)!==r.meta.sha)throw Error('Finished file checksum mismatch.');return real;
 }
 previewKey(r,kind){return r.id+'-'+r.meta.sha+'-'+kind;}
 previewPath(r,kind){return path.join(this.cache,this.previewKey(r,kind)+'.'+(kind==='video'?'mp4':'jpg'));}
 async cached(r,kind){
  const file=this.previewPath(r,kind);
  try{const st=await fsp.lstat(file);if(!st.isFile()||st.isSymbolicLink()||st.size<128)throw Error('Unsafe local preview cache entry.');return {file,st};}
  catch(e){if(e.code==='ENOENT')return null;throw e;}
 }
 render(r,kind,priority=20){
  const key=this.previewKey(r,kind);if(this.closed)return Promise.reject(Error('Preview engine stopped.'));
  const old=this.jobs.get(key);if(old){old.priority=Math.max(old.priority,priority);return old.task;}
  if((this.failures.get(key)||0)>Date.now())return Promise.reject(Error('Preview temporarily unavailable; retry shortly.'));
  if(this.queue.length>=300){
   // Interactive work may displace only a queued background job.
   const victim=this.queue.findIndex(j=>j.priority===0);
   if(priority<=0||victim<0)return Promise.reject(Error('Preview queue is full; retry later.'));
   const removed=this.queue.splice(victim,1)[0];removed.reject(Error('Background preview deferred.'));
  }
  const job={r,kind,key,priority,lane:r.source_kind,resolve:null,reject:null,task:null};
  job.task=new Promise((resolve,reject)=>{job.resolve=resolve;job.reject=reject});
  this.queue.push(job);this.jobs.set(key,job);
  job.task.then(()=>this.jobs.delete(key),()=>this.jobs.delete(key));
  this.pump();return job.task;
 }
 pump(){
  if(this.closed)return;
  for(const lane of ['photo','video']){
   if(this.lanes[lane])continue;
   let i=-1;for(let n=0;n<this.queue.length;n++)if(this.queue[n].lane===lane&&(i<0||this.queue[n].priority>this.queue[i].priority))i=n;
   if(i<0)continue;
   const job=this.queue.splice(i,1)[0];this.lanes[lane]=1;this.inFlight++;
   this.makePreview(job.r,job.kind).then(file=>{this.failures.delete(job.key);job.resolve(file)},e=>{this.failures.set(job.key,Date.now()+30000);job.reject(e)}).finally(()=>{this.lanes[lane]=0;this.inFlight--;this.pump();this.scheduleWarm();});
  }
 }
 scheduleWarm(){if(this.closed||this.warmTimer)return;this.warmTimer=setTimeout(()=>{this.warmTimer=null;this.warm()},1500);this.warmTimer.unref();}
 async largeWarmAllowed(){
  // Never pre-generate extra detail when the local disk is running low. Guest
  // requests and existing thumbnails keep their established behavior.
  try{const disk=await fsp.statfs(this.cache);return Number(disk.bavail)*Number(disk.bsize)>=2*1024*1024*1024;}catch{return false;}
 }
 async warm(){
  if(this.closed||!this.enabled||this.warming)return;
  const idle=lane=>!this.lanes[lane]&&!this.queue.some(j=>j.lane===lane)&&(lane==='photo'?this.photoReady:this.videoReady);
  if(!idle('photo')&&!idle('video'))return;
  this.warming=true;
  const generation=this.generation;
  try{
   const date=today(),from=dayBefore(date,this.settings.days-1),now=Date.now();
   for(const [key,until] of this.failures)if(until<=now)this.failures.delete(key);
   const recent=[...this.catalog.values()].filter(r=>this.active(r)&&r.meta.date>=from&&r.meta.date<=date&&r.meta.event!=='Family Portraits').sort((a,b)=>b.meta.date.localeCompare(a.meta.date)||b.id-a.id);
   if(!recent.length)return;
   const cached=new Set(await fsp.readdir(this.cache)),allowLarge=await this.largeWarmAllowed();
   if(this.closed||!this.enabled||generation!==this.generation)return;
   const missing=(r,k)=>this.active(r)&&!this.jobs.has(this.previewKey(r,k))&&!this.failures.has(this.previewKey(r,k))&&!cached.has(path.basename(this.previewPath(r,k)));
   for(const lane of ['photo','video']){
    if(!idle(lane))continue;
    const byDay=new Map();
    for(const r of recent)if(r.source_kind===lane){if(!byDay.has(r.meta.date))byDay.set(r.meta.date,[]);byDay.get(r.meta.date).push(r)}
    let candidate=null,kind='';
    // Finish today's light thumbnails before today's detail, then older dates.
    // Video playback previews remain ahead of larger video poster images.
    for(const rows of byDay.values()){
     for(const k of lane==='video'?['thumb','video',...(allowLarge?['large']:[])]:['thumb',...(allowLarge?['large']:[])]){
      candidate=rows.find(r=>missing(r,k));
      if(candidate){kind=k;break}
     }
     if(candidate)break;
    }
    if(candidate&&idle(lane))this.render(candidate,kind,0).catch(()=>{});
   }
  }catch(e){if(!this.closed)console.error('Memories background preview check:',e.message)}
  finally{this.warming=false}
 }
 async makePreview(r,kind){
  if(!this.active(r))throw Error('Source unavailable.');
  let ext=kind==='video'?'mp4':'jpg',file=this.previewPath(r,kind);
  if(fs.existsSync(file)){let st=await fsp.lstat(file);if(st.isFile()&&!st.isSymbolicLink()&&st.size>0)return file;throw Error('Unsafe local preview cache entry.')}
  const src=await this.sourceFile(r),output=path.join(this.cache,r.id+'-'+r.meta.sha+'-'+kind+'-'+crypto.randomBytes(6).toString('hex')+'.part.'+ext);
  if(!isInside(this.cache,output)||isInside(r.root,output))throw Error('Preview output is not isolated.');
  const dim=kind==='thumb'?480:1440;
  if(r.source_kind==='photo'&&this.photoExe&&fs.existsSync(this.photoExe)&&kind!=='video'){
    await run(this.photoExe,[src,output,String(dim)],30000);
  }else{
    if(!this.videoReady)throw Error('Preview renderer is unavailable.');
    // Keep alpha through scaling; place the complete diagonal pattern edge to edge.
    // The input watermark is our packaged, local PNG, not a NAS file.
    const span=kind==='video'?640:dim;
    const filter="[0:v]"+(kind==='video'?'fps=24,':'')+"scale=w="+span+":h="+(kind==='video'?480:dim)+":force_original_aspect_ratio=decrease:force_divisible_by=2[base];[1:v]scale="+span+":"+span+"[wm];[base][wm]overlay=x=(main_w-overlay_w)/2:y=(main_h-overlay_h)/2:format=auto[out]";
    let args=['-nostdin','-hide_banner','-loglevel','error','-n','-filter_complex_threads','1','-threads','2','-protocol_whitelist','file,pipe','-i',src,'-protocol_whitelist','file,pipe','-i',this.watermark,'-map','[out]','-map_metadata','-1','-map_chapters','-1','-an','-sn','-dn','-filter_complex',filter];
    if(kind==='video')args.push('-t','8','-c:v','libx264','-preset','ultrafast','-threads','2','-crf','27','-maxrate','1100k','-bufsize','2200k','-pix_fmt','yuv420p','-movflags','+faststart');
    else args.push('-frames:v','1','-q:v','4');
    args.push(output);await run(this.ffmpeg,args,kind==='video'?90000:30000);
  }
  if(!this.active(r))throw Error('Source disconnected while preparing preview.');
  await this.sourceFile(r);const st=await fsp.lstat(output);if(!st.isFile()||st.isSymbolicLink()||st.size<128)throw Error('Preview was not generated.');
  // Rename only a newly created LOCAL preview, never an original.
  await fsp.rename(output,file);return file;
 }
 async serve(req,res,id,token,kind,portraitAuthorized){
  let r=this.catalog.get(Number(id));if(!r||!this.active(r)||r.meta.event==='Family Portraits'&&!portraitAuthorized||!(this.token(r)===token||(r.meta.event==='Family Portraits'&&this.token(r,Math.floor(Date.now()/300000)-1)===token))||!['thumb','large','video'].includes(kind)||kind==='video'&&r.source_kind!=='video'){res.writeHead(404);res.end();return;}
  // Never hold a browser connection while an uncached preview is rendered.
  // Cached media bypasses every queue; the HEAD probe starts/advances one job.
  try{
   await this.sourceFile(r);
   const cached=await this.cached(r,kind);
   const headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};
   if(!cached){
    const key=this.previewKey(r,kind),failed=(this.failures.get(key)||0)>Date.now();
    if(!failed)void this.render(r,kind,kind==='video'?100:kind==='large'?80:20).catch(()=>{});
    if(req.destroyed||res.destroyed)return;
    if(req.method==='HEAD'||kind==='video'){res.writeHead(failed?503:202,{...headers,'Retry-After':failed?'5':'1'});return res.end();}
    const body=failed?FAILED:PENDING;res.writeHead(failed?200:202,{...headers,'Content-Type':'image/svg+xml','Content-Length':body.length});return res.end(body);
   }
   const {file,st}=cached,type=kind==='video'?'video/mp4':'image/jpeg';
   if(req.destroyed||res.destroyed)return;
   if(req.method==='HEAD'){res.writeHead(200,{...headers,'Content-Type':type,'Content-Length':st.size,'Accept-Ranges':'bytes'});return res.end();}
   let range=req.headers.range;
   if(range&&kind==='video'){
    let m=String(range).match(/^bytes=(\d+)-(\d*)$/);
    if(!m){res.writeHead(416,{'Content-Range':'bytes */'+st.size});return res.end()}
    let start=+m[1],end=m[2]?Math.min(+m[2],st.size-1):st.size-1;
    if(start>=st.size||end<start){res.writeHead(416,{'Content-Range':'bytes */'+st.size});return res.end()}
    res.writeHead(206,{...headers,'Content-Type':type,'Content-Length':end-start+1,'Content-Range':`bytes ${start}-${end}/${st.size}`,'Accept-Ranges':'bytes'});
    let stream=fs.createReadStream(file,{start,end});stream.on('error',()=>res.destroy());res.once('close',()=>stream.destroy());return stream.pipe(res);
   }
   res.writeHead(200,{...headers,'Content-Type':type,'Content-Length':st.size,'Accept-Ranges':'bytes'});
   let stream=fs.createReadStream(file);stream.on('error',()=>res.destroy());res.once('close',()=>stream.destroy());stream.pipe(res);
  }catch(e){if(res.destroyed)return;if(kind==='video'||req.method==='HEAD'){res.writeHead(503,{'Cache-Control':'no-store','Retry-After':'5'});res.end();}else{res.writeHead(200,{'Content-Type':'image/svg+xml','Content-Length':PLACEHOLDER.length,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(PLACEHOLDER)}}
 }

 close(){this.closed=true;clearTimeout(this.warmTimer);for(const j of this.queue.splice(0))j.reject(Error('Preview engine stopped.'));this.db.close()}
}
async function hashFile(file){const h=crypto.createHash('sha256');for await(const chunk of fs.createReadStream(file))h.update(chunk);return h.digest('hex')}
async function validateJpegEnd(file,size){if(size<4)throw Error('Incomplete JPEG');const h=await fsp.open(file,'r');try{let b=Buffer.alloc(Math.min(65536,size));let r=await h.read(b,0,b.length,size-b.length);if(b.subarray(0,r.bytesRead).lastIndexOf(Buffer.from([255,217]))<0)throw Error('JPEG end marker missing');}finally{await h.close()}}
async function validateVideoHeader(file){const h=await fsp.open(file,'r');try{let b=Buffer.alloc(16);let r=await h.read(b,0,b.length,0);if(r.bytesRead<8||!['ftyp','moov','mdat','wide','free','skip'].includes(b.toString('ascii',4,8)))throw Error('Unsupported MP4/MOV container');}finally{await h.close()}}
async function jpegOrientation(file){const handle=await fsp.open(file,'r');try{const b=Buffer.alloc(131072);const {bytesRead:n}=await handle.read(b,0,b.length,0);if(n<4||b[0]!==255||b[1]!==216)throw Error('Not a JPEG');let p=2,rot=1,w=0,h=0;
 while(p+4<n){if(b[p++]!==255)break;while(p<n&&b[p]===255)p++;const m=b[p++];if(m===0xda||m===0xd9)break;const l=b.readUInt16BE(p);if(l<2||p+l>n)break;
 if([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf].includes(m)&&l>=7){h=b.readUInt16BE(p+3);w=b.readUInt16BE(p+5)}
 if(m===0xe1&&l>16&&b.toString('ascii',p+2,p+8)==='Exif\0\0'){try{const t=p+8,le=b.toString('ascii',t,t+2)==='II',u16=x=>le?b.readUInt16LE(x):b.readUInt16BE(x),u32=x=>le?b.readUInt32LE(x):b.readUInt32BE(x),f=t+u32(t+4),count=u16(f);for(let i=0;i<Math.min(count,300);i++){const e=f+2+i*12;if(u16(e)===0x112){rot=u16(e+8);break}}}catch{}}
 p+=l}
 if(rot>=5&&rot<=8)[w,h]=[h,w];return h>w?'portrait':'landscape';
 }finally{await handle.close()}}
function run(exe,args,timeout){return new Promise((resolve,reject)=>{const child=spawn(exe,args,{windowsHide:true,stdio:['ignore','ignore','pipe'],shell:false});let msg='',timed=false;const timer=setTimeout(()=>{timed=true;child.kill()},timeout);child.stderr.on('data',d=>{if(msg.length<2048)msg+=d.toString()});child.on('error',e=>{clearTimeout(timer);reject(e)});child.on('close',code=>{clearTimeout(timer);if(code===0&&!timed)resolve();else reject(Error('Preview failed: '+(timed?'timed out':msg.slice(0,300))))})})}
module.exports={MediaIndex,DEFAULTS,REAL_ID,parseFolder,validateSettings,isInside};
