'use strict';
const fs=require('node:fs');
const [oldFile,template,output]=process.argv.slice(2);
if(!oldFile||!template||!output)throw Error('Missing source or destination.');
const base=fs.readFileSync(oldFile,'utf8').split(/\r?\n/),src=fs.readFileSync(template,'utf8');
function unique(label,filter){const a=base.filter(filter);if(a.length!==1)throw Error('Cannot safely locate '+label+' in the existing installed UI: '+a.length+' matches. Stop and ask for an updated package.');return a[0]}
const font=unique('embedded font',l=>l.includes('@font-face')&&l.includes('TPS Memories Elegance')&&l.includes('base64'));
const dict=unique('language dictionaries',l=>/^\s*(?:const|let|var)\s+dictionaries\s*=/.test(l));
const assets=unique('demo and product assets',l=>/^\s*(?:const|let|var)\s+offlineAssets\s*=/.test(l));
const idx=base.findIndex(l=>l.includes('function kioskAttract(){'));
if(idx<0)throw Error('Welcome screen assets could not be found.');
const welcome=base.slice(idx+1,idx+9).find(l=>l.includes('return')&&l.includes('kioskstart'));
if(!welcome||!welcome.includes('kioskstart'))throw Error('Cannot safely locate the existing welcome screen.');
const lines={'670':font,'743':dict,'1259':welcome,'3056':assets};
let count=0;const next=src.replace(/<!-- MEDIA ASSET OMITTED FROM LOCAL TEST COPY (\d+) -->/g,(_,n)=>{if(!lines[n])throw Error('Unknown missing asset');count++;return lines[n]});
if(count!==4)throw Error('Unexpected template asset markers.');
fs.writeFileSync(output,next,{flag:'wx',encoding:'utf8'});
