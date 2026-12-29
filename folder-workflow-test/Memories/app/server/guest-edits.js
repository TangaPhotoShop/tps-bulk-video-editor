/* Shared browser/server image adjustment and crop calculations. No file access. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.TPSGuestEdits=api})(typeof globalThis==='object'?globalThis:this,function(){
'use strict';
const sizes={'original':null,'6x4':[6,4],'5x7':[5,7],'6x8':[6,8],'8x10':[8,10],'8x12':[8,12],'60x90':[60,90]};
const tones=['bright','contrast','warm','sat','shadows','highlights'];
const fields=[...tones,'rotation','crop'];
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
function defaults(){return {bright:0,contrast:0,warm:0,sat:0,shadows:0,highlights:0,rotation:0,crop:0,crops:{}}}
function normalize(input={},strict=false){
 const e=defaults();if(!input||typeof input!=='object'||Array.isArray(input))throw Error('Invalid photo adjustments');
 for(const k of fields){if(input[k]===undefined)continue;let v=input[k],min=['rotation','crop'].includes(k)?0:-100,max=k==='rotation'?270:k==='crop'?40:100;if(typeof v!=='number'||!Number.isFinite(v)||v<min||v>max||k==='rotation'&&v%90)throw Error('Invalid photo adjustment');e[k]=v}
 if(input.crops!==undefined){if(!input.crops||typeof input.crops!=='object'||Array.isArray(input.crops))throw Error('Invalid crop settings');for(const [k,c] of Object.entries(input.crops)){if(!Object.hasOwn(sizes,k)||!c||typeof c!=='object'||Array.isArray(c))throw Error('Invalid crop size');let q={};for(const f of ['zoom','x','y']){let v=c[f];if(typeof v!=='number'||!Number.isFinite(v)||v<(f==='zoom'?0:-100)||v>100)throw Error('Invalid crop position');q[f]=v}e.crops[k]=q}}
 return e
}
function cropSetting(e,key){return e.crops?.[key]||{zoom:key==='original'?e.crop||0:0,x:0,y:0}}
function sizeKey(s){let m=String(s||'').match(/^\s*(\d+)\s*[x×]\s*(\d+)\s*(?:″|"|cm)?\s*$/i);if(!m)return null;return Object.keys(sizes).find(k=>sizes[k]&&((sizes[k][0]===+m[1]&&sizes[k][1]===+m[2])||(sizes[k][1]===+m[1]&&sizes[k][0]===+m[2])))||null}
function gcd(a,b){while(b){let t=a%b;a=b;b=t}return a}
function cropRect(w,h,e,key='original'){
 if(!Number.isInteger(w)||!Number.isInteger(h)||w<2||h<2||!Object.hasOwn(sizes,key))throw Error('Invalid crop dimensions');
 const q=cropSetting(e,key),p=sizes[key];let rw=w,rh=h;
 if(p){rw=Math.max(...p);rh=Math.min(...p);if(h>w)[rw,rh]=[rh,rw]}
 const d=gcd(rw,rh);rw/=d;rh/=d;
 const ratio=rw/rh,scale=1+q.zoom/100;let cw=Math.min(w,h*ratio)/scale,ch=cw/ratio;
 if(p){const unit=Math.floor(Math.min(cw/rw,ch/rh)+1e-8);if(unit<1)throw Error('Image too small for requested print ratio');cw=unit*rw;ch=unit*rh}
 else {cw=Math.max(1,Math.floor(cw+1e-8));ch=Math.max(1,Math.floor(ch+1e-8))}
 return {x:Math.round((w-cw)*(q.x+100)/200),y:Math.round((h-ch)*(q.y+100)/200),w:cw,h:ch}
}
function hasTone(e){return tones.some(k=>e[k]!==0)}
function hasEdit(e){return hasTone(e)||e.rotation!==0||e.crop!==0||Object.values(e.crops).some(c=>c.zoom!==0||c.x!==0||c.y!==0)}
function needsRender(e,key){let c=cropSetting(e,key);return key!=='original'||hasTone(e)||e.rotation!==0||c.zoom!==0}
function tonePixels(data,stride,e){
 if(!hasTone(e))return data;
 const exp=2**(e.bright/100),contrast=1+e.contrast/100,sat=1+e.sat/100,warm=e.warm*0.22,sh=e.shadows/100,hi=e.highlights/100;
 for(let i=0;i<data.length;i+=stride){let r=data[i],g=data[i+1],b=data[i+2],l=(.2126*r+.7152*g+.0722*b)/255;
  let lift=64*(sh*(1-l)**2+hi*l*l)*4*l*(1-l);
  r=(r*exp-127.5)*contrast+127.5+lift+warm;g=(g*exp-127.5)*contrast+127.5+lift;b=(b*exp-127.5)*contrast+127.5+lift-warm;
  let y=.2126*r+.7152*g+.0722*b;
  data[i]=clamp(Math.round(y+(r-y)*sat),0,255);data[i+1]=clamp(Math.round(y+(g-y)*sat),0,255);data[i+2]=clamp(Math.round(y+(b-y)*sat),0,255)
 }
 return data
}
return {sizes,tones,defaults,normalize,cropSetting,sizeKey,cropRect,tonePixels,hasEdit,needsRender};
});
