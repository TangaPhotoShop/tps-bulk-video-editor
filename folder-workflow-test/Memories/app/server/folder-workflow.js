'use strict';
const fs=require('node:fs'),p=fs.promises,path=require('node:path'),crypto=require('node:crypto');
const digest=b=>crypto.createHash('sha256').update(b).digest('hex');
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const same=(a,b)=>(process.platform==='win32'?a.toLowerCase():a)===(process.platform==='win32'?b.toLowerCase():b);
async function decode(file,index){
 const {spawn}=require('node:child_process');const output=path.join(index.cache,'verify-'+crypto.randomBytes(8).toString('hex')+'.jpg');
 const exe=process.platform==='win32'?index.photoExe:'/usr/bin/ffmpeg';
 const args=process.platform==='win32'?[file,output,'480']:['-nostdin','-v','error','-xerror','-i',file,'-f','null','-'];
 try{await new Promise((resolve,reject)=>{let text='';const c=spawn(exe,args,{windowsHide:true,stdio:['ignore','ignore','pipe']});const timer=setTimeout(()=>{c.kill();reject(Error('JPEG decode timed out'))},30000);c.stderr.on('data',b=>{text+=b.toString().slice(0,300)});c.on('error',e=>{clearTimeout(timer);reject(e)});c.on('close',code=>{clearTimeout(timer);if(code===0)resolve();else reject(Error('JPEG could not be decoded: '+path.basename(file)))})});}finally{if(fs.existsSync(output))fs.unlinkSync(output)}
}
async function hash(file){const h=crypto.createHash('sha256');for await(const b of fs.createReadStream(file))h.update(b);return h.digest('hex')}
function atomic(file,obj){const temp=file+'.'+crypto.randomBytes(6).toString('hex')+'.tmp';try{fs.writeFileSync(temp,JSON.stringify(obj),{flag:'wx',mode:0o600});fs.renameSync(temp,file)}finally{if(fs.existsSync(temp))fs.unlinkSync(temp)}}
class FolderWorkflow{
 constructor({root,index,guard,state}){
  this.root=path.resolve(root);this.index=index;this.guard=guard;this.state=state;
  const owner=JSON.parse(fs.readFileSync(path.join(this.root,'.TPS-FOLDER-TEST.json'),'utf8'));
  if(owner.schema!=='TPS-FOLDER-WORKFLOW-TEST-1'||path.basename(this.root)!=='TPS_FOLDER_WORKFLOW_TEST_1')throw Error('Not a folder-workflow test workspace');
  for(const dir of [this.root,...['Originals','Memories','Empty Videos'].map(n=>path.join(this.root,n))]){
   if(fs.lstatSync(dir).isSymbolicLink()||!same(fs.realpathSync.native(dir),dir))throw Error('Test directories cannot be links');
  }
 }
 settings(){return {photos:path.join(this.root,'Memories'),videos:path.join(this.root,'Empty Videos'),enabled:true,days:31,allowManual:false}}
 event(name){
  if(typeof name!=='string'||!/^\d{2}-[A-Z]{3}-\d{4}-[A-Z0-9-]+$/.test(name))throw Error('Invalid event');
  const original=path.join(this.root,'Originals',name),working=path.join(this.root,'Memories',name);
  for(const d of [original,working])if(fs.lstatSync(d).isSymbolicLink()||!same(fs.realpathSync.native(d),d))throw Error('Unsafe event folder');
  const m=JSON.parse(fs.readFileSync(path.join(original,'TPS-IMPORT-MANIFEST.json'),'utf8'));
  if(m.workflow!=='folder-test-1'||m.folder_name!==name||!same(path.resolve(m.backups.backup1.path),original)||!same(path.resolve(m.backups.backup2.path),working))throw Error('Event does not belong to this test');
  if(!Array.isArray(m.selected_files)||m.selected_files.length<1||m.selected_files.length>9999)throw Error('Invalid event files');
  const seen=new Set();for(const x of m.selected_files){if(typeof x.renamed!=='string'||path.basename(x.renamed)!==x.renamed||/[\\/:\x00-\x1f]/.test(x.renamed)||!/\.jpe?g$/i.test(x.renamed)||seen.has(x.renamed.toLowerCase())||!/^[a-f0-9]{64}$/.test(x.sha256))throw Error('Invalid import filename');seen.add(x.renamed.toLowerCase())}
  return {name,original,working,m};
 }
 async verifiedFile(dir,name){
  const file=path.join(dir,name),s=await p.lstat(file),real=await p.realpath(file);
  if(!s.isFile()||s.isSymbolicLink()||!same(real,file)||s.size<4)throw Error('Missing or unsafe photo: '+name);
  const signature=x=>[x.size,x.mtimeMs,x.ctimeMs].join(':');
  const sha256=await hash(file);const after=await p.lstat(file);
  if(signature(s)!==signature(after))throw Error('Export still changing: '+name);
  return {name,size:s.size,sha256,signature:signature(s)};
 }
 async files(e,complete=false){
  const expected=e.m.selected_files.map(x=>x.renamed).sort();
  const actual=(await p.readdir(e.working)).filter(n=>/\.jpe?g$/i.test(n)).sort();
  if(JSON.stringify(expected)!==JSON.stringify(actual))throw Error('Photo names/count changed. Export using the exact original filenames, without suffixes or subfolders.');
  const rows=[];
  for(const x of e.m.selected_files){
   const original=await this.verifiedFile(e.original,x.renamed);
   if(original.sha256!==x.sha256||original.size!==x.size)throw Error('Protected original changed: '+x.renamed);
   const row=await this.verifiedFile(e.working,x.renamed);
   if(complete){const h=await p.open(path.join(e.working,x.renamed),'r');try{
    const head=Buffer.alloc(2),tail=Buffer.alloc(Math.min(65536,row.size));await h.read(head,0,2,0);await h.read(tail,0,tail.length,row.size-tail.length);
    if(head[0]!==255||head[1]!==216||tail.lastIndexOf(Buffer.from([255,217]))<0)throw Error('Incomplete JPEG: '+x.renamed);
   }finally{await h.close()}await decode(path.join(e.working,x.renamed),this.index);const stable=await this.verifiedFile(e.working,x.renamed);if(stable.signature!==row.signature||stable.sha256!==row.sha256)throw Error('Export changed while decoding: '+x.renamed);}
   rows.push(row);
  }
  return rows;
 }
 async status(){
  const out=[];
  for(const name of fs.readdirSync(path.join(this.root,'Originals'))){
   if(!/^\d{2}-[A-Z]{3}-\d{4}-[A-Z0-9-]+$/.test(name))continue;
   try{const e=this.event(name),marker=JSON.parse(fs.readFileSync(path.join(e.working,'TPS-PUBLISHED.json'),'utf8'));
    const rows=await this.files(e),old=new Map(marker.files.map(x=>[x.name,x]));
    const changed=rows.filter(x=>old.get(x.name)?.sha256!==x.sha256||old.get(x.name)?.size!==x.size).length;
    out.push({event:name,photos:rows.length,changed,editing:fs.existsSync(this.guard.marker(path.join(this.root,'Memories'),name)),updatedAt:marker.publishedAt||'',revision:marker.revision||1});
   }catch(err){out.push({event:name,error:err.message,changed:null})}
  }
  return {test:true,version:'1.4.2-folder-test.1',events:out,originals:path.join(this.root,'Originals'),memories:path.join(this.root,'Memories')};
 }
 async begin(name){
  const e=this.event(name),root=path.join(this.root,'Memories'),marker=this.guard.marker(root,name);
  await this.files(e);
  if(fs.existsSync(marker))return {editing:true,event:name};
  await this.guard.begin({event:name,names:e.m.selected_files.map(x=>x.renamed),lease:crypto.randomBytes(32).toString('hex')});
  return {editing:true,event:name,originals:e.original,memories:e.working};
 }
 async refresh(name){
  const e=this.event(name),root=path.join(this.root,'Memories');
  await this.begin(name); // Includes guest-reference guard before publication.
  const marker=this.guard.marker(root,name),lease=JSON.parse(fs.readFileSync(marker,'utf8'));
  const rows=await this.files(e,true);await delay(350);const again=await this.files(e,true);
  if(JSON.stringify(rows)!==JSON.stringify(again))throw Error('Exports are still changing. Wait for Lightroom to finish and click Refresh photos again.');
  // Confirm guest references again, including older/archived orders, on crash recovery.
  const ids=new Set([...this.index.catalog.values()].filter(r=>r.source_kind==='photo'&&same(r.root,root)&&r.meta.folder===name).map(r=>String(r.id)));
  for(const s of Object.values(this.state().stays||{}))if(!s.cancelledAt&&Object.keys(s.choices||{}).some(id=>ids.has(String(id))))throw Error('A guest collection uses this event. No refreshed version was published.');
  const file=path.join(e.working,'TPS-PUBLISHED.json'),old=JSON.parse(fs.readFileSync(file,'utf8'));
  const count=rows.filter(x=>old.files.find(y=>y.name===x.name)?.sha256!==x.sha256).length;
  atomic(file,{...old,folderWorkflow:true,revision:(old.revision||1)+1,publishedAt:new Date().toISOString(),files:rows.map(({name,size,sha256})=>({name,size,sha256}))});
  await this.guard.finish({event:name,lease:lease.token});
  // Keep small preview caches bounded; no previous full-size photo copies are retained.
  for(const r of this.index.catalog.values())if(r.meta.folder===name&&r.present){
   for(const f of fs.readdirSync(this.index.cache))if(f.startsWith(r.id+'-')&&!f.startsWith(r.id+'-'+r.meta.sha+'-'))try{fs.unlinkSync(path.join(this.index.cache,f))}catch{}
  }
  return {complete:true,event:name,changed:count,photos:rows.length};
 }
}
module.exports={FolderWorkflow};
