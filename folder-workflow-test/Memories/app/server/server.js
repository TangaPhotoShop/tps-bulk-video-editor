'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),crypto=require('node:crypto'),vm=require('node:vm'),http=require('node:http'),readline=require('node:readline/promises');
const {DatabaseSync}=require('node:sqlite');
const args=process.argv.slice(2),arg=(name,fallback)=>{let i=args.indexOf(name);return i>=0?args[i+1]:fallback};
const test=args.includes('--test'),isolatedTest=args.includes('--isolated-test'),lan=args.includes('--lan'),port=Number(arg('--port','8765'));
const controlToken=process.env.TPS_MEMORIES_CONTROL_TOKEN||'';delete process.env.TPS_MEMORIES_CONTROL_TOKEN;
const dir=path.resolve(arg('--data-dir',path.join(process.env.LOCALAPPDATA||os.homedir(),'TPS Memories Pilot','server-data')));
if(/^\\\\/.test(dir)||/^\/\/./.test(dir))throw Error('SQLite must be on the server local disk, not the NAS.');
if(!Number.isInteger(port)||port<1||port>65535)throw Error('Invalid port');
fs.mkdirSync(dir,{recursive:true,mode:0o700});
if(args.includes('--managed-log')){
 const log=path.join(dir,'server.log');
 if(fs.existsSync(log)){const st=fs.lstatSync(log);if(!st.isFile()||st.isSymbolicLink())throw Error('Unsafe log path');}
 const logger=(...v)=>{try{fs.appendFileSync(log,new Date().toISOString()+' '+v.map(x=>String(x)).join(' ')+'\n',{mode:0o600});}catch{}};
 console.log=logger;console.error=logger;console.warn=logger;
 process.on('uncaughtExceptionMonitor',e=>logger('Fatal:',e.message));
}

