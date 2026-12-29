'use strict';
// Only the isolated three-copy pilot can acquire write leases. Guest choices block replacement.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const key=p=>process.platform==='win32'?p.toLowerCase():p;
const real=p=>fs.realpathSync.native(p);
const delay=ms=>new Promise(r=>setTimeout(r,ms));
class ThreeCopyGuard{
 constructor({index,state,token,enabled}){this.index=index;this.state=state;this.token=token;this.enabled=enabled;this.leases=new Map();index.isReplacing=(root,event)=>this.locked(root,event);}
 root(){if(!this.enabled||!this.index.enabled||this.index.settings.allowManual)throw Error('Connect the three-copy Memories test with approved-only photos first.');return real(this.index.settings.photos);}
 marker(root,event){return path.join(root,event,'.TPS-REPLACING.json');}
 locked(root,event){return this.leases.has(event)||fs.existsSync(this.marker(root,event));}
 busy(){if(this.leases.size)return true;try{const root=this.root();return fs.readdirSync(root,{withFileTypes:true}).some(x=>x.isDirectory()&&fs.existsSync(this.marker(root,x.name)))}catch{return false}}
 authorized(req){let t=String(req.headers['x-tps-three-token']||'');return this.enabled&&/^[a-f0-9]{64}$/.test(t)&&crypto.timingSafeEqual(Buffer.from(t),Buffer.from(this.token));}
 async wait(){for(let n=0;n<500&&this.index.running;n++)await delay(20);if(this.index.running)throw Error('Memories is still scanning. Retry without changing files.');}
 async begin(body){
  const root=this.root(),event=body.event,names=body.names;
  if(typeof event!=='string'||!/^\d\d-[A-Z]{3}-\d{4}-[A-Z0-9-]+$/.test(event)||!Array.isArray(names)||names.length<1||names.length>9999||names.some(n=>typeof n!=='string'||path.basename(n)!==n||/[\\/:\x00-\x1f]/.test(n)||!/\.jpe?g$/i.test(n)))throw Error('Invalid replacement request');
  const folder=path.join(root,event);if(fs.lstatSync(folder).isSymbolicLink()||key(real(folder))!==key(folder))throw Error('Unsafe event folder');
  if(this.locked(root,event))throw Error('An interrupted replacement needs recovery first.');
  if(!/^[a-f0-9]{64}$/.test(body.lease||''))throw Error('Invalid lease');
  const token=body.lease,lease={event,names,token};
  // Serialize begin with guest API mutations. Hide the event before awaiting the scan.
  this.leases.set(event,lease);
  try{
   await this.wait();
   const ids=new Set([...this.index.catalog.values()].filter(r=>r.source_kind==='photo'&&key(real(r.root))===key(root)&&r.meta.folder===event&&names.includes(r.meta.filename)).map(r=>String(r.id)));
   for(const stay of Object.values(this.state().stays||{}))if(!stay.archivedAt&&!stay.cancelledAt){
    if(Object.keys(stay.choices||{}).some(id=>ids.has(String(id))))throw Error('A guest collection already uses a selected photo. Finish/archive that collection before replacing it. No files were changed.');
   }
   fs.writeFileSync(this.marker(root,event),JSON.stringify(lease),{flag:'wx',mode:0o600});return {lease:token};
  }catch(e){this.leases.delete(event);throw e}
 }
 async finish(body){
  const root=this.root();if(typeof body.event!=='string'||!/^\d\d-[A-Z]{3}-\d{4}-[A-Z0-9-]+$/.test(body.event))throw Error('Invalid event');
  const marker=this.marker(root,body.event);let lease=this.leases.get(body.event);
  if(!lease){if(!fs.existsSync(marker))return {complete:true};lease=JSON.parse(fs.readFileSync(marker,'utf8'));}
  if(!lease||lease.token!==body.lease)throw Error('Replacement lease mismatch');
  this.leases.set(body.event,lease);
  await this.wait();fs.unlinkSync(marker);
  try{
   // Lease still blocks guest writes/previews while the new publication is indexed.
   this.index.scanLease=body.event;
   if(!await this.index.scanNow())throw Error('Memories scan did not run');
   if(this.index.statuses.photo.status!=='Connected'||this.index.statuses.photo.unknown.some(x=>x.startsWith(body.event+' —')))throw Error('Memories could not verify the replacement');
   this.leases.delete(body.event);this.index.scanLease=null;this.index.warm();return {complete:true};
  }catch(e){this.index.scanLease=null;if(!fs.existsSync(marker))fs.writeFileSync(marker,JSON.stringify(lease),{flag:'wx',mode:0o600});throw e}
 }
}
module.exports={ThreeCopyGuard};
