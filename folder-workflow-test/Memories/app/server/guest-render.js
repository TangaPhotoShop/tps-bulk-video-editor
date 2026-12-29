'use strict';
// Render new, local production JPEGs. Source is never opened for writing.
const fs=require('node:fs/promises'),{spawn}=require('node:child_process'),E=require('./guest-edits');
const LIMIT=180*1024*1024;
function ff(exe,args,input=null,limit=LIMIT){
 return new Promise((resolve,reject)=>{
  if(!exe)return reject(Error('Photo renderer is not installed.'));
  const child=spawn(exe,['-hide_banner','-loglevel','error','-nostdin',...args],{windowsHide:true,stdio:[input?'pipe':'ignore','pipe','pipe']});
  let chunks=[],n=0,err='',failed=false;
  const fail=e=>{if(failed)return;failed=true;child.kill();clearTimeout(timer);reject(e)};
  const timer=setTimeout(()=>fail(Error('Photo render timed out. No completed order folder created.')),90000);
  child.on('error',fail);
  child.stdout.on('data',b=>{n+=b.length;if(n>limit)fail(Error('Photo exceeds safe rendering size.'));else chunks.push(b)});
  child.stderr.on('data',b=>{if(err.length<3000)err+=b.toString()});
  child.on('close',code=>{clearTimeout(timer);if(failed)return;if(code!==0)return reject(Error('Photo render failed: '+err.slice(0,300)));resolve(Buffer.concat(chunks,n))});
  if(input){child.stdin.on('error',()=>{});child.stdin.end(input)}
 })
}
function ppm(buf){
 const header=buf.subarray(0,128).toString('ascii'),m=header.match(/^P6\s+(\d+)\s+(\d+)\s+255\r?\n/);
 if(!m)throw Error('Unrecognised decoded photo');let w=+m[1],h=+m[2],pixels=buf.subarray(m[0].length);
 if(w<2||h<2||w*h>55e6||pixels.length!==w*h*3)throw Error('Invalid or oversized decoded photo');
 return {w,h,pixels}
}
async function render(exe,src,dest,edit,key='original'){
 const e=E.normalize(edit),rot=e.rotation===90?'transpose=clock':e.rotation===180?'hflip,vflip':e.rotation===270?'transpose=cclock':'null';
 const decoded=ppm(await ff(exe,['-threads','2','-filter_threads','1','-protocol_whitelist','file,pipe','-i',src,'-map','0:v:0','-vf',rot+',format=rgb24','-frames:v','1','-f','image2pipe','-vcodec','ppm','pipe:1']));
 let c=E.cropRect(decoded.w,decoded.h,e,key);
 E.tonePixels(decoded.pixels,3,e);
 const head=Buffer.from('P6\n'+c.w+' '+c.h+'\n255\n'),out=Buffer.allocUnsafe(head.length+c.w*c.h*3);head.copy(out);
 for(let y=0;y<c.h;y++){let start=((c.y+y)*decoded.w+c.x)*3;decoded.pixels.copy(out,head.length+y*c.w*3,start,start+c.w*3)}
 await ff(exe,['-n','-threads','2','-f','image2pipe','-vcodec','ppm','-i','pipe:0','-map_metadata','-1','-frames:v','1','-q:v','2','-pix_fmt','yuvj444p','-f','image2',dest],out,1024);
 const st=await fs.stat(dest);if(!st.isFile()||st.size<128)throw Error('Rendered JPEG not created');
 return {width:c.w,height:c.h}
}
module.exports={render,ppm};