const lock=path.join(dir,'server.lock');
function acquire(){try{fs.writeFileSync(lock,String(process.pid),{flag:'wx',mode:0o600})}catch(e){if(e.code!=='EEXIST')throw e;let pid=Number(fs.readFileSync(lock,'utf8'));if(!Number.isSafeInteger(pid)||pid<1)throw Error('Inspect stale server.lock manually');try{process.kill(pid,0);throw Error('Another Memories server is running for this data folder')}catch(x){if(x.code!=='ESRCH')throw x}fs.unlinkSync(lock);fs.writeFileSync(lock,String(process.pid),{flag:'wx',mode:0o600})}}
acquire();
process.on('exit',()=>{try{if(fs.readFileSync(lock,'utf8')===String(process.pid))fs.unlinkSync(lock)}catch{}});
const db=new DatabaseSync(path.join(dir,'memories.sqlite'));
db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), document TEXT NOT NULL); CREATE TABLE IF NOT EXISTS secrets (name TEXT PRIMARY KEY, value TEXT NOT NULL)');
function secret(name){let row=db.prepare('SELECT value FROM secrets WHERE name=?').get(name);if(row)return row.value;let value=crypto.randomBytes(32).toString('hex');db.prepare('INSERT INTO secrets VALUES (?,?)').run(name,value);return value}
const pepper=secret('guest-pin'),key='TPS.SalesStudio.IsolatedOfflineDemo.032',store=new Map();
const {MediaIndex,DEFAULTS,validateSettings}=require('./media-index');
const mediaIndex=new MediaIndex({dataDir:dir,appRoot:path.join(__dirname,'..'),secret:secret('published-media-preview'),test});
const saved=db.prepare('SELECT document FROM state WHERE id=1').get();if(saved)store.set(key,saved.document);
function persist(){const json=JSON.stringify(engine.raw());db.prepare('INSERT INTO state VALUES (1,?) ON CONFLICT(id) DO UPDATE SET document=excluded.document').run(json)}
const node={innerHTML:'',textContent:'',style:{},classList:{add(){},remove(){},toggle(){}},querySelector(){return null},querySelectorAll(){return[]},setAttribute(){},addEventListener(){}};
const {collectOrder}=require('./order-collection');
const sandbox={TPSGuestEdits:require('./guest-edits'),collectLiveOrder:options=>collectOrder({...options,...(isolatedTest?{orderRoot:''}:{}),mediaIndex,dataDir:dir}),console,mediaDefaults:DEFAULTS,mediaStatus:()=>({...mediaIndex.publicState(),liveMediaRequired:!test}),mediaAdmin:()=>mediaIndex.admin(),mediaIds:()=>mediaIndex.ids(),mediaLookup:(id,a)=>mediaIndex.row(id,a),mediaPortraitKey:id=>mediaIndex.portraitKeyFor(id),mediaFilters:s=>mediaIndex.filters(s),mediaSettingsValidate:(b,n)=>validateSettings(b,n,test),Date,Intl,URLSearchParams,TextEncoder,TextDecoder,crypto:crypto.webcrypto,structuredClone,secureRandom:()=>crypto.randomBytes(24).toString('hex'),guestPinDigest:(name,pin)=>crypto.createHmac('sha256',pepper).update(String(name).toLowerCase().trim()+'\0'+String(pin)).digest('hex'),localStorage:{getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,String(v)),removeItem:k=>store.delete(k)},document:{querySelector:()=>node,querySelectorAll:()=>[],addEventListener(){},body:node,createElement:()=>node},window:{TPSLocale:{localize:x=>x,selector:()=>''},confirm:()=>true,addEventListener(){},removeEventListener(){}},setTimeout:()=>0,clearTimeout(){},setInterval:()=>0,clearInterval(){}};
vm.createContext(sandbox);vm.runInContext(fs.readFileSync(path.join(__dirname,'engine.js'),'utf8'),sandbox,{filename:'engine.js'});
const engine=sandbox.pilotEngine;
const {ThreeCopyGuard}=require('./three-copy-guard');
const threeGuard=new ThreeCopyGuard({index:mediaIndex,state:()=>engine.raw(),token:secret('three-copy'),enabled:test&&isolatedTest&&!lan});
const {FolderWorkflow}=require('./folder-workflow');
if(!test||!isolatedTest||lan||!process.env.TPS_FOLDER_TEST_ROOT)throw Error('Folder test requires an isolated local workspace.');
const folderWorkflow=new FolderWorkflow({root:process.env.TPS_FOLDER_TEST_ROOT,index:mediaIndex,guard:threeGuard,state:()=>engine.raw()});
const sessions=new Map(),attempts=new Map();
let queue=Promise.resolve();
function serial(fn){let run=queue.then(fn);queue=run.catch(()=>{});return run}
function json(res,status,value){res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(JSON.stringify(value))}
function readBody(req){return new Promise((resolve,reject)=>{let chunks=[],length=0;req.on('data',c=>{length+=c.length;if(length>512*1024){reject(Error('Request too large'));req.destroy()}else chunks.push(c)});req.on('end',()=>{try{resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')||'{}'))}catch{reject(Error('Invalid JSON'))}});req.on('error',reject)})}
function localControlAuthorized(req){const given=String(req.headers['x-tps-control']||'');const local=req.socket.remoteAddress==='127.0.0.1'||req.socket.remoteAddress==='::ffff:127.0.0.1'||req.socket.remoteAddress==='::1';return local&&/^[0-9a-f]{64}$/.test(controlToken)&&/^[0-9a-f]{64}$/.test(given)&&crypto.timingSafeEqual(Buffer.from(controlToken),Buffer.from(given))}
function csrf(req){return (!req.headers.origin||req.headers.origin==='http://'+req.headers.host)&&(!req.headers['sec-fetch-site']||['same-origin','none'].includes(req.headers['sec-fetch-site']))&&String(req.headers['content-type']||'').startsWith('application/json')}
function rate(k,limit,ms){let now=Date.now(),a=(attempts.get(k)||[]).filter(t=>now-t<ms);if(a.length>=limit)throw Object.assign(Error('Too many attempts. Please try again later.'),{code:'RATE'});a.push(now);attempts.set(k,a)}
const html=fs.readFileSync(path.join(__dirname,'..','web','index.html'));
const safeRead=new Set(['health','snapshot','start','resume','staff-login','staff-lock','staff-open','staff-back','staff-employee-save','staff-employee-delete','staff-record-action','staff-gift-settings','staff-event-settings','staff-offer-settings','staff-print-audit','staff-network-settings','staff-media-status','staff-media-settings','staff-media-scan','staff-portrait-list','staff-three-token','staff-folder-status','staff-folder-begin','staff-folder-refresh']);
const server=http.createServer(async(req,res)=>{
 try{
 let u=new URL(req.url,'http://local');
 if(req.method==='GET'&&u.pathname==='/'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self'; font-src 'self' data:; frame-ancestors 'none'; object-src 'none'"});return res.end(html)}
 if(req.method==='GET'&&u.pathname==='/local-control/status'){if(!localControlAuthorized(req))return json(res,403,{error:'Not authorised'});return json(res,200,{version:'0.8.8',lan,pid:process.pid});}
 if(req.method==='POST'&&u.pathname==='/local-control/stop'){if(!localControlAuthorized(req))return json(res,403,{error:'Not authorised'});req.resume();const reply=JSON.stringify({stopping:true});res.writeHead(200,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Connection':'close','Content-Length':Buffer.byteLength(reply)});res.once('finish',()=>setTimeout(stop,250));res.end(reply);return;}
 if(req.method==='GET'&&u.pathname==='/guest-edits.js'){res.writeHead(200,{'Content-Type':'application/javascript; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});return res.end(fs.readFileSync(path.join(__dirname,'guest-edits.js')))}
 if(req.method==='GET'&&u.pathname==='/folder-test'){const b=fs.readFileSync(path.join(__dirname,'..','web','folder-test.html'));res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; object-src 'none'"});return res.end(b)}
 if(req.method==='GET'&&u.pathname==='/health')return json(res,200,{service:'TPS Memories Pilot',version:'0.8.8-folder-test.1',folderTest:true,threeCopy:test&&isolatedTest&&!lan,wizardIsolated:test&&isolatedTest&&!lan,protocol:'tps-memories-pilot-v1',sample:!mediaIndex.enabled});
 if(req.method==='GET'&&u.pathname==='/favicon.ico'){const icon=fs.readFileSync(path.join(__dirname,'..','web','favicon.ico'));res.writeHead(200,{'Content-Type':'image/x-icon','Cache-Control':'public, max-age=3600'});return res.end(icon)}
 if(req.method==='GET'&&u.pathname==='/app-icon.png'){const icon=fs.readFileSync(path.join(__dirname,'..','web','app-icon.png'));res.writeHead(200,{'Content-Type':'image/png','Cache-Control':'public, max-age=3600'});return res.end(icon)}
 if((req.method==='GET'||req.method==='HEAD')&&/^\/media-preview\/\d+\/[a-f0-9]{64}\/(thumb|large|video)$/.test(u.pathname)){
  const [, ,id,signature,kind]=u.pathname.split('/'),cookie=String(req.headers.cookie||'').match(/(?:^|;\s*)tpsMemoriesSession=([a-f0-9]{64})(?:;|$)/),ctx=cookie&&sessions.get(cookie[1]);
  const state=engine.raw(),staffValid=!ctx?.identity||state.employeeRegistry?.people?.some(p=>p.id===ctx.identity.id&&p.revision===ctx.identity.revision&&p.active&&!p.deletedAt&&p.pinHash);
  const record=ctx&&staffValid&&Date.now()-ctx.last<(ctx.identity?30:120)*60000&&state.stays[ctx.record],row=mediaIndex.row(id,false);
  if(!record||record.archivedAt||record.cancelledAt||record.mediaMode!=='published'||!row||row.date<record.arrival||row.date>record.departure){res.writeHead(404);return res.end()}
  const pk=mediaIndex.portraitKeyFor(id),authorized=!!pk&&record.portraitKeys?.includes(pk);
  return await mediaIndex.serve(req,res,id,signature,kind,authorized);
 }
 if(req.method==='GET'&&u.pathname==='/workstation-config')return json(res,200,{updateRoot:engine.raw().networkSettings?.updateRoot||''});
 if(req.method!=='POST'||!csrf(req))return json(res,403,{error:'Not allowed'});
 let ip=req.socket.remoteAddress;
 let body=await readBody(req);
 if(u.pathname.startsWith('/local-folder/')){
  if(!localControlAuthorized(req))return json(res,403,{error:'Not authorised'});
  return await serial(async()=>{const op=u.pathname.slice('/local-folder/'.length);if(op==='status')return json(res,200,await folderWorkflow.status());if(op==='begin')return json(res,200,await folderWorkflow.begin(body.event));if(op==='refresh')return json(res,200,await folderWorkflow.refresh(body.event));return json(res,404,{error:'Unknown test action'})});
 }
 if(u.pathname.startsWith('/local-three/')){if(!threeGuard.authorized(req))return json(res,403,{error:'Not authorised'});return await serial(async()=>{const action=u.pathname.slice('/local-three/'.length);if(action==='begin')return json(res,200,await threeGuard.begin(body));if(action==='finish'||action==='abort')return json(res,200,await threeGuard.finish(body));return json(res,404,{error:'Not found'})});}
 if(u.pathname==='/api/session'){rate('session:'+ip,90,60000);if(sessions.size>=1000)throw Error('Too many sessions');let id=crypto.randomBytes(32).toString('hex');sessions.set(id,{record:'',identity:null,returnRecord:'',last:Date.now()});res.setHeader('Set-Cookie','tpsMemoriesSession='+id+'; Path=/; HttpOnly; SameSite=Strict');return json(res,200,{session:id})}
 if(u.pathname!=='/api')return json(res,404,{error:'Not found'});
 let id=req.headers['x-tps-session'],ctx=sessions.get(id);if(!ctx||Date.now()-ctx.last>(ctx.identity?30:120)*60000){sessions.delete(id);return json(res,401,{code:'SESSION',error:'Session expired. Please sign in again.'})}
 if(typeof body.path!=='string'||!body.body||typeof body.body!=='object')throw Error('Invalid API request');
 let op=body.path.split('?')[0];
 if(['resume','staff-login','lastorder-override'].includes(op))rate('auth:'+ip,15,60000);
 await serial(async()=>{
  let previous=JSON.parse(JSON.stringify(engine.raw())),old={...ctx};
  try{
   if(Date.now()-120*60000>ctx.last)throw Object.assign(Error('Session expired'),{code:'SESSION'});
   if(op==='leave'&&body.recordId!==ctx.record)return json(res,200,{result:{},snapshot:engine.snapshot(ctx)});
   if(op==='start'&&!test&&!mediaIndex.enabled)throw Error('The real photo library is not connected. Please ask a staff member to enable Published media.');
   if(!safeRead.has(op)&&body.recordId!==ctx.record)throw Object.assign(Error('Collection changed. Reopen it.'),{code:'CONFLICT'});
   if(!['health','snapshot','media','state'].includes(op)&&!(op==='staff-media-status'&&body.body.background===true))ctx.last=Date.now();
   if(threeGuard.busy()&&(op==='staff-media-settings'||(!safeRead.has(op)&&!['media','state'].includes(op))))throw Error('Photographs are being safely updated. Please try again shortly.');
   if(op.startsWith('staff-folder-')){
    await engine.dispatch(ctx,'staff-media-status',{},body.version);
    let value;if(op==='staff-folder-status')value=await folderWorkflow.status();else if(op==='staff-folder-begin')value=await folderWorkflow.begin(body.body.event);else if(op==='staff-folder-refresh')value=await folderWorkflow.refresh(body.body.event);else throw Error('Unknown folder action');
    return json(res,200,{result:value});
   }
   if(op==='staff-media-settings')throw Error('Folder test uses only its dedicated test workspace.');
   if(op==='staff-three-token'){await engine.dispatch(ctx,'staff-media-status',{},body.version);if(!threeGuard.enabled)throw Error('Test only');return json(res,200,{result:{token:threeGuard.token}});}
   let result=await engine.dispatch(ctx,body.path,body.body,body.version);
   if(op==='resume'&&!test&&result.result?.stay?.mediaMode!=='published')throw Error('That is a sample collection, not a real guest collection. Start a new collection to find your photographs.');
   let current=engine.raw();if(JSON.stringify(current)!==JSON.stringify(previous))persist();
   if(op==='staff-media-settings'){mediaIndex.configure(current.mediaSettings||DEFAULTS);result.snapshot=engine.snapshot(ctx)}
   if(op==='staff-media-scan'){const requested=mediaIndex.requestScan();result.result={requested,reason:requested?'started':mediaIndex.enabled?'already-scanning':'disabled',status:mediaIndex.admin()};result.snapshot=engine.snapshot(ctx)}
   return json(res,200,result);
  }catch(e){engine.setRaw(previous);Object.assign(ctx,old);if(e.code==='SESSION')sessions.delete(id);let status=e.code==='SESSION'?401:e.code==='CONFLICT'?409:e.code==='RATE'?429:400;return json(res,status,{error:String(e.message||'Operation failed'),code:e.code||'INVALID',snapshot:e.code==='SESSION'?undefined:engine.snapshot(ctx)})}
 });
 }catch(e){if(!res.headersSent&&!res.destroyed)json(res,e.code==='RATE'?429:400,{error:String(e.message||'Request failed'),code:e.code||'INVALID'})}
});
server.requestTimeout=15000;server.headersTimeout=10000;
const cleanup=setInterval(()=>{let now=Date.now();for(let [k,s] of sessions)if(now-s.last>(s.identity?30:120)*60000)sessions.delete(k);for(let [k,a] of attempts)if(!a.some(t=>now-t<60000))attempts.delete(k)},60000);cleanup.unref();
async function main(){if(!engine.hasSetup()){let pin;if(test)pin=process.env.TPS_MEMORIES_TEST_PIN;else if(process.env.TPS_MEMORIES_INITIAL_PIN){pin=process.env.TPS_MEMORIES_INITIAL_PIN;delete process.env.TPS_MEMORIES_INITIAL_PIN;}else{let rl=readline.createInterface({input:process.stdin,output:process.stdout});pin=await rl.question('Enter the dedicated Memories administrator PIN (4 digits): ');rl.close()}await engine.initialize(pin);persist()}else if(!saved)persist();const configured=folderWorkflow.settings();engine.raw().mediaSettings=configured;persist();mediaIndex.configure(configured);const timer=setInterval(()=>mediaIndex.requestScan(),15000);timer.unref();server.listen(port,lan?'0.0.0.0':'127.0.0.1',()=>{console.log('TPS Memories Pilot running: http://localhost:'+port);if(lan)for(const arr of Object.values(os.networkInterfaces()))for(const x of arr||[])if(x.family==='IPv4'&&!x.internal)console.log('LAN: http://'+x.address+':'+port);console.log('Database: '+dir+' (local disk only). Original media is read-only. Staff collection writes verified copies to a separate order destination.')})}
let stopping=false;
function stop(){if(stopping)return;stopping=true;server.close(()=>{db.close();process.exit(0)});server.closeIdleConnections();}
process.on('SIGINT',stop);process.on('SIGTERM',stop);main().catch(e=>{console.error(e);process.exitCode=1});
