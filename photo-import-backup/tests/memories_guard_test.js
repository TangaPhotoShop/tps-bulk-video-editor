'use strict';
// Real SQLite index and real JPEG bytes; a small in-memory guest record supplies references.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const root=process.argv[2],source=path.resolve(__dirname,'../memories_source/app/server');
const {MediaIndex}=require(path.join(source,'media-index')),{ThreeCopyGuard}=require(path.join(source,'three-copy-guard'));
const working=path.join(root,'Working'),event=fs.readdirSync(working).find(n=>/^29-DEC/.test(n)),folder=path.join(working,event),marker=path.join(folder,'TPS-PUBLISHED.json');
const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const names=fs.readdirSync(folder).filter(n=>n.endsWith('.JPG')).sort();
function publish(){let m=JSON.parse(fs.readFileSync(marker,'utf8'));m.files=names.slice(0,2).map(n=>({name:n,size:fs.statSync(path.join(folder,n)).size,sha256:sha(path.join(folder,n))}));fs.writeFileSync(marker,JSON.stringify(m));}
async function wait(index){while(index.running)await new Promise(r=>setTimeout(r,20));}
async function main(){
 fs.mkdirSync(path.join(root,'index-app'));fs.mkdirSync(path.join(root,'videos'));fs.mkdirSync(path.join(root,'index-data'));publish();
 const index=new MediaIndex({dataDir:path.join(root,'index-data'),appRoot:path.join(root,'index-app'),secret:'test',test:true});
 index.configure({photos:working,videos:path.join(root,'videos'),enabled:true,allowManual:false,days:366});await wait(index);
 const present=()=>[...index.catalog.values()].filter(r=>r.present&&r.source_kind==='photo');
 assert.equal(present().length,2,JSON.stringify(index.admin()));const first=present().find(r=>r.meta.filename===names[0]),second=present().find(r=>r.meta.filename===names[1]);
 const state={stays:{guest:{choices:{[first.id]:{identified:true}}}}};
 const guard=new ThreeCopyGuard({index,state:()=>state,token:'a'.repeat(64),enabled:true});
 assert.equal(guard.authorized({headers:{'x-tps-three-token':'bad'}}),false);assert.equal(guard.authorized({headers:{'x-tps-three-token':'a'.repeat(64)}}),true);
 await assert.rejects(()=>guard.begin({event,names:[names[0]],lease:'b'.repeat(64)}),/guest collection/i);assert.equal(guard.busy(),false);
 await guard.begin({event,names:[names[1]],lease:'c'.repeat(64)});assert.equal(guard.busy(),true);assert.equal(index.active(first),false);assert.ok(fs.existsSync(path.join(folder,'.TPS-REPLACING.json')));
 fs.copyFileSync(path.join(folder,names[2]),path.join(folder,names[1]));publish();await guard.finish({event,lease:'c'.repeat(64)});
 assert.equal(guard.busy(),false);assert.equal(present().length,2);assert.equal(present().find(r=>r.meta.filename===names[0]).id,first.id);assert.notEqual(present().find(r=>r.meta.filename===names[1]).id,second.id);assert.equal(index.active(index.catalog.get(first.id)),true);
 // Crash lock persists across a fresh guard instance; source stays hidden until recovery scan.
 await guard.begin({event,names:[names[1]],lease:'d'.repeat(64)});
 const afterRestart=new ThreeCopyGuard({index,state:()=>state,token:'a'.repeat(64),enabled:true});assert.equal(afterRestart.busy(),true);assert.equal(index.active(index.catalog.get(first.id)),false);await afterRestart.finish({event,lease:'d'.repeat(64)});assert.equal(afterRestart.busy(),false);
 let m=JSON.parse(fs.readFileSync(marker,'utf8'));m.files=[];fs.writeFileSync(marker,JSON.stringify(m));await index.scanNow();assert.equal(present().length,0);
 index.closed=true;if(index.warmTimer)clearTimeout(index.warmTimer);index.db.close();
 console.log('Real Memories index PASS: guest references block; lease hides sources; changed file gets new ID; unchanged guest photo keeps ID; crash lease recovery; empty approval hides originals.');
}
main().catch(e=>{console.error(e);process.exitCode=1});
