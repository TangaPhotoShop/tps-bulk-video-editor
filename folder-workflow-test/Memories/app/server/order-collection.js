'use strict';
const fs=require('node:fs'), fsp=require('node:fs/promises'),path=require('node:path'),crypto=require('node:crypto');
const E=require('./guest-edits'),{render}=require('./guest-render');
const hash=async file=>{const h=crypto.createHash('sha256');for await(const b of fs.createReadStream(file))h.update(b);return h.digest('hex')};
const inside=(a,b)=>{let r=path.relative(a,b);return r===''||(!path.isAbsolute(r)&&r!=='..'&&!r.startsWith('..'+path.sep))};
const overlaps=(a,b)=>inside(a,b)||inside(b,a);
const safeName=n=>typeof n==='string'&&n.length>0&&n.length<=180&&!/[\\/:*?"<>|\x00-\x1f]/.test(n)&&!/[. ]$/.test(n)&&! /^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)/i.test(n);
async function normalDirectory(dir){const st=await fsp.lstat(dir);if(!st.isDirectory()||st.isSymbolicLink())throw Error('Order destination must be an ordinary directory.');return await fsp.realpath(dir)}
async function collectOrder({mediaIndex,dataDir,orderRoot,folder,lines,manifest,portraitKeys=[],upsell=false}){
 if(!Array.isArray(lines)||!lines.length||!safeName(folder))throw Error('No order files to collect.');
 const records=new Map(),groups=new Map(),readyPrints=new Map(),readyProducts=new Map();
 for(const line of lines){
  if(line.fulfilment.startsWith('HOLD ·'))throw Error('Resolve held items before collecting.');
  const id=Number(line.id),r=mediaIndex.catalog.get(id);
  if(!r||!mediaIndex.active(r)||!safeName(line.filename)||path.basename(r.rel)!==line.filename)throw Error('An ordered original is unavailable. Refresh the media index before collecting.');
  if(r.meta.event==='Family Portraits'&&!portraitKeys.includes(mediaIndex.portraitKeyFor(id)))throw Error('Private media is not authorised.');
  const group=upsell?'ALL IDENTIFIED - STAFF ONLY - NOT FOR DELIVERY':line.fulfilment==='File delivery'?'DIGITAL DELIVERY':'PRINT AND PRODUCT ORIGINALS';
  const key=group+'/'+line.filename.toLowerCase();
  if(groups.has(key)&&groups.get(key).id!==id)throw Error('Duplicate original filenames. Resolve the collision before collecting.');
  const edit=E.normalize(line.edit||{}),photo=/\.jpe?g$/i.test(line.filename),size=E.sizeKey(line.size);
  const digital=!upsell&&group==='DIGITAL DELIVERY'&&photo&&E.needsRender(edit,'original');
  groups.set(key,{id,group,name:line.filename,edit,digital});records.set(id,r);
  if(!upsell&&photo&&group!=='DIGITAL DELIVERY'){
   if(size&&(line.product==='Photo print'||line.product?.startsWith('FREE · ')&&line.fulfilment.startsWith('Collect in-store'))){
    const k=id+'/'+size,old=readyPrints.get(k);readyPrints.set(k,{id,size,edit,name:line.filename,qty:(old?.qty||0)+Number(line.n||1)});
   }else if(E.needsRender(edit,'original'))readyProducts.set(id,{id,edit,name:line.filename});
  }
 }
 // Verify originals first. Never trust paths supplied by the browser.
 const originals=new Map();
 for(const [id,r] of records)originals.set(id,await mediaIndex.sourceFile(r));
 const local=path.join(dataDir,'order-collections');
 let root;
 if(orderRoot){root=await normalDirectory(orderRoot);if(overlaps(root,await fsp.realpath(dataDir))||overlaps(root,await fsp.realpath(mediaIndex.appRoot)))throw Error('Order destination overlaps application or database files.');}
 else {await fsp.mkdir(local,{recursive:true});root=await normalDirectory(local);if(path.relative(await fsp.realpath(dataDir),root)!=='order-collections')throw Error('Unsafe local order destination.');}
 for(const src of [mediaIndex.settings.photos,mediaIndex.settings.videos].filter(Boolean)){
  const real=await fsp.realpath(await mediaIndex.safeRoot(src));
  if(overlaps(root,real))throw Error('Order destination overlaps the original media source.');
 }
 const suffix=crypto.randomBytes(5).toString('hex'),final=path.join(root,folder+' - '+suffix),stage=await fsp.mkdtemp(path.join(root,'.collecting-'));
 try{
  for(const group of new Set([...groups.values()].map(x=>x.group)))await fsp.mkdir(path.join(stage,group));
  const checks=[];
  for(const x of groups.values()){
   const target=path.join(stage,x.group,x.name),r=records.get(x.id);
   if(x.digital){
    await render(mediaIndex.ffmpeg,originals.get(x.id),target,x.edit);
    checks.push(await hash(target)+'  '+x.group+'/'+x.name);
   }else{
    await fsp.copyFile(originals.get(x.id),target,fs.constants.COPYFILE_EXCL);
    const st=await fsp.stat(target);if(st.size!==r.size||await hash(target)!==r.meta.sha)throw Error('Copy checksum mismatch. No completed order folder created.');
    checks.push(r.meta.sha+'  '+x.group+'/'+x.name);
   }
  }
  const rendered=[];
  if(readyPrints.size)await fsp.mkdir(path.join(stage,'PRINT READY'));
  for(const x of readyPrints.values()){
   // Size-specific copies, including unadjusted prints; no product master is modified.
   const name=x.name.replace(/\.jpe?g$/i,'')+' - '+x.size+' - QTY '+x.qty+'.jpg';
   if(!safeName(name))throw Error('Print output filename too long.');
   const target=path.join(stage,'PRINT READY',name);
   const dim=await render(mediaIndex.ffmpeg,originals.get(x.id),target,x.edit,x.size);
   checks.push(await hash(target)+'  PRINT READY/'+name);rendered.push('PRINT READY/'+name+' ('+dim.width+' x '+dim.height+' pixels)');
  }
  if(readyProducts.size)await fsp.mkdir(path.join(stage,'PRODUCT EDITED COPIES'));
  for(const x of readyProducts.values()){
   const target=path.join(stage,'PRODUCT EDITED COPIES',x.name);
   await render(mediaIndex.ffmpeg,originals.get(x.id),target,x.edit);
   checks.push(await hash(target)+'  PRODUCT EDITED COPIES/'+x.name);rendered.push('PRODUCT EDITED COPIES/'+x.name+' (staff to prepare final product)');
  }
  if(rendered.length)manifest+='\r\n\r\nRENDERED OUTPUTS (do not print the reference originals):\r\n'+rendered.join('\r\n');
  // Detect changes to the original during copying as well.
  for(const r of records.values())await mediaIndex.sourceFile(r);
  await fsp.writeFile(path.join(stage,'ORDER WORKSHEET.txt'),manifest,{flag:'wx'});
  await fsp.writeFile(path.join(stage,'SHA256SUMS.txt'),checks.join('\r\n')+'\r\n',{flag:'wx'});
  await fsp.rename(stage,final);
  return {folder:final,files:groups.size,digital:[...groups.values()].filter(x=>x.group==='DIGITAL DELIVERY').length,production:upsell?0:[...groups.values()].filter(x=>x.group!=='DIGITAL DELIVERY').length,upsell,local:!orderRoot,printReady:readyPrints.size,editedProducts:readyProducts.size,editedDigital:[...groups.values()].filter(x=>x.digital).length};
 }catch(e){await fsp.rm(stage,{recursive:true,force:true}).catch(()=>{});throw e}
}
module.exports={collectOrder};
