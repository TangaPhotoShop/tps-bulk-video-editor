'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),{spawn,execFileSync}=require('node:child_process'),readline=require('node:readline/promises'),net=require('node:net');
const base=path.resolve(process.argv[2]||'.'),root=__dirname;
const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
function trustedFile(rel,manifest){
 const p=path.join(base,...rel.split('/')),s=fs.lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||!manifest[rel]||sha(p)!==String(manifest[rel]).toLowerCase())throw Error('Installed file failed integrity check: '+rel);
 return p
}
async function main(){
 if(process.platform!=='win32')throw Error('This launcher is for Windows only.');
 if(process.version!=='v24.24.0')throw Error('Unexpected Node version.');
 const manifest=JSON.parse(fs.readFileSync(path.join(base,'payload-sha256.json'),'utf8').replace(/^\uFEFF/,''));
 const paths=['runtime/node.exe','app/web/index.html','app/web/favicon.ico','app/web/app-icon.png','app/tools/PhotoPreview.exe','app/tools/ffmpeg.exe','app/tools/watermark.png'];
 const verified=Object.fromEntries(paths.map(p=>[p,trustedFile(p,manifest)]));
 // Only a disposable test location under the current user's local profile.
 const container=path.join(process.env.LOCALAPPDATA,'TPS Memories Three Copy TEST');
 fs.mkdirSync(container,{recursive:true});if(fs.lstatSync(container).isSymbolicLink())throw Error('Unsafe test directory.');
 const run=fs.mkdtempSync(path.join(container,'run-')),app=path.join(run,'app'),data=path.join(container,'test-data');
 fs.mkdirSync(data,{recursive:true});if(fs.lstatSync(data).isSymbolicLink())throw Error('Unsafe test database location.');
 fs.cpSync(path.join(root,'app'),app,{recursive:true,errorOnExist:true,force:false});
 execFileSync(process.execPath,[path.join(root,'restore-ui-assets.js'),verified['app/web/index.html'],path.join(app,'web','index.template.html'),path.join(app,'web','index.html')],{stdio:'inherit'});
 for(const rel of paths.filter(x=>x.startsWith('app/')&&x!=='app/web/index.html')){const target=path.join(run,...rel.split('/'));fs.mkdirSync(path.dirname(target),{recursive:true});fs.copyFileSync(verified[rel],target,fs.constants.COPYFILE_EXCL);}
 // Isolated loopback test; no live database, no production installation changes.
 const port=8878;
 await new Promise((resolve,reject)=>{let check=net.createServer();check.once('error',()=>reject(Error('Test port already in use. Close the other test, never stop the live server.')));check.listen(port,'127.0.0.1',()=>check.close(resolve))});
 const env={...process.env};delete env.TPS_MEMORIES_INITIAL_PIN;delete env.TPS_MEMORIES_CONTROL_TOKEN;
 if(!fs.existsSync(path.join(data,'memories.sqlite'))){
  let rl=readline.createInterface({input:process.stdin,output:process.stdout}),pin=await rl.question('Create a NEW four-digit test administrator PIN (not a real staff PIN): ');rl.close();
  if(!/^\d{4}$/.test(pin))throw Error('Enter exactly four digits.');env.TPS_MEMORIES_TEST_PIN=pin;
 }
 const child=spawn(process.execPath,[path.join(app,'server','server.js'),'--test','--isolated-test','--port',String(port),'--data-dir',data],{stdio:'inherit',env,windowsHide:false});
 let stopped=false;child.on('exit',code=>{stopped=true;process.exitCode=code||0});child.on('error',e=>{console.error(e);stopped=true;process.exitCode=1});
 process.on('SIGINT',()=>{if(!stopped)child.kill()});
 const url='http://127.0.0.1:'+port;
 for(let i=0;i<100&&!stopped;i++){try{const r=await fetch(url+'/health');if(r.ok&&(await r.json()).version==='0.8.8'){console.log('TEST ONLY: '+url);console.log('Test data: '+data);console.log('Keep this window open. Close with Ctrl+C.');spawn('cmd.exe',['/d','/c','start','',''+url],{stdio:'ignore',windowsHide:true}).unref();return}}catch{}await new Promise(r=>setTimeout(r,200))}
 if(!stopped)child.kill();throw Error('Isolated test server did not start.');
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
