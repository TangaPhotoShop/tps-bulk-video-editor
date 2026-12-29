(function () {
'use strict';
const $=s=>document.querySelector(s), app=$('#app'), modal=$('#modal');
const ev=['ATV Quad Bikes','Desert Safari','Dolphin Feeding','Sunset Photos','Family Portraits','Whale Watching','Action Camera Hire','Other'], assets=['atv','desert','dolphin','walk','family','dolphin','atv','family'];
const steps=['Find your memories','More activities?','Choose a package','Choose your photos','Included prints','Wall art & gifts','Wall art & gifts','Review & complete','Review & complete','Free gift'];
const packs=[[1,40],[4,80],[6,120],[8,140],[20,250]], products={'24 × 16 framed print':240,'30 × 20 framed print':330,'36 × 24 framed print':395,'45 × 30 framed print':495,'Trio collection':695,'Photo keyring':15,'Coffee mug':30,'Photo block · 8×12″':60};
const giftCatalogue={
  'Photo keyring':{type:'keyring',description:'Carry a little piece of your island adventure wherever you go.',fulfilment:'Collect in-store',leadTime:'Approx. 15 minutes',shipping:0},
  'Coffee mug':{type:'mug',description:'Start every morning with a favourite island memory on your own photo mug.',fulfilment:'Delivery only',leadTime:'Approx. 2 weeks',shipping:20},
  'Photo block · 8×12″':{type:'block',description:'A frameless Fujifilm photo block, ready to hang on your wall.',fulfilment:'Collect in-store',leadTime:'Approx. 20 minutes',shipping:0}
};
function giftInfo(p){return giftCatalogue[p.name]||null}
function giftShipping(s=stay){return (s?.products||[]).some(p=>giftInfo(p)?.shipping>0&&mediaAllowed(s,offlineMedia(p.mediaId)))?giftCatalogue['Coffee mug'].shipping:0}
function giftDeliveryLine(){let fee=giftShipping();return fee?`<div class="lineitem gift-delivery-line"><span>Coffee mug delivery</span><b data-no-i18n>${money(fee)}</b></div>`:''}
function giftOrderNote(p){let g=giftInfo(p);return g?`<div class="small muted gift-order-note"><span>${g.fulfilment}</span> · <span>${g.leadTime}</span></div>`:''}
let token='',stay=null,stats={},rows=[],page=0,total=0,event='',date='',session='',photographer='',rating=0,sort='',stage=0,focus=false,busy=false,hero=null,roomSize='36 × 24 framed print',frame='black',matboard='white',compare=[],cmpN=2,filterScope='identified',today='',notice='',staff=false;
let mediaKind='',viewerId=null,finderScroll=0,thumbSize=175,displayAdmin=false,finderScope='library',restoredCollection=false;
let staffSession=false,staffReturnToken='',deskFilter='all',deskQuery='',staffIdentity=null,deskMode='orders',employeeQuery='',activityFilter='';
let viewerMode=3,bulkIds=new Set(),bulkAnchor=null,refineMulti=false;try{viewerMode=localStorage.getItem('TPS.Memories.IdentifyViewMode')==='1'?1:3}catch(e){}
const portraitEvent='Family Portraits', whaleEvent='Whale Watching', hireEvent='Action Camera Hire';
const eventSchedule={'ATV Quad Bikes':['0900','1000','1100','1200','1300','1400','1500','1600','1700'],'Desert Safari':['0915','1100','1330','1500'],'Dolphin Feeding':['EVENING'],'Sunset Photos':['1700'],'Family Portraits':[],'Whale Watching':['1200'],'Action Camera Hire':[],'Other':['1100','1300','1500']};
const shortEvent={'ATV Quad Bikes':'ATV','Desert Safari':'Desert Safari','Dolphin Feeding':'Dolphin Feeding','Sunset Photos':'Sunset','Family Portraits':'🔒 Family Portraits','Whale Watching':'Whale Watching','Action Camera Hire':'🔒 Camera Hire','Other':'Other'};
const displayDefaults=Object.fromEntries(ev.map(e=>[e,e!==whaleEvent]));
const displayKey='TPS.Memories.EventDisplay.035';let eventDisplay={...displayDefaults};try{let saved=JSON.parse(localStorage.getItem(displayKey)||'{}');for(let e of ev)if(typeof saved[e]==='boolean')eventDisplay[e]=saved[e]}catch(e){}
const visibleEvents=()=>ev.filter(e=>eventDisplay[e]);
function saveDisplay(){try{localStorage.setItem(displayKey,JSON.stringify(eventDisplay))}catch(e){}}
function sessionLabel(t){if(!t)return 'All times';if(t==='EVENING')return 'Evening';if(!/^\d{4}$/.test(t))return t;let h=Number(t.slice(0,2)),m=t.slice(2);return (h%12||12)+(m==='00'?'':':'+m)+(h<12?'am':'pm')}
function portraitBooking(m){if(m.event!==portraitEvent)return '';if(m.id>49960)return 'tomorrow';if(m.date===offlineAnchor&&m.id<=400)return 'today';return ''}
function portraitAllowed(s,m){return m.event!==portraitEvent||(isMorganDemo(s)&&!!portraitBooking(m)&&Array.isArray(s.portraitAccess)&&s.portraitAccess.includes(portraitBooking(m)))}
function hasPortraitAccess(){return stay?.mediaMode==='published'?!!stay.portraitKeys?.length:isMorganDemo(stay)&&!!stay.portraitAccess?.length}
function hireAllowed(s,m){return m.event!==hireEvent||(isMorganDemo(s)&&[7,15].includes(m.id)&&Array.isArray(s.hireAccess)&&s.hireAccess.includes(m.id))}
function mediaAllowed(s,m){if(!s||!m)return false;if(m.real){return s.mediaMode==='published'&&!!m.event&&(!m.private||s.portraitKeys?.includes(mediaPortraitKey(m.id)))&&(m.available||!!s.choices?.[m.id]?.identified)}if(s.mediaMode==='published')return false;return portraitAllowed(s,m)&&hireAllowed(s,m)}
function isPackagePhoto(m){return m.kind==='photo'&&m.event!==portraitEvent&&m.event!==hireEvent}
function isHirePaid(m){return m.event===hireEvent&&m.id===15}
function mediaEntitlement(m){return m.event===portraitEvent?'Portrait session · already paid':m.event===hireEvent?(isHirePaid(m)?'Camera footage · already purchased':'Camera footage · separate purchase'):'Standard photo / video pricing'}
function allIdentified(){return Object.keys(stay?.choices||{}).map(Number).filter(id=>stay.choices[id].identified).map(id=>({...offlineMedia(id),...stay.choices[id]})).filter(m=>mediaAllowed(stay,m))}
const ultimateRates={adults:80,children:40,infants:0};
function ultimatePeople(u){return u?Number(u.adults||0)+Number(u.children||0)+Number(u.infants||0):0}
function ultimateCost(u){return u?u.adults*ultimateRates.adults+u.children*ultimateRates.children:0}
function activeUltimate(s=stay){return s?.ultimate&&ultimatePeople(s.ultimate)>0?s.ultimate:null}
const offerDefaults={dealDiscount:50,doublePrice:20,up68:10,up810:15,up812:20,wallDiscount:25,maxPrintGroup:0};
let offerSettings={...offerDefaults};try{let legacy=JSON.parse(localStorage.getItem('TPS.Memories.Offers.055')||'{}'),raw=localStorage.getItem('TPS.Memories.Offers.058'),saved=raw?JSON.parse(raw):Object.fromEntries(['dealDiscount','doublePrice','wallDiscount'].map(k=>[k,legacy[k]]));for(let k of Object.keys(offerDefaults))if(Number.isFinite(saved[k])&&saved[k]>=0&&saved[k]<=(k.endsWith('Discount')?100:999)&&(k!=='maxPrintGroup'||Number.isInteger(saved[k])))offerSettings[k]=saved[k]}catch(e){}
let privateDealOpen=false,rightCollapsed=false,refineToolsOpen=false;
function standardFormat(c){return {file:c?.file===undefined?!!c?.selected:!!c.file,prints:Number.isInteger(c?.prints)&&c.prints>=0?c.prints:0}}
function standardLines(s=stay){return standardPhotos(s).map(id=>({id,...standardFormat(s.choices[id])})).filter(l=>l.file||l.prints)}
function standardCounts(s=stay){let lines=standardLines(s);let files=lines.filter(l=>l.file).length,prints=lines.reduce((n,l)=>n+l.prints,0);return {files,prints,items:files+prints,lines}}
function formatPreference(s=stay){return ['digital','print','mix'].includes(s?.formatPreference)?s.formatPreference:'mix'}
function standardIncomplete(s=stay){if(!s||activeUltimate(s))return false;let n=standardCounts(s).items;return n<Number(s.package||0)}
function activeStep(i=stage){return i===6?5:i===8?7:i}
function availableStages(){return [0,1,2,3,...(activeUltimate()?[4]:[]),...(stats.photos?[5]:[]),...(!staffSession&&giftPageAvailable()?[9]:[]),7]}
// The thank-you gift is an unadvertised part of final review, not a public progress tab.
function visibleStages(){return availableStages().filter(i=>i!==9)}
function visibleActiveStep(i=stage){return i===9?7:activeStep(i)}
function stageNumber(i){let a=visibleStages(),n=a.indexOf(visibleActiveStep(i));return String(n<0?a.length:n+1).padStart(2,'0')}
function nextStage(){let a=availableStages();return a[Math.min(a.length-1,Math.max(0,a.indexOf(activeStep())+1))]}
function previousStage(){let a=availableStages();return a[Math.max(0,a.indexOf(activeStep())-1)]}
function formatOptions(){let f=formatPreference();return `<div class="format-options"><div class="format-title"><b>Preferred format (optional)</b><span class="small muted">Each print or digital file uses one package item. You can add both formats and multiple prints of the same photo.</span></div><div class="format-buttons">${[['digital','Digital files'],['print','6×8″ prints'],['mix','Mix of both']].map(([k,t])=>btn(t,'format:'+k,f===k?'active':'')).join('')}</div></div>`}
function regularUpgrade(){if(activeUltimate()||!stats.packagePhotos)return null;let r=photoQuote(),c=standardCounts(),n=r.n;if(!n)return null;let capacity=stats.packagePhotos+c.prints;let candidates=packs.filter(([k,p])=>k>n&&k<=capacity&&p>r.p);if(!candidates.length)return null;let [k,p]=candidates.at(-1);if(candidates.length>1&&k===20&&n<8&&capacity>20)[k,p]=candidates[0];return{n:k,p,extra:k-n,cost:p-r.p}}
function orderAllowance(){let r=photoQuote();return activeUltimate()?r.n:Math.max(r.n,stay.package||0)}
function standardSelectionPanel(){let c=standardCounts(),r=photoQuote(),n=orderAllowance(),u=regularUpgrade(),left=Math.max(0,n-c.items);return `<section class="card pick-summary"><div class="upper">Your photo package</div><div class="price gold" data-no-i18n>${money(r.p)}</div><div class="small muted">${r.n?'Package allowance':'No photo package selected'}</div><div class="allowance-num" data-no-i18n>${c.items} / ${n}</div><div class="allowance-bar"><i style="width:${n?Math.min(100,c.items/n*100):0}%"></i></div><div class="allowance-detail"><span>${c.prints} <span>${c.prints===1?'print':'prints'}</span></span><span>${c.files} <span>${c.files===1?'digital file':'digital files'}</span></span></div><div class="small ${left?'gold':'success'}">${left?`${left} items remaining`:n?'Package selections complete':'Choose photos or skip to wall art.'}</div>${u?`<div class="upgrade-compact"><b class="gold">${u.extra} more items for ${money(u.cost)} extra</b><p class="small muted">${u.n} items · ${money(u.p)}</p>${btn('Upgrade my package','pack:'+u.n,'goldbtn block smallbtn')}</div>`:''}${btn('Change package / view prices','pricelist','block smallbtn ghost')}</section>`}
function standardContinue(target){if(standardIncomplete()){toast('Choose all package items or change your package before continuing.');return}return go(target)}
function showPrices(){modal.innerHTML=`<div class="overlay"><div class="dialog"><div class="between"><h2>Photo packages</h2>${btn('Close','close')}</div><p>Choose any combination of 6×8″ prints and high-resolution JPEG files.</p><div class="stack">${packs.map(([n,p])=>`<div class="lineitem"><span>${n} item${n===1?'':'s'} · ${money(p)}</span>${btn('Choose package','modalpack:'+n,stay.package===n?'active':'')}</div>`).join('')}</div><p class="gold small">Video files are extra and are not included in photo packages.</p>${btn('See all pricing and Ultimate Package','fullprices','primary block')}${btn('No photo package / choose items individually','modalpack:0','block ghost')}</div></div>`}
function formatTile(m){
 let c=standardFormat(m),full=stay.package>0&&(stats.standardItems||0)>=stay.package;
 let disk='<svg class="format-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 3h13l4 4v14H3V3h1Z"/><path d="M7 3v7h10V3M7 21v-7h10v7M14 5v3"/></svg>';
 let photo='<svg class="format-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="1.5"/><circle cx="8" cy="9" r="1.4"/><path d="m5 17 5-5 3 3 3-5 3 7"/></svg>';
 function choice(label,icon,n,minus,plus,minusLabel,plusLabel,disablePlus){return `<div class="format-choice ${n?'is-selected':''}"><div class="format-choice-label">${icon}<span>${label}</span></div><div class="format-quantity"><button aria-label="${minusLabel}" title="${minusLabel}" data-action="${minus}" ${n?'':'disabled'}>−</button><b data-no-i18n aria-label="${label}: ${n}">${n}</b><button aria-label="${plusLabel}" title="${plusLabel}" data-action="${plus}" ${disablePlus?'disabled':''}>+</button></div></div>`}
 return `<div class="format-tile format-choices" data-format-tile="${m.id}">${choice('Digital file',disk,c.file?1:0,'itemfile:'+m.id+':0','itemfile:'+m.id+':1','Remove digital file','Add digital file',c.file||full)}${choice('6×8″ print',photo,c.prints,'itemprint:'+m.id+':-1','itemprint:'+m.id+':1','Remove print','Add print',full)}</div>`;
}
function packageItemLines(){let c=standardCounts();return c.lines.map(l=>`<div class="lineitem standard-item-line"><span>${esc(offlineMedia(l.id).event)} · #${l.id}</span><span>${l.prints?`<span>${l.prints} × 6×8″ print${l.prints===1?'':'s'}</span>`:''}${l.file?`<span>${l.prints?' · ':''}1 digital file</span>`:''}</span></div>`).join('')}

function standardPhotos(s=stay){return Object.keys(s?.choices||{}).map(Number).filter(id=>s.choices[id].identified&&mediaAllowed(s,offlineMedia(id))&&isPackagePhoto(offlineMedia(id))).sort((a,b)=>a-b)}
function dealSignature(s=stay){return JSON.stringify([standardPhotos(s),standardLines(s),s.package||0,!!activeUltimate(s)])}
function dealProposal(s=stay){if(!s||activeUltimate(s)||s.status==='Demo completed'||standardIncomplete(s))return null;let ids=standardPhotos(s),c=standardCounts(s),chosen=ids.filter(id=>standardFormat(s.choices[id]).file),remaining=ids.filter(id=>!standardFormat(s.choices[id]).file);if(!c.items||!remaining.length)return null;let base=recommend(Math.max(c.items,s.package||0)),full=recommend(c.items+remaining.length),normal=Math.max(0,full.p-base.p);if(!normal||offerSettings.dealDiscount<=0)return null;let extra=Math.round(normal*(100-Math.min(100,offerSettings.dealDiscount)))/100;return {signature:dealSignature(s),ids:remaining,chosen:chosen.length,all:ids.length,base:base.p,normal,extra,total:base.p+extra,saving:normal-extra,percent:offerSettings.dealDiscount};}
// Amounts are validated in integer cents; no discount can reduce the existing package or change other products.
function agreedDealPrice(q,raw){let v=String(raw??'').trim();if(!/^\d+(?:\.\d{1,2})?$/.test(v))throw Error('Enter a valid additional charge in dollars and cents.');let cents=Math.round(Number(v)*100),normalCents=Math.round(q.normal*100);if(!Number.isSafeInteger(cents)||cents<0||cents>normalCents)throw Error('Agreed charge must be between $0 and the normal cost to add the remaining photos.');return {...q,suggestedExtra:q.extra,priceSource:cents===Math.round(q.extra*100)?'suggested':'manual',extra:cents/100,total:(Math.round(q.base*100)+cents)/100,saving:(normalCents-cents)/100}}
function validDeal(s=stay){let d=s?.staffDeal;if(!d||d.signature!==dealSignature(s)||activeUltimate(s))return null;return d}
function printSizes(){return {'6×4″':0,'6×8″':offerSettings.up68,'8×10″':offerSettings.up810,'8×12″':offerSettings.up812}}
function printConfig(s=stay){let x=s?.ultimatePrints||{},sizes=printSizes(),legacy=!Object.hasOwn(x,'size')&&Object.keys(x).length>0, size=Object.hasOwn(sizes,x.size)?x.size:'6×4″',bundle=x.bundle==='double'?'double':'included',quantities={};for(let [id,v] of Object.entries(x.lines||{})){let n=typeof v==='number'?v:Object.values(v||{}).reduce((a,n)=>a+(Number.isInteger(n)&&n>0?n:0),0);if(Number.isInteger(n)&&n>0)quantities[id]=n}return {bundle,size,lines:quantities,legacy}}
function printOrder(s=stay){let people=ultimatePeople(activeUltimate(s)),x=printConfig(s),sizes=printSizes(),allowed=new Set(standardPhotos(s)),lines=people?Object.entries(x.lines).filter(([id])=>allowed.has(+id)).map(([id,n])=>({id:+id,size:x.size,n})):[],double=x.bundle==='double',limit=people*(double?2:1),count=lines.reduce((a,l)=>a+l.n,0),restricted=offerSettings.maxPrintGroup>0&&people>offerSettings.maxPrintGroup;return{people,bundle:x.bundle,size:x.size,extra:double?people:0,fee:people&&double?offerSettings.doublePrice:0,limit,lines,count,upgrades:people?sizes[x.size]:0,restricted,needsStaffQuote:restricted&&(double||x.size!=='6×4″'),legacy:x.legacy}}
function setPrintConfig(s,x){s.ultimatePrints={bundle:x.bundle,size:x.size,lines:x.lines}}
function wallProduct(name){return Object.keys(products).slice(0,5).includes(name)}
function productCost(p,s=stay){return Math.round(p.price*(activeUltimate(s)&&wallProduct(p.name)?1-offerSettings.wallDiscount/100:1)*100)/100}
function offerSettingsDialog(){requireAdmin();modal.innerHTML=`<div class="overlay"><div class="dialog"><div class="between"><h2>Offer settings · Admin</h2>${btn('Close','close')}</div><p>Sample pricing. Changes are local to this demo.</p><form id="offerform">${Object.entries({dealDiscount:'Staff final-offer discount (%)',doublePrice:'Double prints ($)',maxPrintGroup:'Maximum group size for flat-price print upgrades (0 = no limit)',up68:'6×8″ upgrade — per package ($)',up810:'8×10″ upgrade — per package ($)',up812:'8×12″ upgrade — per package ($)',wallDiscount:'Ultimate wall art discount (%)'}).map(([k,label])=>`<label class="small">${label}<input class="input" name="${k}" type="number" min="0" max="${k.endsWith('Discount')?100:999}" step="${k==='maxPrintGroup'?1:0.01}" required value="${offerSettings[k]}"></label>`).join('')}<button class="primary">Save offer settings</button></form></div></div>`}

 const employeeSeedSalt="",employeeSeed=[{"id":"emp-steve","name":"Steve","role":"admin","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-brett","name":"Brett","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-dylan","name":"Dylan","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-pete","name":"Pete","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-naoki","name":"Naoki","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-nana","name":"Nana","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-beth","name":"Beth","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-princess","name":"Princess","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-hannah","name":"Hannah","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-summer","name":"Summer","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-mackenzie","name":"Mackenzie","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-charlotte","name":"Charlotte Jay Pither","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-chloe","name":"Chloe Robins","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"},{"id":"emp-jemima","name":"Jemima Osborne","role":"employee","active":false,"pinHash":"","revision":1,"source":"Pending pilot setup"}];
 function ensureEmployees(d){let changed=false;if(!d.employeeRegistry||!Array.isArray(d.employeeRegistry.people)){d.employeeRegistry={salt:employeeSeedSalt,people:JSON.parse(JSON.stringify(employeeSeed))};changed=true}if(!Array.isArray(d.staffAudit)){d.staffAudit=[];changed=true}return changed}
 function registry(){return offlineData().employeeRegistry}
 function employeeActive(e){return !!e&&e.active&&!e.deletedAt&&!!e.pinHash}
 function currentEmployee(d=offlineData()){if(!staffIdentity)return null;let p=d.employeeRegistry.people.find(p=>p.id===staffIdentity.id);return employeeActive(p)&&p.revision===staffIdentity.revision?p:null}
 function requireEmployee(d=offlineData()){let p=currentEmployee(d);if(!staffSession||!p)throw Error('Staff session expired. Lock the staff screen and sign in again.');return p}
 function adminActive(){return staffSession&&currentEmployee()?.role==='admin'}
 function requireAdmin(d=offlineData()){let p=requireEmployee(d);if(p.role!=='admin')throw Error('Administrator access required');return p}
 async function employeePinHash(pin,salt){if(!validPin(pin))throw Error('Enter exactly four digits');if(!globalThis.crypto?.subtle)throw Error('Secure browser PIN processing is unavailable. Open the HTML in a current browser or use a trusted local server.');let enc=new TextEncoder(),key=await crypto.subtle.importKey('raw',enc.encode(pin),'PBKDF2',false,['deriveBits']);let bits=await crypto.subtle.deriveBits({name:'PBKDF2',salt:enc.encode(salt),iterations:120000,hash:'SHA-256'},key,256);return Array.from(new Uint8Array(bits),n=>n.toString(16).padStart(2,'0')).join('')}
 function staffSnapshot(p){return {id:p.id,name:p.name,role:p.role}}
 function staffTime(t){if(!t)return '—';let date=new Date(t);return isNaN(+date)?'—':date.toLocaleString('en-AU',{timeZone:'Australia/Brisbane',day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:true})}
 function addAudit(d,p,action,s=null,detail=''){let event={at:new Date().toISOString(),staff:p?staffSnapshot(p):null,action,orderId:s?.id||'',orderRef:s?orderReference(s):'',detail};d.staffAudit.push(event);return event}
 function auditWrite(action,s=null,detail=''){let d=offlineData(),p=requireEmployee(d);addAudit(d,p,action,s,detail);offlineWrite(d)}
 async function authenticateStaff(pin,adminOnly=false){pin=String(pin??'').trim();if(!validPin(pin))throw Error('Enter exactly four digits');let salt=registry().salt,hash=await employeePinHash(pin,salt),d=offlineData();let p=d.employeeRegistry.people.find(p=>employeeActive(p)&&p.pinHash===hash);if(!p||adminOnly&&p.role!=='admin'){addAudit(d,null,'Unsuccessful staff sign-in',null,adminOnly?'Administrator sign-in':'Staff sign-in');offlineWrite(d);throw Error(adminOnly?'Incorrect administrator PIN':'Incorrect staff PIN or inactive employee')}p.lastLoginAt=new Date().toISOString();addAudit(d,p,'Signed in');offlineWrite(d);staffIdentity={id:p.id,revision:p.revision};return p}
 function employeeNav(){if(!adminActive())return '';return `<div class="employee-nav" aria-label="Staff navigation">${[['orders','Guest orders & collections'],['employees','Employees'],['activity','Staff activity']].map(([k,label])=>`<button data-action="deskmode:${k}" class="${deskMode===k?'active':''}" aria-pressed="${deskMode===k}">${label}</button>`).join('')}</div>`}
 function employeeStatus(p){return p.deletedAt?'Deleted':employeeActive(p)?'Active':p.pinHash?'Disabled':'Pending setup'}
 function employeeRows(){let d=offlineData();requireAdmin(d);let q=surnameKey(employeeQuery);return d.employeeRegistry.people.filter(p=>!q||[p.name,p.role,employeeStatus(p)].some(x=>surnameKey(x).includes(q))).map(p=>`<tr><td><div class="employee-name" data-no-i18n>${esc(p.name)}</div>${p.source?`<div class="employee-sub">${esc(p.source)}</div>`:''}</td><td>${p.role==='admin'?'Administrator':'Employee'}</td><td><span class="employee-status ${p.deletedAt?'deleted':employeeActive(p)?'active':'pending'}">${employeeStatus(p)}</span></td><td class="employee-pin-status">${p.pinHash&&!p.deletedAt?'•••• · Set':'Not set'}</td><td data-no-i18n>${esc(staffTime(p.lastLoginAt))}</td><td><div class="employee-actions">${btn(p.deletedAt?'Restore':'Edit','employeeedit:'+p.id,'smallbtn')}${btn('Activity','employeeactivity:'+p.id,'smallbtn')}${p.deletedAt||p.id===staffIdentity.id?'':btn('Delete','employeedelete:'+p.id,'smallbtn employee-danger')}</div></td></tr>`).join('')||'<tr><td colspan="6" class="desk-empty">No matching employees.</td></tr>'}
 function employeePage(){requireAdmin();let d=offlineData(),people=d.employeeRegistry.people;return `<main class="main staff-desk"><div class="between desk-heading"><div><div class="kicker">ADMINISTRATOR ONLY</div><h1>Employees</h1><p>Manage individual Memories logins and employee access.</p></div>${btn('+ Add employee','employeeadd','primary')}</div>${employeeNav()}<div class="employee-list-actions"><input class="input employee-search" id="employee-search" placeholder="Search employees" value="${esc(employeeQuery)}" autocomplete="off"><span class="muted small" data-no-i18n>${people.filter(employeeActive).length} active · ${people.filter(p=>!employeeActive(p)&&!p.deletedAt).length} pending or disabled · ${people.filter(p=>p.deletedAt).length} deleted</span></div><div class="desk-table-wrap"><table class="desk-table employee-table"><thead><tr><th>Employee</th><th>Role</th><th>Status</th><th>PIN</th><th>Last login (Brisbane)</th><th>Actions</th></tr></thead><tbody id="employee-rows">${employeeRows()}</tbody></table></div><p class="employee-help">PINs are masked and can be reset in Edit. Pending employees cannot sign in. Deleting an employee removes access but preserves their historical order activity. This standalone browser preview is not secure production authentication; do not distribute it or enter real guest data.</p></main>`}
 function employeeForm(id=''){let d=offlineData();requireAdmin(d);let p=d.employeeRegistry.people.find(p=>p.id===id);if(id&&!p)throw Error('Employee not found');let own=p?.id===staffIdentity.id;modal.innerHTML=`<div class="overlay"><div class="dialog" role="dialog" aria-modal="true"><div class="between"><h2>${p?(p.deletedAt?'Restore employee':'Edit employee'):'Add employee'}</h2>${btn('Cancel','close')}</div><form id="employeeform" class="employee-form"><input name="employeeId" type="hidden" value="${esc(p?.id||'')}"><label>Employee name<input class="input" name="name" required maxlength="80" value="${esc(p?.name||'')}" autocomplete="off"></label><label>Role<select name="role" class="input" ${own?'disabled':''}><option value="employee" ${p?.role!=='admin'?'selected':''}>Employee</option><option value="admin" ${p?.role==='admin'?'selected':''}>Administrator</option></select>${own?'<input name="role" type="hidden" value="admin">':''}</label><label>Status<select name="active" class="input" ${own?'disabled':''}><option value="yes" ${!p||p.active||p.deletedAt?'selected':''}>Active</option><option value="no" ${p&&!p.active&&!p.deletedAt?'selected':''}>Disabled / pending</option></select>${own?'<input name="active" type="hidden" value="yes">':''}</label><label>${p?.pinHash&&!p.deletedAt?'New PIN (leave blank to keep existing PIN)':'Set four-digit PIN'}<input class="input" type="password" name="pin" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" autocomplete="new-password"></label><label>Confirm new PIN<input class="input" type="password" name="confirm" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" autocomplete="new-password"></label><p class="small muted">Leading zeros are accepted. Each employee must have a unique PIN. PINs are never displayed in the employee list.</p><button class="primary" type="submit">Save employee</button></form></div></div>`;modal.querySelector('[name=name]')?.focus()}
 async function saveEmployee(f){let d=offlineData(),admin=requireAdmin(d),p=d.employeeRegistry.people.find(p=>p.id===f.employeeId);if(f.employeeId&&!p)throw Error('Employee not found');let name=surnameClean(f.name),role=f.role,active=f.active==='yes',pin=String(f.pin||'');if(!name||name.length>80||!['admin','employee'].includes(role))throw Error('Enter a valid employee name and role');if(p?.id===admin.id&&(!active||role!=='admin'))throw Error('You cannot disable or demote your own administrator login');if(pin!==String(f.confirm||''))throw Error('PINs do not match');let originalRevision=p?.revision,hash=p&&!p.deletedAt?p.pinHash:'';if(pin)hash=await employeePinHash(pin,d.employeeRegistry.salt);d=offlineData();admin=requireAdmin(d);p=d.employeeRegistry.people.find(p=>p.id===f.employeeId);if(f.employeeId&&(!p||p.revision!==originalRevision))throw Error('Employee changed in another window. Reopen and try again.');if(active&&!hash)throw Error('Set a four-digit PIN before activating this employee');if(hash&&d.employeeRegistry.people.some(e=>e.id!==p?.id&&!e.deletedAt&&e.pinHash===hash))throw Error('That PIN is already assigned to another employee');if(d.employeeRegistry.people.some(e=>e.id!==p?.id&&!e.deletedAt&&surnameKey(e.name)===surnameKey(name)))throw Error('An employee with this name already exists');let old=p?{...p}:null;let next={...(p||{}),id:p?.id||'emp-'+Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join(''),name,role,active,pinHash:hash,revision:(p?.revision||0)+1,source:'Managed in Memories'};delete next.deletedAt;if(p)d.employeeRegistry.people[d.employeeRegistry.people.findIndex(e=>e.id===p.id)]=next;else d.employeeRegistry.people.push(next);addAudit(d,admin,old?(old.deletedAt?'Employee restored':'Employee updated'):'Employee added',null,name+' · '+role+' · '+(active?'active':'disabled')+(pin?' · PIN set/reset':''));offlineWrite(d);if(next.id===staffIdentity.id)staffIdentity.revision=next.revision;modal.innerHTML='';render();toast('Employee saved')}
 function deleteEmployee(id){let d=offlineData(),admin=requireAdmin(d),p=d.employeeRegistry.people.find(p=>p.id===id);if(!p||p.deletedAt)throw Error('Employee not found');if(p.id===admin.id)throw Error('You cannot delete your own administrator login');if(!window.confirm('Delete '+p.name+'’s Memories login? Their historical activity will be kept.'))return;p.deletedAt=new Date().toISOString();p.active=false;p.pinHash='';p.revision++;addAudit(d,admin,'Employee deleted',null,p.name);offlineWrite(d);render();toast('Employee login deleted')}
 function auditRows(events){return events.slice().reverse().map(a=>`<tr><td data-no-i18n>${esc(staffTime(a.at))}</td><td data-no-i18n>${esc(a.staff?.name||'Unidentified')}</td><td>${esc(a.action)}</td><td data-no-i18n>${esc(a.orderRef||'—')}</td><td data-no-i18n>${esc(a.detail||'—')}</td></tr>`).join('')||'<tr><td colspan="5" class="desk-empty">No activity recorded.</td></tr>'}
 function auditTable(events){return `<div class="desk-table-wrap employee-history"><table class="desk-table employee-audit"><thead><tr><th>Time (Brisbane)</th><th>Employee</th><th>Action</th><th>Order / collection</th><th>Details</th></tr></thead><tbody>${auditRows(events)}</tbody></table></div>`}
 function activityPage(){let d=offlineData();requireAdmin(d);let people=d.employeeRegistry.people,events=d.staffAudit.filter(a=>!activityFilter||a.staff?.id===activityFilter);return `<main class="main staff-desk"><div class="between desk-heading"><div><div class="kicker">ADMINISTRATOR ONLY</div><h1>Staff activity</h1><p>Sign-ins, employee changes and activity on guest records.</p></div>${btn('Refresh','deskrefresh')}</div>${employeeNav()}<div class="desk-controls"><label>Employee <select class="input" id="activity-filter"><option value="">All employees</option>${people.map(p=>`<option value="${esc(p.id)}" ${activityFilter===p.id?'selected':''}>${esc(p.name)}${p.deletedAt?' (deleted)':''}</option>`).join('')}</select></label><span class="muted small">${events.length} events</span></div>${auditTable(events)}<p class="employee-help">Local preview activity only. Production audit records must be stored centrally and protected against tampering.</p></main>`}
 function orderActivity(){let d=offlineData();requireEmployee(d);if(!stay)throw Error('Open a record first');modal.innerHTML=`<div class="overlay"><div class="dialog employee-audit-dialog" role="dialog" aria-modal="true"><div class="between"><h2>Order activity · <span data-no-i18n>${esc(orderReference(stay))}</span></h2>${btn('Close','close')}</div>${auditTable(d.staffAudit.filter(a=>a.orderId===stay.id))}</div></div>`}
 function staffActionLabel(p,b={}){let labels={freegift:b.remove?'Removed promotional gift':'Confirmed promotional gift',manualgift:b.remove?'Removed staff gift':'Offered staff gift',staffdeal:b.remove?'Removed staff offer':'Applied staff offer',stage:b.status==='Demo completed'?'Completed order':b.status==='Ready for staff'?'Submitted order':'Changed order stage',package:'Changed package',ultimate:'Changed Ultimate package',item:'Changed print / file selection',itembatch:'Changed print / file selections',product:b.remove?'Removed product':'Added product',printbundle:'Changed print allowance',printsize:'Changed print size',printqty:'Changed included prints',savepin:'Saved collection / hold',change:'Updated media selection',batch:'Updated media selections',editbatch:'Edited photographs',editundo:'Undid photo edit',future:'Changed future activities',departuretime:'Changed boat departure time',wallau:'Changed delivery eligibility',portraitunlock:'Linked private portrait',hireunlock:'Linked private hire',format:'Changed format',release:'Released sample media'};return labels[p]||'Updated record'}
  function staffUnlock(){if(stay&&!staffSession&&isFinalStay(stay))return;modal.innerHTML=`<div class="overlay"><div class="dialog" role="dialog" aria-modal="true"><div class="between"><h2>Staff sign-in</h2>${btn('Cancel','close')}</div><p>Access guest orders, collections and holds.</p><form id="stafflogin"><label>Staff PIN<input class="input" type="password" name="pin" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" required autocomplete="off"></label><button class="primary">Open orders & collections</button></form><p class="tiny muted">Local browser demonstration · not production authentication.</p></div></div>`;modal.querySelector('[name=pin]')?.focus()}
 function recordClosed(s){return !!s&&(!!s.archivedAt||s.status==='Cancelled')}
 function isFinalStay(s){return !!s&&(recordClosed(s)||s.stage===8||['Ready for staff','Demo completed'].includes(s.status))}

 function recordCanCancel(s){return !s.fulfilment?.paidAt&&!recordClosed(s)&&s.status!=='Demo completed'&&(s.status==='Ready for staff'||s.status==='Editing order'||!!s.staffReviewStartedAt||s.stage===8)}
 function recordCanDelete(s,p){return !s.fulfilment?.paidAt&&!s.archivedAt&&!recordCanCancel(s)&&(s.status!=='Demo completed'||p?.role==='admin')}
 function recordButtons(s,includeOpen){let p=requireEmployee(),c=deskCategory(s),id=s.id;return `<div class="record-actions">${includeOpen?btn(s.status==='Editing order'?'Take over order':c==='ready'?'Review order':['completed','cancelled','archived'].includes(c)?'View order':'View collection','deskopen:'+id,'smallbtn'):''}${btn('Print order','recordprint:'+id,'smallbtn record-print')}${recordCanCollect(s)?btn('Collect ordered files','recordcollect:'+id,'smallbtn record-collect'):''}${recordCanCollectAll(s)?btn('Collect ALL files','recordcollectall:'+id,'smallbtn record-collect'):''}${recordCanPreparePrints(s)?btn('Prepare print files','printprepare:'+id,'smallbtn record-print-prepare'):''}${recordCanCancel(s)?btn('Cancel order','recordcancel:'+id,'smallbtn record-danger'):recordCanDelete(s,p)?btn('Delete record','recorddelete:'+id,'smallbtn record-danger'):''}</div>`}
 function requireRecord(d,id,p){let s=d.stays[id];if(!s||s.archivedAt&&p.role!=='admin')throw Error('Record not found');return s}
 function recordActionAllowed(s,p,kind){return kind==='cancel'?recordCanCancel(s):kind==='delete'&&recordCanDelete(s,p)}
 function recordActionDialog(id,kind){let d=offlineData(),p=requireEmployee(d),s=requireRecord(d,id,p);if(!recordActionAllowed(s,p,kind))throw Error('This action is not available for the current record status.');let cancel=kind==='cancel',label=cancel?'Cancel order':'Delete record';modal.innerHTML=`<div class="overlay"><div class="dialog record-action-dialog" role="dialog" aria-modal="true"><div class="between"><h2>${label}</h2>${btn('Go back','close')}</div><p><b data-no-i18n>${esc(orderReference(s))}</b> · ${esc(deskStatus(s))}</p><p>${cancel?'This order will be marked cancelled and removed from the payment queue. The guest will no longer be able to edit it.':'This record will be removed from the active list and retained in the administrator archive. No original media or transaction history will be deleted.'}</p>${s.status==='Demo completed'?'<p class="gold">This does not cancel, refund or reverse a payment. Completed order history is retained.</p>':''}<form id="recordactionform"><input type="hidden" name="recordId" value="${esc(s.id)}"><input type="hidden" name="kind" value="${kind}"><input type="hidden" name="version" value="${s.version}"><label>Reason<textarea class="input" name="reason" required maxlength="500" placeholder="Enter the reason for this action"></textarea></label><label>Confirm with your staff PIN · <span data-no-i18n>${esc(p.name)}</span><input class="input" name="pin" type="password" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" required autocomplete="off"></label><button class="confirm-danger" type="submit">Confirm ${cancel?'cancellation':'deletion'}</button></form></div></div>`;modal.querySelector('[name=reason]').focus()}
 async function confirmRecordAction(f){let d=offlineData(),p=requireEmployee(d),s=requireRecord(d,f.recordId,p),reason=String(f.reason||'').trim(),kind=f.kind;if(!reason||reason.length>500)throw Error('Enter a reason (up to 500 characters).');if(!recordActionAllowed(s,p,kind)||String(s.version)!==String(f.version))throw Error('Record changed. Close this dialog and review the latest status.');let hash=await employeePinHash(String(f.pin||''),d.employeeRegistry.salt);d=offlineData();p=requireEmployee(d);s=requireRecord(d,f.recordId,p);if(hash!==p.pinHash)throw Error('Incorrect PIN for the signed-in employee.');if(!recordActionAllowed(s,p,kind)||String(s.version)!==String(f.version))throw Error('Record changed. Close this dialog and review the latest status.');let old=deskStatus(s),at=new Date().toISOString();if(kind==='cancel'){s.cancelledAt=at;s.cancelledBy=staffSnapshot(p);s.cancellationReason=reason;s.status='Cancelled'}else{s.archivedAt=at;s.archivedBy=staffSnapshot(p);s.archiveReason=reason;s.archivedPreviousStatus=s.status}s.version++;s.lastStaffAction=addAudit(d,p,kind==='cancel'?'Cancelled order':'Deleted record (archived)',s,`Previous status: ${old} · Reason: ${reason}`);offlineWrite(d);modal.innerHTML='';if(stay?.id===s.id)showStaffDesk();else render();toast(kind==='cancel'?'Order cancelled. History retained.':'Record archived. History retained.')}
 function closedRecordPage(){let s=stay;return `<main class="main staff-desk record-terminal"><div class="between desk-heading"><div><div class="kicker">STAFF ONLY · READ-ONLY RECORD</div><h1 data-no-i18n>${esc(orderReference(s))}</h1><p>${esc(deskStatus(s))}</p></div>${recordButtons(s,false)}</div><div class="card"><h2>Record history</h2>${s.cancelledAt?`<p>Cancelled by <b data-no-i18n>${esc(s.cancelledBy?.name||'Staff')}</b> · <span data-no-i18n>${esc(staffTime(s.cancelledAt))}</span></p><p data-no-i18n>${esc(s.cancellationReason)}</p>`:''}${s.archivedAt?`<p>Archived by <b data-no-i18n>${esc(s.archivedBy?.name||'Staff')}</b> · <span data-no-i18n>${esc(staffTime(s.archivedAt))}</span></p><p data-no-i18n>${esc(s.archiveReason)}</p>`:''}<p class="muted">Read-only historical record. Do not fulfil this order from the archive.</p>${btn('Order activity','orderactivity','smallbtn')}</div>${btn('Back to staff desk','deskback','primary')}</main>`}
 function sheetAmount(n){return Number(n).toLocaleString('en-AU',{style:'currency',currency:'AUD'})}
 function sheetAdjust(s,id,size){let e=editValues(s.choices[id]),labels={bright:'Exposure',contrast:'Contrast',warm:'Warmth',sat:'Saturation',shadows:'Shadows',highlights:'Highlights',rotation:'Rotation',crop:'Crop'};let values=Object.keys(labels).filter(k=>Number(e[k])!==0).map(k=>labels[k]+' '+e[k]+(k==='rotation'?'°':k==='crop'?'%':''));let key=TPSGuestEdits.sizeKey(size)||'original',c=e.crops[key];if(c&&(c.zoom||c.x||c.y))values.push('Crop '+key+' · zoom '+c.zoom+'% · position '+c.x+'/'+c.y);return values.join(' · ')}
 function sheetData(s,skipGifts=false){if(s.fulfilment?.sheet&&!skipGifts)return {...s.fulfilment.sheet,closed:recordClosed(s)};let o=s.completedOrder,closed=recordClosed(s),a=offlineState(s).stats,u=activeUltimate(s),d=o?o.staffDeal:validDeal(s),pr=o?.printOrder||printOrder(s),lines=[],separate=[],products=o?.products||(s.products||[]).filter(p=>mediaAllowed(s,offlineMedia(p.mediaId))),std=standardLines(s),files=o?.photoIds||standardPhotos(s).filter(id=>u||standardFormat(s.choices[id]).file||d?.ids.includes(id)),prints=o?.standardPrints||(u?[]:std.filter(l=>l.prints).map(l=>({id:l.id,size:'6×8″',n:l.prints}))),vid=o?.selectedVideoIds||Object.keys(s.choices).map(Number).filter(id=>s.choices[id].identified&&s.choices[id].selected&&mediaAllowed(s,offlineMedia(id))&&offlineMedia(id).kind==='video'&&offlineMedia(id).event!==hireEvent);
  function line(id,product,size,n,fulfilment,design=''){let m=offlineMedia(id);return {id,filename:m.filename,event:m.event,product,size,n,fulfilment,design,adjust:m.kind==='photo'?sheetAdjust(s,id,size):'',edit:m.kind==='photo'?editValues(s.choices[id]):undefined}}
  for(let id of new Set(files))lines.push(line(id,'Digital photograph','High-resolution JPEG',1,'File delivery'));
  for(let l of [...prints,...(pr.lines||[])])if(l.n>0)lines.push(line(l.id,'Photo print',l.size,l.n,'Collect in-store'));
  for(let id of new Set(vid))lines.push(line(id,'Professional video','MP4',1,'File delivery'));
  let grouped=new Map();for(let p of products){let g=giftInfo(p),design=p.wallDesign,size=design?wallDimensions(design):p.name.includes('8×12')?'8 × 12″':wallProduct(p.name)?p.name.replace(' framed print',''):'—',detail=design?`${design.orientation} · ${design.frame} frame · ${design.matboard==='none'?'no mat':design.matboard+' mat'} · outer ${wallNumber(design.outerW)} × ${wallNumber(design.outerH)}″`:p.name==='Trio collection'?'Confirm collection composition with staff':p.name==='Photo block · 8×12″'?`${offlineMedia(p.mediaId).orientation} · frameless wall mount`:'';let x=line(p.mediaId,design?'Framed print':p.name,size,1,g?`${g.fulfilment} · ${g.leadTime}`:wallProduct(p.name)?'Delivery · Australia only':'Confirm with staff',detail);let key=JSON.stringify([x.id,x.product,x.size,x.fulfilment,x.design]);if(grouped.has(key))grouped.get(key).n++;else grouped.set(key,x)}lines.push(...grouped.values());
  let freebies=skipGifts?[]:complimentaryGiftRows(s);for(let g of freebies){let gift=freeGiftCatalogue[g.giftId];if(!gift)continue;let issue=o?'':freeGiftIssue(s,g);lines.push(line(g.mediaId,'FREE · '+gift.name,gift.size,1,issue?'HOLD · check gift eligibility':giftFulfilmentText(g),[g.source==='staff'?'Staff gift · '+(g.staff?.name||'Staff')+' · '+(g.reason||''):'Promotional gift',s.departureTime?'Boat '+s.departureTime+' AEST':'',issue].filter(Boolean).join(' · ')))}
  for(let id of Object.keys(s.choices).map(Number)){let c=s.choices[id],m=offlineMedia(id);if(!c.identified||!mediaAllowed(s,m))continue;if(m.event===portraitEvent)separate.push(line(id,'Family portrait','Already paid',1,'Verify portrait entitlement'));else if(m.event===hireEvent&&(isHirePaid(m)||c.selected))separate.push(line(id,'Action camera footage',isHirePaid(m)?'Already purchased':'Separate purchase requested',1,'Verify in hire system'))}
  let base=u?ultimateCost(u):a.packagePhotos?recommend(Math.max(standardCounts(s).items,s.package||0)).p:0,photo=d?d.total:base,shipping=o?.giftDelivery??giftShipping(s),total=o&&Number.isFinite(o.total)?o.total:photo+vid.length*50+pr.fee+pr.upgrades+products.reduce((n,p)=>n+(p.chargedPrice??productCost(p,s)),0)+shipping;
  return {lines,separate,shipping,total,closed,files:files.length,prints:[...prints,...(pr.lines||[])].reduce((n,l)=>n+l.n,0)+freebies.filter(g=>freeGiftCatalogue[g.giftId]?.kind==='print').length,videos:vid.length,extras:products.length+freebies.filter(g=>freeGiftCatalogue[g.giftId]?.kind==='product').length,complimentary:freebies.length};
 }

 // Staff-only order collection. Original files are never modified or sourced from preview thumbnails.
 let collectJob=null,collectSource=null,collectDestination=null,collectBusy=false;
 function recordCanCollect(s){return !!s&&!recordClosed(s)&&['Ready for staff','Demo completed'].includes(s.status);}
 function recordCanCollectAll(s){return !!s&&s.mediaMode==='published'&&!recordClosed(s)&&Object.values(s.choices||{}).some(c=>c.identified);}
 function safeFolderPart(x){return String(x||'Unknown').replace(/[<>:"/\\|?*\x00-\x1F]/g,'-').replace(/\s+/g,' ').trim().replace(/[. ]+$/,'').slice(0,64)||'Unknown';}
 // Standalone, administrator-configured print-production destination.
// The browser stores a permission-protected directory handle, not a Windows path.
const PRINT_DB='TPS.Memories.PrintProduction.1',PRINT_STORE='folders',PRINT_KEY='destination';
let printFolderMemory=null,printJob=null,printBusy=false;
function printDb(){return new Promise((resolve,reject)=>{if(typeof indexedDB==='undefined')return reject(Error('Persistent folder access is unavailable'));let r=indexedDB.open(PRINT_DB,1);r.onupgradeneeded=()=>{if(!r.result.objectStoreNames.contains(PRINT_STORE))r.result.createObjectStore(PRINT_STORE)};r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error||Error('Folder settings unavailable'));r.onblocked=()=>reject(Error('Folder settings blocked by another window'))})}
async function printDbRead(){let db=await printDb();try{return await new Promise((resolve,reject)=>{let t=db.transaction(PRINT_STORE,'readonly'),r=t.objectStore(PRINT_STORE).get(PRINT_KEY);r.onsuccess=()=>resolve(r.result||null);r.onerror=()=>reject(r.error||Error('Could not restore print folder'));t.onabort=()=>reject(t.error||Error('Folder settings transaction aborted'))})}finally{db.close()}}
async function printDbWrite(value){let db=await printDb();try{await new Promise((resolve,reject)=>{let t=db.transaction(PRINT_STORE,'readwrite'),st=t.objectStore(PRINT_STORE);if(value)st.put(value,PRINT_KEY);else st.delete(PRINT_KEY);t.oncomplete=()=>resolve();t.onerror=()=>reject(t.error||Error('Could not save print folder'));t.onabort=()=>reject(t.error||Error('Folder settings transaction aborted'))})}finally{db.close()}}
async function currentPrintFolder(d=offlineData()){
 let cfg=d.printProductionFolder;if(!cfg)return null;
 if(printFolderMemory?.id===cfg.id)return printFolderMemory;
 try{let r=await printDbRead();if(r?.id===cfg.id&&r.handle?.kind==='directory'){printFolderMemory=r;return r}}catch(e){}
 return null;
}
async function printFolderPermission(r){if(!r?.handle)return 'missing';try{return typeof r.handle.queryPermission==='function'?await r.handle.queryPermission({mode:'readwrite'}):'granted'}catch(e){return 'missing'}}
async function printSettingsDialog(){
 let d=offlineData();requireAdmin(d);let cfg=d.printProductionFolder,r=await currentPrintFolder(d),permission=await printFolderPermission(r);requireAdmin();
 modal.innerHTML=`<div class="overlay"><div class="dialog collect-dialog" role="dialog" aria-modal="true"><div class="between"><h2>Print production folder · Admin</h2>${btn('Close','close')}</div><p>Choose the destination root for completed in-store photo print orders. Only an administrator can change this location.</p><div class="collect-path-row"><div><span>Print destination</span><br><b data-no-i18n>${esc(cfg?.name||'Not configured')}</b><div class="small muted">${permission==='granted'?'Connected on this workstation':cfg?'Permission needed · reconnect or choose folder':'Choose a dedicated print-production folder'}</div></div>${btn(cfg?'Change folder':'Choose print folder','printfolderchoose','primary smallbtn')}</div>${r&&permission!=='granted'?btn('Reconnect saved folder','printfolderreconnect','smallbtn'):''}${cfg?btn('Clear setting','printfolderclear','smallbtn employee-danger'):''}<div class="card print-example"><h3>Example output</h3><div data-no-i18n class="collect-folder">MORGAN - 00021 - 2026-12-22</div><div class="small" data-no-i18n>22-DEC-2026-ATV-SW-0137 - 6x8 - QTY 03.jpg</div><div class="small" data-no-i18n>22-DEC-2026-ATV-SW-0137 - 8x12 - QTY 01.jpg</div></div><p class="small muted">In-store paid, included and complimentary photo prints are grouped by original and print size; the quantity is in the filename. Digital files, video, wall art and other products stay in the existing collection workflow.</p><p class="small muted">Original JPEGs are copied unchanged with an order worksheet; no print jobs are sent. Use a staging folder, not a live printer hot folder, until production integration is verified. Browser permissions and folder settings are local to this workstation.</p>${cfg&&!cfg.persistent?'<p class="gold small">This browser could not persist the folder handle; reconnect after reloading.</p>':''}</div></div>`;
}
async function choosePrintFolder(){throw Error('Physical NAS access is disabled in the pilot.')}
async function clearPrintFolder(){throw Error('Physical NAS access is disabled in the pilot.')}
async function reconnectPrintFolder(){throw Error('Physical NAS access is disabled in the pilot.')}
function printPaperSize(size){let m=String(size||'').match(/^\s*(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*[″"]?\s*$/i);if(!m||Number(m[1])<=0||Number(m[2])<=0)throw Error('Invalid print size: '+size);return Number(m[1])+'x'+Number(m[2])}
function printExportLines(s){
 let groups=new Map();
 for(let l of sheetData(s).lines){
  let isPrint=l.product==='Photo print'||l.product.startsWith('FREE · ')&&Object.values(freeGiftCatalogue).some(g=>g.kind==='print'&&'FREE · '+g.name===l.product);
  if(!isPrint||!l.fulfilment.startsWith('Collect in-store'))continue;
  if(!Number.isSafeInteger(l.n)||l.n<=0||!/\.jpe?g$/i.test(l.filename))throw Error('Invalid print production line');
  let size=printPaperSize(l.size),key=JSON.stringify([l.filename.toLowerCase(),size]);if(!groups.has(key))groups.set(key,{filename:l.filename,size,qty:0,lines:[]});let g=groups.get(key);g.qty+=l.n;g.lines.push(l);
 }
 return [...groups.values()].map(g=>({...g,output:safeFolderPart(g.filename.replace(/\.jpe?g$/i,''))+' - '+g.size+' - QTY '+String(g.qty).padStart(2,'0')+'.jpg'}));
}
function printOrderFolderName(s){
 let t=s.submittedAt||s.completedOrder?.completedAt||s.staffReviewStartedAt,at=new Date(t||Date.now());if(!Number.isFinite(+at))at=new Date();
 let v=Object.fromEntries(new Intl.DateTimeFormat('en-AU',{timeZone:'Australia/Brisbane',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(at).filter(x=>x.type!=='literal').map(x=>[x.type,x.value]));
 let ref=Number.isSafeInteger(s.orderNumber)&&s.orderNumber>=0?String(s.orderNumber).padStart(5,'0'):legacyOrderReference(s);
 return [safeFolderPart(String(s.surname||s.name||'Guest').toUpperCase()),safeFolderPart(ref),[v.year,v.month,v.day].join('-')].join(' - ');
}
function recordCanPreparePrints(s){return !!s&&!recordClosed(s)&&s.status==='Demo completed'&&!!s.completedOrder&&printExportLines(s).length>0}
function printExportHistory(s,d=offlineData()){return (d.staffAudit||[]).filter(a=>a.orderId===s.id&&a.action==='Prepared print files').slice().reverse()}
function printExportCard(s){
 let rows=printExportLines(s);if(!rows.length)return '';let h=printExportHistory(s),cfg=offlineData().printProductionFolder;
 return `<section class="card staff-print-production"><div class="between"><div><h2>Print production</h2><p class="small muted">${rows.reduce((n,r)=>n+r.qty,0)} physical prints · ${rows.length} size / file entries</p></div>${recordCanPreparePrints(s)?btn('Prepare print files','printprepare:'+s.id,'primary'):''}</div><div class="lineitem"><span>Configured print folder</span><b data-no-i18n>${esc(cfg?.name||'Administrator setup required')}</b></div><div class="lineitem"><span>Order folder</span><b data-no-i18n>${esc(printOrderFolderName(s))}</b></div>${recordCanPreparePrints(s)?'':'<p class="small gold">Complete the order after verifying payment to prepare named print files.</p>'}${h.length?`<div class="print-history"><h3>Print-preparation history</h3>${h.map(a=>`<div class="staff-file-line"><b>Prepared by ${esc(a.staff?.name||'Staff')}</b><span data-no-i18n>${esc(a.detail)}</span><small class="muted">${esc(staffTime(a.at))}</small></div>`).join('')}</div>`:''}</section>`;
}
function requirePrintJob(){
 if(!printJob)throw Error('Open a completed order first.');let d=offlineData(),p=requireEmployee(d),s=requireRecord(d,printJob.id,p);
 if(!recordCanPreparePrints(s)||s.version!==printJob.version||p.id!==printJob.staffId||d.printProductionFolder?.id!==printJob.folderId)throw Error('Order, staff session or print destination changed. Reopen Prepare print files.');
 return {s,p}
}
async function openPrintExport(id){
 let d=offlineData(),p=requireEmployee(d),s=requireRecord(d,id,p);if(!recordCanPreparePrints(s))throw Error('Complete the order first and ensure it contains photo prints.');
 let r=await currentPrintFolder(d),permission=await printFolderPermission(r);if(!r||permission!=='granted'){
  if(adminActive()){await printSettingsDialog();toast('Connect a print destination, then reopen Prepare print files.');return}
  throw Error('Ask the administrator to connect the print production folder on this workstation.');
 }
 printJob={id:s.id,version:s.version,staffId:p.id,folderId:r.id,destination:r.handle,source:collectSource,folder:printOrderFolderName(s),rows:printExportLines(s),done:false};drawPrintExport();
}
function drawPrintExport(message=''){
 let {s,p}=requirePrintJob(),j=printJob;
 modal.innerHTML=`<div class="overlay"><div class="dialog collect-dialog" role="dialog" aria-modal="true"><div class="between"><h2>Prepare print files</h2>${btn('Close','close')}</div><p data-no-i18n>${esc(orderReference(s))} · ${esc(p.name)}</p><div class="collect-folder" data-no-i18n>${esc(j.destination.name)} / ${esc(j.folder)}</div><div class="collect-summary"><div><b>${j.rows.length}</b>Named JPEG copies</div><div><b>${j.rows.reduce((a,b)=>a+b.qty,0)}</b>Physical prints</div></div><div class="collect-path-row"><div><span>Original JPEGs folder</span><br><b data-no-i18n>${esc(j.source?.name||'Not selected')}</b></div>${btn('Choose originals','printsource','smallbtn')}</div><div class="staff-file-list print-export-list">${j.rows.map(r=>`<div class="staff-file-line"><b>${esc(r.output)}</b><small class="muted">${r.size}″ · Qty ${r.qty}</small></div>`).join('')}</div><p class="small muted">Copies are unchanged original JPEGs. The print size and count are instructions in the filename. Review any recorded edits and crop before printing. The existing order folder will never be overwritten.</p><div class="collect-progress" id="print-progress" role="status">${esc(message)}</div><button class="primary block" data-action="printcopy" ${!j.source||j.done?'disabled':''}>${j.done?'Print folder prepared':'Create print folder & copy JPEGs'}</button></div></div>`
}
async function choosePrintSource(){throw Error('Physical NAS access is disabled in the pilot.')}
function printManifest(s,p,j){
 let t=['TPS MEMORIES — PRINT PRODUCTION','Order: '+orderReference(s),'Folder: '+j.folder,'Prepared by: '+p.name,'Prepared: '+staffTime(new Date().toISOString())+' AEST','OFFLINE DEMO — no payment or printing was processed by this software. Verify payment before fulfilment.','JPEG copies are unchanged. Review the recorded edits and crop to the requested size before printing.',''];
 for(let r of j.rows){t.push(r.output+' | Qty '+r.qty+' | Size '+r.size+' inches','  Source: '+r.filename);for(let l of r.lines)t.push('  '+l.product+' | Qty '+l.n+(l.adjust?' | Edits: '+l.adjust:'')+(l.design?' | '+l.design:''));t.push('')}
 return t.join('\r\n');
}
async function jpegDigest(f){let b=await f.arrayBuffer();return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('')}
async function copyPrintFiles(){throw Error('Physical NAS access is disabled in the pilot.')}
function orderFolderName(s,p,at=new Date()){
  let vals=Object.fromEntries(new Intl.DateTimeFormat('en-AU',{timeZone:'Australia/Brisbane',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'}).formatToParts(at).filter(x=>x.type!=='literal').map(x=>[x.type,x.value]));
  let ref=Number.isSafeInteger(s.orderNumber)&&s.orderNumber>=0?String(s.orderNumber).padStart(5,'0'):legacyOrderReference(s);
  return [safeFolderPart(String(s.surname||s.name||'Guest').toUpperCase()),safeFolderPart(ref),[vals.year,vals.month,vals.day].join('-'),vals.hour+vals.minute+vals.second,safeFolderPart(p.name)].join(' - ');
 }
 function collectItems(s){
  let a=sheetData(s),delivery=new Map(),production=new Map();
  for(let l of a.lines){if(l.fulfilment.startsWith('HOLD ·'))continue;let target=l.fulfilment==='File delivery'?delivery:production;let key=String(l.id);if(!target.has(key))target.set(key,{filename:l.filename,lines:[]});target.get(key).lines.push(l)}
  return {delivery:[...delivery.values()],production:[...production.values()]};
 }
 function collectManifest(s,p,job){
  let a=sheetData(s),text=['TPS MEMORIES — STAFF ORDER COLLECTION','Order: '+orderReference(s),'Folder: '+job.name,'Prepared by: '+p.name,'Status: '+deskStatus(s),'Created: '+staffTime(job.at)+' AEST','OFFLINE PREVIEW — sample filenames; verify originals and payment before fulfilment.','Digital delivery files include saved guest edits. Use PRINT READY for size-specific prints. Reference originals are unchanged; prepare custom products separately.',''];
  for(let [group,items] of [['DIGITAL DELIVERY',job.items.delivery],['PRINT & PRODUCT ORIGINALS — DO NOT DELIVER DIGITALLY',job.items.production]]){
   text.push(group);
   for(let item of items){text.push(item.filename);for(let l of item.lines)text.push('  '+l.product+' | '+l.size+' | Qty '+l.n+' | '+l.fulfilment+(l.adjust?' | Edits: '+l.adjust:'')+(l.design?' | Design: '+l.design:''))}
   if(!items.length)text.push('None');text.push('');
  }
  if(a.separate.length){text.push('SEPARATE SERVICES — verify separately, not included in collection.');for(let l of a.separate)text.push(l.filename+' | '+l.product+' | '+l.fulfilment)}
  return text.join('\r\n');
 }
 function collectRecord(){
  if(!collectJob)throw Error('Open an order first.');
  let d=offlineData(),p=requireEmployee(d),s=requireRecord(d,collectJob.id,p);
  if(!recordCanCollect(s)||s.version!==collectJob.version||p.id!==collectJob.staffId)throw Error('Order or staff session changed. Close and reopen Collect order files.');
  return {s,p};
 }
 function openCollectFiles(id){
  let d=offlineData(),p=requireEmployee(d),s=requireRecord(d,id,p);
  if(!recordCanCollect(s))throw Error('Only submitted or completed orders can be collected.');if(!s.completedOrder)verifyComplimentaryGifts(s);
  let at=new Date();collectJob={id:s.id,version:s.version,staffId:p.id,at:at.toISOString(),name:orderFolderName(s,p,at),items:collectItems(s)};
  drawCollectFiles();
 }
 function drawCollectFiles(message=''){
  let {s,p}=collectRecord(),job=collectJob,canPick=typeof window.showDirectoryPicker==='function',count=job.items.delivery.length+job.items.production.length;
  modal.innerHTML=`<div class="overlay"><div class="dialog collect-dialog" role="dialog" aria-modal="true"><div class="between"><h2>Collect order files</h2>${btn('Close','close')}</div><p data-no-i18n>${esc(orderReference(s))} · ${esc(p.name)}</p><div class="collect-folder" data-no-i18n>${esc(job.name)}</div><div class="collect-summary"><div><b data-no-i18n>${job.items.delivery.length}</b>Digital delivery files</div><div><b data-no-i18n>${job.items.production.length}</b>Print / product originals</div></div><p class="collect-note">Offline preview: these are sample filenames. Use the actual original JPEGs and movies when connected to your Memories media store. No watermarked previews are copied.</p>${canPick?`<div class="collect-path-row"><div><span>Originals folder</span><br><b data-no-i18n>${esc(collectSource?.name||'Not selected')}</b></div>${btn('Choose folder','collectsource','smallbtn')}</div><div class="collect-path-row"><div><span>Order destination</span><br><b data-no-i18n>${esc(collectDestination?.name||'Not selected')}</b></div>${btn('Choose folder','collectdestination','smallbtn')}</div><p class="tiny muted">Originals are copied, never moved or deleted. Verify payment before delivering files. Apply any listed guest edits during production.</p><div class="collect-progress" id="collect-progress" role="status">${esc(message)}</div><button class="primary block" data-action="collectcopy" ${!collectSource||!collectDestination||!count||job.done?'disabled':''}>${job.done?'Order folder created':'Create order folder & copy files'}</button>`:'<p>This browser does not support local folder access. Open this preview in Chrome or Edge to use the folder feature.</p>'}${btn('Download collection list','collectmanifest','block ghost')}</div></div>`;
 }
 async function pickCollectFolder(){throw Error('Physical NAS access is disabled in the pilot.')}
function downloadCollectManifest(){
  let {s,p}=collectRecord(),blob=new Blob([collectManifest(s,p,collectJob)],{type:'text/plain;charset=utf-8'}),href=URL.createObjectURL(blob),a=document.createElement('a');a.href=href;a.download=collectJob.name+' - Collection list.txt';a.click();setTimeout(()=>URL.revokeObjectURL(href),1000);auditWrite('Downloaded order collection list',s,collectJob.name);
 }
 async function findOrderOriginals(dir,items,progress){
  let wanted=new Map(items.map(x=>[x.filename.toLowerCase(),x.filename])),found=new Map(),duplicates=new Set(),visited=0;
  async function scan(folder){
   for await(let [name,entry] of folder.entries()){
    if(entry.kind==='directory')await scan(entry);
    else if(entry.kind==='file'){let key=name.toLowerCase();if(wanted.has(key)){if(found.has(key))duplicates.add(wanted.get(key));else found.set(key,entry)}}
    if(++visited%500===0)progress('Checking original filenames… '+visited+' entries scanned');
   }
  }
  await scan(dir);
  let missing=[...wanted].filter(([k])=>!found.has(k)).map(([,v])=>v);
  if(missing.length||duplicates.size)throw Error([missing.length?'Missing originals: '+missing.slice(0,8).join(', ')+(missing.length>8?' and '+(missing.length-8)+' more':''):'',duplicates.size?'Duplicate filenames (choose a narrower source folder): '+[...duplicates].slice(0,8).join(', '):''].filter(Boolean).join('\n'));
  return found;
 }
 async function writeCollectionText(){throw Error('Physical NAS access is disabled in the pilot.')}
function sheetRows(lines){return lines.map(l=>`<tr><td><span class="sheet-file">${esc(l.filename)}</span>${l.adjust?`<div class="sheet-adjust">Edits: ${esc(l.adjust)}</div>`:''}</td><td><b>${esc(l.product==='Photo print'?'Print':l.product==='Digital photograph'?'Digital file':l.product)}</b> · ${esc(l.size)}${l.fulfilment==='Collect in-store'||l.fulfilment==='File delivery'?'':`<div class="sheet-note">${esc(l.fulfilment)}</div>`}${l.design?`<div class="sheet-note">${esc(l.design)}</div>`:''}</td><td>${l.n}</td><td class="sheet-check">[ ]</td></tr>`).join('')}
 function sheetTable(lines){return `<table class="sheet-table"><thead><tr><th>Filename</th><th>Product / size / fulfilment</th><th>Qty</th><th>Done</th></tr></thead><tbody>${sheetRows(lines)}</tbody></table>`}
 function orderSheet(s,p){let a=sheetData(s),c=deskCategory(s),completed=c==='completed',status=c==='archived'||c==='cancelled'?'HISTORICAL RECORD — DO NOT FULFIL':s.status==='Editing order'?'GUEST EDITING — DO NOT FULFIL':completed?'COMPLETED DEMO ORDER — PAYMENT NOT PROCESSED':c==='ready'?(s.fulfilment?.paidAt?'PAYMENT CONFIRMED BY STAFF — FULFIL REMAINING ITEMS':'AWAITING STAFF / PAYMENT — VERIFY BEFORE FULFILMENT'):'DRAFT / HOLD — NOT AN ORDER FOR FULFILMENT';let u=activeUltimate(s);return `<article id="print-order-sheet" class="print-order-sheet" data-no-i18n><div class="sheet-top"><div class="sheet-kicker">Tangalooma Photo Shop · Memories</div><h1>Order worksheet</h1><div class="sheet-ref">${esc(orderReference(s))}</div><div class="sheet-meta"><div><b>Guest:</b> ${esc(s.name||s.surname)}</div><div><b>Prepared by:</b> ${esc(p.name)}</div><div><b>Stay:</b> ${esc(s.arrival)} to ${esc(s.departure)}</div><div><b>Boat departure:</b> ${esc(boatTimeFor(s)||'Not provided')} ${boatTimeFor(s)?'AEST':''}</div><div><b>Printed:</b> ${esc(staffTime(new Date().toISOString()))} AEST</div><div><b>Status:</b> ${esc(deskStatus(s))}</div><div><b>Order type:</b> ${u?'Ultimate Package':'Standard / individual'}</div>${s.completedOrder?.lastOrderOverride||lastOrderOverrideValid(s)?`<div><b>Late order authorised:</b> ${esc((s.completedOrder?.lastOrderOverride||s.lastOrderOverride).staff.name)} · ${esc((s.completedOrder?.lastOrderOverride||s.lastOrderOverride).reason)}</div>`:''}${s.completedOrder?.completedBy?`<div><b>Completed by:</b> ${esc(s.completedOrder.completedBy.name)}</div>`:''}</div></div><div class="sheet-status">${esc(status)}</div><p class="sheet-disclaimer">${s.mediaMode==='published'?'Live order worksheet · Not proof of payment.':'OFFLINE DEMO · Sample filenames and prices · Not proof of payment.'}</p><div class="sheet-summary"><span><b>${a.files}</b> digital photos</span><span><b>${a.prints}</b> prints</span><span><b>${a.videos}</b> videos</span><span><b>${a.extras}</b> wall art / gifts</span>${a.complimentary?`<span><b>${a.complimentary}</b> complimentary (included above)</span>`:''}</div><h2>Ordered items</h2>${a.lines.length?sheetTable(a.lines):'<p class="sheet-no-lines">No ordered items selected.</p>'}${a.separate.length?`<h2>Separate service entitlements / requests</h2><p class="sheet-note">Not charged or fulfilled by this order. Verify in the relevant independent system.</p>${sheetTable(a.separate)}`:''}${['hold','collection'].includes(c)?`<h2>Identified collection — reference only</h2><p class="sheet-note">These are identified photos/videos, not additional purchased items.</p>${Object.keys(s.choices).map(Number).filter(id=>s.choices[id].identified&&mediaAllowed(s,offlineMedia(id))).map(id=>`<div class="sheet-note">${esc(offlineMedia(id).filename)} · ${esc(offlineMedia(id).event)}</div>`).join('')||'<p>None.</p>'}`:''}${a.shipping?`<p><b>Gift delivery (per order):</b> ${sheetAmount(a.shipping)}</p>`:''}<div class="sheet-total"><span>${a.closed?'Recorded order total':completed?'Recorded order total':'Current order total'} (AUD)</span><span>${sheetAmount(a.total)}</span></div>${s.cancellationReason?`<p><b>Cancellation reason:</b> ${esc(s.cancellationReason)}</p>`:''}${s.archiveReason?`<p><b>Archive reason:</b> ${esc(s.archiveReason)}</p>`:''}<div class="sheet-sign">Payment verified by: _____________________ &nbsp; Fulfilled by: _____________________<p>Check actual file export, print quantities and delivery details before releasing products.</p></div></article>`}
 function openOrderPrint(id){let d=offlineData(),p=requireEmployee(d),s=requireRecord(d,id,p);modal.innerHTML=`<div class="overlay"><div class="dialog order-print-dialog" role="dialog" aria-modal="true"><div class="order-print-controls"><h2>A4 order worksheet</h2><div class="row">${btn('Print / Save as PDF','printsheet:'+s.id,'primary')}${btn('Close','close')}</div></div><p class="sheet-print-note">Choose your printer or Save as PDF in the browser print dialog. A4 portrait.</p>${orderSheet(s,p)}</div></div>`}
 function printOrderSheet(id){let d=offlineData(),p=requireEmployee(d),s=requireRecord(d,id,p);if(!modal.querySelector('#print-order-sheet'))throw Error('Open the order worksheet first.');modal.querySelector('#print-order-sheet').outerHTML=orderSheet(s,p);addAudit(d,p,'Opened order print dialog',s,'A4 order worksheet · printing or PDF saving is controlled by the browser');offlineWrite(d);window.print()}
 function guestEditing(s=stay){return !!s&&s.status==='Editing order'&&!staffSession}
 function canGuestEdit(s){return !!s&&s.status==='Ready for staff'&&!s.staffReviewStartedAt&&!staffSession}
 function guestEditBanner(){return guestEditing()?`<div class="staff-context guest-edit-banner"><b>Editing your order</b> · <span data-no-i18n>${esc(orderReference(stay))}</span> · <span>Finish selection again to send your updated order to the front desk.</span></div>`:''}
 async function editSubmittedOrder(){try{use(await api('reopenorder',{}));focus=false;resetFinder();await load();render()}catch(e){use(await api('state'));render();toast(window.TPSLocale.localize(e.message))}}
 function legacyOrderReference(s){return s.id==='4821'?'MEM-DEMO01':'MEM-'+String(s.id).split('-').at(-1).toUpperCase()}
 function orderReference(s){return Number.isSafeInteger(s.orderNumber)&&s.orderNumber>=0?surnameClean(s.surname||s.name||'Guest').toLocaleUpperCase('en-AU')+'-'+String(s.orderNumber).padStart(5,'0'):legacyOrderReference(s)}
 function orderReferenceKey(x){return surnameKey(x).replace(/[\s-]+/g,'')}
 function deskCategory(s){if(s.archivedAt)return 'archived';if(s.status==='Cancelled')return 'cancelled';if(s.status==='Demo completed')return 'completed';if(isFinalStay(s))return 'ready';if(['Waiting for more photos','Saved for later'].includes(s.status))return 'hold';return 'collection'}
 function deskStatus(s){let c=deskCategory(s);if(c==='archived')return s.fulfilment?.paidAt?'Archived · paid and fulfilled':'Archived / deleted';if(c==='cancelled')return 'Cancelled';if(s.status==='Editing order')return 'Guest editing order';if(c==='ready'&&s.fulfilment?.paidAt)return 'Paid · fulfilment pending';if(c==='ready'&&s.staffReviewStartedAt)return 'Staff reviewing order';return c==='ready'?'Ready for payment':c==='completed'?'Demo completed':c==='hold'?(s.status==='Waiting for more photos'?'Waiting for more photos':'Saved / on hold'):'Collection in progress'}
 function deskRecords(){requireEmployee();let rank={ready:0,hold:1,collection:2,completed:3,cancelled:4,archived:5};return Object.values(offlineData().stays).filter(s=>!s.archivedAt||adminActive()).sort((a,b)=>rank[deskCategory(a)]-rank[deskCategory(b)]||String(a.departure).localeCompare(String(b.departure))||String(a.surname).localeCompare(String(b.surname)))}
 function fileCollectionHistory(s,d=offlineData()){return (d.staffAudit||[]).filter(a=>a.orderId===s.id&&['Collected order originals','Collected all identified originals for upsell','Collected all identified originals'].includes(a.action)).slice().reverse()}
function fileCollectionStatus(s,d=offlineData()){let pr=printExportHistory(s,d)[0],printStatus=pr?`<div class="collected-file-status"><b>Print files prepared</b><span data-no-i18n>${esc(pr.detail)}</span><small data-no-i18n>${esc(pr.staff?.name||'Staff')} · ${esc(staffTime(pr.at))}</small></div>`:'',a=fileCollectionHistory(s,d)[0];if(a)return `<div class="collected-file-status"><b>Files collected</b><span data-no-i18n>${esc(a.detail)}</span><small data-no-i18n>${esc(a.staff?.name||'Staff')} · ${esc(staffTime(a.at))}</small></div>${printStatus}`;return `${printStatus||`<span class="small muted">${recordCanCollect(s)?'Not collected yet':'—'}</span>`}`}
function fileCollectionCard(s){let h=fileCollectionHistory(s);return `<section class="card staff-file-history"><h2>File collection history</h2>${h.length?h.map(a=>`<div class="staff-file-line"><strong>Files collected · ${esc(a.staff?.name||'Staff')}</strong><span data-no-i18n>${esc(a.detail)}</span><small class="muted" data-no-i18n>${esc(staffTime(a.at))}</small></div>`).join(''):'<p class="muted">No originals collected for this order yet.</p>'}<p class="small muted">Find the recorded order folder inside the destination selected during file collection.</p></section>`}
function deskRows(){let query=surnameKey(deskQuery),d=offlineData();return deskRecords().filter(s=>(deskFilter==='all'?deskCategory(s)!=='archived':deskFilter==='filecollections'?deskCategory(s)!=='archived'&&(fileCollectionHistory(s,d).length>0||printExportHistory(s,d).length>0):deskCategory(s)===deskFilter)&&(!query||([s.surname,s.name,orderReference(s),legacyOrderReference(s)].some(x=>surnameKey(x).includes(query))||([orderReference(s),legacyOrderReference(s)].some(x=>orderReferenceKey(x).includes(orderReferenceKey(query)))&&!!orderReferenceKey(query))))).map(s=>{let a=offlineState(s).stats,c=deskCategory(s);return `<tr><td><b data-no-i18n>${esc(s.surname)}</b><div class="tiny muted desk-ref" data-no-i18n>${esc(orderReference(s))}</div></td><td><span class="desk-status ${c}">${deskStatus(s)}</span>${s.lastStaffAction?`<div class="tiny muted" data-no-i18n>${esc(s.lastStaffAction.staff?.name||'')}</div>`:''}</td><td class="desk-meta" data-no-i18n>${esc(s.arrival)} → ${esc(s.departure)}${boatTimeFor(s)?`<div class="gold tiny desk-boat-time">Boat: ${esc(boatTimeFor(s))}</div>${!recordClosed(s)&&s.status!=='Demo completed'?(lastOrderOverrideValid(s)?'<div class="success tiny">Late order approved</div>':lastOrderState(s).kind==='closed'?'<div class="gold tiny">Last orders closed</div>':lastOrderState(s).kind==='warning'?`<div class="gold tiny">Last orders ${esc(lastOrderState(s).label)}</div>`:''):''}`:''}</td><td><span data-no-i18n>${a.photos}</span> photos · <span data-no-i18n>${a.videos}</span> videos</td><td>${fileCollectionStatus(s,d)}</td><td>${recordButtons(s,true)}</td></tr>`}).join('')||'<tr><td colspan="6" class="desk-empty">No matching records.</td></tr>'}
 function staffDeskPage(){if(deskMode==='employees')return employeePage();if(deskMode==='activity')return activityPage();let records=deskRecords(),tabs=[['all','All records'],['ready','Orders awaiting staff'],['hold','Holds'],['collection','Collections'],['filecollections','Collected files'],['completed','Completed orders'],['cancelled','Cancelled orders'],...(adminActive()?[['archived','Archived records']]:[])];return `<main class="main staff-desk"><div class="between desk-heading"><div><div class="kicker">STAFF ONLY</div><h1>Guest orders & collections</h1><p>Review orders awaiting payment, find saved collections, manage holds and collect original files.</p></div>${btn('Refresh','deskrefresh')}</div>${employeeNav()}<div class="desk-controls"><input id="desk-search" class="input desk-search" aria-label="Search surname or order reference" placeholder="Search surname or order reference" value="${esc(deskQuery)}" autocomplete="off"><div class="desk-tabs">${tabs.map(([k,label])=>`<button data-action="deskfilter:${k}" class="${deskFilter===k?'active':''}" aria-pressed="${deskFilter===k}"><span>${label}</span><span class="desk-count" data-no-i18n>${records.filter(s=>k==='all'?deskCategory(s)!=='archived':k==='filecollections'?deskCategory(s)!=='archived'&&(fileCollectionHistory(s).length>0||printExportHistory(s).length>0):deskCategory(s)===k).length}</span></button>`).join('')}</div></div><div class="desk-table-wrap"><table class="desk-table"><thead><tr><th>Order / collection</th><th>Status</th><th>Stay dates</th><th>Media</th><th>File collection</th><th>Actions</th></tr></thead><tbody id="desk-rows">${deskRows()}</tbody></table></div><p class="desk-local">Local browser only. Shared staff access across workstations requires the dedicated Memories LAN server.</p></main>`}
 async function enterStaffDesk(){clearTimeout(toast.timer);$('#toast').innerHTML='';staffReturnToken=token;staffSession=true;requireEmployee();deskFilter='all';deskQuery='';deskMode='orders';employeeQuery='';activityFilter='';showStaffDesk()}
 function showStaffDesk(){requireEmployee();staffCollectionView=false;deskMode='orders';token='';stay=null;stats={};stage=0;rows=[];page=0;focus=false;viewerId=null;modal.innerHTML='';resetFinder();staff=true;render()}
 async function openDeskRecord(id){staffCollectionView=false;let d=offlineData(),person=requireEmployee(d),s=d.stays[id];if(!s||s.archivedAt&&!adminActive())throw Error('Record not found');if(recordClosed(s)){addAudit(d,person,'Viewed closed record',s);offlineWrite(d);resetFinder();staff=true;focus=false;modal.innerHTML='';use({...offlineState(s),token:s.id});render();return}if(s.status==='Editing order'&&!window.confirm(window.TPSLocale.localize('The guest is editing this order. Take over and stop guest editing?')))return;if(s.status==='Editing order'||s.status==='Ready for staff'){let first=!s.staffReviewStartedAt;s.staffReviewStartedAt=s.staffReviewStartedAt||new Date().toISOString();if(first)s.staffReviewStartedBy=staffSnapshot(person);s.status='Ready for staff';s.stage=8;s.version++;s.lastStaffAction=addAudit(d,person,first?'Started staff review':'Opened order for review',s); }else addAudit(d,person,'Opened record',s);offlineWrite(d);resetFinder();staff=true;focus=false;modal.innerHTML='';use({...offlineState(s),token:s.id});if(isFinalStay(s))stage=8;else{staffCollectionView=true;if(stage===0&&collectionCount())finderScope='identified';}if(s.status!=='Demo completed')await load();render()}
 async function lockStaffDesk(){staffCollectionView=false;printJob=null;collectJob=null;collectSource=null;collectDestination=null;let returnToken=staffReturnToken,d=offlineData(),p=currentEmployee(d);if(p){addAudit(d,p,'Signed out');offlineWrite(d)}staffIdentity=null;deskMode='orders';staffSession=false;staffReturnToken='';kioskWelcome=true;token='';stay=null;stats={};rows=[];stage=0;focus=false;modal.innerHTML='';resetFinder();if(returnToken){let s=offlineData().stays[returnToken];if(s){use({...offlineState(s),token:s.id});if(!isFinalStay(s))await load()}}render()}
 function staffCompletedPage(){let o=stay.completedOrder||{},products=o.products||stay.products||[],files=o.photoIds||[],prints=o.standardPrints||[],bonus=o.printOrder?.lines||[];return `<main class="main staff-desk"><div class="desk-heading"><div class="kicker">STAFF ONLY · COMPLETED DEMO ORDER</div><h1 data-no-i18n>${esc(stay.name)} · ${esc(orderReference(stay))}</h1><p>Saved completion record. Demo completion does not process payment, print or send email. Use Collect order files to prepare originals separately.</p>${o.completedBy?`<p data-no-i18n>Completed by ${esc(o.completedBy.name)}</p>`:''}${recordButtons(stay,false)} ${btn('Order activity','orderactivity','smallbtn')}</div><div class="card"><h2>Order total</h2><div class="price gold" data-no-i18n>${Number.isFinite(o.total)?money(o.total):'—'}</div><p data-no-i18n>${esc(o.completedAt?new Date(o.completedAt).toLocaleString('en-AU',{timeZone:'Australia/Brisbane'}):'')}</p><p class="small gold">Boat departure: ${esc(boatTimeFor(stay)||'Not provided')}</p><div class="rule"></div><h3>Digital files</h3><p data-no-i18n>${files.length?files.map(id=>'#'+id).join(', '):'—'}</p>${o.staffDeal?`<div class="lineitem"><span>Agreed additional digital photographs · <span data-no-i18n>${o.staffDeal.ids.length}</span>${o.staffDeal.priceSource==='manual'?' · Manual price':''}</span><b data-no-i18n>${money(o.staffDeal.extra)}</b></div>`:''}<h3>Prints</h3>${[...prints,...bonus].map(l=>`<div class="lineitem"><span data-no-i18n>#${l.id} · ${esc(l.size)}</span><b data-no-i18n>× ${l.n}</b></div>`).join('')||'<p>None</p>'}<h3>Complimentary gifts</h3>${(o.freeGifts||[]).map(g=>`<div class="lineitem"><span>${esc(freeGiftCatalogue[g.giftId]?.name||'Gift')} · #${g.mediaId} · ${giftFulfilmentText(g)}${g.staff?' · Offered by '+esc(g.staff.name):''}</span><b>FREE</b></div>`).join('')||'<p>None</p>'}<h3>Additional wall art and gifts</h3>${products.map(p=>`<div class="lineitem"><span>${esc(p.name)} · <span data-no-i18n>#${p.mediaId}</span>${giftOrderNote(p)}</span><b data-no-i18n>${money(p.chargedPrice??productCost(p))}</b></div>`).join('')||'<p>None</p>'}${o.giftDelivery?`<div class="lineitem"><span>Gift delivery</span><b data-no-i18n>${money(o.giftDelivery)}</b></div>`:''}<h3>Professional videos</h3><p data-no-i18n>${(o.selectedVideoIds||allIdentified().filter(m=>m.kind==='video'&&m.event!==hireEvent&&m.selected).map(m=>m.id)).map(id=>'#'+id).join(', ')||'—'}</p></div>${printExportCard(stay)}${fileCollectionCard(stay)}<div class="card"><h2>Identified media</h2><div class="staff-collection-grid">${allIdentified().map(m=>`<figure><img loading="lazy" src="${img(m,true)}" alt="Watermarked preview"><figcaption data-no-i18n>#${m.id} · ${esc(m.event)}</figcaption></figure>`).join('')}</div></div>${btn('Back to staff desk','deskback','primary')}</main>`}

function staffDealPanel(){if(!staff||stage!==8)return '';let accepted=validDeal(),d=dealProposal();if(!privateDealOpen)return d||accepted?`<div class="card"><div class="between"><div><h3>Staff sales tools</h3><p class="small muted">Private review. Open only on a staff-facing screen.</p></div>${btn('Open private review','dealshow')}</div></div>`:'';if(!d&&!accepted)return '';let q=accepted||d,suggested=q.suggestedExtra??q.extra;return `<section class="card staff-offer"><div class="between"><div><div class="upper gold">STAFF ONLY · DO NOT DISPLAY TO GUESTS</div><h2>Final offer · all remaining photos</h2></div>${btn('Hide private review','dealhide')}</div><div class="grid3"><div><div class="upper">Digital files chosen</div><div class="price">${q.chosen}</div></div><div><div class="upper">Remaining digital files</div><div class="price">${q.ids.length}</div></div><div><div class="upper">Total eligible photos</div><div class="price">${q.all}</div></div></div><div class="rule"></div><div class="lineitem"><span>Current photo package</span><b>${money(q.base)}</b></div><div class="lineitem"><span>Normal cost to add the rest</span><b>${money(q.normal)}</b></div><div class="lineitem"><span>Suggested additional charge (${q.percent}% off)</span><b class="gold">${money(suggested)}</b></div>${accepted?`<div class="lineitem"><span>Agreed additional charge${q.priceSource==='manual'?' · Manual price':''}</span><b class="gold" data-no-i18n>${money(q.extra)}</b></div>`:`<div class="lineitem deal-price-row"><label for="dealprice"><strong>Agreed additional charge ($)</strong><small class="muted">Change this amount if you negotiate a different price.</small></label><div class="deal-price-controls"><input class="input" id="dealprice" type="number" inputmode="decimal" min="0" max="${q.normal}" step="0.01" value="${suggested.toFixed(2)}" aria-label="Agreed additional charge ($)" aria-describedby="dealprice-error"><button type="button" class="smallbtn" data-action="dealreset">Use suggested price</button></div></div><p id="dealprice-error" class="small gold" role="status" hidden></p>`}<div class="lineitem"><span>New photo total</span><b id="deal-photo-total" data-no-i18n>${money(q.total)}</b></div><div class="lineitem"><span>Guest saving</span><b id="deal-guest-saving" data-no-i18n>${money(q.saving)}</b></div><p class="small">Additional eligible photos are digital JPEGs only. Existing selections and prices for prints, videos, portraits, camera hire, wall art and gifts are unchanged. Check group eligibility and compare Ultimate before offering.</p>${accepted?`<div class="notice success">Staff offer accepted and recorded.</div>${stay.status==='Demo completed'?'':btn('Remove staff offer','dealremove')}`:`<label class="ultimate-confirm"><input id="dealconfirm" type="checkbox"><span>I have checked the photographs and the guest has accepted this offer.</span></label><button type="button" data-action="dealaccept" class="goldbtn" disabled>Apply agreed offer</button>`}</section>`}
function syncDealPrice(changed=false){let input=$('#dealprice'),confirm=$('#dealconfirm'),apply=$('[data-action="dealaccept"]'),err=$('#dealprice-error'),d=dealProposal();if(!staffSession||!privateDealOpen||!input||!confirm||!apply||!err||!d)return;if(changed)confirm.checked=false;let value;try{if(input.validity.badInput||input.validity.stepMismatch||input.validity.rangeOverflow||input.validity.rangeUnderflow)throw Error('Agreed charge must be between $0 and the normal cost to add the remaining photos.');value=agreedDealPrice(d,input.value);err.hidden=true;err.textContent='';input.removeAttribute('aria-invalid')}catch(e){err.hidden=false;err.textContent=window.TPSLocale.localize(e.message);input.setAttribute('aria-invalid','true')}$('#deal-photo-total').textContent=value?money(value.total):'—';$('#deal-guest-saving').textContent=value?money(value.saving):'—';apply.disabled=!value||!confirm.checked;}
function quoteSlots(){return stats.packagePhotos?Math.max(standardCounts().items,stay?.package||0):0}
function photoQuote(){let u=activeUltimate();return u?{n:stats.packagePhotos||0,p:ultimateCost(u),ultimate:true,parts:[]}:recommend(quoteSlots())}
function ultimateSummary(){let u=activeUltimate();return u?`${u.adults} × $80 + ${u.children} × $40 + ${u.infants} × $0`:''}
function ultimateCard(){let u=activeUltimate();return `<section class="card ultimate-card" aria-label="Ultimate Package"><div class="ultimate-head"><div><div class="upper gold">ALL QUALIFYING DIGITAL PHOTOS</div><h2>The Ultimate Package</h2><p>All qualifying digital photos plus one bonus 6×4″ print per person.</p></div>${u?'<span class="tag gold">Selected</span>':''}</div><form id="ultimateform"><p class="ultimate-rule">Please enter the number of adults, children and infants appearing in your photographs.</p><div class="ultimate-rates">${[['adults','Adults · 16 years and over',80],['children','Children · 3–15 years',40],['infants','Infants · under 3 years',0]].map(([k,label,rate])=>`<label class="ultimate-rate"><span>${label}</span><strong>${rate?money(rate)+' each':'FREE'}</strong><span class="small muted">${({adults:"Number of adults in photos",children:"Number of children in photos",infants:"Number of infants in photos"})[k]}</span><input class="input" type="number" inputmode="numeric" min="0" max="99" step="1" name="${k}" value="${u?.[k]||0}" required></label>`).join('')}</div><h3 class="ultimate-conditions-title">Package conditions</h3><p class="small ultimate-rule">All people appearing in your photographs must be included in the Ultimate Package. Group photographs featuring people who are not included in your package are excluded but may be purchased separately.</p><label class="ultimate-confirm"><input type="checkbox" name="confirmed" required ${u?'checked':''}> <span>I confirm that I have included everyone appearing in the photographs I wish to receive.</span></label><div class="ultimate-bottom"><div><span class="upper">Your group price</span><strong id="ultimate-total" class="price gold" data-no-i18n>${u?money(ultimateCost(u)):'—'}</strong><span class="small muted" id="ultimate-included">${u?stats.packagePhotos+' photos · '+ultimatePeople(u)+' bonus prints':'Enter your group numbers'}</span></div><button class="goldbtn" type="submit">${u?'Update Ultimate Package':'Choose Ultimate Package'}</button>${u?btn('Remove Ultimate Package','ultimateclear'):''}</div></form><p class="small muted">Staff will confirm eligibility, people and bonus print choices. Professional videos, private portraits and camera hire footage are not included in this demo package. Wall art and gifts cost extra.</p></section>`}
function totalMediaText(){return `${stats.photos||0} photos + ${stats.videos||0} videos identified`}
function hireRequests(){return allIdentified().filter(m=>m.event===hireEvent&&!isHirePaid(m)&&m.selected)}
function hireLogin(){modal.innerHTML=`<div class="overlay"><div class="dialog"><div class="between"><h2>Private action camera footage</h2>${btn('Cancel','close')}</div><p>Link a hire to this stay to view your own watermarked footage. Camera footage is sold separately through the camera hire system.</p><form id="hirelogin"><label>Booking surname<input class="input" name="surname" required maxlength="100" value="${esc(stay.surname)}" autocomplete="off"></label><label>Private hire reference<input class="input" name="code" type="password" required autocomplete="off"></label><button class="primary" style="margin-top:12px">Link my hire</button></form><p class="small muted">Demo booking surname Morgan: 6382 (not purchased), 6383 (already purchased). No real hire data is connected.</p></div></div>`}

function saveStayDialog(){modal.innerHTML=`<div class="overlay"><div class="dialog" role="dialog" aria-modal="true"><div class="between"><h2>Save your memories</h2>${btn('Cancel','close')}</div><p>Return to any viewing station in the finished system using your surname and chosen PIN. This demo stores the stay in this browser only.</p><div class="card"><div class="upper">Collection surname</div><h2 data-no-i18n>${esc(stay.surname)}</h2><p class="small">${esc(totalMediaText())} · all choices and ratings retained</p></div><form id="savepin"><label>Choose a four-digit PIN<input class="input" name="pin" type="password" required inputmode="numeric" pattern="[0-9]{4}" maxlength="4" autocomplete="off" placeholder="4 digits"></label><label>Confirm PIN<input class="input" name="confirm" type="password" required inputmode="numeric" pattern="[0-9]{4}" maxlength="4" autocomplete="off" placeholder="Repeat PIN"></label><div class="row" style="margin-top:12px"><button class="primary">Save &amp; return later</button>${validPin(stay.pin)?btn('Keep existing PIN','savekeep'):''}</div></form><p class="tiny muted">Your PIN is linked to your surname. Choose a code you can remember.</p></div></div>`;modal.querySelector('[name="pin"]')?.focus()}
async function finishSave(pin,confirm){use(await api('savepin',{pin,confirm}));render();modal.innerHTML=`<div class="overlay"><div class="dialog" role="dialog" aria-modal="true"><div class="upper success">Collection saved</div><h2>See you again soon!</h2><p>Use the surname <b data-no-i18n>${esc(stay.surname)}</b> and your chosen PIN to resume.</p><p>${esc(totalMediaText())}. Your selection, ratings and products have been retained.</p><div class="row">${btn('Return to welcome screen','savehome','primary')}${btn('Continue viewing','close')}</div><p class="tiny muted">Local demo only · not synced to another computer.</p></div></div>`}
function resetFinder(){refineMulti=false;staff=staffSession;privateDealOpen=false;clearBulk();event='';date='';session='';photographer='';mediaKind='';page=0;hero=null;compare=[];displayAdmin=false;finderScope='library';restoredCollection=false;}
function collectionCount(){return (stats.photos||0)+(stats.videos||0)}
function collectionLabel(){return 'My collection ('+collectionCount()+')'}
function finderEvents(){if(finderScope!=='identified')return visibleEvents();let found=new Set(allIdentified().map(m=>m.event));return ev.filter(e=>found.has(e))}
async function setFinderScope(scope,restored=false){if(!stay)return;resetFinder();finderScope=scope==='identified'?'identified':'library';restoredCollection=restored&&finderScope==='identified'&&!staffSession;if(stage!==0)use(await api('stage',{stage:0,rememberStage:true}));await load();render();if($('.librarypane'))$('.librarypane').scrollTop=0;}
function eventSettings(){requireAdmin();displayAdmin=true;modal.innerHTML=`<div class="overlay"><div class="dialog" role="dialog" aria-modal="true"><div class="between"><h2>Event display · Admin</h2>${btn('Close','close')}</div><p>Choose which events appear on the main guest finder and in service promotions. Existing identified public media stays in saved collections.</p><div class="card">${ev.map(e=>`<div class="between event-setting"><div><b>${esc(e)}</b><div class="tiny muted">${e===portraitEvent?'Private · already paid; extra products available':e===hireEvent?'Private · separately priced footage':e===whaleEvent?'Seasonal · switch on when in season':'Public event'}</div></div><label class="display-switch"><input type="checkbox" data-display-event="${esc(e)}" ${eventDisplay[e]?'checked':''}> <span>${eventDisplay[e]?'Shown':'Hidden'}</span></label></div>`).join('')}</div><p class="tiny muted">Local demo settings only. Production will publish these centrally to all workstations.</p><div class="row">${btn('Restore defaults','displaydefaults')}${btn('Offer settings','offersettings')}${btn('Free gift settings','freegiftsettings')}${btn('Network storage','networksettings')}${btn('Done','close','primary')}</div></div></div>`}
function adminLogin(){if(staffSession){requireAdmin();eventSettings();return}modal.innerHTML=`<div class="overlay"><div class="dialog"><div class="between"><h2>Event display settings</h2>${btn('Cancel','close')}</div><p>Administrator sign-in required.</p><form id="displaylogin"><label>Administrator PIN<input name="pin" class="input" type="password" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" required autocomplete="off"></label><button class="primary" style="margin-top:12px">Open settings</button></form></div></div>`;modal.querySelector('[name=pin]')?.focus()}
function portraitLogin(){modal.innerHTML=`<div class="overlay"><div class="dialog" role="dialog" aria-modal="true"><div class="between"><h2>Private family portraits</h2>${btn('Cancel','close')}</div><p>Enter your private session access code. Other guests' portrait sessions will never be listed in the main gallery.</p><form id="portraitlogin"><label>Booking surname<input class="input" name="surname" required maxlength="100" value="${esc(stay.surname)}" autocomplete="off"></label><label>Session access code<input class="input" name="code" type="password" required autocomplete="off" inputmode="numeric"></label><button class="primary" style="margin-top:12px">Unlock my session</button></form><p class="small muted" style="margin-top:12px">Demo only: booking surname Morgan, portrait code 7284 (today). After releasing tomorrow's demo portrait session, use code 7285 for that session.</p>${isMorganDemo(stay)&&!stay.released?btn('Simulate new portrait photos','release','smallbtn ghost'):''}</div></div>`}

const thumbPresets={S:110,M:175,L:260,XL:360,XXL:520};try{let saved=Number(localStorage.getItem('TPS.Memories.ThumbSize'));if(saved>0)thumbSize=Object.values(thumbPresets).reduce((best,n)=>Math.abs(n-saved)<Math.abs(best-saved)?n:best,175)}catch(e){}
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=n=>'$'+Number(n).toLocaleString('en-AU');const btn=(s,a,cls='')=>`<button type="button" class="${cls}" data-action="${esc(a)}">${esc(s)}</button>`;
const staffCog=(cls='')=>`<button type="button" class="smallbtn staff-cog ${cls}" data-action="staffunlock" title="Staff access" aria-label="Staff access"><svg viewBox="0 0 24 24" width="23" height="23" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 2.7h-1.3l-.5 2.1a7.4 7.4 0 0 0-1.9.8L6.4 4.4 4.5 6.3l1.2 1.9a7.4 7.4 0 0 0-.8 1.9l-2.2.5v2.8l2.2.5a7.4 7.4 0 0 0 .8 1.9l-1.2 1.9 1.9 1.9 1.9-1.2a7.4 7.4 0 0 0 1.9.8l.5 2.1h2.6l.5-2.1a7.4 7.4 0 0 0 1.9-.8l1.9 1.2 1.9-1.9-1.2-1.9a7.4 7.4 0 0 0 .8-1.9l2.2-.5v-2.8l-2.2-.5a7.4 7.4 0 0 0-.8-1.9l1.2-1.9-1.9-1.9-1.9 1.2a7.4 7.4 0 0 0-1.9-.8l-.5-2.1H12Z"/><circle cx="12" cy="12" r="3.15"/></svg></button>`;
const img=(m,thumb=false)=>{let prefix=(thumb?'thumb-':'')+m.asset;return offlineAssets[prefix+(m.kind==='photo'?'-'+(m.orientation||'landscape'):'')+'.jpg']||offlineAssets[prefix+'.jpg']};
const addDays=(d,n)=>{let t=new Date(d+'T12:00:00Z');t.setUTCDate(t.getUTCDate()+n);return t.toISOString().slice(0,10)};
function brisbaneToday(){const p=new Intl.DateTimeFormat('en-AU',{timeZone:'Australia/Brisbane',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(x=>x.type===k).value).join('-')}
function recentDates(s=stay){let d=brisbaneToday();return Array.from({length:s?.mediaMode==='published'?mediaStatus().days:8},(_,i)=>addDays(d,-i))}
function dateLabel(d,days){let t=new Date(d+'T12:00:00Z'),n=t.getUTCDate(),suffix=n%100>=11&&n%100<=13?'th':({1:'st',2:'nd',3:'rd'}[n%10]||'th'),weekday=['SUN','MON','TUES','WED','THURS','FRI','SAT'][t.getUTCDay()],month=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][t.getUTCMonth()];return d===days[0]?'TODAY':d===days[1]?'YESTERDAY':weekday+' '+n+suffix+' '+month+' '+t.getUTCFullYear()}
function dateOptions(collection){let days=recentDates();return days.map(d=>`<option value="${d}" ${date===d?'selected':''}>${dateLabel(d,days)}</option>`).join('')+`<option value="" ${!date?'selected':''}>${collection?'All saved dates':'All recent dates'}</option>`}

async function api(path,body){return offlineApi(path,body)}
function use(v){if(v.token)token=v.token;if(v.stay){stay=v.stay;stats=v.stats;stage=isFinalStay(stay)&&!staffSession?8:stay.stage===4&&!activeUltimate(stay)?5:stay.stage;if((stage===5||stage===6)&&!stats.photos)stage=7;}}
function toast(t){notice=t;$('#toast').innerHTML=`<div class="toast">${esc(t)}</div>`;clearTimeout(toast.timer);toast.timer=setTimeout(()=>{$('#toast').innerHTML=''},3500)}
function defaultEdit(){return TPSGuestEdits.defaults()}
function recommend(n){if(!n)return{n:0,p:0,parts:[]};let cap=Math.max(n+20,40), dp=[{p:0,parts:[]}];for(let k=1;k<=cap;k++){dp[k]=packs.filter(([a])=>a<=k).map(([a,p])=>({p:dp[k-a].p+p,parts:[...dp[k-a].parts,a]})).sort((a,b)=>a.p-b.p||a.parts.length-b.parts.length)[0]}let candidates=dp.slice(n).map((o,i)=>({...o,n:i+n})).sort((a,b)=>a.p-b.p||a.n-b.n),best=candidates[0];best.up=candidates.filter(x=>x.p>best.p&&x.n>best.n&&x.n<=stats.packagePhotos).sort((a,b)=>a.p-b.p||b.n-a.n)[0];return best}
function quote(){let r=photoQuote(),pr=printOrder(),d=staff&&stage===8?validDeal():null;return (d?d.total:r.p)+(stats.selectedVideos||0)*50+pr.fee+pr.upgrades+(stay?.products||[]).filter(p=>mediaAllowed(stay,offlineMedia(p.mediaId))).reduce((t,p)=>t+productCost(p),0)+giftShipping()}
function selectedRow(){return rows.find(r=>r.id===hero)||rows[0]}
function countByEvent(e){return Object.entries(stay?.choices||{}).filter(([id,c])=>c.identified&&rows.find(r=>r.id===Number(id)&&r.event===e)).length}
async function load(){if(!stay)return;if(stage===0&&date&&!recentDates().includes(date))date='';let scope=stage===0?finderScope:stage===3?filterScope:'identified';let q=new URLSearchParams({scope,page:String(page),event:stage===0?event:'',date:stage===0?date:'',session:stage===0?session:'',photographer:stage===0?photographer:'',rating:String(stage===3?rating:0),sort:stage===3?sort:'',kind:stage===0?mediaKind:''});let d=await api('media?'+q);rows=d.rows;page=d.page;total=d.total;if(!rows.some(x=>x.id===hero))hero=rows[0]?.id??null;compare=compare.filter(id=>rows.some(x=>x.id===id));if(stage===3){let matching=new Set(refineMatchingMedia().map(x=>x.id));for(let id of bulkIds)if(!matching.has(id))bulkIds.delete(id);if(!matching.has(bulkAnchor))bulkAnchor=null;if(bulkIds.size&&!bulkIds.has(hero)){let visibleSelected=rows.filter(m=>bulkIds.has(m.id));if(visibleSelected.length)hero=visibleSelected.at(-1).id}}}
async function refresh(){use(await api('state'));await load();render()}
async function change(path,b,loadRows=true){use(await api(path,b));if(loadRows)await load();render()}
async function go(s,status=''){if(!staffSession&&s===7&&stage!==7&&stage!==9&&giftPageAvailable())s=9;if(s===9&&(!giftPageAvailable()||staffSession))s=7;if(isFinalStay(stay)&&!staffSession)throw Error('Selection is complete.');if(stay?.status==='Demo completed')throw Error('Completed orders are read-only.');if(staffSession&&s===7&&isFinalStay(stay))s=8;if((stage===5||stage===6)&&(s===5||s===6)&&stats.photos){await change('stage',{stage:s,status},false);return}if(s===4&&!activeUltimate())s=5;if((s===5||s===6)&&!stats.photos)s=!staffSession&&giftPageAvailable()?9:7;if(s>3&&stage<=3&&standardIncomplete()){toast('Choose all package items or change your package before continuing.');s=3;status=''}if(s===8&&standardIncomplete()){toast('Choose all package items or change your package before continuing.');s=3;status=''}refineMulti=false;staff=staffSession;privateDealOpen=false;clearBulk();page=0;rating=0;await change('stage',{stage:s,status});}
 function renderHeader(){let finished=stay&&isFinalStay(stay)&&!staffSession,staffControls=staffSession?`${stay?btn('Back to staff desk','deskback','smallbtn'):''}${adminActive()?btn('Event display','displayadmin','smallbtn ghost')+btn('Free gift settings','freegiftsettings','smallbtn ghost')+btn('Print destination','printsettings','smallbtn ghost'):''}${btn('Lock staff screen','stafflock','smallbtn')}`:finished?'':`${btn('Event display','displayadmin','smallbtn ghost')}${staffCog('staff-entry')}`;return `<header class="header"><div class="brand"><div class="logo">TPS</div><div><div class="brandname">Memories</div><div class="brand-slogan memories-slogan">Because some memories deserve forever.</div></div></div><div class="row">${window.TPSLocale.selector()}<span class="tag gold">DEMO 0.6.46 · NO LIVE CONNECTIONS</span>${stay&&!finished&&!recordClosed(stay)&&stay.status!=='Demo completed'?btn(focus?'Show panels':'Focus view','focus','smallbtn'):''}${stay&&!finished&&stage===3&&!focus?btn(rightCollapsed?'Show order panel':'Hide order panel','righttoggle','smallbtn'):''}${stay&&!finished&&stage!==0&&stay.status!=='Demo completed'&&!staffSession?btn(collectionLabel(),'finderscope:identified','smallbtn'):''}${stay&&!finished&&!staffSession&&!guestEditing()?btn('Home / switch stay','home','smallbtn'):''}${staffControls}${finished?'':`<span class="tag">${staffSession?`<span>Signed in as</span> <span class="employee-who" data-no-i18n>${esc(currentEmployee()?.name||'Session expired')}</span>`:'GUEST'}</span>`}</div></header>`}
function stat(n,s){return `<div class="stat"><b>${n||0}</b><span class="tiny muted">${s}</span></div>`}

function left(){return `<aside class="side simple-stay"><div class="upper">Guest stay</div><h2 data-no-i18n>${esc(stay.name)}</h2><p class="small muted">Arrival: <span data-no-i18n>${esc(stay.arrival)}</span></p><div class="gold small">Departure: ${esc(stay.departure)}${boatTimeFor(stay)?' · ' + esc(boatTimeFor(stay)):''}</div><div class="rule"></div><div class="stats">${stat(stats.photos,'Identified photos')}${stat(stats.videos,'Identified videos')}</div>${stage===0?`<p class="small muted">${stats.packagePhotos||0} eligible · ${stats.portraitPhotos||0} prepaid portraits · ${stats.hireVideos||0} camera videos</p>`:''}<div class="rule"></div><div class="small muted">Saved stay access</div><div class="small">${validPin(stay.pin)?esc(stay.surname)+' · PIN ••••':'Choose a 4-digit PIN when saving'}</div><div class="sidebottom"><span class="small muted">Your choices are automatically saved in this demo.</span></div></aside>`}

function right(){if(stage===3&&!activeUltimate())return `<aside class="side right refine-order-panel">${standardSelectionPanel()}${stats.standardVideos?`<div class="small muted">${stats.selectedVideos||0} professional videos · ${money((stats.selectedVideos||0)*50)}</div>`:''}<div class="sidebottom">${btn(stats.photos?'Continue →':'Review order →','standardnext','primary block')}</div></aside>`;if(stage===3&&activeUltimate())return `<aside class="side right refine-order-panel"><div class="card"><div class="upper">Your photo package</div><h2 class="gold">Ultimate Package</h2><div class="price">${money(quote())}</div><p>${stats.packagePhotos} qualifying photos</p><p>${ultimatePeople(activeUltimate())} included prints</p></div><div class="sidebottom">${btn('Choose included prints →','go:4','primary block')}</div></aside>`;return `<aside class="side right"><div class="upper">Your order</div><div class="price gold">${money(quote())}</div><div class="small muted">${stay.products.length} additional products</div>${stay.products.length?`<div class="rule"></div>${stay.products.map(p=>`<div class="lineitem"><span>${esc(p.name)}</span><b>${money(productCost(p))}</b></div>`).join('')}${giftDeliveryLine()}`:''}</aside>`}
function heading(k,t,d){if(/^\d\d ·/.test(k)&&stay)k=k.replace(/^\d\d/,stageNumber(stage));return `<div class="hgroup"><div class="kicker">${k}</div><h1>${t}</h1><p>${d}</p></div>`}
let kioskWelcome=true;
function kioskAttract(){
 let scenes=[['activity-atv.webp','ATV Quad Bikes'],['activity-desert.webp','Desert Safari'],['activity-dolphin.webp','Dolphin Feeding'],['sunset-promotion.jpg','Sunset Photos']];
 return `<main class="kiosk-attract"><button type="button" class="attract-touch" data-action="kioskstart" aria-label="Find your photos. Touch to continue."><div class="attract-scenes" aria-hidden="true">${scenes.map(([key],i)=>`<div class="attract-scene" style="--scene-delay:${i*5}s"><img src="${offlineAssets[key]}" alt=""></div>`).join('')}</div><div class="attract-shade"></div><div class="attract-brand"><div class="attract-logo"><img src="data:image/png;base64," alt="Tangalooma Photo Shop"></div><span class="memories-slogan">Because some memories deserve forever.</span></div><div class="attract-message"><span class="attract-kiosk-label">SELF-SERVICE KIOSK</span><h1>FIND YOUR PHOTOS</h1><span class="attract-cta"><svg width="30" height="30" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 13V5a2 2 0 0 1 4 0v7m0-3a2 2 0 0 1 4 0v3m0-2a2 2 0 0 1 4 0v4a7 7 0 0 1-7 7h-2c-2 0-3-1-4-3l-4-5a2 2 0 0 1 3-2l2 2"/></svg> Touch screen to continue →</span></div></button><div class="attract-staff">${staffCog('ghost')}</div><small class="attract-demo">OFFLINE DEMO · Sample imagery</small></main>`;
}

function home(){return `<main class="main welcome-home" style="max-width:1100px;margin:auto"><div class="welcome-intro"><div class="welcome-topline">${btn('← Welcome','kioskwelcome','smallbtn ghost')}<span class="kicker">SELF-SERVICE KIOSK</span></div><h1>Relive your island adventure.</h1><p>Find all your photos and videos, then choose what you'd love to take home.</p></div><div class="grid2 welcome-options"><form class="card" id="newstay"><h2>Start a new collection</h2><p>Find your photos and videos from your stay.</p><label>Surname / family name<input class="input" name="surname" required placeholder="Enter your surname" maxlength="100" autocomplete="off"></label><div class="grid2"><label>Arrival<input class="input" name="arrival" type="date" required value="${addDays(today,-2)}"></label><label>Departure<input class="input" name="departure" type="date" required value="${addDays(today,2)}"></label></div><label class="welcome-boat-time">Boat departure time <span class="muted small">(optional)</span><input class="input" name="departureTime" type="time" step="60" aria-label="Boat departure time (optional)"><small class="muted">Leave blank if you’re not sure yet.</small></label><p class="small">Choose your own four-digit PIN when you save.</p><button class="primary welcome-action" type="submit">Start new collection →</button></form><form class="card" id="resume"><h2>Resume / retrieve a collection</h2><p>Retrieve your saved collection using your surname and PIN.</p><label>Surname / family name<input class="input" name="surname" required placeholder="Enter your surname" maxlength="100" autocomplete="off"></label><label>Collection PIN<input class="input" name="pin" type="password" required placeholder="4 digits" inputmode="numeric" pattern="[0-9]{4,6}" maxlength="6" autocomplete="off"></label><p class="small">Your identified media, ratings and selections will be restored.</p><button class="primary welcome-action" type="submit">Resume collection →</button></form></div><p class="small welcome-demo muted">Offline demo only · To test an existing collection, use surname <b>Morgan</b> and PIN <b>4821</b> (unless changed). Use fictional guest data only. Saved collections stay in this browser; no live connections.</p><div class="welcome-staff-access">${staffCog('staff-entry')}</div></main>`}
function options(vals,v){return vals.map(x=>`<option ${x===v?'selected':''} value="${esc(x)}">${esc(x||'All')}</option>`).join('')}
function mineHeader(m){return `<span class="mine-header">${m.identified?'<span class="mine-badge" data-no-i18n>✓ MINE</span>':''}</span>`}
function mediaCaption(m,status=''){return `<span class="cap filename-cap"><span class="media-filename" data-no-i18n>${esc(m.filename||('Media #'+m.id))}</span>${status?`<span class="media-caption-status">${esc(status)}</span>`:''}</span>`}
function thumbnail(m,ident){let c=m.identified?'chosen mine-photo':'';return `<button class="photo ${ident?c:m.selected?'buy':''} ${hero===m.id?'focused':''}" data-bulk-id="${m.id}" data-orientation="${m.orientation}" data-action="${ident?(m.identified||finderScope==='identified'?'openmedia':'identify'):'hero'}:${m.id}" title="${esc(m.filename)}">${ident?mineHeader(m):''}<span class="thumb-image"><img loading="lazy" draggable="false" src="${img(m,true)}" alt="Sample ${esc(m.event)}">${m.kind==='video'?'<span class="video-badge">▶ VIDEO · 0:04</span>':''}</span>${mediaCaption(m,(!ident||finderScope==='identified')&&m.rating?'★'.repeat(m.rating):'')}</button>`}
function tileMark(m,ident){if(!ident&&(m.event===portraitEvent||isHirePaid(m)||activeUltimate()&&isPackagePhoto(m)))return '';let on=ident?m.identified:m.selected,label=ident?(on?'Remove from collection':'Add to collection'):(on?'Remove purchase selection':'Select for purchase');return `<button type="button" class="tile-mark ${on?'remove-mark':'add-mark'}" data-action="${ident?'tileidentify':'tilepurchase'}:${m.id}" title="${label}" aria-label="${label}">${on?'−':'+'}</button>`}
function finderTile(m){return `<div class="finder-tile">${m.kind==='video'?`<button class="photo ${m.identified?'chosen mine-photo':''}" data-bulk-id="${m.id}" data-orientation="${m.orientation}" data-action="openmedia:${m.id}" title="${esc(m.filename)}" aria-label="Play video ${esc(m.filename)}">${mineHeader(m)}<span class="thumb-image"><img loading="lazy" draggable="false" src="${img(m,true)}" alt="Watermarked video thumbnail"><span class="video-badge">▶ VIDEO · 0:04</span></span>${mediaCaption(m)}</button>`:thumbnail(m,true)}<button type="button" class="open-media" title="Open large preview" aria-label="Open large preview ${esc(m.filename)}" data-action="openmedia:${m.id}">⛶</button>${tileMark(m,true)}</div>`}
function thumbControl(){return `<div class="thumb-control" role="group" aria-label="Thumbnail size"><span>Thumbnail size</span><div class="thumb-presets">${Object.entries(thumbPresets).map(([k,n])=>`<button type="button" data-action="thumbpreset:${k}" class="${thumbSize===n?'active':''}" aria-pressed="${thumbSize===n}" title="${{S:'Small',M:'Medium',L:'Large',XL:'Extra large',XXL:'Double extra large'}[k]}">${k}</button>`).join('')}</div></div>`}
function viewerStatus(m){return m.identified?'✓ Identified as yours':'Not identified yet'}
function viewerButton(m){return m.identified?(finderScope==='identified'?'Remove from collection':'Remove from collection'):'＋ That’s us'}

function refineMatchingMedia(){if(!stay)return [];return allIdentified().filter(m=>(m.id<=49960||stay.released)&&!(m.rating<rating)&&(filterScope!=='purchase'||m.selected||activeUltimate()&&isPackagePhoto(m))).sort((a,b)=>(sort==='rating'?b.rating-a.rating:0)||b.date.localeCompare(a.date)||a.id-b.id)}
function selectedStandardIds(){return refineMatchingMedia().filter(m=>bulkIds.has(m.id)&&isPackagePhoto(m)).map(m=>m.id)}
function groupQuantityIds(id,eligible=selectedStandardIds()){return stage===3&&bulkIds.size>1&&bulkIds.has(id)&&eligible.includes(id)?eligible:[id]}
function quantityButtonState(ids,kind,value){
 let adding=kind==='file'?value===true:value===1;
 let enabled=kind==='file'?ids.some(id=>standardFormat(stay.choices[id]).file!==value):adding||ids.some(id=>standardFormat(stay.choices[id]).prints>0);
 if(adding&&stay.package>0&&standardCounts().items>=stay.package)enabled=false;
 let label=kind==='file'?(adding?'Add digital file':'Remove digital file'):(adding?'Add print':'Remove print');
 if(ids.length>1)label=kind==='file'?(adding?'Add digital file to selected photos':'Remove digital files from selected photos'):(adding?'Add one print to each selected photo':'Remove one print from each selected photo');
 return {disabled:!enabled,label};
}
async function changeTileQuantity(id,kind,value){
 if(stage!==3||!bulkIds.has(id)||bulkIds.size<2||!isPackagePhoto(offlineMedia(id)))return editPreserveScroll(()=>change('item',{id,kind,...(kind==='file'?{value}:{delta:value})}));
 let targets=groupQuantityIds(id),ids=targets.filter(id=>{let f=standardFormat(stay.choices[id]);return kind==='file'?f.file!==value:value===1||f.prints>0});
 if(!ids.length)return;
 if((kind==='file'?value:value===1)&&stay.package>0&&ids.length>Math.max(0,stay.package-standardCounts().items))throw Error('Selected items exceed the remaining package allowance. Select fewer photos or change your package.');
 return editPreserveScroll(()=>change('itembatch',{ids,kind,...(kind==='file'?{value}:{delta:value})}));
}
function selectAllRefine(){if(stage!==3)return;let ms=refineMatchingMedia();bulkIds.clear();for(let m of ms)bulkIds.add(m.id);bulkAnchor=ms[0]?.id??null;hero=rows[0]?.id??null;refineMulti=true;syncBulk()}
function clearBulk(){bulkIds.clear();bulkAnchor=null;syncBulk()}
function syncBulk(){
 document.querySelectorAll('[data-bulk-id]').forEach(el=>{let on=bulkIds.has(+el.dataset.bulkId);el.classList.toggle('bulk-mark',on);if(el.closest('.refine-tile')){el.closest('.refine-tile').classList.toggle('is-active',on);el.setAttribute('aria-pressed',String(on))}});
 document.querySelectorAll('[data-bulk-tools]').forEach(el=>el.hidden=el.classList.contains('refine-bulk')?(!bulkIds.size||bulkIds.size<2&&!refineMulti):!bulkIds.size);
 document.querySelectorAll('[data-bulk-count]').forEach(el=>el.textContent=window.TPSLocale.localize(`${bulkIds.size} selected for batch action`));
 if(stage===3){let n=bulkIds.size,selected=refineMatchingMedia().filter(m=>bulkIds.has(m.id)),photos=selected.filter(m=>m.kind==='photo').length,eligible=selected.filter(isPackagePhoto).length;
 let count=$('#refine-selection-count');if(count)count.textContent=window.TPSLocale.localize(`${n} selected`);
 for(let [action,disabled] of [['editopen',!photos],['compareopen',!n||n>6],['refineclear',!n],['refineselectall',!total],['refineselectpage',!rows.length]]){let b=document.querySelector('.refine-bar [data-action="'+action+'"]')||document.querySelector('.refine-selection-line [data-action="'+action+'"]');if(b)b.disabled=disabled}
 let multi=$('.refine-selection-line [data-action="refinemulti"]');if(multi){multi.classList.toggle('active',refineMulti);multi.setAttribute('aria-pressed',String(refineMulti))}
 let grid=$('.refine-grid');if(grid)grid.classList.toggle('multi-select-mode',refineMulti);
 for(let action of ['batchfile','batchprint']){let b=$('.refine-bulk [data-action="'+action+'"]');if(b)b.disabled=!eligible}
 let allowance=$('#refine-batch-allowance');if(allowance)allowance.textContent=stay.package>0&&!activeUltimate()?window.TPSLocale.localize(Math.max(0,stay.package-standardCounts().items)+' package items remaining'):'';
 let groupHint=$('#refine-group-quantity-hint');if(groupHint)groupHint.hidden=eligible<2||!!activeUltimate();
 let eligibleIds=selected.filter(isPackagePhoto).map(m=>m.id);
 document.querySelectorAll('.refine-grid [data-format-tile]').forEach(tile=>{
  let id=+tile.dataset.formatTile,ids=groupQuantityIds(id,eligibleIds);
  tile.classList.toggle('group-quantity',ids.length>1);
  for(let b of tile.querySelectorAll('button[data-action]')){
   let [action,rawId,rawValue]=b.dataset.action.split(':');
   if(!['itemfile','itemprint'].includes(action))continue;
   let state=quantityButtonState(ids,action==='itemfile'?'file':'print',action==='itemfile'?rawValue==='1':Number(rawValue));
   b.disabled=state.disabled;let label=window.TPSLocale.localize(state.label);b.title=label;b.setAttribute('aria-label',label);
  }
 });
 }
}
function refinePick(id,mode='single'){
 let i=rows.findIndex(m=>m.id===id);if(i<0)return;
 if(mode==='range'){let ms=refineMatchingMedia(),end=ms.findIndex(m=>m.id===id),start=ms.findIndex(m=>m.id===bulkAnchor);if(end<0)return;if(start<0){start=end;bulkAnchor=id}for(let m of ms.slice(Math.min(start,end),Math.max(start,end)+1))bulkIds.add(m.id)}
 else if(mode==='toggle'){if(bulkIds.has(id))bulkIds.delete(id);else bulkIds.add(id);bulkAnchor=id}
 else{bulkIds.clear();bulkIds.add(id);bulkAnchor=id}
 hero=bulkIds.has(id)?id:([...bulkIds].at(-1)??null);syncBulk();
}
function bulkPick(id,range){if(stage===3){refinePick(id,range?'range':'toggle');return}let i=rows.findIndex(m=>m.id===id);if(i<0)return;if(range){let start=rows.findIndex(m=>m.id===bulkAnchor);if(start<0)start=i;rows.slice(Math.min(start,i),Math.max(start,i)+1).forEach(m=>bulkIds.add(m.id));if(bulkAnchor===null)bulkAnchor=id}else{if(bulkIds.has(id))bulkIds.delete(id);else bulkIds.add(id);bulkAnchor=id}syncBulk()}
function bulkTools(refine=false){return `<div class="bulk-tools ${refine?'refine-bulk':''}" data-bulk-tools ${bulkIds.size?'':'hidden'}><b data-bulk-count>${bulkIds.size} selected for batch action</b>${refine?(!activeUltimate()?btn('Add digital files','batchfile','primary')+btn('Add one print each','batchprint')+btn('Remove purchase selection','bulkunbuy')+'<span class="small muted" id="refine-batch-allowance"></span>':'')+'<span class="batch-stars"><span class="small muted">Rating:</span>'+[1,2,3,4,5].map(n=>btn('★'.repeat(n),'rate:'+n,'smallbtn')).join('')+btn('Clear rating','rate:0','smallbtn')+'</span>':(finderScope==='identified'?btn('Remove from collection','bulkunidentify'):btn('Mark selected as ours','bulkidentify','primary')+btn('Unmark selected','bulkunidentify'))}${btn('Clear selection','bulkclear','ghost')}</div>`}
async function bulkApply(field,value){if(stage===0&&field==='identified'&&!value&&!window.confirm(window.TPSLocale.localize(stay.products.some(p=>bulkIds.has(p.mediaId))?'Remove selected media and their associated products?':'Remove selected from your identified collection?')))return;let ids=[...bulkIds];if(field==='selected')ids=ids.filter(id=>{let m=offlineMedia(id);return m.event!==portraitEvent&&!isHirePaid(m)&&!(activeUltimate()&&isPackagePhoto(m))});if(!ids.length){toast('No eligible media selected');return}use(await api('batch',{ids,field,value}));if(stage!==3)clearBulk();await load();render();if(viewerId!==null){if(rows.some(x=>x.id===viewerId))showFinderViewer(viewerId);else closeFinderViewer()}toast(`${ids.length} ${field==='identified'?(value?'identified':'unmarked'):field==='rating'?'rated':'purchase selections updated'}`)}
function finderSlot(m,current){let label=m.identified?'Already identified':'Not identified yet';return `<div class="finder-slot ${current?'current':''} ${m.identified?'identified':''}" data-bulk-id="${m.id}" data-action="viewerchoose:${m.id}"><div class="finder-big">${m.kind==='video'?`<video ${current?'id="finder-video"':''} controls playsinline preload="metadata" controlsList="nodownload noremoteplayback" disablePictureInPicture poster="${img(m,true)}" src="${offlineAssets['dolphin.mp4']}"></video>`:`<img draggable="false" src="${img(m)}" alt="Watermarked photograph">`}</div>${viewerMode===3?`<div class="finder-slot-actions"><div class="slot-meta"><b>${esc(m.event)} · ${m.kind==='video'?'Video':'Photo'}</b><small class="finder-slot-status">${label} · #${m.id}</small></div>${btn(viewerButton(m),'vieweridentify:'+m.id,m.identified?'active':'primary')}</div>`:''}</div>`}

function showFinderViewer(id){
 let m=rows.find(x=>x.id===id);if(!m)return;viewerId=id;hero=id;let idx=rows.findIndex(x=>x.id===id),position=page*60+idx+1,from=Math.max(0,Math.min(idx-1,rows.length-3));let visible=viewerMode===3?rows.slice(from,from+3):[m];
 modal.innerHTML=`<div class="finder-viewer" role="dialog" aria-modal="true" aria-label="Full-screen media identification"><header class="finder-viewer-top"><div><b>${esc(m.event)} · ${m.kind==='video'?'Video':'Photo'}</b><div class="small muted">${esc(m.date)}${m.session?' · '+esc(sessionLabel(m.session)):''} · ${esc(m.photographer)} · ${position} of ${total.toLocaleString()}</div></div><span class="spacer"></span>${window.TPSLocale.selector()}<span id="viewer-status" class="${m.identified?'success':'muted'}">${viewerStatus(m)}</span><div class="viewer-mode"><button data-action="viewmode:1" aria-pressed="${viewerMode===1}">1 image</button><button data-action="viewmode:3" aria-pressed="${viewerMode===3}">3 images</button></div>${btn('⛶ Full screen','nativefull')}${btn('✕ Back to thumbnails','closemedia','primary')}</header><div class="finder-viewer-body"><button class="viewer-arrow" data-action="viewerstep:-1" aria-label="Previous media" ${position===1?'disabled':''}>‹</button><div class="finder-media-grid ${viewerMode===3?'three':''}">${visible.map(x=>finderSlot(x,x.id===id)).join('')}</div><button class="viewer-arrow" data-action="viewerstep:1" aria-label="Next media" ${position===total?'disabled':''}>›</button></div><div class="finder-viewer-bottom"><div class="viewer-film">${rows.slice(Math.max(0,idx-3),Math.min(rows.length,idx+4)).map(x=>`<button data-bulk-id="${x.id}" data-action="viewermedia:${x.id}" class="viewer-film-item ${x.id===id?'current':''} ${x.identified?'identified':''}" aria-label="Preview ${esc(x.filename)}"><img loading="lazy" draggable="false" src="${img(x,true)}" alt=""><span>${x.identified?'✓ ':''}${x.kind==='video'?'▶ ':''}${x.id}</span></button>`).join('')}</div><div class="between viewer-actions"><div><b id="viewer-count">${stats.photos} photos + ${stats.videos} videos identified</b><div class="tiny muted">← / → browse · I identify / undo · Esc close · Ctrl/Cmd-click or Shift-click to batch select.</div></div><div class="row"><button data-action="viewerstep:-1" ${position===1?'disabled':''}>Previous</button>${btn(viewerButton(m),'vieweridentify',m.identified?'active':'primary')}<button data-action="viewerstep:1" ${position===total?'disabled':''}>Next →</button></div></div>${bulkTools()}</div></div>`;
 document.body.classList.add('viewer-open');app.inert=true;syncBulk();let close=modal.querySelector('[data-action="closemedia"]');if(close)close.focus({preventScroll:true})
}
function closeFinderViewer(){viewerId=null;modal.innerHTML='';document.body.classList.remove('viewer-open');app.inert=false;if(document.fullscreenElement&&document.exitFullscreen)document.exitFullscreen().catch(()=>{});let pane=$('.librarypane');if(pane)pane.scrollTop=finderScroll;}
async function viewerStep(dir){if(viewerId===null)return;let idx=rows.findIndex(m=>m.id===viewerId),next=idx+dir,position=page*60+idx+1;if(position+dir<1||position+dir>total)return;if(next>=0&&next<rows.length){showFinderViewer(rows[next].id);return}page+=dir;await load();if(!rows.length){closeFinderViewer();render();return}render();finderScroll=0;showFinderViewer(rows[dir>0?0:rows.length-1].id)}
async function viewerIdentify(id=viewerId){let m=rows.find(x=>x.id===id);if(!m)return;let adding=!m.identified;if(!adding&&stay.products.some(p=>p.mediaId===id)&&!window.confirm(window.TPSLocale.localize('This photo is used in your order. Remove the photo and its associated products?')))return;let idx=rows.findIndex(x=>x.id===id),position=page*60+idx+1;viewerId=id;hero=id;bulkAnchor=id;use(await api('change',{id:m.id,field:'identified',value:adding?1:0}));await load();render();if(!rows.some(x=>x.id===id)){closeFinderViewer();return}if(adding&&position<total){await viewerStep(1);return}showFinderViewer(id);if(adding)toast('Last media identified')}
async function nativeFullscreen(){if(document.fullscreenElement){await document.exitFullscreen();return}let el=modal;if(!$('.finder-viewer'))return;try{if(el.requestFullscreen)await el.requestFullscreen();else if(el.webkitRequestFullscreen)el.webkitRequestFullscreen();else toast('The viewer already fills the browser. Use your browser’s full-screen mode if desired.')}catch(e){toast('Full-screen mode is not available in this browser.')}}
function pager(){return `<div class="toolbar">${btn('← Previous','page:-1','smallbtn')}<span class="muted small">${total?1+page*60:0}–${Math.min(total,(page+1)*60)} of ${total.toLocaleString()} records</span>${btn('Next →','page:1','smallbtn')}</div>`}
function finder(){let collection=finderScope==='identified',privateMode=!collection&&event===portraitEvent,hireMode=!collection&&event===hireEvent,locked=privateMode&&!hasPortraitAccess()||hireMode&&!stay.hireAccess?.length,times=eventSchedule[event]||[];return `<div class="finder-heading collection-heading"><div><h1>${collection?(restoredCollection?'Welcome back!':'Your saved collection'):'Find every photo and video'}</h1>${collection?`<div class="saved-collection-summary" role="group" aria-label="Your saved collection"><div class="saved-media-count"><strong data-no-i18n>${(stats.photos||0).toLocaleString()}</strong><span>Photos saved</span></div><div class="saved-media-count"><strong data-no-i18n>${(stats.videos||0).toLocaleString()}</strong><span>Videos saved</span></div></div><p>Choose Find more photos &amp; videos, then tap + on new memories to add them to this collection.</p><p class="small muted">Tap a saved item to view it, or − to remove it.</p>`:`<p>Tap + on every photo and video featuring your group, even those you do not like. Choose favourites later.</p>`}</div><div class="collection-tabs" aria-label="Media library"><button type="button" class="${collection?'collection-active':''}" data-action="finderscope:identified" aria-pressed="${collection}">${collectionLabel()}</button><button type="button" class="${collection?'primary collections-add':'active'}" data-action="finderscope:library" aria-pressed="${!collection}">${collection?'Find more photos & videos →':'Find more photos & videos'}</button></div></div><div class="compact-events" aria-label="Events">${btn('All events','event:',!event?'active':'')}${finderEvents().map(e=>btn(shortEvent[e],'event:'+e,event===e?'active':'')).join('')}</div><div class="compact-filters" aria-label="Media filters"><select id="datefilter" aria-label="Date" title="Event date">${dateOptions(collection)}</select>${times.length?`<select id="sessionfilter" aria-label="Session time" title="Session time">${(times.length>1?['',...times]:times).map(t=>`<option value="${esc(t)}" ${session===t?'selected':''}>${esc(sessionLabel(t))}</option>`).join('')}</select>`:''}<select id="photofilter" aria-label="Photographer"><option value="">All photographers</option>${options(['SW','HT','DM','PD','NM'],photographer)}</select><div class="compact-kind">${[['','All media'],['photo','Photos'],['video','Videos']].map(([k,t])=>btn(t,'kind:'+k,mediaKind===k?'active':'')).join('')}</div><span class="spacer"></span>${thumbControl()}${btn('⛶ Viewer','openmedia:'+(rows[0]?.id||''),'smallbtn')}</div>${locked?`<div class="private-finder"><div class="price">🔒</div><h2>${hireMode?'Your private action camera footage':'Your private portrait session'}</h2><p>${hireMode?'Link your own hire. Optional footage purchases are separate from all photo packages.':'Portraits are private and already paid. You can still purchase wall art and gifts separately.'}</p>${hireMode?btn('Link private hire','hireunlock','primary'):btn('Enter session access code','portraitunlock','primary')}</div>`:`${privateMode||hireMode?`<div class="private-unlocked between"><span class="success">${privateMode?'🔒 Already-paid portraits · wall art & gifts available separately':'🔒 Your linked hires · separate purchase'}</span>${privateMode?btn('Unlock another session','portraitunlock','smallbtn'):btn('Link another hire','hireunlock','smallbtn')}</div>`:''}${bulkTools()}<div class="librarypane"><div class="photo-grid finder-grid" style="--thumbpx:${thumbSize}px">${rows.map(finderTile).join('')}</div>${rows.length?'':collection?`<div class="empty collection-empty">${collectionCount()?'No matching saved media.':'No photos or videos saved yet. Choose Find more photos & videos to get started.'}</div>`:'<div class="empty">No matching demo media.</div>'}</div><div class="compact-bottom">${btn('←','page:-1','smallbtn')}<span class="tiny muted">${total?1+page*60:0}–${Math.min(total,(page+1)*60)} of ${total.toLocaleString()}</span>${btn('→','page:1','smallbtn')}${collection?'':btn('Mark page as ours','all','smallbtn')}<span class="bulk-hint">${collection?'Click to view · Ctrl/Cmd-click · Shift-click range':'Ctrl/Cmd-click · Shift-click range'}</span><span class="spacer"></span><span class="success small">${stats.photos} photos + ${stats.videos} videos identified</span></div>`}`}

const activityDescriptions={
 'ATV Quad Bikes':'Ride a quad bike on island tracks and capture the adventure.',
 'Desert Safari':'Experience the sand dunes and have your sandboarding moments photographed.',
 'Dolphin Feeding':'Professional evening photographs of your dolphin feeding experience.',
 'Sunset Photos':'Relaxed beach photographs in the beautiful evening light.',
 'Family Portraits':'A private family portrait session. Separate booking and payment.',
 'Whale Watching':'Capture your whale watching adventure during the season.',
 'Action Camera Hire':'Record your own adventure with a hire camera. Footage is sold separately.',
 'Other':'Ask our team about other photography and video experiences.'
};
function isFutureActivity(e){return ev.includes(e)&&e!==portraitEvent&&e!==hireEvent&&e!=='Other'}
function futureStatus(v){return v==='Yes'||v==='Planned'?'Yes':v==='Maybe'?'Maybe':'No'}
// Brisbane daily sunset: NOAA/Meeus-style solar terms, standard 90.833-degree sunset zenith.
// Atmospheric conditions and horizon affect observed sunset; this is an indicative session start.
function brisbaneSunsetMinutes(date=brisbaneToday()){
 const jd=Date.parse(date+'T00:00:00Z')/86400000+2440587.5;
 const rad=Math.PI/180,deg=180/Math.PI,lat=-27.4698*rad,lon=153.0251;
 function terms(j){
  const t=(j-2451545)/36525;
  const L=((280.46646+t*(36000.76983+.0003032*t))%360+360)%360*rad;
  const M=(357.52911+t*(35999.05029-.0001537*t))*rad;
  const e=.016708634-t*(.000042037+.0000001267*t);
  const C=Math.sin(M)*(1.914602-t*(.004817+.000014*t))+Math.sin(2*M)*(.019993-.000101*t)+Math.sin(3*M)*.000289;
  const omega=(125.04-1934.136*t)*rad,lambda=L+(C-.00569-.00478*Math.sin(omega))*rad;
  const meanOb=23+(26+(21.448-t*(46.815+t*(.00059-.001813*t)))/60)/60;
  const ob=(meanOb+.00256*Math.cos(omega))*rad,dec=Math.asin(Math.sin(ob)*Math.sin(lambda));
  const y=Math.tan(ob/2)**2;
  const eq=4*deg*(y*Math.sin(2*L)-2*e*Math.sin(M)+4*e*y*Math.sin(M)*Math.cos(2*L)-.5*y*y*Math.sin(4*L)-1.25*e*e*Math.sin(2*M));
  const h=Math.acos(Math.max(-1,Math.min(1,(Math.cos(90.833*rad)-Math.sin(lat)*Math.sin(dec))/(Math.cos(lat)*Math.cos(dec)))))*deg;
  return 720-4*lon-eq+4*h;
 }
 let utc=terms(jd+8/24);
 for(let i=0;i<2;i++)utc=terms(jd+utc/1440);
 return utc+600;
}
function sunsetSessionTime(date=brisbaneToday()){
 // Round down to the previous quarter-hour so the advertised start is never later.
 const minutes=Math.floor((brisbaneSunsetMinutes(date)-45)/15)*15;
 const h=Math.floor(minutes/60),m=minutes%60;
 return (h%12||12)+':'+String(m).padStart(2,'0')+' '+(h>=12?'pm':'am');
}
function refreshSunsetPromotionTime(){
 const time=sunsetSessionTime();
 document.querySelectorAll('[data-sunset-start]').forEach(el=>{if(el.textContent!==time)el.textContent=time});
}
function sunsetPromotion(){let planned=futureStatus(stay.future['Sunset Photos'])==='Yes';return `<section class="sunset-promo card" aria-label="Sunset photo sessions"><img class="sunset-studio-accent" src="${offlineAssets['sunset-session-accent.jpg']}" alt="" aria-hidden="true"><div class="sunset-promo-photo"><img src="${offlineAssets['sunset-promotion.jpg']}" alt="Family enjoying golden sunset on the beach"></div><div class="sunset-promo-copy"><h2>Sunset photo sessions</h2><h3>Create beautiful family moments</h3><div class="sunset-session-time"><span>Today's approximate start time</span><strong data-no-i18n data-sunset-start>${sunsetSessionTime()}</strong></div><div class="sunset-promo-details"><span>Daily (weather permitting)</span><span>No booking needed</span></div><p>On the beach in front of the Resort Shop.</p><div class="sunset-promo-action">${planned?'<span class="sunset-added success">✓ Sunset photos added to your plans</span>':btn('Add sunset photos to my plans','future:Sunset Photos','goldbtn')}</div></div></section>`}
const planningAssetKeys={'ATV Quad Bikes':'activity-atv.webp','Desert Safari':'activity-desert.webp','Dolphin Feeding':'activity-dolphin.webp'};
function future(){let list=visibleEvents().filter(isFutureActivity),yes=list.filter(e=>futureStatus(stay.future[e])==='Yes').length,maybe=list.filter(e=>futureStatus(stay.future[e])==='Maybe').length,more=yes+maybe>0,recommendSave=more&&!guestEditing()&&!staffSession;
return heading('02 · Departure & services','Are you planning to do any of these activities before you leave?','Choose No, Maybe or Yes for each activity.')+`<div class="card future-summary"><div><b class="gold">Leaving ${esc(stay.departure)}${boatTimeFor(stay)?' · ' + esc(boatTimeFor(stay)):''}</b><div class="future-boat-time"><span class="small muted">${boatTimeFor(stay)?'Boat departure time':'Boat time not provided'}</span>${btn(boatTimeFor(stay)?'Change':'Add departure time','departuretimeedit','smallbtn ghost')}</div><p>${recommendSave?'You may have more memories to add before you leave.':more?(guestEditing()?'Continue to pricing when you are ready.':'Save your collection and return after your remaining activities, or explore prices now.'):'No more activities selected. Continue to pricing when you are ready.'}</p></div><div class="future-counts"><span class="success"><b>${yes}</b> <span>Confirmed</span></span><span class="gold"><b>${maybe}</b> <span>Possible</span></span></div></div><div class="card future-list"><div class="future-list-head"><b>Activity / experience</b><span class="upper">Your plans</span></div>${list.map(e=>{let i=ev.indexOf(e),status=futureStatus(stay.future[e]);return `<div class="eventcheck" data-plan-event="${esc(e)}"><div class="future-info">${e!=='Other'?`<img alt="" src="${offlineAssets[planningAssetKeys[e]||('thumb-'+assets[i]+'.jpg')]}">`:'<span class="future-placeholder" aria-hidden="true">···</span>'}<div><b>${esc(e)}</b><p>${esc(activityDescriptions[e])}</p></div></div><div class="future-choices" role="radiogroup" aria-label="${esc(e)}">${['No','Maybe','Yes'].map(v=>`<label class="future-choice" data-choice="${v}"><input type="radio" name="future-${i}" data-future="${esc(e)}" value="${v}" ${status===v?'checked':''}><span>${v}</span></label>`).join('')}</div></div>`}).join('')}</div>${recommendSave?'<div class="future-recommendation card"><div class="future-recommendation-copy"><h2>We recommend saving for now</h2><p>Come back after your remaining activities and add your new photos and videos to this same collection using your surname and PIN. Choose your package when you have finished all your activities.</p></div>':''}<div class="future-toolbar">${guestEditing()?'':btn('Save & return later','save',more?'primary':'')}${btn('Continue to pricing','go:2',more&&!guestEditing()?'':'primary')}</div>${recommendSave?'</div>':''}${!staffSession&&!guestEditing()&&list.includes('Sunset Photos')?sunsetPromotion():''}`}
function packageOptions(){return `<div class="package-options"><div class="package-option"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.7"/><path d="m3 17 5-5 4 4 4-6 5 6"/></svg><div><h3>6×8″ photographic print</h3><p>Printed on professional Fujifilm archival photographic paper.</p></div></div><div class="package-option"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V10zM13 3v7h7M12 12v6m-3-3 3 3 3-3"/></svg><div><h3>High-resolution digital file</h3><p>High-resolution JPEG file, suitable for printing up to A3 size (subject to image resolution and crop).</p></div></div></div>`}
function pricing(up=false){let r=photoQuote(),u=r.up;return heading('03 · Pricing first','Choose your photo package',`${stats.packagePhotos} package-eligible photos · ${stats.standardVideos} standard videos. Illustrative prices.`)+`<div class="pricing-intro">${stats.portraitPhotos?`<span class="success">${stats.portraitPhotos} prepaid portraits · separate from packages</span>`:''}${stats.hireVideos?`<span>${stats.hireVideos} camera videos · separate purchase</span>`:''}</div>${stats.packagePhotos?`<div class="grid5">${packs.map(([n,p])=>`<button class="card package ${!activeUltimate()&&stay.package===n?'picked':''}" data-action="pack:${n}"><span class="upper">${n} item${n===1?'':'s'}</span><span class="price">${money(p)}</span><span class="muted small">${money(p/n)} per item</span><span class="package-format">6×8″ print or hi-res file</span><span class="package-choose">Choose package →</span></button>`).join('')}</div>${packageOptions()}<p class="package-video-note">Video files are extra and are not included in photo packages.</p>${ultimateCard()}<p class="small muted">Eligible professional video: $50 each (demo).</p>`:'<div class="notice">No standard photo package required. Continue to choose favourites and explore additional products.</div><p class="package-video-note">Video files are extra and are not included in photo packages.</p>'}<div class="toolbar">${stats.packagePhotos?btn('Choose items without a preset package','individual','ghost'):''}${btn(activeUltimate()?'Continue with Ultimate →':stay.package?'Continue with chosen package →':'Continue to your photos →','go:3','primary')}</div>`}
function mediaPreview(m){if(!m)return '<div class="empty">Identify photos first.</div>';let e=m.edit||defaultEdit(),f=editFilter(e);return `<div class="preview ${hero===m.id?'selected':''}" data-bulk-id="${m.id}" data-action="hero:${m.id}"><div class="media-plane">${m.kind==='video'?'<video controls playsinline preload="metadata" src="'+offlineAssets['dolphin.mp4']+'" controlsList="nodownload noremoteplayback"></video>':`<img class="${e.rotation%180?'quarter-turn':''}" draggable="false" src="${img(m)}" style="filter:${f};transform:rotate(${e.rotation}deg) scale(${1+e.crop/100})" alt="Watermarked preview">`}</div><div class="cap">${esc(m.filename)} · ${esc(mediaEntitlement(m))} <span class="gold">${'★'.repeat(m.rating||0)}</span></div></div>`}
 function editValues(m){return TPSGuestEdits.normalize(m?.edit||{})}
 function editFilter(e){return `brightness(${1+e.bright/150}) contrast(${1+e.contrast/150}) saturate(${1+e.sat/100}) sepia(${Math.abs(e.warm)/120}) hue-rotate(${e.warm<0?165:0}deg)`}
 function isEdited(m){return TPSGuestEdits.hasEdit(editValues(m))}
 function refineTile(m){let e=editValues(m);return `<div class="refine-tile ${bulkIds.has(m.id)?'is-active':''}"><button class="photo ${m.identified?'mine-photo':''}" data-bulk-id="${m.id}" data-action="hero:${m.id}" aria-pressed="${bulkIds.has(m.id)}" title="${esc(m.filename)}"><span class="refine-check" aria-hidden="true">✓</span>${mineHeader(m)}<span class="thumb-image"><img loading="lazy" draggable="false" src="${img(m,true)}" alt="Watermarked preview" style="filter:${editFilter(e)};transform:rotate(${e.rotation}deg) scale(${1+e.crop/100})">${m.kind==='video'?'<span class="video-badge">▶ VIDEO · 0:04</span>':''}${m.kind==='photo'&&isEdited(m)?'<span class="edited-tag">Edited</span>':''}</span>${mediaCaption(m,m.selected||activeUltimate()&&isPackagePhoto(m)?(activeUltimate()&&isPackagePhoto(m)?'Included':'In order'):'')}</button><button class="open-media" data-action="refineview:${m.id}" title="Open large view" aria-label="Open large view">⛶</button><div class="refine-stars" role="group" aria-label="Rating:">${[1,2,3,4,5].map(n=>`<button class="${n<=m.rating?'lit':''}" data-action="tilerate:${m.id}:${n}" aria-label="${n} stars" title="${n} stars">${n<=m.rating?'★':'☆'}</button>`).join('')}<button class="clear-rating" data-action="tilerate:${m.id}:0" title="Clear rating" aria-label="Clear rating">×</button></div>${isPackagePhoto(m)&&!activeUltimate()?formatTile(m):videoPurchaseControl(m)}</div>`}
 function videoPurchaseControl(m){if(m.event===portraitEvent)return '<div class="media-entitlement success">Already-paid portrait</div>';if(isHirePaid(m))return '<div class="media-entitlement success">Footage already purchased</div>';if(m.kind==='video'){let label=m.event===hireEvent?(m.selected?'Remove footage request':'Request footage · separate payment'):(m.selected?'Remove video · $50':'Add video · $50');return `<div class="format-tile video-purchase"><button class="${m.selected?'active':''}" aria-pressed="${!!m.selected}" data-action="tilepurchase:${m.id}">${label}</button></div>`}return activeUltimate()&&isPackagePhoto(m)?'<div class="media-entitlement success">Included digital file</div>':''}
 function refine(){return heading('04 · Refine and rate',activeUltimate()?'Choose your favourites':stay.package?`Choose your ${stay.package} package item${stay.package===1?'':'s'}`:'Choose your photos and formats',activeUltimate()?'Your qualifying digital photos are included. Rate favourites if you wish.':'Each file or print uses one item. Add both formats or multiple prints of the same photo.')+`${!activeUltimate()?`<div class="inline-order ${rightCollapsed||focus?'visible':''}"><b data-no-i18n>${standardCounts().items} / ${orderAllowance()}</b><span>Package items chosen</span><span data-no-i18n>${money(photoQuote().p)}</span><span class="spacer"></span>${btn('Change package / view prices','pricelist','smallbtn')}${btn('Continue →','standardnext','primary smallbtn')}</div>`:`<div class="inline-order ${rightCollapsed||focus?'visible':''}"><b>Ultimate Package</b><span>${ultimatePeople(activeUltimate())} included prints</span><span class="spacer"></span>${btn('Choose included prints →','go:4','primary smallbtn')}</div>`}<div class="refine-bar"><select id="ratefilter" class="input" style="width:auto;margin:0">${[0,1,2,3,4,5].map(n=>`<option value="${n}" ${rating===n?'selected':''}>${n?n+'+ stars':'All ratings'}</option>`).join('')}</select>${btn(sort==='rating'?'Sort: highest rating':'Sort by rating','sort')}${btn(filterScope==='purchase'?'Show all identified':'Show purchase selections','scope')}${btn('Compare','compareopen')}${btn('Edit selected','editopen')}${btn('More tools','refinetools','ghost')}<span class="spacer"></span>${thumbControl()}</div><div class="refine-selection-line refine-main-select"><div class="row refine-select-controls"><button type="button" data-action="refinemulti" aria-pressed="${refineMulti}" class="${refineMulti?'active':''}">Multi-select</button><button type="button" data-action="refineselectall" title="Select all media matching the current filter (all pages)" aria-label="Select all media matching the current filter (all pages)">Select all</button>${btn('Clear selection','refineclear','ghost')}<strong id="refine-selection-count" aria-live="polite">${bulkIds.size} selected</strong></div><span class="small muted">Ctrl/Cmd-click to add or remove · Shift-click for a range · Multi-select for touch</span></div><div id="refine-group-quantity-hint" class="refine-group-hint" role="status" hidden>Use + or − on any highlighted photo to change the quantity for all selected photos.</div><div class="refine-selection-line refine-extra-tools" ${refineToolsOpen?'':'hidden'}><div class="row refine-select-controls">${btn('Select page','refineselectpage')}${btn('Edit all','editall')}</div><span class="small muted">Double-click to enlarge</span></div>${bulkTools(true)}<div class="refine-grid ${refineMulti?'multi-select-mode':''}" style="--thumbpx:${thumbSize}px;margin-top:9px">${rows.map(refineTile).join('')||'<div class="empty">No media in this filter.</div>'}</div><div class="between" style="margin-top:8px">${pager()}${''}</div>`}
function ultimatePrintPage(){let p=printOrder(),eligible=allIdentified().filter(isPackagePhoto).sort((a,b)=>b.rating-a.rating||a.id-b.id),sizes=printSizes();let quantity=[['included','Standard prints',p.people,0,'One print per person'],['double','Double your prints',p.people*2,offerSettings.doublePrice,'Two prints per person']];return heading('05 · Included prints','Choose your included prints','Choose different photographs or multiple copies of the same photograph.')+`<section class="card ultimate-print-options"><h2 class="gold">1. Choose how many prints</h2><div class="print-option-qty">${quantity.map(([k,t,n,c,desc])=>`<button type="button" data-action="printbundle:${k}" aria-pressed="${p.bundle===k}" class="print-choice ${p.bundle===k?'is-chosen':''} ${k==='double'?'quantity-deal':''}" ${k==='double'&&p.restricted&&p.bundle!==k?'disabled':''}><span class="upper">${t}</span><strong>${n} <span>prints</span></strong><b class="gold">${c?'+'+money(c):'Included'}</b><span class="small muted">${desc}</span></button>`).join('')}</div><div class="rule"></div><h2 class="gold">2. Choose your print size</h2><p class="small">Upgrade all your prints for one additional price per package, including doubled prints.</p><div class="print-option-sizes">${Object.entries(sizes).map(([size,c],i)=>{let [w,h]=[[6,4],[8,6],[10,8],[12,8]][i];return `<button type="button" data-action="printsize:${i}" aria-pressed="${p.size===size}" class="print-choice size-choice ${p.size===size?'is-chosen':''}" ${i&&p.restricted&&p.size!==size?'disabled':''}><span class="print-size-diagram"><span style="width:${w/12*100}%;aspect-ratio:${w}/${h}"></span></span><strong>${size}</strong><b class="gold">${c?'+'+money(c):'Included'}</b></button>`}).join('')}</div>${p.restricted?'<p class="notice">For larger groups, please ask our team for a print upgrade quote.</p>':''}${p.legacy?'<p class="notice">Previous print quantities have been retained. Please review the new print options and size.</p>':''}<div class="rule"></div><div class="print-option-summary"><div><div class="upper">Your print selection</div><div class="price gold" data-no-i18n>${p.limit} × ${p.size}</div><span class="small muted">Professional Fujifilm photographic paper</span></div><div><div class="upper">Prints chosen</div><div class="price ${p.count===p.limit?'success':'gold'}">${p.count} / ${p.limit}</div><span class="small muted">${p.count>p.limit?'Remove prints to match your allowance.':'Choose your favourite photographs below.'}</span></div><div><div class="upper">Extra print charges</div><div class="price" data-no-i18n>${money(p.fee+p.upgrades)}</div><span class="small muted">${p.bundle==='double'?'Double your prints':'Standard prints'} · ${p.size}</span></div></div></section><div class="print-grid">${eligible.map(m=>{let count=p.lines.find(l=>l.id===m.id)?.n||0;return `<div class="card print-tile"><img src="${img(m,true)}" style="filter:${editFilter(editValues(m))}" alt="Photo ${m.id}"><div class="between"><b>${esc(m.event)}</b><span class="gold">${'★'.repeat(m.rating)}</span></div><span class="tiny muted">#${m.id}</span><div class="print-line"><span data-no-i18n>${p.size}</span><button data-action="printqty:${m.id}:-1" aria-label="Remove print" ${count?'':'disabled'}>−</button><b>${count}</b><button data-action="printqty:${m.id}:1" aria-label="Add print" ${p.count>=p.limit?'disabled':''}>+</button></div></div>`}).join('')}</div><div class="card"><h2 class="gold">${offerSettings.wallDiscount}% OFF WALL ART</h2><p>Exclusive Ultimate Package offer. Australian delivery only. Estimated turnaround 2–4 weeks.</p></div><div class="toolbar">${btn('Continue to wall art →','go:5','primary')}${btn('Choose prints later with staff','go:5')}</div>`}
function productPhoto(){let eligible=allIdentified().filter(m=>m.kind==='photo');return eligible.find(m=>m.id===hero)||eligible[0]}
function productsPage(){let m=productPhoto(),added=stay.products.length;
 let tabs=`<div class="row product-tabs">${btn('Wall art','go:5',stage===5?'active':'')}${btn('Gifts','go:6',stage===6?'active':'')}</div>`,next=btn(added?'Review order →':'Skip extras →','go:7','primary');
 let pick=`<div class="product-photo-choice"><label for="heroSelect">Choose photograph</label><select id="heroSelect" class="input">${allIdentified().filter(x=>x.kind==='photo').map(x=>`<option value="${x.id}" ${x.id===m?.id?'selected':''}>${esc(x.event)} · ${x.id} ${'★'.repeat(x.rating)}</option>`).join('')}</select>${m?.event===portraitEvent?'<span class="small muted">Prepaid portrait · products cost extra</span>':''}</div>`;
 if(stage===5)return `<div class="wall-page-head"><div class="wall-page-title"><div class="kicker">${stageNumber(stage)} · Wall art &amp; gifts</div><h1>Make your memories special</h1></div><div class="wall-page-tools"><div class="product-stage-nav">${tabs}${pick}<span class="spacer"></span>${next}</div></div></div>${wall()}`;
 return heading('06 · Wall art & gifts','Make your memories special','Optional extras. Choose a photograph and explore wall art or gifts.')+`<div class="product-stage-nav">${tabs}<span class="spacer"></span>${next}</div>${pick}${gifts()}`;
}
// Nominal catalogue keys are unchanged. The selected long-edge tier determines the opening.
// The demo knows the sample orientations; real media can supply pixelWidth/pixelHeight.
const wallTiers={'24 × 16 framed print':24,'30 × 20 framed print':30,'36 × 24 framed print':36,'45 × 30 framed print':45};
const frameColours={black:'#282723',white:'#f4f0e5',oak:'#ad8056'};
const matColours={white:'#faf8f2',black:'#302e2b',none:'#faf8f2'};
function wallGeometry(m,name=roomSize,frameChoice=frame,matChoice=matboard){
 let e=editValues(m),quarter=Math.abs(e.rotation%180)===90;
 let w=Number(m?.pixelWidth||m?.width),h=Number(m?.pixelHeight||m?.height);
 if(!(w>0&&h>0)){w=m?.orientation==='portrait'?2:3;h=m?.orientation==='portrait'?3:2}
 if(quarter)[w,h]=[h,w];let ratio=w/h,edge=wallTiers[name]||36;
 let pw=ratio>=1?edge:edge*ratio,ph=ratio>=1?edge/ratio:edge;
 let mat=matChoice==='none'?0:1.5,trim=.65,outerW=pw+2*(mat+trim),outerH=ph+2*(mat+trim);
 return {pw,ph,outerW,outerH,mat,trim,ratio,quarter,frame:frameChoice,matboard:matChoice,rotation:e.rotation,orientation:ratio>1?'Landscape':ratio<1?'Portrait':'Square'};
}
function wallNumber(n){return String(Math.round(n*10)/10)}
function wallDimensions(g){return `${wallNumber(g.pw)} × ${wallNumber(g.ph)}″`}
function wallSpecLabel(g){return wallDimensions(g)+' · '+g.orientation}
function wallPreview(m,g){
 let e=editValues(m),scale=104, pct=(n,d)=>`${n/d*100}%`;
 // Room is illustrative, with one consistent scale for all orientations and sizes.
 let fw=pct(g.outerW,scale),fh=pct(g.outerH,scale),mx=pct(g.trim,g.outerW),my=pct(g.trim,g.outerH),mw=pct(g.pw+2*g.mat,g.outerW),mh=pct(g.ph+2*g.mat,g.outerH);
 let ox=pct(g.mat,g.pw+2*g.mat),oy=pct(g.mat,g.ph+2*g.mat),ow=pct(g.pw,g.pw+2*g.mat),oh=pct(g.ph,g.ph+2*g.mat);
 let iw=g.quarter?pct(g.ph,g.pw):'100%',ih=g.quarter?pct(g.pw,g.ph):'100%';
 return `<div class="frame adaptive-frame" data-orientation="${g.orientation.toLowerCase()}" style="width:${fw};height:${fh};background:${frameColours[g.frame]||frameColours.black}"><div class="adaptive-mat" style="left:${mx};top:${my};width:${mw};height:${mh};background:${matColours[g.matboard]||matColours.white}"><div class="adaptive-opening" style="left:${ox};top:${oy};width:${ow};height:${oh}"><img draggable="false" alt="Watermarked preview" src="${img(m)}" style="width:${iw};height:${ih};filter:${editFilter(e)};transform:translate(-50%,-50%) rotate(${e.rotation}deg) scale(${1+e.crop/100})"></div></div></div>`;
}
function wallRoom(m,g,zoom=true){
 return `<div class="room wall-room"><img class="roomimg" src="${offlineAssets['room.jpg']}" alt="Sample room"><div class="roomscene"><div class="frames">${m?wallPreview(m,g):''}</div></div><div class="roomnote"><span>Sample room · watermarked preview</span> · <span data-no-i18n>${wallDimensions(g)}</span> · <span>${g.orientation}</span></div>${zoom?'<button type="button" class="wall-enlarge" data-action="wallzoom" aria-label="Enlarge wall art preview" title="Enlarge wall art preview"><span aria-hidden="true">⛶</span> Enlarge preview</button>':''}</div>`;
}
function showWallPreview(){
 if(stage!==5||!stay)return;
 let m=productPhoto();if(!m)return;
 let g=wallGeometry(m);
 modal.innerHTML=`<div class="overlay"><div class="dialog wall-preview-dialog" role="dialog" aria-modal="true" aria-label="Enlarged wall art preview"><div class="between wall-preview-title"><div><h2>Wall art preview</h2><span class="small muted" data-no-i18n>${esc(wallSpecLabel(g))}</span></div>${btn('Close preview','close','primary')}</div>${wallRoom(m,g,false)}</div></div>`;
 modal.querySelector('[data-action="close"]')?.focus();
}
function wall(){let m=productPhoto(),g=wallGeometry(m);const wp=n=>money(productCost({name:n,price:products[n]}));
 function swatch(k,t,kind){let selected=kind==='frame'?frame===k:matboard===k,col=kind==='frame'?frameColours[k]:matColours[k];return `<button type="button" class="wall-swatch-button ${selected?'active':''}" data-action="${kind}:${k}" aria-pressed="${selected}"><span class="wall-swatch ${kind==='mat'&&k==='none'?'no-mat':''}" aria-hidden="true" style="--swatch:${col}"></span><span>${t}</span></button>`}
 return `<div class="wall-workspace"><div class="wall-layout"><div class="wall-preview-panel">${wallRoom(m,g)}</div><div class="wall-options"><section class="wall-choice-panel" aria-label="Size"><h2>Size</h2><div class="grid4 wall-size-options">${Object.keys(wallTiers).map(n=>`<button data-action="size:${n}" class="${roomSize===n?'active':''}" aria-pressed="${roomSize===n}"><b data-no-i18n>${wallDimensions(wallGeometry(m,n))}</b><span data-no-i18n>${wp(n)}</span></button>`).join('')}</div></section><section class="wall-choice-panel" aria-label="Frame colour"><h2>Frame colour</h2><div class="wall-option-buttons">${[['black','Black frame'],['white','White frame'],['oak','Oak frame']].map(([k,t])=>swatch(k,t,'frame')).join('')}</div></section><section class="wall-choice-panel" aria-label="Mat colour"><h2>Mat colour</h2><div class="wall-option-buttons">${[['white','White mat'],['black','Black mat'],['none','No mat']].map(([k,t])=>swatch(k,t,'mat')).join('')}</div></section><div class="card wall-delivery">${activeUltimate()?`<h2 class="gold">${offerSettings.wallDiscount}% OFF WALL ART</h2>`:''}<p>Australian delivery only. Estimated turnaround 2–4 weeks.</p><label class="ultimate-confirm"><input id="wallau" type="checkbox" ${stay.wallAU?'checked':''}> <span>I confirm delivery is to an Australian address.</span></label></div><div class="toolbar wall-add-actions"><button class="primary" data-action="product:${roomSize}" ${m?'':'disabled'}><span>Add framed print</span> · <span data-no-i18n>${wallDimensions(g)} · ${wp(roomSize)}</span></button>${btn('Add trio · '+wp('Trio collection'),'product:Trio collection')}</div></div></div></div>`;
}

function giftExampleImage(m){return m.orientation==='landscape'&&offlineAssets[m.asset+'.jpg']?offlineAssets[m.asset+'.jpg']:img(m)}
function giftPhotoSVG(m,x,y,w,h,id,r=0,fit='xMidYMid meet'){
  let e=editValues(m),quarter=Math.abs(e.rotation)%180===90,iw=quarter?h:w,ih=quarter?w:h,cx=x+w/2,cy=y+h/2;
  // Use the complete sample photograph at its natural aspect ratio. A softly extended
  // background fills only the spaces outside the fitted image; never stretch the subject.
  let square=m.orientation==='landscape'&&offlineAssets[m.asset+'.jpg'],srcW=square?1:m.orientation==='portrait'?2:3,srcH=square?1:m.orientation==='portrait'?3:2;
  let contain=Math.min(iw/srcW,ih/srcH),cover=Math.max(iw/srcW,ih/srcH),fw=srcW*contain,fh=srcH*contain,hasSide=iw-fw>.7,hasTop=ih-fh>.7,bleed=hasSide||hasTop,feather=.085;
  let base='gift-source-'+id,mask='gift-feather-'+id,grad='gift-grad-'+id,blur='gift-bleed-'+id;
  let photoId='gift-photo-'+id,adjust='filter:'+editFilter(e),rotation=`translate(${cx} ${cy}) rotate(${e.rotation}) scale(${1+e.crop/100}) translate(${-cx} ${-cy})`;
  let defs=`<defs><clipPath id="${photoId}"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}"/></clipPath><image href="${giftExampleImage(m)}" id="${base}" x="0" y="0" width="${srcW}" height="${srcH}" preserveAspectRatio="xMidYMid meet"/>${bleed?`<filter id="${blur}" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="${Math.max(iw,ih)*.014}"/></filter><linearGradient id="${grad}" x1="0" y1="0" x2="${hasSide?1:0}" y2="${hasSide?0:1}"><stop stop-color="white" stop-opacity="0"/><stop offset="${feather}" stop-color="white"/><stop offset="${1-feather}" stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></linearGradient><mask id="${mask}" maskUnits="userSpaceOnUse" x="${cx-fw/2}" y="${cy-fh/2}" width="${fw}" height="${fh}"><rect x="${cx-fw/2}" y="${cy-fh/2}" width="${fw}" height="${fh}" fill="url(#${grad})"/></mask>`:''}</defs>`;
  let use=(k)=>`<use href="#${base}" transform="translate(${cx-srcW*k/2} ${cy-srcH*k/2}) scale(${k})"/>`;
  let reflect=hasSide?`<g transform="translate(${2*(cx-fw/2)} 0) scale(-1 1)">${use(contain)}</g><g transform="translate(${2*(cx+fw/2)} 0) scale(-1 1)">${use(contain)}</g>`:`<g transform="translate(0 ${2*(cy-fh/2)}) scale(1 -1)">${use(contain)}</g><g transform="translate(0 ${2*(cy+fh/2)}) scale(1 -1)">${use(contain)}</g>`;
  return defs+`<g clip-path="url(#${photoId})" data-gift-photo-fit="full-bleed-subject"><g transform="${rotation}" style="${adjust}">${bleed?`<g filter="url(#${blur})">${use(cover*1.07)}${reflect}${use(contain)}</g><g mask="url(#${mask})">${use(contain)}</g>`:use(contain)}</g></g>`;
}
function giftPreview(m,type){
  if(!m)return '<div class="gift-empty">Choose an identified photograph to preview your gift.</div>';
  let portrait=wallGeometry(m).ratio<1,body='';
  if(type==='keyring'){
    let w=portrait?91:143,h=portrait?142:95,x=166-w/2,y=106-h/2,cy=106,ringX=x-31;
    body=`<g transform="rotate(-6 150 105)" data-keyring-mount="left-side"><ellipse cx="155" cy="182" rx="104" ry="10" fill="#463e34" opacity=".12"/><ellipse cx="${ringX-7}" cy="${cy}" rx="25" ry="25" fill="none" stroke="#6c7475" stroke-width="6.5"/><ellipse cx="${ringX-7}" cy="${cy}" rx="25" ry="25" fill="none" stroke="url(#gift-metal-${type})" stroke-width="4.4"/><path d="M${ringX-7} ${cy-25} A25 25 0 0 1 ${ringX+17} ${cy-3}" fill="none" stroke="#fff" stroke-opacity=".8" stroke-width="1.2"/><path d="M${x-13} ${cy-9} H${x+4} V${cy+9} H${x-13} A9 9 0 0 1 ${x-13} ${cy-9}Z" fill="#dce4e1" stroke="#9ca8a8"/><ellipse cx="${x-11}" cy="${cy}" rx="4.5" ry="4.5" fill="#6f7777" stroke="#f3f5f3" stroke-width="1.5"/><rect x="${x-6}" y="${y-4}" width="${w+13}" height="${h+13}" rx="10" fill="#b9c4c0" stroke="#939f9b" stroke-width="1" filter="url(#gift-shadow-keyring)"/><rect x="${x-7}" y="${y-7}" width="${w+14}" height="${h+14}" rx="10" fill="url(#gift-clear-${type})" stroke="#98a4a0" stroke-width="1.1"/><rect x="${x-1.5}" y="${y-1.5}" width="${w+3}" height="${h+3}" rx="4" fill="#fff" stroke="#9ca7a3" stroke-width=".8"/>${giftPhotoSVG(m,x,y,w,h,'keyring',2)}<path d="M${x-3.5} ${y+h-1} V${y+4} Q${x-3.5} ${y-3.5} ${x+4} ${y-3.5} H${x+w-3}" stroke="#fff" stroke-opacity=".9" stroke-width="1.6" fill="none"/><path d="M${x+w+4} ${y+4} V${y+h-3} Q${x+w+4} ${y+h+4} ${x+w-4} ${y+h+4} H${x+5}" fill="none" stroke="#7f9992" stroke-opacity=".5" stroke-width="1.2"/></g>`;
  }else if(type==='mug'){
    // Map one edited photograph onto the visible cylindrical wrap. Reuse a single embedded image
    // through SVG references; curved upper/lower edges and compressed sides preserve the cup shape.
    let sh=142,sw=sh*(m.orientation==='landscape'&&offlineAssets[m.asset+'.jpg']?1:wallGeometry(m).ratio),n=48,slices='';
    for(let i=0;i<n;i++){
      let a=-Math.PI/2+Math.PI*i/n,b=-Math.PI/2+Math.PI*(i+1)/n,mid=(a+b)/2;
      let x0=141+69*Math.sin(a),x1=141+69*Math.sin(b),top=49+10*Math.cos(mid),bottom=155+24*Math.cos(mid);
      slices+=`<svg x="${x0.toFixed(3)}" y="${(top-1.5).toFixed(3)}" width="${(x1-x0+.22).toFixed(3)}" height="${(bottom-top+3).toFixed(3)}" viewBox="${(sw*i/n).toFixed(3)} 0 ${(sw/n).toFixed(3)} ${sh}" preserveAspectRatio="none" overflow="hidden"><use href="#mug-wrap-art"/></svg>`;
    }
    let band='M72 49 Q141 69 210 49 L210 155 Q205 179 141 179 Q77 179 72 155 Z';
    body=`<defs><g id="mug-wrap-art">${giftPhotoSVG(m,0,0,sw,sh,'mug-wrap',0,'xMidYMid meet')}</g><clipPath id="mug-wrap-band"><path d="${band}"/></clipPath><linearGradient id="mug-wrap-light" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#100e0b" stop-opacity=".34"/><stop offset=".14" stop-color="#fff" stop-opacity=".11"/><stop offset=".30" stop-color="#fff" stop-opacity=".045"/><stop offset=".57" stop-color="#fff" stop-opacity="0"/><stop offset=".84" stop-color="#231f1c" stop-opacity=".13"/><stop offset="1" stop-color="#1b1711" stop-opacity=".30"/></linearGradient></defs><ellipse cx="152" cy="185" rx="94" ry="12" fill="#55483c" opacity=".18"/><path d="M205 64 C280 38 286 159 207 151" fill="none" stroke="#d6d4cd" stroke-width="23"/><path d="M205 63 C277 42 278 155 207 150" fill="none" stroke="#fffdf7" stroke-width="17"/><path d="M72 39 Q141 25 210 39 L210 158 Q205 186 141 185 Q78 185 72 158 Z" fill="url(#gift-ceramic-${type})" stroke="#c7c7c1" stroke-width="1" filter="url(#gift-shadow-mug)"/><g clip-path="url(#mug-wrap-band)" data-mug-wrap="cylindrical">${slices}<path d="${band}" fill="url(#mug-wrap-light)"/></g><path d="M76 63 V145 Q78 157 81 160" fill="none" stroke="#fff" stroke-opacity=".19" stroke-width="2.4"/><ellipse cx="141" cy="40" rx="69" ry="17" fill="#fffdf8" stroke="#d2d1c9"/><ellipse cx="141" cy="40" rx="58" ry="11" fill="#dad7ce"/><ellipse cx="141" cy="43" rx="55" ry="8" fill="#f2eee5"/>`;
  }else{
    let w=portrait?100:155,h=portrait?150:155*2/3,x=150-w/2,y=105-h/2;
    body=`<g transform="rotate(-5 150 105)"><path d="M${x} ${y} L${x+12} ${y-8} H${x+w+12} L${x+w} ${y} Z" fill="#414342"/><path d="M${x+w} ${y} L${x+w+12} ${y-8} V${y+h-8} L${x+w} ${y+h} Z" fill="#292a29"/><rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#242524" filter="url(#gift-shadow-block)"/>${giftPhotoSVG(m,x,y,w,h,'block')}<path d="M${x} ${y} H${x+w} V${y+h}" fill="none" stroke="#111" stroke-opacity=".42" stroke-width=".9"/></g>`;
  }
  return `<svg class="gift-illustration" viewBox="0 0 300 210" aria-hidden="true"><defs><linearGradient id="gift-metal-${type}"><stop stop-color="#8a8e8d"/><stop offset=".28" stop-color="#f9faf8"/><stop offset=".5" stop-color="#9ea4a3"/><stop offset=".78" stop-color="#f3f5f3"/><stop offset="1" stop-color="#777e81"/></linearGradient><linearGradient id="gift-clear-${type}" x2=".7" y2="1"><stop stop-color="#fff" stop-opacity=".91"/><stop offset=".55" stop-color="#c4cdca" stop-opacity=".55"/><stop offset="1" stop-color="#eaf0eb" stop-opacity=".88"/></linearGradient><linearGradient id="gift-ceramic-${type}"><stop stop-color="#d8d7d2"/><stop offset=".17" stop-color="#fffdf9"/><stop offset=".66" stop-color="#fffefa"/><stop offset="1" stop-color="#ccc9c0"/></linearGradient><filter id="gift-shadow-${type}" x="-40%" y="-40%" width="190%" height="200%"><feDropShadow dx="5" dy="8" stdDeviation="6" flood-color="#4a4136" flood-opacity=".33"/></filter></defs>${body}</svg>`;
}
function gifts(){let m=productPhoto();return `<div class="grid3 gift-grid">${Object.entries(giftCatalogue).map(([p,g])=>{let n=stay.products.filter(item=>item.name===p&&item.mediaId===m?.id).length;return `<div class="card gift-card" data-gift="${g.type}"><div class="gift-preview">${giftPreview(m,g.type)}</div><div class="gift-title"><h2><span>${esc(p)}</span></h2><span class="gift-price" data-no-i18n>${money(products[p])}</span></div><p class="gift-description">${g.description}</p><div class="gift-fulfilment"><strong class="${g.shipping?'gold':'success'}">${g.fulfilment}</strong><span>${g.leadTime}</span>${g.shipping?`<span class="gift-shipping-note">${money(g.shipping)} <span>delivery per order</span></span>`:''}</div><div class="gift-action"><button type="button" class="primary" data-action="${esc('product:'+p)}" ${m?'':'disabled'}>Add to order</button>${n?`<span class="success small"><span>Added</span> <span data-no-i18n>× ${n}</span></span>`:''}</div></div>`}).join('')}</div><p class="small muted gift-caption">Product previews are illustrative. Preparation times begin after payment at the Photo Shop.</p>`}

 /* Embedded QRCode for JavaScript by Kazuhiko Arase (c) 2009, MIT.
   Vendored from qrcode-terminal's QRCode directory; original notices retained.
   Permission is hereby granted, free of charge, to any person obtaining a copy
   of this software and associated documentation files (the "Software"), to deal
   in the Software without restriction, including without limitation the rights
   to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
   copies of the Software, and to permit persons to whom the Software is
   furnished to do so, subject to the following conditions:
   The above copyright notice and this permission notice shall be included in
   all copies or substantial portions of the Software.
   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
   IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
   FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
   AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
   LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
   OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
   THE SOFTWARE. */
const GuestOrderQRCode=(()=>{const modules={'./QR8bitByte':function(module,exports,require){
var QRMode = require('./QRMode');

function QR8bitByte(data) {
	this.mode = QRMode.MODE_8BIT_BYTE;
	this.data = data;
}

QR8bitByte.prototype = {

	getLength : function() {
		return this.data.length;
	},
	
	write : function(buffer) {
		for (var i = 0; i < this.data.length; i++) {
			// not JIS ...
			buffer.put(this.data.charCodeAt(i), 8);
		}
	}
};

module.exports = QR8bitByte;

},
'./QRBitBuffer':function(module,exports,require){
function QRBitBuffer() {
	this.buffer = [];
	this.length = 0;
}

QRBitBuffer.prototype = {

	get : function(index) {
		var bufIndex = Math.floor(index / 8);
		return ( (this.buffer[bufIndex] >>> (7 - index % 8) ) & 1) == 1;
	},
	
	put : function(num, length) {
		for (var i = 0; i < length; i++) {
			this.putBit( ( (num >>> (length - i - 1) ) & 1) == 1);
		}
	},
	
	getLengthInBits : function() {
		return this.length;
	},
	
	putBit : function(bit) {
	
		var bufIndex = Math.floor(this.length / 8);
		if (this.buffer.length <= bufIndex) {
			this.buffer.push(0);
		}
	
		if (bit) {
			this.buffer[bufIndex] |= (0x80 >>> (this.length % 8) );
		}
	
		this.length++;
	}
};

module.exports = QRBitBuffer;

},
'./QRErrorCorrectLevel':function(module,exports,require){
module.exports = {
	L : 1,
	M : 0,
	Q : 3,
	H : 2
};


},
'./QRMaskPattern':function(module,exports,require){
module.exports = {
	PATTERN000 : 0,
	PATTERN001 : 1,
	PATTERN010 : 2,
	PATTERN011 : 3,
	PATTERN100 : 4,
	PATTERN101 : 5,
	PATTERN110 : 6,
	PATTERN111 : 7
};

},
'./QRMath':function(module,exports,require){
var QRMath = {

	glog : function(n) {
	
		if (n < 1) {
			throw new Error("glog(" + n + ")");
		}
		
		return QRMath.LOG_TABLE[n];
	},
	
	gexp : function(n) {
	
		while (n < 0) {
			n += 255;
		}
	
		while (n >= 256) {
			n -= 255;
		}
	
		return QRMath.EXP_TABLE[n];
	},
	
	EXP_TABLE : new Array(256),
	
	LOG_TABLE : new Array(256)

};
	
for (var i = 0; i < 8; i++) {
	QRMath.EXP_TABLE[i] = 1 << i;
}
for (var i = 8; i < 256; i++) {
	QRMath.EXP_TABLE[i] = QRMath.EXP_TABLE[i - 4]
		^ QRMath.EXP_TABLE[i - 5]
		^ QRMath.EXP_TABLE[i - 6]
		^ QRMath.EXP_TABLE[i - 8];
}
for (var i = 0; i < 255; i++) {
	QRMath.LOG_TABLE[QRMath.EXP_TABLE[i] ] = i;
}

module.exports = QRMath;

},
'./QRMode':function(module,exports,require){
module.exports = {
    MODE_NUMBER :       1 << 0,
    MODE_ALPHA_NUM :    1 << 1,
    MODE_8BIT_BYTE :    1 << 2,
    MODE_KANJI :        1 << 3
};

},
'./QRPolynomial':function(module,exports,require){
var QRMath = require('./QRMath');

function QRPolynomial(num, shift) {
	if (num.length === undefined) {
		throw new Error(num.length + "/" + shift);
	}

	var offset = 0;

	while (offset < num.length && num[offset] === 0) {
		offset++;
	}

	this.num = new Array(num.length - offset + shift);
	for (var i = 0; i < num.length - offset; i++) {
		this.num[i] = num[i + offset];
	}
}

QRPolynomial.prototype = {

	get : function(index) {
		return this.num[index];
	},
	
	getLength : function() {
		return this.num.length;
	},
	
	multiply : function(e) {
	
		var num = new Array(this.getLength() + e.getLength() - 1);
	
		for (var i = 0; i < this.getLength(); i++) {
			for (var j = 0; j < e.getLength(); j++) {
				num[i + j] ^= QRMath.gexp(QRMath.glog(this.get(i) ) + QRMath.glog(e.get(j) ) );
			}
		}
	
		return new QRPolynomial(num, 0);
	},
	
	mod : function(e) {
	
		if (this.getLength() - e.getLength() < 0) {
			return this;
		}
	
		var ratio = QRMath.glog(this.get(0) ) - QRMath.glog(e.get(0) );
	
		var num = new Array(this.getLength() );
		
		for (var i = 0; i < this.getLength(); i++) {
			num[i] = this.get(i);
		}
		
		for (var x = 0; x < e.getLength(); x++) {
			num[x] ^= QRMath.gexp(QRMath.glog(e.get(x) ) + ratio);
		}
	
		// recursive call
		return new QRPolynomial(num, 0).mod(e);
	}
};

module.exports = QRPolynomial;

},
'./QRRSBlock':function(module,exports,require){
var QRErrorCorrectLevel = require('./QRErrorCorrectLevel');

function QRRSBlock(totalCount, dataCount) {
	this.totalCount = totalCount;
	this.dataCount  = dataCount;
}

QRRSBlock.RS_BLOCK_TABLE = [

	// L
	// M
	// Q
	// H

	// 1
	[1, 26, 19],
	[1, 26, 16],
	[1, 26, 13],
	[1, 26, 9],
	
	// 2
	[1, 44, 34],
	[1, 44, 28],
	[1, 44, 22],
	[1, 44, 16],

	// 3
	[1, 70, 55],
	[1, 70, 44],
	[2, 35, 17],
	[2, 35, 13],

	// 4		
	[1, 100, 80],
	[2, 50, 32],
	[2, 50, 24],
	[4, 25, 9],
	
	// 5
	[1, 134, 108],
	[2, 67, 43],
	[2, 33, 15, 2, 34, 16],
	[2, 33, 11, 2, 34, 12],
	
	// 6
	[2, 86, 68],
	[4, 43, 27],
	[4, 43, 19],
	[4, 43, 15],
	
	// 7		
	[2, 98, 78],
	[4, 49, 31],
	[2, 32, 14, 4, 33, 15],
	[4, 39, 13, 1, 40, 14],
	
	// 8
	[2, 121, 97],
	[2, 60, 38, 2, 61, 39],
	[4, 40, 18, 2, 41, 19],
	[4, 40, 14, 2, 41, 15],
	
	// 9
	[2, 146, 116],
	[3, 58, 36, 2, 59, 37],
	[4, 36, 16, 4, 37, 17],
	[4, 36, 12, 4, 37, 13],
	
	// 10		
	[2, 86, 68, 2, 87, 69],
	[4, 69, 43, 1, 70, 44],
	[6, 43, 19, 2, 44, 20],
	[6, 43, 15, 2, 44, 16],

	// 11
	[4, 101, 81],
	[1, 80, 50, 4, 81, 51],
	[4, 50, 22, 4, 51, 23],
	[3, 36, 12, 8, 37, 13],

	// 12
	[2, 116, 92, 2, 117, 93],
	[6, 58, 36, 2, 59, 37],
	[4, 46, 20, 6, 47, 21],
	[7, 42, 14, 4, 43, 15],

	// 13
	[4, 133, 107],
	[8, 59, 37, 1, 60, 38],
	[8, 44, 20, 4, 45, 21],
	[12, 33, 11, 4, 34, 12],

	// 14
	[3, 145, 115, 1, 146, 116],
	[4, 64, 40, 5, 65, 41],
	[11, 36, 16, 5, 37, 17],
	[11, 36, 12, 5, 37, 13],

	// 15
	[5, 109, 87, 1, 110, 88],
	[5, 65, 41, 5, 66, 42],
	[5, 54, 24, 7, 55, 25],
	[11, 36, 12],

	// 16
	[5, 122, 98, 1, 123, 99],
	[7, 73, 45, 3, 74, 46],
	[15, 43, 19, 2, 44, 20],
	[3, 45, 15, 13, 46, 16],

	// 17
	[1, 135, 107, 5, 136, 108],
	[10, 74, 46, 1, 75, 47],
	[1, 50, 22, 15, 51, 23],
	[2, 42, 14, 17, 43, 15],

	// 18
	[5, 150, 120, 1, 151, 121],
	[9, 69, 43, 4, 70, 44],
	[17, 50, 22, 1, 51, 23],
	[2, 42, 14, 19, 43, 15],

	// 19
	[3, 141, 113, 4, 142, 114],
	[3, 70, 44, 11, 71, 45],
	[17, 47, 21, 4, 48, 22],
	[9, 39, 13, 16, 40, 14],

	// 20
	[3, 135, 107, 5, 136, 108],
	[3, 67, 41, 13, 68, 42],
	[15, 54, 24, 5, 55, 25],
	[15, 43, 15, 10, 44, 16],

	// 21
	[4, 144, 116, 4, 145, 117],
	[17, 68, 42],
	[17, 50, 22, 6, 51, 23],
	[19, 46, 16, 6, 47, 17],

	// 22
	[2, 139, 111, 7, 140, 112],
	[17, 74, 46],
	[7, 54, 24, 16, 55, 25],
	[34, 37, 13],

	// 23
	[4, 151, 121, 5, 152, 122],
	[4, 75, 47, 14, 76, 48],
	[11, 54, 24, 14, 55, 25],
	[16, 45, 15, 14, 46, 16],

	// 24
	[6, 147, 117, 4, 148, 118],
	[6, 73, 45, 14, 74, 46],
	[11, 54, 24, 16, 55, 25],
	[30, 46, 16, 2, 47, 17],

	// 25
	[8, 132, 106, 4, 133, 107],
	[8, 75, 47, 13, 76, 48],
	[7, 54, 24, 22, 55, 25],
	[22, 45, 15, 13, 46, 16],

	// 26
	[10, 142, 114, 2, 143, 115],
	[19, 74, 46, 4, 75, 47],
	[28, 50, 22, 6, 51, 23],
	[33, 46, 16, 4, 47, 17],

	// 27
	[8, 152, 122, 4, 153, 123],
	[22, 73, 45, 3, 74, 46],
	[8, 53, 23, 26, 54, 24],
	[12, 45, 15, 28, 46, 16],

	// 28
	[3, 147, 117, 10, 148, 118],
	[3, 73, 45, 23, 74, 46],
	[4, 54, 24, 31, 55, 25],
	[11, 45, 15, 31, 46, 16],

	// 29
	[7, 146, 116, 7, 147, 117],
	[21, 73, 45, 7, 74, 46],
	[1, 53, 23, 37, 54, 24],
	[19, 45, 15, 26, 46, 16],

	// 30
	[5, 145, 115, 10, 146, 116],
	[19, 75, 47, 10, 76, 48],
	[15, 54, 24, 25, 55, 25],
	[23, 45, 15, 25, 46, 16],

	// 31
	[13, 145, 115, 3, 146, 116],
	[2, 74, 46, 29, 75, 47],
	[42, 54, 24, 1, 55, 25],
	[23, 45, 15, 28, 46, 16],

	// 32
	[17, 145, 115],
	[10, 74, 46, 23, 75, 47],
	[10, 54, 24, 35, 55, 25],
	[19, 45, 15, 35, 46, 16],

	// 33
	[17, 145, 115, 1, 146, 116],
	[14, 74, 46, 21, 75, 47],
	[29, 54, 24, 19, 55, 25],
	[11, 45, 15, 46, 46, 16],

	// 34
	[13, 145, 115, 6, 146, 116],
	[14, 74, 46, 23, 75, 47],
	[44, 54, 24, 7, 55, 25],
	[59, 46, 16, 1, 47, 17],

	// 35
	[12, 151, 121, 7, 152, 122],
	[12, 75, 47, 26, 76, 48],
	[39, 54, 24, 14, 55, 25],
	[22, 45, 15, 41, 46, 16],

	// 36
	[6, 151, 121, 14, 152, 122],
	[6, 75, 47, 34, 76, 48],
	[46, 54, 24, 10, 55, 25],
	[2, 45, 15, 64, 46, 16],

	// 37
	[17, 152, 122, 4, 153, 123],
	[29, 74, 46, 14, 75, 47],
	[49, 54, 24, 10, 55, 25],
	[24, 45, 15, 46, 46, 16],

	// 38
	[4, 152, 122, 18, 153, 123],
	[13, 74, 46, 32, 75, 47],
	[48, 54, 24, 14, 55, 25],
	[42, 45, 15, 32, 46, 16],

	// 39
	[20, 147, 117, 4, 148, 118],
	[40, 75, 47, 7, 76, 48],
	[43, 54, 24, 22, 55, 25],
	[10, 45, 15, 67, 46, 16],

	// 40
	[19, 148, 118, 6, 149, 119],
	[18, 75, 47, 31, 76, 48],
	[34, 54, 24, 34, 55, 25],
	[20, 45, 15, 61, 46, 16]
];

QRRSBlock.getRSBlocks = function(typeNumber, errorCorrectLevel) {
	
	var rsBlock = QRRSBlock.getRsBlockTable(typeNumber, errorCorrectLevel);
	
	if (rsBlock === undefined) {
		throw new Error("bad rs block @ typeNumber:" + typeNumber + "/errorCorrectLevel:" + errorCorrectLevel);
	}

	var length = rsBlock.length / 3;
	
	var list = [];
	
	for (var i = 0; i < length; i++) {

		var count = rsBlock[i * 3 + 0];
		var totalCount = rsBlock[i * 3 + 1];
		var dataCount  = rsBlock[i * 3 + 2];

		for (var j = 0; j < count; j++) {
			list.push(new QRRSBlock(totalCount, dataCount) );	
		}
	}
	
	return list;
};

QRRSBlock.getRsBlockTable = function(typeNumber, errorCorrectLevel) {

	switch(errorCorrectLevel) {
	case QRErrorCorrectLevel.L :
		return QRRSBlock.RS_BLOCK_TABLE[(typeNumber - 1) * 4 + 0];
	case QRErrorCorrectLevel.M :
		return QRRSBlock.RS_BLOCK_TABLE[(typeNumber - 1) * 4 + 1];
	case QRErrorCorrectLevel.Q :
		return QRRSBlock.RS_BLOCK_TABLE[(typeNumber - 1) * 4 + 2];
	case QRErrorCorrectLevel.H :
		return QRRSBlock.RS_BLOCK_TABLE[(typeNumber - 1) * 4 + 3];
	default :
		return undefined;
	}
};

module.exports = QRRSBlock;

},
'./QRUtil':function(module,exports,require){
var QRMode = require('./QRMode');
var QRPolynomial = require('./QRPolynomial');
var QRMath = require('./QRMath');
var QRMaskPattern = require('./QRMaskPattern');

var QRUtil = {

    PATTERN_POSITION_TABLE : [
        [],
        [6, 18],
        [6, 22],
        [6, 26],
        [6, 30],
        [6, 34],
        [6, 22, 38],
        [6, 24, 42],
        [6, 26, 46],
        [6, 28, 50],
        [6, 30, 54],        
        [6, 32, 58],
        [6, 34, 62],
        [6, 26, 46, 66],
        [6, 26, 48, 70],
        [6, 26, 50, 74],
        [6, 30, 54, 78],
        [6, 30, 56, 82],
        [6, 30, 58, 86],
        [6, 34, 62, 90],
        [6, 28, 50, 72, 94],
        [6, 26, 50, 74, 98],
        [6, 30, 54, 78, 102],
        [6, 28, 54, 80, 106],
        [6, 32, 58, 84, 110],
        [6, 30, 58, 86, 114],
        [6, 34, 62, 90, 118],
        [6, 26, 50, 74, 98, 122],
        [6, 30, 54, 78, 102, 126],
        [6, 26, 52, 78, 104, 130],
        [6, 30, 56, 82, 108, 134],
        [6, 34, 60, 86, 112, 138],
        [6, 30, 58, 86, 114, 142],
        [6, 34, 62, 90, 118, 146],
        [6, 30, 54, 78, 102, 126, 150],
        [6, 24, 50, 76, 102, 128, 154],
        [6, 28, 54, 80, 106, 132, 158],
        [6, 32, 58, 84, 110, 136, 162],
        [6, 26, 54, 82, 110, 138, 166],
        [6, 30, 58, 86, 114, 142, 170]
    ],

    G15 : (1 << 10) | (1 << 8) | (1 << 5) | (1 << 4) | (1 << 2) | (1 << 1) | (1 << 0),
    G18 : (1 << 12) | (1 << 11) | (1 << 10) | (1 << 9) | (1 << 8) | (1 << 5) | (1 << 2) | (1 << 0),
    G15_MASK : (1 << 14) | (1 << 12) | (1 << 10)    | (1 << 4) | (1 << 1),

    getBCHTypeInfo : function(data) {
        var d = data << 10;
        while (QRUtil.getBCHDigit(d) - QRUtil.getBCHDigit(QRUtil.G15) >= 0) {
            d ^= (QRUtil.G15 << (QRUtil.getBCHDigit(d) - QRUtil.getBCHDigit(QRUtil.G15) ) );    
        }
        return ( (data << 10) | d) ^ QRUtil.G15_MASK;
    },

    getBCHTypeNumber : function(data) {
        var d = data << 12;
        while (QRUtil.getBCHDigit(d) - QRUtil.getBCHDigit(QRUtil.G18) >= 0) {
            d ^= (QRUtil.G18 << (QRUtil.getBCHDigit(d) - QRUtil.getBCHDigit(QRUtil.G18) ) );    
        }
        return (data << 12) | d;
    },

    getBCHDigit : function(data) {

        var digit = 0;

        while (data !== 0) {
            digit++;
            data >>>= 1;
        }

        return digit;
    },

    getPatternPosition : function(typeNumber) {
        return QRUtil.PATTERN_POSITION_TABLE[typeNumber - 1];
    },

    getMask : function(maskPattern, i, j) {
        
        switch (maskPattern) {
            
        case QRMaskPattern.PATTERN000 : return (i + j) % 2 === 0;
        case QRMaskPattern.PATTERN001 : return i % 2 === 0;
        case QRMaskPattern.PATTERN010 : return j % 3 === 0;
        case QRMaskPattern.PATTERN011 : return (i + j) % 3 === 0;
        case QRMaskPattern.PATTERN100 : return (Math.floor(i / 2) + Math.floor(j / 3) ) % 2 === 0;
        case QRMaskPattern.PATTERN101 : return (i * j) % 2 + (i * j) % 3 === 0;
        case QRMaskPattern.PATTERN110 : return ( (i * j) % 2 + (i * j) % 3) % 2 === 0;
        case QRMaskPattern.PATTERN111 : return ( (i * j) % 3 + (i + j) % 2) % 2 === 0;

        default :
            throw new Error("bad maskPattern:" + maskPattern);
        }
    },

    getErrorCorrectPolynomial : function(errorCorrectLength) {

        var a = new QRPolynomial([1], 0);

        for (var i = 0; i < errorCorrectLength; i++) {
            a = a.multiply(new QRPolynomial([1, QRMath.gexp(i)], 0) );
        }

        return a;
    },

    getLengthInBits : function(mode, type) {

        if (1 <= type && type < 10) {

            // 1 - 9

            switch(mode) {
            case QRMode.MODE_NUMBER     : return 10;
            case QRMode.MODE_ALPHA_NUM  : return 9;
            case QRMode.MODE_8BIT_BYTE  : return 8;
            case QRMode.MODE_KANJI      : return 8;
            default :
                throw new Error("mode:" + mode);
            }

        } else if (type < 27) {

            // 10 - 26

            switch(mode) {
            case QRMode.MODE_NUMBER     : return 12;
            case QRMode.MODE_ALPHA_NUM  : return 11;
            case QRMode.MODE_8BIT_BYTE  : return 16;
            case QRMode.MODE_KANJI      : return 10;
            default :
                throw new Error("mode:" + mode);
            }

        } else if (type < 41) {

            // 27 - 40

            switch(mode) {
            case QRMode.MODE_NUMBER     : return 14;
            case QRMode.MODE_ALPHA_NUM  : return 13;
            case QRMode.MODE_8BIT_BYTE  : return 16;
            case QRMode.MODE_KANJI      : return 12;
            default :
                throw new Error("mode:" + mode);
            }

        } else {
            throw new Error("type:" + type);
        }
    },

    getLostPoint : function(qrCode) {
        
        var moduleCount = qrCode.getModuleCount();
        var lostPoint = 0;
        var row = 0; 
        var col = 0;

        
        // LEVEL1
        
        for (row = 0; row < moduleCount; row++) {

            for (col = 0; col < moduleCount; col++) {

                var sameCount = 0;
                var dark = qrCode.isDark(row, col);

                for (var r = -1; r <= 1; r++) {

                    if (row + r < 0 || moduleCount <= row + r) {
                        continue;
                    }

                    for (var c = -1; c <= 1; c++) {

                        if (col + c < 0 || moduleCount <= col + c) {
                            continue;
                        }

                        if (r === 0 && c === 0) {
                            continue;
                        }

                        if (dark === qrCode.isDark(row + r, col + c) ) {
                            sameCount++;
                        }
                    }
                }

                if (sameCount > 5) {
                    lostPoint += (3 + sameCount - 5);
                }
            }
        }

        // LEVEL2

        for (row = 0; row < moduleCount - 1; row++) {
            for (col = 0; col < moduleCount - 1; col++) {
                var count = 0;
                if (qrCode.isDark(row,     col    ) ) count++;
                if (qrCode.isDark(row + 1, col    ) ) count++;
                if (qrCode.isDark(row,     col + 1) ) count++;
                if (qrCode.isDark(row + 1, col + 1) ) count++;
                if (count === 0 || count === 4) {
                    lostPoint += 3;
                }
            }
        }

        // LEVEL3

        for (row = 0; row < moduleCount; row++) {
            for (col = 0; col < moduleCount - 6; col++) {
                if (qrCode.isDark(row, col) && 
                        !qrCode.isDark(row, col + 1) && 
                         qrCode.isDark(row, col + 2) && 
                         qrCode.isDark(row, col + 3) && 
                         qrCode.isDark(row, col + 4) && 
                        !qrCode.isDark(row, col + 5) && 
                         qrCode.isDark(row, col + 6) ) {
                    lostPoint += 40;
                }
            }
        }

        for (col = 0; col < moduleCount; col++) {
            for (row = 0; row < moduleCount - 6; row++) {
                if (qrCode.isDark(row, col) &&
                        !qrCode.isDark(row + 1, col) &&
                         qrCode.isDark(row + 2, col) &&
                         qrCode.isDark(row + 3, col) &&
                         qrCode.isDark(row + 4, col) &&
                        !qrCode.isDark(row + 5, col) &&
                         qrCode.isDark(row + 6, col) ) {
                    lostPoint += 40;
                }
            }
        }

        // LEVEL4
        
        var darkCount = 0;

        for (col = 0; col < moduleCount; col++) {
            for (row = 0; row < moduleCount; row++) {
                if (qrCode.isDark(row, col) ) {
                    darkCount++;
                }
            }
        }
        
        var ratio = Math.abs(100 * darkCount / moduleCount / moduleCount - 50) / 5;
        lostPoint += ratio * 10;

        return lostPoint;       
    }

};

module.exports = QRUtil;

},
'./index':function(module,exports,require){
//---------------------------------------------------------------------
// QRCode for JavaScript
//
// Copyright (c) 2009 Kazuhiko Arase
//
// URL: http://www.d-project.com/
//
// Licensed under the MIT license:
//   http://www.opensource.org/licenses/mit-license.php
//
// The word "QR Code" is registered trademark of 
// DENSO WAVE INCORPORATED
//   http://www.denso-wave.com/qrcode/faqpatent-e.html
//
//---------------------------------------------------------------------
// Modified to work in node for this project (and some refactoring)
//---------------------------------------------------------------------

var QR8bitByte = require('./QR8bitByte');
var QRUtil = require('./QRUtil');
var QRPolynomial = require('./QRPolynomial');
var QRRSBlock = require('./QRRSBlock');
var QRBitBuffer = require('./QRBitBuffer');

function QRCode(typeNumber, errorCorrectLevel) {
	this.typeNumber = typeNumber;
	this.errorCorrectLevel = errorCorrectLevel;
	this.modules = null;
	this.moduleCount = 0;
	this.dataCache = null;
	this.dataList = [];
}

QRCode.prototype = {
	
	addData : function(data) {
		var newData = new QR8bitByte(data);
		this.dataList.push(newData);
		this.dataCache = null;
	},
	
	isDark : function(row, col) {
		if (row < 0 || this.moduleCount <= row || col < 0 || this.moduleCount <= col) {
			throw new Error(row + "," + col);
		}
		return this.modules[row][col];
	},

	getModuleCount : function() {
		return this.moduleCount;
	},
	
	make : function() {
		// Calculate automatically typeNumber if provided is < 1
		if (this.typeNumber < 1 ){
			var typeNumber = 1;
			for (typeNumber = 1; typeNumber < 40; typeNumber++) {
				var rsBlocks = QRRSBlock.getRSBlocks(typeNumber, this.errorCorrectLevel);

				var buffer = new QRBitBuffer();
				var totalDataCount = 0;
				for (var i = 0; i < rsBlocks.length; i++) {
					totalDataCount += rsBlocks[i].dataCount;
				}

				for (var x = 0; x < this.dataList.length; x++) {
					var data = this.dataList[x];
					buffer.put(data.mode, 4);
					buffer.put(data.getLength(), QRUtil.getLengthInBits(data.mode, typeNumber) );
					data.write(buffer);
				}
				if (buffer.getLengthInBits() <= totalDataCount * 8)
					break;
			}
			this.typeNumber = typeNumber;
		}
		this.makeImpl(false, this.getBestMaskPattern() );
	},
	
	makeImpl : function(test, maskPattern) {
		
		this.moduleCount = this.typeNumber * 4 + 17;
		this.modules = new Array(this.moduleCount);
		
		for (var row = 0; row < this.moduleCount; row++) {
			
			this.modules[row] = new Array(this.moduleCount);
			
			for (var col = 0; col < this.moduleCount; col++) {
				this.modules[row][col] = null;//(col + row) % 3;
			}
		}
	
		this.setupPositionProbePattern(0, 0);
		this.setupPositionProbePattern(this.moduleCount - 7, 0);
		this.setupPositionProbePattern(0, this.moduleCount - 7);
		this.setupPositionAdjustPattern();
		this.setupTimingPattern();
		this.setupTypeInfo(test, maskPattern);
		
		if (this.typeNumber >= 7) {
			this.setupTypeNumber(test);
		}
	
		if (this.dataCache === null) {
			this.dataCache = QRCode.createData(this.typeNumber, this.errorCorrectLevel, this.dataList);
		}
	
		this.mapData(this.dataCache, maskPattern);
	},

	setupPositionProbePattern : function(row, col)  {
		
		for (var r = -1; r <= 7; r++) {
			
			if (row + r <= -1 || this.moduleCount <= row + r) continue;
			
			for (var c = -1; c <= 7; c++) {
				
				if (col + c <= -1 || this.moduleCount <= col + c) continue;
				
				if ( (0 <= r && r <= 6 && (c === 0 || c === 6) ) || 
                     (0 <= c && c <= 6 && (r === 0 || r === 6) ) || 
                     (2 <= r && r <= 4 && 2 <= c && c <= 4) ) {
					this.modules[row + r][col + c] = true;
				} else {
					this.modules[row + r][col + c] = false;
				}
			}		
		}		
	},
	
	getBestMaskPattern : function() {
	
		var minLostPoint = 0;
		var pattern = 0;
	
		for (var i = 0; i < 8; i++) {
			
			this.makeImpl(true, i);
	
			var lostPoint = QRUtil.getLostPoint(this);
	
			if (i === 0 || minLostPoint >  lostPoint) {
				minLostPoint = lostPoint;
				pattern = i;
			}
		}
	
		return pattern;
	},
	
	createMovieClip : function(target_mc, instance_name, depth) {
	
		var qr_mc = target_mc.createEmptyMovieClip(instance_name, depth);
		var cs = 1;
	
		this.make();

		for (var row = 0; row < this.modules.length; row++) {
			
			var y = row * cs;
			
			for (var col = 0; col < this.modules[row].length; col++) {
	
				var x = col * cs;
				var dark = this.modules[row][col];
			
				if (dark) {
					qr_mc.beginFill(0, 100);
					qr_mc.moveTo(x, y);
					qr_mc.lineTo(x + cs, y);
					qr_mc.lineTo(x + cs, y + cs);
					qr_mc.lineTo(x, y + cs);
					qr_mc.endFill();
				}
			}
		}
		
		return qr_mc;
	},

	setupTimingPattern : function() {
		
		for (var r = 8; r < this.moduleCount - 8; r++) {
			if (this.modules[r][6] !== null) {
				continue;
			}
			this.modules[r][6] = (r % 2 === 0);
		}
	
		for (var c = 8; c < this.moduleCount - 8; c++) {
			if (this.modules[6][c] !== null) {
				continue;
			}
			this.modules[6][c] = (c % 2 === 0);
		}
	},
	
	setupPositionAdjustPattern : function() {
	
		var pos = QRUtil.getPatternPosition(this.typeNumber);
		
		for (var i = 0; i < pos.length; i++) {
		
			for (var j = 0; j < pos.length; j++) {
			
				var row = pos[i];
				var col = pos[j];
				
				if (this.modules[row][col] !== null) {
					continue;
				}
				
				for (var r = -2; r <= 2; r++) {
				
					for (var c = -2; c <= 2; c++) {
					
						if (Math.abs(r) === 2 || 
                            Math.abs(c) === 2 ||
                            (r === 0 && c === 0) ) {
							this.modules[row + r][col + c] = true;
						} else {
							this.modules[row + r][col + c] = false;
						}
					}
				}
			}
		}
	},
	
	setupTypeNumber : function(test) {
	
		var bits = QRUtil.getBCHTypeNumber(this.typeNumber);
        var mod;
	
		for (var i = 0; i < 18; i++) {
			mod = (!test && ( (bits >> i) & 1) === 1);
			this.modules[Math.floor(i / 3)][i % 3 + this.moduleCount - 8 - 3] = mod;
		}
	
		for (var x = 0; x < 18; x++) {
			mod = (!test && ( (bits >> x) & 1) === 1);
			this.modules[x % 3 + this.moduleCount - 8 - 3][Math.floor(x / 3)] = mod;
		}
	},
	
	setupTypeInfo : function(test, maskPattern) {
	
		var data = (this.errorCorrectLevel << 3) | maskPattern;
		var bits = QRUtil.getBCHTypeInfo(data);
        var mod;
	
		// vertical		
		for (var v = 0; v < 15; v++) {
	
			mod = (!test && ( (bits >> v) & 1) === 1);
	
			if (v < 6) {
				this.modules[v][8] = mod;
			} else if (v < 8) {
				this.modules[v + 1][8] = mod;
			} else {
				this.modules[this.moduleCount - 15 + v][8] = mod;
			}
		}
	
		// horizontal
		for (var h = 0; h < 15; h++) {
	
			mod = (!test && ( (bits >> h) & 1) === 1);
			
			if (h < 8) {
				this.modules[8][this.moduleCount - h - 1] = mod;
			} else if (h < 9) {
				this.modules[8][15 - h - 1 + 1] = mod;
			} else {
				this.modules[8][15 - h - 1] = mod;
			}
		}
	
		// fixed module
		this.modules[this.moduleCount - 8][8] = (!test);
	
	},
	
	mapData : function(data, maskPattern) {
		
		var inc = -1;
		var row = this.moduleCount - 1;
		var bitIndex = 7;
		var byteIndex = 0;
		
		for (var col = this.moduleCount - 1; col > 0; col -= 2) {
	
			if (col === 6) col--;
	
			while (true) {
	
				for (var c = 0; c < 2; c++) {
					
					if (this.modules[row][col - c] === null) {
						
						var dark = false;
	
						if (byteIndex < data.length) {
							dark = ( ( (data[byteIndex] >>> bitIndex) & 1) === 1);
						}
	
						var mask = QRUtil.getMask(maskPattern, row, col - c);
	
						if (mask) {
							dark = !dark;
						}
						
						this.modules[row][col - c] = dark;
						bitIndex--;
	
						if (bitIndex === -1) {
							byteIndex++;
							bitIndex = 7;
						}
					}
				}
								
				row += inc;
	
				if (row < 0 || this.moduleCount <= row) {
					row -= inc;
					inc = -inc;
					break;
				}
			}
		}
		
	}

};

QRCode.PAD0 = 0xEC;
QRCode.PAD1 = 0x11;

QRCode.createData = function(typeNumber, errorCorrectLevel, dataList) {
	
	var rsBlocks = QRRSBlock.getRSBlocks(typeNumber, errorCorrectLevel);
	
	var buffer = new QRBitBuffer();
	
	for (var i = 0; i < dataList.length; i++) {
		var data = dataList[i];
		buffer.put(data.mode, 4);
		buffer.put(data.getLength(), QRUtil.getLengthInBits(data.mode, typeNumber) );
		data.write(buffer);
	}

	// calc num max data.
	var totalDataCount = 0;
	for (var x = 0; x < rsBlocks.length; x++) {
		totalDataCount += rsBlocks[x].dataCount;
	}

	if (buffer.getLengthInBits() > totalDataCount * 8) {
		throw new Error("code length overflow. (" + 
            buffer.getLengthInBits() + 
            ">" +  
            totalDataCount * 8 + 
            ")");
	}

	// end code
	if (buffer.getLengthInBits() + 4 <= totalDataCount * 8) {
		buffer.put(0, 4);
	}

	// padding
	while (buffer.getLengthInBits() % 8 !== 0) {
		buffer.putBit(false);
	}

	// padding
	while (true) {
		
		if (buffer.getLengthInBits() >= totalDataCount * 8) {
			break;
		}
		buffer.put(QRCode.PAD0, 8);
		
		if (buffer.getLengthInBits() >= totalDataCount * 8) {
			break;
		}
		buffer.put(QRCode.PAD1, 8);
	}

	return QRCode.createBytes(buffer, rsBlocks);
};

QRCode.createBytes = function(buffer, rsBlocks) {

	var offset = 0;
	
	var maxDcCount = 0;
	var maxEcCount = 0;
	
	var dcdata = new Array(rsBlocks.length);
	var ecdata = new Array(rsBlocks.length);
	
	for (var r = 0; r < rsBlocks.length; r++) {

		var dcCount = rsBlocks[r].dataCount;
		var ecCount = rsBlocks[r].totalCount - dcCount;

		maxDcCount = Math.max(maxDcCount, dcCount);
		maxEcCount = Math.max(maxEcCount, ecCount);
		
		dcdata[r] = new Array(dcCount);
		
		for (var i = 0; i < dcdata[r].length; i++) {
			dcdata[r][i] = 0xff & buffer.buffer[i + offset];
		}
		offset += dcCount;
		
		var rsPoly = QRUtil.getErrorCorrectPolynomial(ecCount);
		var rawPoly = new QRPolynomial(dcdata[r], rsPoly.getLength() - 1);

		var modPoly = rawPoly.mod(rsPoly);
		ecdata[r] = new Array(rsPoly.getLength() - 1);
		for (var x = 0; x < ecdata[r].length; x++) {
            var modIndex = x + modPoly.getLength() - ecdata[r].length;
			ecdata[r][x] = (modIndex >= 0)? modPoly.get(modIndex) : 0;
		}

	}
	
	var totalCodeCount = 0;
	for (var y = 0; y < rsBlocks.length; y++) {
		totalCodeCount += rsBlocks[y].totalCount;
	}

	var data = new Array(totalCodeCount);
	var index = 0;

	for (var z = 0; z < maxDcCount; z++) {
		for (var s = 0; s < rsBlocks.length; s++) {
			if (z < dcdata[s].length) {
				data[index++] = dcdata[s][z];
			}
		}
	}

	for (var xx = 0; xx < maxEcCount; xx++) {
		for (var t = 0; t < rsBlocks.length; t++) {
			if (xx < ecdata[t].length) {
				data[index++] = ecdata[t][xx];
			}
		}
	}

	return data;

};

module.exports = QRCode;

}};const cache={};function require(name){if(!cache[name]){let m={exports:{}};cache[name]=m;modules[name](m,m.exports,require)}return cache[name].exports}return require('./index')})();
/* Guest counter handoff: no payment, network, credentials or third-party links. */
let guestCounterTimer=null,guestCounterDeadline=0,guestCounterKey='',guestCounterPrinting=false;
function guestCounterEligible(s=stay){return !!s&&!staffSession&&s.status==='Ready for staff'&&!recordClosed(s)}
function guestCounterSummary(s=stay){
  const order=sheetData(s),name=surnameClean(s.name||s.surname||'Guest'),reference=orderReference(s),amount='$'+Number(order.total).toLocaleString('en-AU',{minimumFractionDigits:2,maximumFractionDigits:2});
  const separate=offlineState(s).stats.hireRequests>0||printOrder(s).needsStaffQuote;
  return {name,reference,amount,separate,instruction:'Please proceed to the Photo Shop counter to pay for and complete your order.'};
}
function guestCounterText(c){return ['TANGALOOMA PHOTO SHOP — ORDER SUMMARY','Order name: '+c.name,'Order number: '+c.reference,'Amount payable: AUD '+c.amount,c.instruction,...(c.separate?['Staff will confirm separately priced services.']:[]),'Not a payment receipt.'].join('\n')}
function guestCounterQR(c){
  // The QR contains UTF-8 plain text, not a URL, guest PIN or stored-media token.
  let q=new GuestOrderQRCode(-1,0);
  q.addData(String.fromCharCode(...new TextEncoder().encode(guestCounterText(c))));q.make();
  let n=q.getModuleCount(),d='';
  for(let y=0;y<n;y++)for(let x=0;x<n;x++)if(q.isDark(y,x))d+='M'+(x+4)+' '+(y+4)+'h1v1h-1z';
  return '<svg class="counter-qr-svg" viewBox="0 0 '+(n+8)+' '+(n+8)+'" role="img" aria-label="QR code for your order summary" shape-rendering="crispEdges" xmlns="http://www.w3.org/2000/svg"><rect width="100%" height="100%" fill="#fff"/><path fill="#000" d="'+d+'"/></svg>';
}
function guestCounterSlip(c){return `<article class="counter-slip"><header><strong>TANGALOOMA PHOTO SHOP</strong><h1>ORDER SUMMARY</h1></header><div class="slip-line"><span>ORDER NAME</span><b>${esc(c.name)}</b></div><div class="slip-line"><span>ORDER NUMBER</span><b>${esc(c.reference)}</b></div><div class="slip-pay"><span>AMOUNT PAYABLE (AUD)</span><strong>${esc(c.amount)}</strong></div><p class="slip-counter">${esc(c.instruction)}</p>${c.separate?'<p>Staff will confirm separately priced services.</p>':''}<p class="slip-note">Not a payment receipt. Staff will confirm the order total.</p></article>`}
function stopGuestCounterCountdown(){
  if(guestCounterTimer!==null)clearTimeout(guestCounterTimer);
  guestCounterTimer=null;guestCounterDeadline=0;guestCounterKey='';
}
function returnGuestHome(){
  if(!stay||!isFinalStay(stay)||staffSession)return;
  stopGuestCounterCountdown();kioskWelcome=true;token='';stay=null;stats={};rows=[];stage=0;focus=false;modal.innerHTML='';resetFinder();render();
}
function syncGuestCounterCountdown(){
  if(!guestCounterEligible()){stopGuestCounterCountdown();return}
  if(guestCounterPrinting)return;
  let key=String(stay.id);
  if(guestCounterKey!==key||!guestCounterDeadline){stopGuestCounterCountdown();guestCounterKey=key;guestCounterDeadline=Date.now()+30000}
  if(guestCounterTimer!==null)clearTimeout(guestCounterTimer);
  const tick=()=>{
    guestCounterTimer=null;
    if(!guestCounterEligible()||String(stay.id)!==key||guestCounterPrinting){stopGuestCounterCountdown();return}
    let remaining=Math.max(0,Math.ceil((guestCounterDeadline-Date.now())/1000));
    let label=$('#guest-counter-seconds'),bar=$('#guest-counter-progress');
    if(label)label.textContent=String(remaining);
    if(bar)bar.style.width=(remaining/30*100)+'%';
    if(remaining<=0){returnGuestHome();return}
    guestCounterTimer=setTimeout(tick,Math.min(250,Math.max(1,guestCounterDeadline-Date.now())));
  };
  tick();
}
function printGuestCounterSlip(){
  if(!guestCounterEligible()||guestCounterPrinting)return;
  const c=guestCounterSummary(stay),root=document.createElement('div');
  root.id='guest-counter-print-root';root.setAttribute('data-no-i18n','');root.innerHTML=guestCounterSlip(c);
  guestCounterPrinting=true;stopGuestCounterCountdown();document.body.appendChild(root);document.body.classList.add('guest-counter-printing');
  let finished=false;
  const finish=()=>{
    if(finished)return;finished=true;window.removeEventListener('afterprint',finish);root.remove();document.body.classList.remove('guest-counter-printing');
    guestCounterPrinting=false;syncGuestCounterCountdown();
  };
  window.addEventListener('afterprint',finish,{once:true});
  try{window.print()}catch(e){finish();throw e}
}
function guestCounterPage(){
 let c=guestCounterSummary(stay),qr='';
 try{qr=guestCounterQR(c)}catch(e){qr='<p class="muted">QR unavailable. Print your order summary or take a photo of the order details.</p>'}
 const gifts=complimentaryGiftRows(stay),last=lastOrderState(stay);
 return `<section class="card guest-finish guest-counter-page"><div class="counter-thanks"><div class="guest-finish-check" aria-hidden="true">✓</div><div><h1>Thank you! Your selection is complete.</h1><p class="guest-finish-instruction">Please proceed to the Photo Shop counter to pay for and complete your order.</p>${['early','warning'].includes(last.kind)?`<p class="gold small">Please pay at the counter by <b data-no-i18n>${esc(last.label)}</b>.</p>`:last.kind==='closed'?'<p class="gold small">Please go straight to the counter and speak to staff.</p>':''}</div></div>
 <div class="counter-handoff-grid"><section class="counter-summary"><div class="counter-detail"><span>ORDER NAME</span><strong data-no-i18n>${esc(c.name)}</strong></div><div class="counter-detail"><span>ORDER NUMBER</span><strong class="counter-order-reference" data-no-i18n>${esc(c.reference)}</strong></div><div class="counter-detail counter-pay"><span>AMOUNT PAYABLE (AUD)</span><strong data-no-i18n>${esc(c.amount)}</strong></div>
 ${gifts.length?`<p class="counter-complimentary">${gifts.map(g=>esc(freeGiftCatalogue[g.giftId]?.name||'Gift')).join(' + ')} · Complimentary</p>`:''}${c.separate?'<p class="small muted">Staff will confirm separately priced services.</p>':''}
 <button class="primary counter-print-button" type="button" data-action="guestcounterprint"><svg aria-hidden="true" width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9V3h12v6M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2M6 15h12v6H6z"/><path d="M18 12h1"/></svg>Print order summary</button><p class="small muted counter-not-paid">Order saved · Payment at the counter</p></section>
 <section class="counter-qr-panel"><h2>Or scan to keep your order details</h2><div class="counter-qr-wrap">${qr}</div><p>Use your phone’s QR scanner or take a photo of this screen.</p></section></div>
 <div class="counter-bottom"><div class="counter-timebox"><span>Returning to Home in <b id="guest-counter-seconds" data-no-i18n>30</b> seconds</span><div class="counter-countdown-track" aria-hidden="true"><div id="guest-counter-progress"></div></div></div><div class="guest-finish-actions">${canGuestEdit(stay)?btn('Edit order','editorder',''):''}${btn('Home','donehome','primary')}</div></div>
 ${stay.staffReviewStartedAt?'<p class="small muted">Please ask our team at the counter to make any further changes.</p>':''}</section>`;
}

function guestFinish(){if(guestCounterEligible())return guestCounterPage();if(recordClosed(stay))return `<div class="card guest-finish"><h1>This order is no longer active.</h1><p class="guest-finish-instruction">Please ask our team at the Photo Shop front desk for assistance.</p><div class="guest-finish-actions">${btn('Return to welcome screen','donehome','primary')}</div></div>`;let done=stay.status==='Demo completed',pay=quote()>0||stats.hireRequests>0;return `<div class="card guest-finish"><div class="guest-finish-check" aria-hidden="true">✓</div><h1>${done?'Your order is complete.':'Thank you! Your selection is complete.'}</h1><p class="guest-finish-instruction">${done?'Thank you for visiting the Photo Shop.':pay?'Please head to the Photo Shop front desk to pay for and complete your order.':'Please head to the Photo Shop front desk to complete your order.'}</p>${complimentaryGiftRows(stay).length?`<p class="gold">${complimentaryGiftRows(stay).map(g=>esc(freeGiftCatalogue[g.giftId]?.name||'Gift')).join(' + ')} · Complimentary</p>`:''}<p class="muted">${done?'Demo completion saved. No payment or email sent.':'Your choices have been saved.'}</p><div class="guest-reference"><span class="upper">Order reference</span><strong data-no-i18n>${esc(orderReference(stay))}</strong></div><div class="guest-finish-actions">${canGuestEdit(stay)?btn('Edit order','editorder',''):''}${btn('Return to welcome screen','donehome','primary')}</div>${!done&&stay.staffReviewStartedAt?'<p class="small muted">Please ask our team at the front desk to make any further changes.</p>':''}</div>`}
const freeGiftCatalogue={
 print68:{name:'6×8″ photo print',size:'6×8″',kind:'print',minutes:5,threshold:80},
 print810:{name:'8×10″ photo print',size:'8×10″',kind:'print',minutes:5,threshold:140},
 print812:{name:'8×12″ photo print',size:'8×12″',kind:'print',minutes:5,threshold:140},
 keyring:{name:'Photo keyring',size:'—',kind:'product',minutes:15,threshold:250},
 block:{name:'Photo block · 8×12″',size:'8×12″',kind:'product',minutes:20,threshold:400},
 mug:{name:'Coffee mug',size:'—',kind:'product',minutes:null,threshold:250}
};
function freeGiftSettings(d=offlineData()){
 let cfg=d.freeGiftSettings||{};
 return {enabled:cfg.enabled!==false,rules:Object.fromEntries(Object.entries(freeGiftCatalogue).map(([id,g])=>{let r=cfg.rules?.[id];return [id,{enabled:r?r.enabled===true:id==='print68',minSpend:r?.minSpend??g.threshold,minutes:g.minutes===null?null:r?.minutes??g.minutes}]}))};
}
function freeGiftSettingsDialog(){
 requireAdmin();let c=freeGiftSettings();
 modal.innerHTML=`<div class="overlay"><div class="dialog" role="dialog" aria-modal="true" style="max-width:760px"><div class="between"><h2>Complimentary gifts · Admin</h2>${btn('Close','close')}</div><p>Configure the automatic thank-you gift. Complimentary prints are offered only when at least 10 minutes remain before boat departure. Staff can also offer one discretionary gift, subject to preparation time.</p><form id="freegiftconfig"><label class="freegift-toggle"><input type="checkbox" name="enabled" ${c.enabled?'checked':''}> Enable automatic free gifts</label><div class="freegift-settings-table"><div class="freegift-settings-row freegift-settings-head"><span>Gift</span><span>Qualifying spend ($)</span><span>Prep (min)</span></div>${Object.entries(c.rules).map(([id,r])=>`<div class="freegift-settings-row"><label><input type="checkbox" name="enable_${id}" ${r.enabled?'checked':''}> ${esc(freeGiftCatalogue[id].name)}</label><input class="input" type="number" name="spend_${id}" min="0" max="999999" step=".01" required value="${r.minSpend}" aria-label="${esc(freeGiftCatalogue[id].name)} qualifying spend">${r.minutes===null?'<span class="muted small">Delivery included</span>':`<input class="input" type="number" name="prep_${id}" min="${freeGiftCatalogue[id].minutes}" max="1440" step="1" required value="${r.minutes}" aria-label="${esc(freeGiftCatalogue[id].name)} preparation minutes">`}</div>`).join('')}</div><p class="small muted">Qualifying spend excludes delivery. In-store gifts must have enough time before boat departure; a free mug includes delivery. Gift settings are stored locally for this independent preview.</p><button type="submit" class="primary">Save gift settings</button></form></div></div>`;
}
function saveFreeGiftSettings(f){
 let d=offlineData(),person=requireAdmin(d),rules={};
 for(let [id,g] of Object.entries(freeGiftCatalogue)){
  let spend=Number(f['spend_'+id]),minutes=g.minutes===null?null:Number(f['prep_'+id]);
  if(f['spend_'+id]===''||f['spend_'+id]===undefined||!Number.isFinite(spend)||spend<0||spend>999999||minutes!==null&&(!Number.isInteger(minutes)||minutes<g.minutes||minutes>1440))throw Error('Enter a valid qualifying spend and preparation time.');
  rules[id]={enabled:f['enable_'+id]==='on',minSpend:Math.round(spend*100)/100,minutes};
 }
 d.freeGiftSettings={enabled:f.enabled==='on',rules};addAudit(d,person,'Changed complimentary gift settings',null,Object.entries(rules).filter(([id,r])=>r.enabled).map(([id,r])=>freeGiftCatalogue[id].name+' at '+money(r.minSpend)).join(' · ')||'No automatic gift rules enabled');offlineWrite(d);modal.innerHTML='';render();toast('Gift settings saved');
}
function qualifyingGiftSpend(s){return Math.max(0,Math.round((sheetData(s,true).total-giftShipping(s))*100)/100)}
function complimentaryPhotoIds(s,manual=false){
 let paid=new Set(standardPhotos(s).filter(id=>activeUltimate(s)||standardFormat(s.choices[id]).file||standardFormat(s.choices[id]).prints>0||validDeal(s)?.ids.includes(id)));
 for(let p of s.products||[])if(p.mediaId)paid.add(p.mediaId);
 return Object.keys(s.choices||{}).map(Number).filter(id=>s.choices[id]?.identified&&offlineMedia(id).kind==='photo'&&mediaAllowed(s,offlineMedia(id))&&(manual?isPackagePhoto(offlineMedia(id))||paid.has(id):paid.has(id))).sort((a,b)=>(s.choices[b].rating||0)-(s.choices[a].rating||0)||a-b);
}
function validBoatTime(t){return typeof t==='string'&&/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(t)}
function normalBoatTime(value){let t=String(value??'').trim();if(t&&!validBoatTime(t))throw Error('Enter a valid boat departure time.');return t}
function boatTimeDisplay(t){if(!validBoatTime(t))return '';let [h,m]=t.split(':').map(Number);return (h%12||12)+':'+String(m).padStart(2,'0')+' '+(h<12?'am':'pm')}
function boatTimeFor(s){return boatTimeDisplay(s?.completedOrder?.departureTime??s?.departureTime??'')}
function departureTimeDialog(){if(!stay||recordClosed(stay)||stay.status==='Demo completed'||(!staffSession&&isFinalStay(stay)))throw Error('This order is read-only. Please ask staff for assistance.');if(staffSession)requireEmployee();modal.innerHTML=`<div class="overlay"><div class="dialog" role="dialog" aria-modal="true"><div class="between"><h2>Boat departure time</h2>${btn('Cancel','close')}</div><p>Departure date: <b data-no-i18n>${esc(stay.departure)}</b></p><form id="departuretimeform"><label>Boat departure time <span class="muted small">(Brisbane time, optional)</span><input class="input" name="departureTime" type="time" step="60" value="${esc(validBoatTime(stay.departureTime)?stay.departureTime:'')}"><small class="muted">Leave blank if you’re not sure. Staff can confirm it later.</small></label><button class="primary block" type="submit">Save departure time</button></form></div></div>`}
/* A per-collection last-orders deadline, independent of every other TPS system. */
const LAST_ORDER_BUFFER=10,LAST_ORDER_NOTICE=30;
function lastOrderState(s=stay,now=Date.now()){
 if(!s||recordClosed(s)||s.status==='Demo completed')return {kind:'none'};
 let date=s.departure,time=validBoatTime(s.departureTime)?s.departureTime:'',day=brisbaneToday();
 if(!date)return {kind:'none'};
 if(!time)return {kind:date<=day?'unknown':'none'};
 let departure=Date.parse(date+'T'+time+':00+10:00');
 if(!Number.isFinite(departure))return {kind:'none'};
 let deadline=departure-LAST_ORDER_BUFFER*60000,remaining=deadline-now;
 let label=new Intl.DateTimeFormat('en-AU',{timeZone:'Australia/Brisbane',hour:'numeric',minute:'2-digit',hour12:true}).format(new Date(deadline));
 let kind=remaining<=0?'closed':remaining<=LAST_ORDER_NOTICE*60000?'warning':date===day?'early':'none';
 return {kind,departure,deadline,remaining,label};
}
function lastOrderOverrideValid(s=stay){let o=s?.lastOrderOverride;return !!o&&o.departure===s.departure&&o.departureTime===(s.departureTime||'')&&!!o.staff?.id&&!!o.reason}
function lastOrderIssue(s=stay,now=Date.now()){
 if(staffSession&&s?.status==='Ready for staff'&&s.submittedAt)return '';
 if(lastOrderOverrideValid(s))return '';
 let x=lastOrderState(s,now);
 return x.kind==='unknown'?'Please confirm your boat departure time, or ask staff for assistance.':x.kind==='closed'?'Last orders have closed for your boat. Please ask staff at the counter to continue.':'';
}
function lastOrderCountdown(ms){let sec=Math.max(0,Math.ceil(ms/1000)),m=Math.floor(sec/60),ss=String(sec%60).padStart(2,'0');return m+':'+ss}
function lastOrderContent(s=stay){
 if(!s||s.status==='Ready for staff'&&s.submittedAt||recordClosed(s)||s.status==='Demo completed')return '';
 let x=lastOrderState(s),over=lastOrderOverrideValid(s);
 if(over)return `<div class="lastorders-line approved"><span><b>Staff approved this order</b>${staffSession?' · '+esc(s.lastOrderOverride.staff.name)+' · '+esc(s.lastOrderOverride.reason):' · Please proceed to the counter as soon as possible.'}</span></div>`;
 if(x.kind==='none')return '';
 if(x.kind==='unknown')return `<div class="lastorders-line caution"><span><b>Leaving today?</b> Confirm your boat time so we can help you finish before departure.</span><div class="lastorders-actions">${btn('Add boat time','departuretimeedit','smallbtn')}${btn('Staff assistance','lastorderoverride','smallbtn ghost')}</div></div>`;
 if(x.kind==='closed')return `<div class="lastorders-line closed"><span><b>Last orders closed · ${esc(x.label)}</b> ${staffSession?'Confirm travel and fulfilment arrangements before authorising this order.':'Please ask staff at the Photo Shop counter to continue. Your collection is saved.'} ${staffSession?'':`<span data-no-i18n>${esc(orderReference(s))}</span>`}</span>${btn(staffSession?'Authorise late order':'Staff assistance','lastorderoverride','smallbtn')}</div>`;
 let urgent=x.remaining<=10*60000;
 return `<div class="lastorders-line ${x.kind==='warning'?(urgent?'urgent':'caution'):'early'}"><span><b>Last orders at ${esc(x.label)}</b> · Please complete your order and pay at the counter 10 minutes before your boat leaves.</span>${x.kind==='warning'?`<strong class="lastorders-clock" data-no-i18n aria-label="Time remaining until last orders">${lastOrderCountdown(x.remaining)}</strong>`:''}</div>`;
}
function lastOrderBanner(s=stay){if(!s||s.status==='Ready for staff'&&s.submittedAt||recordClosed(s)||s.status==='Demo completed'||(!staffSession&&isFinalStay(s)))return '';return `<div class="lastorders-slot" data-lastorders>${lastOrderContent(s)}</div>`}
let liveGiftOfferSignature='';
function refreshLastOrders(){
 if(!stay||recordClosed(stay)||stay.status==='Demo completed'||(!staffSession&&isFinalStay(stay)))return;
 document.querySelectorAll('[data-lastorders]').forEach(el=>{let html=lastOrderContent(stay);if(el.dataset.lastordersMarkup!==html){el.dataset.lastordersMarkup=html;el.innerHTML=html}});
 const action=$('[data-action="handover"]');if(action&&stage===7)action.textContent=lastOrderIssue(stay)?'Ask staff to continue':'Finish selection';const complete=$('[data-action="complete"]');if(complete&&staffSession&&stage===8)complete.textContent=lastOrderIssue(stay)?'Authorise last order':'Complete order · demo';
 if(stage===9&&!staffSession){
  let sig=eligibleGiftChoices(stay).map(([id])=>id).join('|');
  if(sig!==liveGiftOfferSignature&&!modal.innerHTML){liveGiftOfferSignature=sig;render()}
 }else if(stage===7&&!staffSession){
  // Remove a promotion from final review as soon as the offer window expires.
  let review=$('.reward-review');
  if(review){let html=guestGiftSummary();if(review.dataset.rewardMarkup!==html){if(!html)review.remove();else{review.outerHTML=html;let current=$('.reward-review');if(current)current.dataset.rewardMarkup=html}}}
 }else if(stage===8&&staffSession){
  // Staff can retain previously confirmed gifts, but may not offer new late prints.
  for(let form of document.querySelectorAll('#manualgiftform,#freegiftform')){
   let select=form.querySelector('select[name="giftId"]'),submit=form.querySelector('button[type="submit"]');if(!select||!submit)continue;
   let allowed=0;for(let opt of select.options){let r=freeGiftSettings().rules[opt.value],blocked=!r||!!giftOfferTiming(stay,opt.value,r.minutes);opt.disabled=blocked;opt.hidden=blocked;if(!blocked)allowed++}
   if(select.selectedOptions[0]?.disabled){let first=Array.from(select.options).find(opt=>!opt.disabled);if(first)select.value=first.value}
   submit.disabled=!allowed;
  }
 }
}
function lastOrderOverrideDialog(){
 if(!stay||recordClosed(stay)||stay.status==='Demo completed'||(!staffSession&&isFinalStay(stay)))throw Error('Order is read-only.');
 if(!lastOrderIssue(stay)){toast('This order is still within the last-orders time.');return}
 if(staffSession)requireEmployee();
 modal.innerHTML=`<div class="overlay"><div class="dialog" role="dialog" aria-modal="true"><div class="between"><h2>Staff assistance required</h2>${btn('Cancel','close')}</div><p>As you are due to be boarding your boat soon, please call a staff member over to assist you with completing your order.</p><p class="small muted">Staff will check that there is enough time or arrange an alternative way to fulfil your order.</p><form id="lastorderoverrideform"><label>Staff PIN<input class="input" type="password" name="pin" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" required autocomplete="off"></label><button class="primary" type="submit">Approve and continue</button></form></div></div>`;modal.querySelector('[name=pin]')?.focus();
}
async function approveLastOrder(f){
 const id=stay?.id;
 if(!id||recordClosed(stay)||stay.status==='Demo completed'||(!staffSession&&isFinalStay(stay)))throw Error('Order is read-only.');
 const reason='Staff PIN approval · checked travel and fulfilment arrangements';
 let d=offlineData(),pin=String(f.pin||'').trim();if(!validPin(pin))throw Error('Enter a four-digit staff PIN.');
 const hash=await employeePinHash(pin,d.employeeRegistry.salt);d=offlineData();
 let p=d.employeeRegistry.people.find(x=>employeeActive(x)&&x.pinHash===hash);
 if(!p||staffSession&&p.id!==requireEmployee(d).id)throw Error('Incorrect staff PIN or inactive employee.');
 let s=d.stays[id];if(stay?.id!==id||token!==id||!s||recordClosed(s)||s.status==='Demo completed'||(!staffSession&&isFinalStay(s)))throw Error('Order changed. Please reopen the record.');
 if(!lastOrderIssue(s))throw Error('This order no longer requires an override.');
 s.lastOrderOverride={staff:staffSnapshot(p),reason,at:new Date().toISOString(),departure:s.departure,departureTime:s.departureTime||''};
 s.lastStaffAction=addAudit(d,p,'Authorised last-order exception',s,reason);s.version++;offlineWrite(d);use(offlineState(s));modal.innerHTML='';render();toast('Staff authorisation saved. This order can continue.');
}
/* Promotional in-store print offers stop a full ten minutes before the boat.
   Already claimed gifts retain their actual preparation-time validation. */
function giftOfferTiming(s,id,minutes,now=Date.now()){return freeGiftTiming(s,freeGiftCatalogue[id]?.kind==='print'?Math.max(10,Number(minutes)||0):minutes,now)}

function freeGiftTiming(s,minutes,now=Date.now()){
 if(minutes===null)return '';
 if(!s.departure||s.departure<brisbaneToday())return 'Departure has passed. Choose a delivery gift or remove this gift.';
 if(!validBoatTime(s.departureTime)){
  if(s.departure===brisbaneToday())return 'Please enter your boat departure time.';
  if(Date.parse(s.departure+'T00:00:00+10:00')-now>=minutes*60000)return '';
  return 'Please enter your boat departure time.';
 }
 let at=Date.parse(s.departure+'T'+s.departureTime+':00+10:00');
 return Number.isFinite(at)&&at-now>=minutes*60000?'':'Not enough time before boat departure. This gift needs at least '+minutes+' minutes.';
}
function complimentaryGiftRows(s){return s.completedOrder?.freeGifts||[s.freeGift,s.manualGift].filter(Boolean)}
function freeGiftIssue(s,g){
 if(!g||!freeGiftCatalogue[g.giftId])return 'Invalid complimentary gift.';
 if(g.source==='promotion'&&qualifyingGiftSpend(s)<g.minSpend)return 'Order no longer meets this gift’s qualifying spend.';
 if(!complimentaryPhotoIds(s,g.source==='staff').includes(g.mediaId))return 'Choose an eligible photograph for this gift.';
 return freeGiftTiming(s,g.minutes);
}
function verifyComplimentaryGifts(s){for(let g of complimentaryGiftRows(s)){let issue=freeGiftIssue(s,g);if(issue)throw Error(freeGiftCatalogue[g.giftId].name+': '+issue+' Change or remove the free gift before continuing.');}}
function giftFulfilmentText(g){return g.minutes===null?'Delivery included · Approx. 2 weeks':'Collect in-store · Approx. '+g.minutes+' min'}
function giftChoiceName(id,r){let g=freeGiftCatalogue[id];return g.name+' · '+(r.minutes===null?'Delivery included':r.minutes+' min · Collect in-store')}
function giftPhotoOptions(s,ids,selected){return ids.map(id=>{let m=offlineMedia(id);return `<option value="${id}" ${id===selected?'selected':''}>${esc(m.event)} · ${id}${s.choices[id]?.rating?' · '+s.choices[id].rating+'★':''}</option>`}).join('')}
function giftSelectedLine(s,g,removeAction){if(!g)return '';let issue=freeGiftIssue(s,g),m=offlineMedia(g.mediaId);return `<div class="freegift-selected"><img src="${img(m,true)}" alt="Selected photograph"><div><b>${esc(freeGiftCatalogue[g.giftId].name)} · FREE</b><p class="small muted">${esc(m.event)} · image ${g.mediaId} · ${giftFulfilmentText(g)}</p>${g.source==='staff'?'<p class="small muted">Offered by '+esc(g.staff?.name||'Staff')+' · '+esc(g.reason||'')+'</p>':''}${issue?`<p class="gold small" role="status">${esc(issue)}</p>`:''}</div>${btn('Remove',removeAction,'smallbtn')}</div>`}
function giftBoatField(s){return `<label>Boat departure time <span class="muted small">(Brisbane time · ${esc(s.departure)})</span><input class="input" name="departureTime" type="time" value="${esc(s.departureTime||'')}" aria-label="Boat departure time"><small class="muted">${validBoatTime(s.departureTime)?'Saved with your collection. Change if needed.':'Enter if leaving today and collecting in-store.'}</small></label>`}
function complimentaryGiftPanel(){
 let s=stay;if(!s||![7,8].includes(stage))return '';let ids=complimentaryPhotoIds(s),current=s.freeGift,choices=eligibleGiftChoices(s);
 if(!current&&(!ids.length||!choices.length))return '';
 return `<section class="card freegift-card"><div class="freegift-heading"><span class="freegift-icon" aria-hidden="true">✦</span><div><h2>Thank you! Enjoy a free gift on us.</h2><p>Choose one complimentary gift featuring one of your purchased photographs. No extra charge.</p></div></div>${giftSelectedLine(s,current,'freegiftremove')}${choices.length&&ids.length?`<form id="freegiftform" class="freegift-form"><label>Your complimentary gift<select class="input" name="giftId">${choices.map(([id,r])=>`<option value="${id}" ${id===current?.giftId?'selected':''}>${esc(giftChoiceName(id,r))}</option>`).join('')}</select></label><label>Choose your photograph<select class="input" name="mediaId">${giftPhotoOptions(s,ids,current?.mediaId)}</select></label><button class="primary" type="submit">${current?'Update free gift':'Add my free gift'}</button></form><p class="small muted">No obligation to accept. In-store gifts need enough preparation time before departure.</p>`:''}</section>`;
}
function manualGiftPanel(){
 if(!staffSession||!staff||stage!==8)return '';let s=stay,ids=complimentaryPhotoIds(s,true),g=s.manualGift,cfg=freeGiftSettings(),choices=Object.entries(cfg.rules).filter(([id,r])=>!giftOfferTiming(s,id,r.minutes));
 return `<section class="card freegift-staff"><div class="between"><div><h3>Staff complimentary gift</h3><p class="small muted">Staff only · discretionary gift, including orders below the qualifying spend.</p></div></div>${giftSelectedLine(s,g,'manualgiftremove')}${ids.length&&choices.length?`<form class="freegift-form" id="manualgiftform"><label>Gift<select class="input" name="giftId">${choices.map(([id,r])=>`<option value="${id}" ${id===g?.giftId?'selected':''}>${esc(giftChoiceName(id,r))}</option>`).join('')}</select></label><label>Photograph<select class="input" name="mediaId">${giftPhotoOptions(s,ids,g?.mediaId)}</select></label><label>Reason<input class="input" name="reason" maxlength="160" required value="${esc(g?.reason||'')}" placeholder="e.g. Guest service recovery"></label><button type="submit">${g?'Update staff gift':'Offer free gift'}</button></form>`:ids.length?'<p class="muted">No gifts available within the remaining preparation time.</p>':'<p class="muted">Identify an eligible photograph first.</p>'}</section>`;
}
function applyComplimentaryGift(s,d,p,b,person){
 let manual=p==='manualgift',field=manual?'manualGift':'freeGift';
 if(manual&&(!person||!staff||stage!==8))throw Error('Staff access required');
 if(!manual&&stage!==7&&stage!==9&&!(staff&&stage===8&&person))throw Error('Review the order before choosing a free gift.');
 if(b.remove){delete s[field];return}
 let g=freeGiftCatalogue[b.giftId],cfg=freeGiftSettings(d),rule=cfg.rules[b.giftId],prior=s[field];
 if(!g||!rule)throw Error('Choose a valid gift');
 let keep=prior?.giftId===b.giftId;
 if(!manual&&!keep&&(!cfg.enabled||!rule.enabled))throw Error('This complimentary gift is no longer available.');
 let reason=String(b.reason||'').trim();if(manual&&(!reason||reason.length>160))throw Error('Enter a reason for the staff gift.');
 let time=normalBoatTime(Object.hasOwn(b,'departureTime')?b.departureTime:s.departureTime);
 let gift={giftId:b.giftId,mediaId:Number(b.mediaId),minutes:keep?prior.minutes:rule.minutes,minSpend:manual?0:keep?prior.minSpend:rule.minSpend,source:manual?'staff':'promotion',acceptedAt:new Date().toISOString(),...(manual?{reason,staff:staffSnapshot(person)}:{})};
 let next={...s,departureTime:time,[field]:gift},unchanged=keep&&prior.mediaId===gift.mediaId,issue=unchanged?freeGiftIssue(next,gift):giftOfferTiming(next,gift.giftId,gift.minutes)||freeGiftIssue(next,gift);if(issue)throw Error(issue);
 s.departureTime=time;s[field]=gift;
}

function eligibleGiftChoices(s=stay){if(!s)return [];let c=freeGiftSettings(),spend=qualifyingGiftSpend(s),current=s.freeGift,choices=Object.entries(c.rules).filter(([id,r])=>c.enabled&&r.enabled&&spend>=r.minSpend&&!giftOfferTiming(s,id,r.minutes));if(current&&!choices.some(([id])=>id===current.giftId)&&freeGiftCatalogue[current.giftId]&&!giftOfferTiming(s,current.giftId,current.minutes))choices.unshift([current.giftId,{minutes:current.minutes,minSpend:current.minSpend}]);return choices}
function giftPageAvailable(s=stay){return !!s&&(!!s.freeGift||complimentaryPhotoIds(s).length>0&&eligibleGiftChoices(s).length>0)}
function giftPrintVisual(m,g,key='print'){if(!m)return '';let portrait=wallGeometry(m).ratio<1,w=portrait?100:150,h=portrait?150:100;return `<div class="reward-print-stage"><div class="reward-print" style="aspect-ratio:${w}/${h}"><svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Your photograph as a complimentary print">${giftPhotoSVG(m,0,0,w,h,'reward-'+key)}</svg></div><span class="reward-print-size">${esc(g.size)}</span></div>`}
function rewardGiftVisual(m,id,key){if(!m)return '';let g=freeGiftCatalogue[id]||freeGiftCatalogue.print68;if(g.kind==='print')return giftPrintVisual(m,g,key);let markup=giftPreview(m,id);let names=[...markup.matchAll(/id="([^"]+)"/g)].map(x=>x[1]);for(let name of names)markup=markup.replaceAll('id="'+name+'"','id="'+name+'-'+key+'"').replaceAll('url(#'+name+')','url(#'+name+'-'+key+')').replaceAll('href="#'+name+'"','href="#'+name+'-'+key+'"');return markup}
function updateRewardPreview(){if(stage!==9)return;let form=$('#freegiftpageform');if(!form)return;let id=Number(form.querySelector('[name=mediaId]:checked')?.value),gift=form.querySelector('[name=giftId]:checked')?.value;if(!complimentaryPhotoIds(stay).includes(id)||!freeGiftCatalogue[gift])return;let m={...offlineMedia(id),...stay.choices[id]};document.querySelectorAll('[data-reward-gift]').forEach(el=>{el.innerHTML=rewardGiftVisual(m,el.dataset.rewardGift,'card-'+el.dataset.rewardGift)});let hero=$('[data-reward-hero]');if(hero)hero.innerHTML=rewardGiftVisual(m,gift,'hero');let name=$('[data-reward-name]'),fulfilment=$('[data-reward-fulfilment]'),rule=eligibleGiftChoices(stay).find(([id])=>id===gift)?.[1];if(name)name.textContent=freeGiftCatalogue[gift].name;if(fulfilment&&rule)fulfilment.textContent=giftFulfilmentText(rule)}

function complimentaryGiftPage(){
 let s=stay,current=s.freeGift,ids=complimentaryPhotoIds(s),choices=eligibleGiftChoices(s),selected=ids.includes(current?.mediaId)?current.mediaId:ids[0],m=selected?{...offlineMedia(selected),...s.choices[selected]}:null;
 let selectedGift=choices.some(([id])=>id===current?.giftId)?current.giftId:choices[0]?.[0],selectedRule=choices.find(([id])=>id===selectedGift)?.[1],selectedProduct=freeGiftCatalogue[selectedGift];liveGiftOfferSignature=choices.map(([id])=>id).join('|');if(!choices.length||!ids.length)return `<section class="card reward-section"><h2>${current?'Your complimentary gift':'Continue to review'}</h2><p>${current&&!freeGiftIssue(s,current)?'Your previously selected gift is saved.':'No new complimentary gifts are available with the remaining time.'}</p>${current&&freeGiftIssue(s,current)?`<p class="gold">${esc(freeGiftIssue(s,current))}</p>${btn('Remove gift and continue','giftskip','primary')}`:`${btn('Continue to review','go:7','primary')}`}</section>`;
 let thanks=`<div class="reward-hero reward-hero-compact"><div class="reward-present" aria-hidden="true"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><rect x="7" y="19" width="34" height="9" rx="2"/><path d="M10 28v13h28V28M24 19v22M24 19C10 17 10 3 18 7c5 2 6 12 6 12ZM24 19C38 17 38 3 30 7c-5 2-6 12-6 12Z"/></svg></div><div class="reward-hero-copy"><h1>Thank you for your purchase!</h1><h2>Enjoy a FREE gift on us.</h2></div><p>Take home a little extra island memory, with our compliments.</p></div>`;
 return `<section class="reward-page reward-page-feature">${thanks}
 ${current&&freeGiftIssue(s,current)?`<p class="reward-warning">${esc(freeGiftIssue(s,current))} Choose a different gift or continue without it.</p>`:''}
 ${choices.length&&ids.length?`<form id="freegiftpageform"><div class="reward-feature-grid"><section class="reward-section reward-product-panel"><div class="reward-primary-card"><div class="reward-primary-visual" data-reward-hero>${rewardGiftVisual(m,selectedGift,'hero')}</div><div class="reward-primary-label"><div><h2 data-reward-name>${esc(selectedProduct.name)}</h2><p data-reward-fulfilment>${giftFulfilmentText(selectedRule)}</p></div><span class="reward-free reward-free-feature">FREE</span></div></div>
 ${choices.length===1?`<input class="reward-single-radio" type="radio" name="giftId" value="${selectedGift}" checked required aria-label="${esc(selectedProduct.name)}">`:`<div class="reward-alt-heading">Choose your complimentary gift</div><div class="reward-gift-options reward-gift-choices">${choices.map(([id,r])=>{let g=freeGiftCatalogue[id];return `<label class="reward-gift-option"><input type="radio" name="giftId" value="${id}" ${id===selectedGift?'checked':''} required><div class="reward-gift-visual" data-reward-gift="${id}">${rewardGiftVisual(m,id,'card-'+id)}</div><div class="reward-gift-label"><strong>${esc(g.name)}</strong></div></label>`}).join('')}</div>`}</section>
 <section class="reward-section reward-photo-panel"><div class="reward-photo-heading"><h2>Choose your favourite photo</h2><span class="muted small">${ids.length} purchased photograph${ids.length===1?'':'s'}</span></div><div class="reward-photo-options">${ids.map(id=>{let p=offlineMedia(id);return `<label class="reward-photo-option"><input type="radio" name="mediaId" value="${id}" ${id===selected?'checked':''} required aria-label="${esc(p.event)} · ${id}"><img src="${img(p,true)}" alt="Watermarked ${esc(p.event)} photograph"><span>${esc(p.event)} · ${id}</span><span class="reward-tick">✓</span></label>`}).join('')}</div>
 
 <div class="reward-actions">${btn('No thanks, continue','giftskip','ghost')}<button class="primary" type="submit">${current?'Confirm my free gift →':'Claim my free gift →'}</button></div></section></div></form>`:`<div class="reward-section"><p>No eligible gifts are available for your current order.</p>${btn('Continue to review','giftskip','primary')}</div>`}</section>`
}

function guestGiftSummary(){if(!giftPageAvailable())return '';let g=stay.freeGift,canChoose=eligibleGiftChoices(stay).length>0;return `<section class="card reward-review"><div><h2>${g?'Your complimentary gift':'A complimentary gift is waiting for you'}</h2><p>${g?esc(freeGiftCatalogue[g.giftId].name)+' · FREE · '+giftFulfilmentText(g):'Thank you for your purchase. Choose a free gift on us.'}</p>${g&&freeGiftIssue(stay,g)?`<p class="gold">${esc(freeGiftIssue(stay,g))}</p>`:''}</div>${canChoose?btn(g?'Change free gift':'Choose free gift','go:9','goldbtn'):g?btn('Remove free gift','freegiftremove','smallbtn'):''}</section>`}

let staffCollectionView=false;
function staffEntryActions(s){return `<div class="staff-record-head"><div><div class="kicker">STAFF ONLY</div><h1>${esc(s.surname)} · ${esc(orderReference(s))}</h1><p>${esc(s.arrival)} to ${esc(s.departure)} · <span class="desk-status ${deskCategory(s)}">${deskStatus(s)}</span></p><div class="staff-boat-time"><b class="gold">Boat: ${esc(boatTimeFor(s)||'Not provided')}</b> ${s.status!=='Demo completed'&&!recordClosed(s)?btn(boatTimeFor(s)?'Change departure time':'Add departure time','departuretimeedit','smallbtn'):''}</div></div><div class="staff-record-actions">${btn('← All guest orders & collections','deskback','primary')}${recordButtons(s,false)}${btn('Order activity','orderactivity','smallbtn')}</div></div>${lastOrderBanner(s)}`}
function staffOrderPage(){let s=stay,a=sheetData(s),files=collectItems(s);return `<main class="main staff-desk staff-order-page">${staffEntryActions(s)}<div class="staff-order-columns"><div class="staff-order-review">${review()}</div><aside class="staff-production"><section class="card staff-total-card"><span class="upper">CURRENT ORDER TOTAL</span><div class="price gold">${money(a.total)}</div><p>Verify payment at the front desk before completion.</p><div class="staff-production-counts"><div><b>${a.files}</b><span>Digital photos</span></div><div><b>${a.prints}</b><span>Prints</span></div><div><b>${a.videos}</b><span>Videos</span></div><div><b>${a.extras}</b><span>Wall art / gifts</span></div></div>${btn('Edit guest selections','go:3','block')}${btn('Collect order files','recordcollect:'+s.id,'primary block')}${btn('Print A4 order worksheet','recordprint:'+s.id,'block')}</section><section class="card staff-file-card"><h2>Order production list</h2><p class="small muted">${files.delivery.length} digital delivery originals · ${files.production.length} print / product originals</p><div class="staff-file-list">${a.lines.map(l=>`<div class="staff-file-line"><strong>${esc(l.product)} · Qty ${l.n}</strong><span>${esc(l.filename)}</span><small class="muted">${esc(l.size)} · ${esc(l.fulfilment)}</small></div>`).join('')||'<p>No ordered items selected.</p>'}</div></section>${printExportCard(s)}${fileCollectionCard(s)}</aside></div></main>`}
function staffSavedCollectionPage(){let s=stay,a=offlineState(s).stats,ids=Object.keys(s.choices).map(Number).filter(id=>s.choices[id].identified&&mediaAllowed(s,offlineMedia(id)));return `<main class="main staff-desk staff-order-page">${staffEntryActions(s)}<div class="card"><h2>Saved guest collection</h2><div class="staff-production-counts"><div><b>${a.photos}</b><span>Identified photos</span></div><div><b>${a.videos}</b><span>Identified videos</span></div><div><b>${a.standardItems}</b><span>Selected items</span></div></div><p class="muted">This is a collection or hold, not an order for fulfilment.</p>${btn('Open guest collection for editing','staffeditcollection','primary')}</div><div class="card"><h2>Identified photographs & videos</h2><div class="staff-file-list">${ids.map(id=>{let m=offlineMedia(id);return `<div class="staff-file-line"><strong>${esc(m.event)} · ${m.kind==='video'?'Video':'Photo'} #${id}</strong><span>${esc(m.filename)}</span></div>`}).join('')||'<p>No media identified yet.</p>'}</div></div></main>`}

function review(){if(stage===8&&!staff)return guestFinish();let r=photoQuote(),pr=printOrder(),d=staff&&stage===8?validDeal():null,items=stay.products.filter(p=>mediaAllowed(stay,offlineMedia(p.mediaId)));return (stage===8?'<div class="staff-review-title"><h2>Review & complete order</h2><p>Check the selections, collect originals and verify payment before recording completion.</p></div>':heading('08 · Review & complete','Review your memories','Please check your order before heading to the front desk.'))+`<div class="card"><h2 data-no-i18n>${esc(stay.name)}</h2><h3>Standard photo and video order</h3>${r.ultimate?`<div class="lineitem"><span>The Ultimate Package · ${r.n} photos</span><b>${money(r.p)}</b></div><div class="lineitem"><span data-no-i18n>${ultimateSummary()}</span><b>${ultimatePeople(activeUltimate())} people</b></div><div class="lineitem"><span data-no-i18n>${pr.limit} × ${pr.size}</span><b>${window.TPSLocale.localize('Included prints')}</b></div><div class="lineitem"><span>Double your prints</span><b>${money(pr.fee)}</b></div><div class="lineitem"><span>Print size upgrade · per package</span><b>${money(pr.upgrades)}</b></div><div class="lineitem"><span>Prints chosen</span><b>${pr.count} / ${pr.limit}</b></div>${pr.lines.map(l=>`<div class="lineitem"><span data-no-i18n>#${l.id} · ${l.size} × ${l.n}</span></div>`).join('')}${pr.needsStaffQuote?'<p class="gold">For larger groups, please ask our team for a print upgrade quote.</p>':''}${btn('Edit print selection','go:4','smallbtn')}<p class="gold">Staff must verify all people and qualifying events, and record bonus print choices before completion.</p>${stage===8?`<label class="ultimate-confirm"><input id="ultimate-staff-confirm" type="checkbox"> <span>I have verified the group numbers and confirmed which photographs qualify for the Ultimate Package.</span></label>`:''}`:`<div class="lineitem"><span>${r.n} package items · ${standardCounts().items} chosen</span><b>${money(r.p)}</b></div><div class="lineitem"><span>${standardCounts().prints} × 6×8″ ${standardCounts().prints===1?'print':'prints'} · ${standardCounts().files} digital ${standardCounts().files===1?'file':'files'}</span>${btn('Edit selections','go:3','smallbtn')}</div>${packageItemLines()}`}<div class="lineitem"><span>${stats.selectedVideos} professional videos</span><b>${money(stats.selectedVideos*50)}</b></div>${stats.portraitPhotos?`<div class="lineitem"><span>Family portraits · ${stats.portraitPhotos} identified · already paid</span><b>$0 additional</b></div>`:''}${stats.hireVideos?`<div class="lineitem"><span>Action camera hires · ${stats.paidHireVideos} already purchased · ${stats.hireRequests} separate purchase requested</span><b>${stats.hireRequests?'Staff to confirm':'No additional charge here'}</b></div>`:''}<div class="rule"></div><h3>Additional wall art and gifts</h3>${items.length?items.map(p=>`<div class="lineitem"><span>${p.wallDesign?`<span data-no-i18n>${wallDimensions(p.wallDesign)}</span> <span>framed print</span> · <span>${({black:'Black frame',white:'White frame',oak:'Oak frame'})[p.wallDesign.frame]||'Black frame'}</span> · <span>${({white:'White mat',black:'Black mat',none:'No mat'})[p.wallDesign.matboard]||'No mat'}</span>`:esc(p.name)} · ${esc(offlineMedia(p.mediaId).event)} · image ${p.mediaId}${giftOrderNote(p)}</span><b>${money(productCost(p))} ${btn('Remove','remove:'+p.id,'smallbtn')}</b></div>`).join(''):'<p class="muted">No additional products selected.</p>'}${giftDeliveryLine()}<div class="rule"></div>${d?`<div class="lineitem"><span>Agreed additional digital photographs · ${d.ids.length}</span><b>${privateDealOpen?money(d.extra):'Recorded'}</b></div>`:''}<div class="price"><span>Order total</span> <span data-no-i18n>${d&&!privateDealOpen?'—':money(quote())}</span></div>${stats.hireRequests?'<p class="gold">Camera footage is not included in this total. Staff must confirm its price and payment in the separate hire system.</p>':''}${!activeUltimate()&&r.n>standardCounts().items?`<p class="gold">${r.n-standardCounts().items} unused package items. Review before completion.</p>`:''}</div>${staffDealPanel()}${staffSession?complimentaryGiftPanel():guestGiftSummary()}${manualGiftPanel()}<div class="toolbar">${stage===7?btn(lastOrderIssue(stay)?'Ask staff to continue':'Finish selection','handover','primary'):btn(lastOrderIssue(stay)?'Authorise last order':'Complete order · demo','complete','primary')}${stage===8&&staff?btn('Back to staff desk','deskback'):''}</div><div class="notice">Production checkout, final file export and Filemail delivery are not connected in this pilot. Staff sign-ins and orders use the independent local server.</div>`}
function render(){if(!guestCounterEligible())stopGuestCounterCountdown();if(!stay&&!staffSession&&kioskWelcome){app.innerHTML=kioskAttract();return}if(staffSession&&!currentEmployee()){void lockStaffDesk().catch(e=>toast(e.message));return}if(staffSession&&!stay){app.innerHTML=renderHeader()+staffDeskPage();return}if(staffSession&&recordClosed(stay)){app.innerHTML=renderHeader()+closedRecordPage();return}if(staffSession&&stay?.status==='Demo completed'){app.innerHTML=renderHeader()+staffCompletedPage();return}if(staffSession&&stay&&stage===8){app.innerHTML=renderHeader()+staffOrderPage();return}if(staffSession&&stay&&staffCollectionView){app.innerHTML=renderHeader()+staffSavedCollectionPage();return}if(stay&&isFinalStay(stay)&&!staffSession){clearTimeout(toast.timer);$('#toast').innerHTML='';app.innerHTML=renderHeader()+`<main class="main guest-done">${guestFinish()}</main>`;syncGuestCounterCountdown();return}let scroll=stage===0?($('.librarypane')?.scrollTop||0):0;let showRight=!focus&&((stage===3&&!rightCollapsed)||stage===5||stage===6);app.innerHTML=renderHeader()+guestEditBanner()+(stay?lastOrderBanner(stay):'')+(staffSession&&stay?`<div class="staff-context">STAFF ONLY · <span data-no-i18n>${esc(stay.surname)} · ${esc(orderReference(stay))}</span> ${btn('Return to staff record','staffreviewreturn','primary smallbtn')} ${btn('Order activity','orderactivity','smallbtn')} ${recordButtons(stay,false)}</div>`:'')+(stay?`<nav class="stepbar">${visibleStages().map((i,pos)=>`<button class="step ${i===visibleActiveStep()?'active':''}" data-action="go:${i}"><span class="stepnum">${pos<visibleStages().indexOf(visibleActiveStep())?'✓':pos+1}</span>${i===4?'Included prints':steps[i]}</button>`).join('')}</nav><div class="shell ${focus||stage===9?'focus':!showRight?'no-right':''}" ${focus||stage===9?'style="grid-template-columns:1fr"':''}>${focus||stage===9?'':left()}<main class="main">${[finder,future,()=>pricing(),refine,ultimatePrintPage,productsPage,productsPage,review,review,complimentaryGiftPage][stage]()}</main>${showRight?right():''}</div><footer class="foot${stage===0?' finder-foot':''}">${stage===0?(guestEditing()?'<span></span>':btn('Save & return later','save')):stage===8?'<span></span>':btn('← Back','go:'+previousStage())}<span class="small muted">Standalone demo · no live integrations · sample prices and imagery</span>${stage===0?(finderScope==='identified'&&(!staffSession||stay.resumeStage>0)?btn('Continue →','go:'+(staffSession?stay.resumeStage:1),'primary collection-continue'):btn('Next step →','go:1','primary finder-next')):stage===1||stage===8||stage===9||isFinalStay(stay)||guestEditing()?'<span></span>':btn('Save & return later','save')}</footer>`:home());if(stage===0&&$('.librarypane'))$('.librarypane').scrollTop=scroll;syncBulk()}
async function run(a){if(collectBusy||printBusy)throw Error('Wait for file preparation to finish.');let [cmd,...rest]=a.split(':'),v=rest.join(':'),m=selectedRow();if(stay&&isFinalStay(stay)&&!staffSession&&!['donehome','editorder','close','guestcounterprint'].includes(cmd))return;if(guestEditing()&&['save','savekeep','savehome','home'].includes(cmd))return;if(staffSession&&cmd!=='stafflock')requireEmployee();if(staffSession&&recordClosed(stay)&&!['deskback','stafflock','close','orderactivity','recorddelete','recordprint','printsheet','displayadmin'].includes(cmd))return;switch(cmd){case 'deskmode':requireAdmin();if(stay||!['orders','employees','activity'].includes(v))return;deskMode=v;render();break;case 'employeeadd':requireAdmin();employeeForm();break;case 'employeeedit':employeeForm(v);break;case 'employeedelete':deleteEmployee(v);break;case 'employeeactivity':requireAdmin();activityFilter=v;deskMode='activity';render();break;case 'orderactivity':orderActivity();break;case 'editorder':stopGuestCounterCountdown();await editSubmittedOrder();break;case 'kioskstart':if(!stay&&!staffSession){kioskWelcome=false;render()}break;case 'kioskwelcome':if(!stay&&!staffSession){kioskWelcome=true;render()}break;case 'lastorderoverride':lastOrderOverrideDialog();break;case 'departuretimeedit':departureTimeDialog();break;case 'guestcounterprint':printGuestCounterSlip();break;case 'donehome':returnGuestHome();break;case 'deskback':showStaffDesk();break;case 'staffeditcollection':if(!staffSession||!stay)throw Error('Staff access required');staffCollectionView=false;render();break;case 'staffreviewreturn':if(!staffSession||!stay)throw Error('Staff access required');if(isFinalStay(stay))await go(8);else{staffCollectionView=true;render()}break;case 'giftskip':if(stage!==9)break;if(stay.freeGift)await change('freegift',{remove:true},false);await go(7);break;case 'deskrefresh':if(staffSession&&!stay)render();break;case 'deskfilter':if(!staffSession||stay||!['all','ready','hold','collection','filecollections','completed','cancelled',...(adminActive()?['archived']:[])].includes(v))return;deskFilter=v;render();break;case 'deskopen':await openDeskRecord(v);break;case 'recordcancel':recordActionDialog(v,'cancel');break;case 'recorddelete':recordActionDialog(v,'delete');break;case 'recordprint':openOrderPrint(v);break;case 'recordcollect':openCollectFiles(v);break;case 'printsettings':await printSettingsDialog();break;case 'printfolderchoose':await choosePrintFolder();break;case 'printfolderclear':await clearPrintFolder();break;case 'printfolderreconnect':await reconnectPrintFolder();break;case 'printprepare':await openPrintExport(v);break;case 'printsource':await choosePrintSource();break;case 'printcopy':await copyPrintFiles();break;case 'collectsource':await pickCollectFolder('source');break;case 'collectdestination':await pickCollectFolder('destination');break;case 'collectmanifest':downloadCollectManifest();break;case 'collectcopy':await copyOrderFiles();break;case 'printsheet':printOrderSheet(v);break;case 'thumbpreset':if(thumbPresets[v]){thumbSize=thumbPresets[v];try{localStorage.setItem('TPS.Memories.ThumbSize',String(thumbSize))}catch(e){}render()}break;case 'home':if(stay&&!validPin(stay.pin)){saveStayDialog();break;}case 'savehome':kioskWelcome=true;token='';stay=null;staff=false;focus=false;viewerId=null;modal.innerHTML='';resetFinder();render();break;case 'refresh':await refresh();toast('Local demo stay refreshed');break;case 'go':await go(+v);break;case 'righttoggle':rightCollapsed=!rightCollapsed;render();break;case 'standardnext':await standardContinue(5);break;case 'pricelist':showPrices();break;case 'fullprices':modal.innerHTML='';await go(2);break;case 'modalpack':await editPreserveScroll(()=>change('package',{count:+v}));modal.innerHTML='';break;case 'format':await editPreserveScroll(()=>change('format',{format:v},false));break;case 'itemfile':{let [rawId,target]=v.split(':'),id=+rawId;if(target!==undefined&&!['0','1'].includes(target))throw Error('Invalid file quantity');await changeTileQuantity(id,'file',target===undefined?!standardFormat(stay.choices[id]).file:target==='1');break;}case 'itemprint':{let [id,delta]=v.split(':').map(Number);if(![1,-1].includes(delta))throw Error('Invalid item format');await changeTileQuantity(id,'print',delta);break;}case 'batchfile':case 'batchprint':{let ids=refineMatchingMedia().filter(m=>bulkIds.has(m.id)&&isPackagePhoto(m)).map(m=>m.id);if(cmd==='batchfile')ids=ids.filter(id=>!standardFormat(stay.choices[id]).file);if(!ids.length){toast(cmd==='batchfile'?'No additional eligible digital files selected.':'Choose eligible photos first.');break}let left=Math.max(0,stay.package-standardCounts().items);if(stay.package>0&&ids.length>left)throw Error('Selected items exceed the remaining package allowance. Select fewer photos or change your package.');await editPreserveScroll(()=>change('itembatch',{ids,kind:cmd==='batchfile'?'file':'print'}));break;}case 'focus':focus=!focus;render();break;case 'save':saveStayDialog();break;case 'savekeep':if(!validPin(stay.pin))throw Error('Choose a four-digit PIN');await finishSave(stay.pin,stay.pin);break;case 'finderscope':await setFinderScope(v);break;case 'kind':clearBulk();mediaKind=v;page=0;await load();render();if($('.librarypane'))$('.librarypane').scrollTop=0;break;case 'openmedia':if(v){bulkAnchor=+v;finderScroll=$('.librarypane')?.scrollTop||0;showFinderViewer(+v)}break;case 'viewermedia':case 'viewerchoose':bulkAnchor=+v;if(viewerId!==+v)showFinderViewer(+v);break;case 'viewmode':viewerMode=+v===1?1:3;try{localStorage.setItem('TPS.Memories.IdentifyViewMode',String(viewerMode))}catch(e){}showFinderViewer(viewerId);break;case 'bulkclear':clearBulk();break;case 'bulkidentify':await bulkApply('identified',1);break;case 'bulkunidentify':await bulkApply('identified',0);break;case 'bulkbuy':await bulkApply('selected',1);break;case 'bulkunbuy':await bulkApply('selected',0);break;case 'viewerstep':await viewerStep(+v);break;case 'vieweridentify':await viewerIdentify(v?+v:viewerId);break;case 'closemedia':closeFinderViewer();break;case 'nativefull':await nativeFullscreen();break;case 'event':if(v&&!finderEvents().includes(v))break;clearBulk();event=v;session=(eventSchedule[v]||[]).length===1?eventSchedule[v][0]:'';page=0;await load();render();if($('.librarypane'))$('.librarypane').scrollTop=0;break;case 'displayadmin':adminLogin();break;case 'displaydefaults':requireAdmin();eventDisplay={...displayDefaults};saveDisplay();auditWrite('Changed event display',null,JSON.stringify(eventDisplay));if(event&&!eventDisplay[event]){event='';session='';page=0}if(stay)await load();render();eventSettings();break;case 'portraitunlock':portraitLogin();break;case 'hireunlock':hireLogin();break;case 'page':page=Math.max(0,page+Number(v));await load();render();break;case 'tilepurchase':{let x=rows.find(r=>r.id===+v);if(!x||x.event===portraitEvent||isHirePaid(x))break;await change('change',{id:x.id,field:'selected',value:x.selected?0:1});break}case 'tileidentify':case 'identify':{let x=rows.find(r=>r.id===+v);if(!x)break;bulkAnchor=x.id;if(x.identified&&stay.products.some(p=>p.mediaId===x.id)&&!window.confirm(window.TPSLocale.localize('This photo is used in your order. Remove the photo and its associated products?')))break;await change('change',{id:x.id,field:'identified',value:x.identified?0:1});if(x.identified){bulkIds.delete(x.id);syncBulk();toast('Removed from collection')}break}case 'all':if(!window.confirm(window.TPSLocale.localize('Confirm that every photo on this page belongs to this guest. Videos must be identified individually.')))break;for(let x of rows.filter(r=>!r.identified&&r.kind==='photo'))use(await api('change',{id:x.id,field:'identified',value:1}));await load();render();break;case 'future':await change('future',{event:v,status:'Yes'},false);break;case 'release':await change('release',{});if(modal.querySelector('#portraitlogin'))portraitLogin();toast('40 sample portrait records released. They appear in the finder on their event date.');break;case 'pack':{let fromPricing=stage===2;await editPreserveScroll(()=>change('package',{count:+v}));if(fromPricing&&+v>0)await go(3);break}case 'individual':await change('package',{count:0});await go(3);break;case 'ultimateclear':await change('ultimate',{clear:true});break;case 'hero':if(stage===3){refinePick(+v,refineMulti?'toggle':'single')}else{bulkAnchor=+v;hero=+v;render()}break;case 'sort':clearBulk();sort=sort?'':'rating';page=0;await load();render();break;case 'scope':clearBulk();filterScope=filterScope==='purchase'?'identified':'purchase';page=0;await load();render();break;case 'compare':if(m){compare=compare.includes(m.id)?compare.filter(id=>id!==m.id):[...compare,m.id].slice(-6);render()}break;case 'compareclear':compare=[];render();break;case 'rate':if(bulkIds.size)await bulkApply('rating',+v);else if(stage===3)toast('Choose a photo first');else if(m)await change('change',{id:m.id,field:'rating',value:+v});break;case 'buy':if(m)await change('change',{id:m.id,field:'selected',value:m.selected?0:1});break;case 'buyhigh':for(let x of rows.filter(r=>isPackagePhoto(r)&&r.rating>=4&&!r.selected))use(await api('change',{id:x.id,field:'selected',value:1}));await load();render();break;case 'wallzoom':showWallPreview();break;case 'frame':if(frameColours[v])frame=v;render();break;case 'mat':if(Object.prototype.hasOwnProperty.call(matColours,v))matboard=v;render();break;case 'size':roomSize=v;render();break;case 'product':{let photo=productPhoto();if(wallProduct(v)&&!stay.wallAU)throw Error('Confirm Australian delivery before adding wall art.');if(photo){await change('product',{mediaId:photo.id,name:v,...(wallTiers[v]?{wallDesign:wallGeometry(photo,v)}:{})},false);toast('Added to order')}else toast('Identify a photo first');break;}case 'remove':await change('product',{remove:v});break;case 'handover':if(lastOrderIssue(stay)){if(lastOrderState(stay).kind==='unknown'&&!staffSession)departureTimeDialog();else lastOrderOverrideDialog();break}await go(8,'Ready for staff');break;case 'staffunlock':if(!staffSession)staffUnlock();break;case 'stafflock':await lockStaffDesk();break;case 'dealshow':if(staff&&stage===8){privateDealOpen=true;render()}break;case 'dealhide':privateDealOpen=false;render();break;case 'dealreset':if(!staffSession||stage!==8||!privateDealOpen||validDeal())throw Error('Staff access required');{let d=dealProposal(),input=$('#dealprice');if(!d||!input)throw Error('No eligible offer');input.value=d.extra.toFixed(2);syncDealPrice(true)}break;case 'dealaccept':if(!staffSession||stage!==8||!privateDealOpen||!$('#dealconfirm')?.checked)throw Error('Confirm guest acceptance first');{let input=$('#dealprice'),d=dealProposal();if(!d||!input||!input.validity.valid)throw Error('Enter a valid additional charge in dollars and cents.');let q=agreedDealPrice(d,input.value);await change('staffdeal',{accept:true,agreedCharge:input.value},false)}break;case 'dealremove':if(!staff||stage!==8||!privateDealOpen)throw Error('Staff access required');await change('staffdeal',{remove:true},false);break;case 'offersettings':offerSettingsDialog();break;case 'freegiftsettings':freeGiftSettingsDialog();break;case 'freegiftremove':await change('freegift',{remove:true},false);break;case 'manualgiftremove':await change('manualgift',{remove:true},false);break;case 'printbundle':await change('printbundle',{bundle:v},false);break;case 'printsize':await change('printsize',{size:Object.keys(printSizes())[+v]},false);break;case 'printqty':{let [id,delta]=v.split(':').map(Number);await change('printqty',{id,delta},false);break;}case 'complete':if(!staff||stage!==8)throw Error('Staff access required');if(lastOrderIssue(stay)){lastOrderOverrideDialog();break}if(standardIncomplete())throw Error('Choose all package items or change your package before continuing.');if(activeUltimate()&&printOrder().needsStaffQuote)throw Error('For larger groups, please ask our team for a print upgrade quote.');if(activeUltimate()&&printOrder().count!==printOrder().limit)throw Error('Choose all included prints before completing the order.');if(activeUltimate()&&!$('#ultimate-staff-confirm')?.checked)throw Error('Please confirm group numbers and photograph eligibility before completing the order.');await change('stage',{stage:8,status:'Demo completed',ultimateVerified:!!$('#ultimate-staff-confirm')?.checked});toast('Demo completion saved. No payment or email sent.');break;case 'refinetools':refineToolsOpen=!refineToolsOpen;render();break;case 'refinemulti':refineMulti=!refineMulti;syncBulk();break;case 'refineclear':clearBulk();break;case 'refineselectall':selectAllRefine();break;case 'refineselectpage':refineMulti=true;rows.forEach(x=>bulkIds.add(x.id));if(rows.length){bulkAnchor=rows[0].id;hero=rows[0].id}syncBulk();break;
case 'tilerate':{let [id,n]=v.split(':').map(Number);await editPreserveScroll(()=>change('change',{id,field:'rating',value:n}));break;}
case 'compareopen':openRefineCompare();break;case 'editcompare':openPhotoEditor([+v]);break;case 'refineview':openRefineCompare([+v]);break;
case 'editopen':case 'edit':openPhotoEditor(stage===3?[...bulkIds]:bulkIds.size?[...bulkIds]:m?[m.id]:[]);break;case 'editall':openPhotoEditor(allIdentified().filter(x=>x.kind==='photo').map(x=>x.id));break;
case 'editpick':if(editor){editor.current=+v;editor.original=false;drawEditor()}break;
case 'editstep':if(editor){let i=editor.ids.indexOf(editor.current);editor.current=editor.ids[Math.max(0,Math.min(editor.ids.length-1,i+Number(v)))];editor.original=false;drawEditor()}break;
case 'editoriginal':if(editor){editor.original=!editor.original;drawEditor()}break;
case 'editsync':if(editor){let ref=editor.draft[editor.current];for(let id of editor.ids){editor.draft[id]={...editor.draft[id],bright:ref.bright,contrast:ref.contrast,warm:ref.warm,sat:ref.sat}}editor.original=false;drawEditor()}break;
case 'editreset':if(editor){for(let id of editor.ids)editor.draft[id]=defaultEdit();editor.original=false;drawEditor()}break;
case 'editauto':if(editor)await autoAdjustEditor();break;
case 'editundo':if(editor){if(editorDirty()&&!window.confirm(window.TPSLocale.localize('Unsaved changes will be discarded. Continue?')))break;use(await api('editundo',{}));let ids=editor.ids;await load();closeRefineModal();render();toast('Last edit restored');openPhotoEditor(ids)}break;
case 'editsave':if(editor){let edits=editor.ids.filter(id=>JSON.stringify(editor.draft[id])!==JSON.stringify(editor.initial[id])).map(id=>({id,edit:editor.draft[id]}));if(edits.length){await editPreserveScroll(async()=>{use(await api('editbatch',{edits}));await load();closeRefineModal();render()});toast('Adjustments saved')}else closeRefineModal()}break;
case 'editcancel':if(!editorDirty()||window.confirm(window.TPSLocale.localize('Unsaved changes will be discarded. Continue?')))closeRefineModal();break;
case 'refineclose':closeRefineModal();break;
case 'close':modal.innerHTML='';break;}}
 let editor=null,refineModalOpen=false;
 async function editPreserveScroll(f){let top=$('.main')?.scrollTop||0;await f();if($('.main'))$('.main').scrollTop=top;}
 function closeRefineModal(){editor=null;refineModalOpen=false;modal.oninput=null;modal.innerHTML='';app.inert=false;document.body.classList.remove('viewer-open')}
 function openRefineCompare(ids){let available=new Map(allIdentified().map(m=>[m.id,m])),chosen=(ids||[...bulkIds]).filter(id=>available.has(id));if(chosen.length>6){toast('Compare up to six selected photos.');return}let ms=chosen.map(id=>available.get(id));if(!ms.length){toast('Choose a photo first');return}refineModalOpen=true;app.inert=true;modal.innerHTML=`<div class="overlay"><div class="dialog edit-compare" role="dialog" aria-modal="true"><div class="between"><h2>${ms.length===1?'Image preview':'Compare view'}</h2>${btn('Close viewer','refineclose','primary')}</div><div class="edit-compare-grid" style="--compare-cols:${ms.length===1?1:ms.length<=4?2:3}">${ms.map(mediaPreview).join('')}</div><div class="toolbar">${ms.length===1&&ms[0].kind==='photo'?btn('Edit current photo','editcompare:'+ms[0].id):''}${btn('Back to thumbnails','refineclose')}</div></div></div>`;modal.querySelector('[data-action="refineclose"]')?.focus()}
 function openPhotoEditor(ids){let available=new Map(allIdentified().filter(m=>m.kind==='photo').map(m=>[m.id,m]));ids=[...new Set(ids)].filter(id=>available.has(id));if(!ids.length){toast('No photos to edit. Videos are excluded.');return}let initial=Object.fromEntries(ids.map(id=>[id,editValues(available.get(id))]));editor={ids,media:available,initial,draft:JSON.parse(JSON.stringify(initial)),current:ids.includes(hero)?hero:ids[0],original:false,working:false};refineModalOpen=true;app.inert=true;drawEditor()}
 function editorDirty(){return !!editor&&JSON.stringify(editor.initial)!==JSON.stringify(editor.draft)}
 function drawEditor(){if(!editor)return;let x=editor,e=x.draft[x.current],m=x.media.get(x.current),idx=x.ids.indexOf(x.current),n=x.ids.length;modal.innerHTML=`<div class="overlay"><div class="dialog edit-workspace" role="dialog" aria-modal="true"><div class="between"><div><h2>${n>1?'Batch photo editor':'Photo editor'}</h2><span class="small muted">${n} photos in editor · ${esc(m.event)} · #${m.id}</span></div>${btn('Cancel changes','editcancel')}</div><div class="edit-layout"><div class="edit-left"><div class="edit-media-plane"><img id="editimg" draggable="false" src="${img(m)}" alt="Watermarked preview"></div><div class="between"><div class="row">${btn('←','editstep:-1')}${btn('→','editstep:1')}<span class="small muted">Photo ${idx+1} of ${n}</span></div>${btn(x.original?'Show adjusted':'Show original','editoriginal',x.original?'active':'')}</div><div class="edit-strip">${x.ids.slice(Math.max(0,idx-10),Math.min(n,idx+11)).map(id=>`<button data-action="editpick:${id}" class="${id===x.current?'active':''}" title="#${id}"><img loading="lazy" src="${img(x.media.get(id),true)}" alt=""><span>${id}</span></button>`).join('')}</div></div><div class="edit-controls"><div class="upper gold">Photo adjustments</div><p class="small muted">${n>1?'Manual adjustments affect the current photo only.':'Review and save your adjustments.'}</p>${[['bright','Brightness'],['contrast','Contrast'],['warm','Warmth'],['sat','Saturation'],['crop','Crop (zoom preview)'],['rotation','Rotation']].map(([k,t])=>`<label class="subhead">${t} <span id="v-${k}">${e[k]}</span><input data-edit="${k}" type="range" min="${k==='crop'||k==='rotation'?0:-100}" max="${k==='crop'?40:k==='rotation'?270:100}" step="${k==='rotation'?90:1}" value="${e[k]}"></label>`).join('')}<div class="rule"></div><div class="toolbar">${btn(n>1?'Auto adjust each photo':'Auto adjust','editauto','primary')}${n>1?btn('Synchronise from current photo','editsync'):''}${btn('Reset these photos','editreset')}${stay.undoEdits?.length?btn('Undo last saved edit','editundo'):''}</div><p class="small muted">Auto adjust analyses each preview separately.</p><p class="small muted">Only preview adjustments are saved in this demo; master files are untouched.</p></div></div><div class="between"><span class="small gold" id="edit-dirty">${editorDirty()?'Changes ready to save':'No unsaved changes'}</span><div class="row">${btn('Cancel changes','editcancel')}${btn('Save adjustments','editsave','primary')}</div></div></div></div>`;modal.oninput=ev=>{let key=ev.target.dataset.edit;if(!key||!editor)return;editor.draft[editor.current][key]=+ev.target.value;editor.original=false;let b=modal.querySelector('[data-action=editoriginal]');if(b){b.classList.remove('active');b.textContent=window.TPSLocale.localize('Show original')}drawEditPreview();};drawEditPreview()}
 function drawEditPreview(){if(!editor)return;let e=editor.original?defaultEdit():editor.draft[editor.current],p=$('#editimg');if(!p)return;p.style.filter=editFilter(e);p.style.transform=`rotate(${e.rotation}deg) scale(${1+e.crop/100})`;p.classList.toggle('quarter-turn',Boolean(e.rotation%180));for(let k of Object.keys(defaultEdit())){let v=$('#v-'+k);if(v)v.textContent=editor.draft[editor.current][k]}let d=$('#edit-dirty');if(d)d.textContent=editorDirty()?'Changes ready to save':'No unsaved changes'}
 const autoCache=new Map();
 async function analyzePreview(m){let key=m.asset+'-'+m.orientation;if(autoCache.has(key))return autoCache.get(key);let im=new Image();let done=new Promise((res,rej)=>{im.onload=res;im.onerror=()=>rej(Error('Preview unavailable'))});im.src=img(m,true);await done;let c=document.createElement('canvas');c.width=96;c.height=96;let ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(im,0,0,96,96);let a=ctx.getImageData(0,0,96,96).data,h=new Array(256).fill(0),sum=0,n=0,sat=0;for(let i=0;i<a.length;i+=4){let r=a[i],g=a[i+1],b=a[i+2],l=Math.round(.2126*r+.7152*g+.0722*b);h[l]++;sum+=l;n++;sat+=(Math.max(r,g,b)-Math.min(r,g,b))/Math.max(1,r,g,b)}let q=p=>{let x=0;for(let i=0;i<256;i++){x+=h[i];if(x>=n*p)return i}return 255};let clip=(v,a,b)=>Math.max(a,Math.min(b,Math.round(v)));let v={bright:clip((132-sum/n)*.45,-20,28),contrast:clip((185-(q(.95)-q(.05)))*.20,-8,20),sat:clip((.35-sat/n)*22,-5,8)};autoCache.set(key,v);return v}
 async function autoAdjustEditor(){let x=editor;toast('Analyzing previews…');let next={};for(let id of x.ids){let v=await analyzePreview(x.media.get(id));next[id]={...x.draft[id],...v}}if(editor!==x)return;x.draft=next;x.original=false;drawEditor();toast('Auto adjustments ready. Review before saving.')}
async function safe(f){if(busy)return;busy=true;try{modal.querySelector('.form-error')?.remove();await f()}catch(e){toast(e.message);let form=modal.querySelector('form');if(form){let msg=document.createElement('p');msg.className='form-error gold small';msg.setAttribute('role','alert');msg.textContent=e.message;form.appendChild(msg)}}finally{busy=false}}
document.addEventListener('click',e=>{let b=e.target.closest('[data-action]');if(!b||b.disabled||e.target.closest('video'))return;let [action,id]=b.dataset.action.split(':');if(stage===3&&action==='hero'&&e.detail>1)return;if(stay&&(stage===0||stage===3)&&(e.ctrlKey||e.metaKey||e.shiftKey)&&['identify','openmedia','viewermedia','viewerchoose','hero'].includes(action)&&rows.some(m=>m.id===+id)){e.preventDefault();bulkPick(+id,e.shiftKey);return}safe(()=>run(b.dataset.action))});document.addEventListener('change',e=>{let x=e.target;if(x.id==='dealconfirm'){syncDealPrice();return}if(x.id==='activity-filter'&&staffSession){safe(()=>{requireAdmin();activityFilter=x.value;render()});return}if(x.id==='wallau'&&stay)safe(()=>change('wallau',{confirmed:x.checked},false));else if(x.dataset.displayEvent&&displayAdmin)safe(async()=>{requireAdmin();clearBulk();eventDisplay[x.dataset.displayEvent]=x.checked;saveDisplay();auditWrite('Changed event display',null,JSON.stringify(eventDisplay));if(event&&!eventDisplay[event]){event='';session='';page=0}if(stay)await load();render();eventSettings()});else if(x.dataset.future&&x.checked)safe(async()=>{let name=x.name,value=x.value,hadFocus=document.activeElement===x;await change('future',{event:x.dataset.future,status:value},false);if(hadFocus){let radio=document.querySelector('input[name="'+name+'"][value="'+value+'"]');radio?.focus({preventScroll:true})}});else if(['datefilter','sessionfilter','photofilter','ratefilter','heroSelect'].includes(x.id))safe(async()=>{if(x.id==='heroSelect'){hero=+x.value;render();return}clearBulk();if(x.id==='datefilter')date=x.value;if(x.id==='sessionfilter')session=x.value;if(x.id==='photofilter')photographer=x.value;if(x.id==='ratefilter')rating=+x.value;page=0;await load();render()})});document.addEventListener('input',e=>{if(e.target.id==='dealprice'){syncDealPrice(true);return}if(e.target.id==='employee-search'&&staffSession){safe(()=>{requireAdmin();employeeQuery=e.target.value;$('#employee-rows').innerHTML=employeeRows()});return}if(e.target.id==='desk-search'&&staffSession&&!stay){deskQuery=e.target.value;$('#desk-rows').innerHTML=deskRows();return}let f=e.target.closest('#ultimateform');if(!f)return;if(['adults','children','infants'].includes(e.target.name)){f.elements.confirmed.checked=false}let u=Object.fromEntries(new FormData(f));u={adults:Number(u.adults||0),children:Number(u.children||0),infants:Number(u.infants||0)};let valid=Object.values(u).every(n=>Number.isInteger(n)&&n>=0&&n<=99)&&ultimatePeople(u)>0;$('#ultimate-total').textContent=valid?money(ultimateCost(u)):'—';$('#ultimate-included').textContent=window.TPSLocale.localize(valid?stats.packagePhotos+' photos · '+ultimatePeople(u)+' bonus prints':'Enter your group numbers')});document.addEventListener('change',e=>{if(e.target?.closest?.('#freegiftpageform')&&['giftId','mediaId'].includes(e.target.name))updateRewardPreview()});document.addEventListener('submit',e=>{if(!['newstay','resume','displaylogin','portraitlogin','hirelogin','savepin','ultimateform','stafflogin','offerform','employeeform','recordactionform','freegiftconfig','freegiftform','manualgiftform','freegiftpageform','departuretimeform','lastorderoverrideform'].includes(e.target.id))return;e.preventDefault();safe(async()=>{let d=Object.fromEntries(new FormData(e.target));if(e.target.id==='lastorderoverrideform'){await approveLastOrder(d);return}if(e.target.id==='departuretimeform'){await change('departuretime',d,false);modal.innerHTML='';let issue=complimentaryGiftRows(stay).map(g=>freeGiftIssue(stay,g)).find(Boolean);toast(issue?'Departure time saved. Please review your complimentary gift.':'Departure time saved.');return}if(e.target.id==='freegiftconfig'){saveFreeGiftSettings(d);return}if(e.target.id==='freegiftpageform'){await change('freegift',d,false);await go(7);toast('Your complimentary gift is added');return}if(e.target.id==='freegiftform'||e.target.id==='manualgiftform'){await change(e.target.id==='manualgiftform'?'manualgift':'freegift',d,false);toast('Complimentary gift added');return}if(e.target.id==='recordactionform'){await confirmRecordAction(d);return}if(e.target.id==='employeeform'){await saveEmployee(d);return}if(e.target.id==='stafflogin'){if(staffSession||isFinalStay(stay))throw Error('Staff sign-in unavailable here');await authenticateStaff(d.pin);await enterStaffDesk();return}if(e.target.id==='offerform'){requireAdmin();let next={};for(let k of Object.keys(offerDefaults)){let n=Number(d[k]);if(!Number.isFinite(n)||n<0||n>(k.endsWith('Discount')?100:999)||(k==='maxPrintGroup'&&!Number.isInteger(n)))throw Error('Invalid offer setting');next[k]=n}offerSettings=next;try{localStorage.setItem('TPS.Memories.Offers.058',JSON.stringify(next))}catch(e){}auditWrite('Changed offer settings');modal.innerHTML='';render();return}if(e.target.id==='ultimateform'){await change('ultimate',{...d,confirmed:d.confirmed==='on'});await go(3);return}if(e.target.id==='savepin'){await finishSave(d.pin,d.confirm);return}if(e.target.id==='displaylogin'){await authenticateStaff(d.pin,true);await enterStaffDesk();eventSettings();return}if(e.target.id==='hirelogin'){clearBulk();use(await api('hireunlock',{code:d.code.trim(),surname:d.surname}));modal.innerHTML='';event=hireEvent;date='';session='';page=0;await load();render();toast('Private hire linked');return}if(e.target.id==='portraitlogin'){clearBulk();use(await api('portraitunlock',{code:d.code.trim(),surname:d.surname}));modal.innerHTML='';event=portraitEvent;date='';session='';page=0;await load();render();toast('Private session unlocked');return}resetFinder();let resuming=e.target.id==='resume';use(await api(resuming?'resume':'start',d));page=0;if(resuming&&isFinalStay(stay)){render()}else if(resuming){await setFinderScope('identified',true);toast('Collection restored')}else{await load();render()}})});document.addEventListener('dblclick',e=>{let t=e.target.closest('.refine-tile [data-bulk-id]');if(t&&stage===3&&!refineModalOpen&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey){e.preventDefault();safe(()=>run('refineview:'+t.dataset.bulkId))}});document.addEventListener('keydown',e=>{if(e.key==='Escape'&&modal.querySelector('.wall-preview-dialog')){e.preventDefault();modal.innerHTML='';return}if(refineModalOpen&&e.key==='Escape'){e.preventDefault();safe(()=>run(editor?'editcancel':'refineclose'));return}if(viewerId!==null){if(e.key==='Escape'){e.preventDefault();closeFinderViewer();return}if(['INPUT','SELECT','TEXTAREA','VIDEO'].includes(e.target.tagName))return;if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();safe(()=>viewerStep(e.key==='ArrowRight'?1:-1))}else if(e.key.toLowerCase()==='i'){e.preventDefault();safe(()=>viewerIdentify())}return}if(!stay||stage!==3||modal.innerHTML||['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName))return;if(/^[0-5]$/.test(e.key)&&!e.ctrlKey&&!e.metaKey&&!e.altKey)safe(()=>run('rate:'+e.key));else if(e.key==='Escape'){clearBulk()}else if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='a'){e.preventDefault();safe(()=>run('refineselectall'))}else if((e.key==='ArrowRight'||e.key==='ArrowLeft')&&rows.length){e.preventDefault();let i=bulkIds.size?rows.findIndex(r=>r.id===hero):-1;let id=rows[i<0?0:Math.max(0,Math.min(rows.length-1,i+(e.key==='ArrowRight'?1:-1)))].id;refinePick(id,e.shiftKey?'range':'single');document.querySelector('.refine-tile [data-bulk-id="'+id+'"]')?.scrollIntoView({block:'nearest'})}else if(e.key.toLowerCase()==='f')run('focus')});document.addEventListener('contextmenu',e=>{if(e.target.closest('img,video'))e.preventDefault()});
const offlineAssets={};
const offlineKey='TPS.SalesStudio.IsolatedOfflineDemo.032';
let offlineMemory={};let offlinePersistent=true;
function offlineRead(){try{return JSON.parse(localStorage.getItem(offlineKey)||'{}')}catch(e){offlinePersistent=false;return offlineMemory}}
function offlineWrite(v){offlineMemory=v;try{localStorage.setItem(offlineKey,JSON.stringify(v))}catch(e){offlinePersistent=false}}
const offlineAnchor=(()=>{let d=offlineRead();if(!d.anchor){d.anchor=new Date(Date.now()+36000000).toISOString().slice(0,10);d.stays={};offlineWrite(d)}return d.anchor})();
function surnameClean(x){return String(x??'').normalize('NFKC').trim().replace(/\s+/g,' ')}
function surnameKey(x){return surnameClean(x).toLocaleLowerCase('en-AU').replace(/[’‘]/g,"'")}
function validPin(p){return /^[0-9]{4}$/.test(String(p??''))}
function isMorganDemo(s){return !!s&&s.id==='4821'&&surnameKey(s.surname)==='morgan'}
function offlineNew(surname,arrival,departure,id,pin=''){return {id,pin,name:surname,surname,arrival,departure,departureTime:'',stage:0,status:'Finding media',future:{},choices:{},products:[],released:false,version:1,package:0}}
function nextOrderNumber(d){if(!Number.isSafeInteger(d.lastOrderNumber)||d.lastOrderNumber<0)d.lastOrderNumber=0;if(d.lastOrderNumber>=Number.MAX_SAFE_INTEGER)throw Error('Order number limit reached');return ++d.lastOrderNumber}
function ensureOrderNumbers(d){let changed=false,high=Number.isSafeInteger(d.lastOrderNumber)&&d.lastOrderNumber>=0?d.lastOrderNumber:0,used=new Set([0]);for(let [id,s] of Object.entries(d.stays)){if(id==='4821'){if(s.orderNumber!==0){s.orderNumber=0;changed=true}continue}if(Number.isSafeInteger(s.orderNumber)&&s.orderNumber>0&&!used.has(s.orderNumber)){used.add(s.orderNumber);high=Math.max(high,s.orderNumber)}else if(Object.hasOwn(s,'orderNumber')){delete s.orderNumber;changed=true}}if(d.lastOrderNumber!==high){d.lastOrderNumber=high;changed=true}for(let [id,s] of Object.entries(d.stays)){if(id!=='4821'&&!Object.hasOwn(s,'orderNumber')){s.orderNumber=nextOrderNumber(d);changed=true}}return changed}
function offlineData(){let d=offlineRead(),changed=false;if(!d.anchor){d.anchor=offlineAnchor;d.stays={};changed=true}if(!d.stays){d.stays={};changed=true}if(!d.stays['4821']){d.stays['4821']=offlineNew('Morgan',addDays(d.anchor,-2),addDays(d.anchor,2),'4821',guestPinDigest('Morgan','4821'));d.stays['4821'].name='Morgan family';changed=true}for(let [id,s] of Object.entries(d.stays)){if(!s.surname){let name=surnameClean(s.name||'Guest').replace(/\s+family$/i,'');s.surname=id==='4821'?'Morgan':name.split(' ').pop();changed=true}if(s.id!==id){s.id=id;changed=true}}if(ensureOrderNumbers(d))changed=true;if(ensureEmployees(d))changed=true;if(changed)offlineWrite(d);return d}
function realDescriptor(id,s=stay){let k=mediaPortraitKey(id),allow=!!k&&s?.portraitKeys?.includes(k);return mediaLookup(id,allow)||{id:Number(id),real:true,available:false,event:'',date:'',session:'',photographer:'',filename:'Unavailable',kind:'photo',orientation:'landscape'}}
function validMediaId(id){id=Number(id);return Number.isSafeInteger(id)&&(id>=1&&id<=50000||id>=1000001&&!!mediaLookup(id,false))}
function realDescriptorIfNeeded(id,s){return Number(id)>=1000001?realDescriptor(id,s):offlineMedia(id)}
function offlineMedia(id){if(Number(id)>=1000001)return realDescriptor(id);let j=(id-1)%8,d=addDays(offlineAnchor,-Math.floor((id-1)/400));if(id>49960){j=4;d=addDays(offlineAnchor,1)}const kind=j===6||(j===2&&id%7===0)?'video':'photo',p=['SW','HT','DM','PD','NM'][Math.floor(id/8)%5],t=(eventSchedule[ev[j]]?.length?eventSchedule[ev[j]][Math.floor((id-1)/8)%eventSchedule[ev[j]].length]:j===4?'1730':'');return {id,event:ev[j],date:d,session:t,photographer:p,filename:d+'-'+['ATV','SAND','DOL','SUN','POR','WHALE','CAM','OTHER'][j]+'-'+(t||'NOSLOT')+'-'+p+'-'+String(id).padStart(6,'0')+(kind==='video'?'.mp4':'.jpg'),asset:assets[j],orientation:kind==='photo'?((Math.floor((id-1)/8)+j)%2===0?'landscape':'portrait'):'video',kind}}
function offlineChoice(){return {identified:false,selected:false,rating:0,edit:defaultEdit()}}
function applyStandardItem(s,id,kind,value){let c=s.choices[id],m=offlineMedia(id);if(!c?.identified||!isPackagePhoto(m)||!mediaAllowed(s,m)||activeUltimate(s))throw Error('Choose eligible photos first.');if(m.real&&!m.available&&(kind==='file'?value:value>0))throw Error('This published file is currently unavailable.');let f=standardFormat(c);if(kind==='file')f.file=!!value;else if(kind==='print')f.prints=Math.max(0,f.prints+value);else throw Error('Invalid item format');s.choices[id]={...c,...f,selected:f.file||f.prints>0}}
function validateAllowance(s,oldCount){let count=standardCounts(s).items;if(s.package>0&&count>s.package&&count>oldCount)throw Error('Package allowance reached. Remove an item or upgrade your package.')}

function offlineState(s){let a={photos:0,videos:0,packagePhotos:0,standardVideos:0,portraitPhotos:0,hireVideos:0,paidHireVideos:0,hireRequests:0,favourites:0,selected:0,selectedVideos:0};Object.keys(s.choices).forEach(k=>{let c=s.choices[k];if(!c.identified)return;let m=offlineMedia(+k);if(!mediaAllowed(s,m))return;if(m.kind==='video')a.videos++;else a.photos++;if(m.event===portraitEvent){a.portraitPhotos++}else if(m.event===hireEvent){a.hireVideos++;if(isHirePaid(m))a.paidHireVideos++;else if(c.selected)a.hireRequests++}else if(m.kind==='video'){a.standardVideos++;if(c.selected)a.selectedVideos++}else{a.packagePhotos++;if(c.selected||activeUltimate(s))a.selected++}if(c.rating>=4)a.favourites++});let c=standardCounts(s);a.standardItems=c.items;a.standardPrints=c.prints;a.standardFiles=c.files;return {stay:s,stats:a,version:'0.6.46-pilot'}}
function offlineApplyChoice(s,b){let m=offlineMedia(b.id),c={...(s.choices[b.id]||offlineChoice())};if(!Number.isInteger(b.id)||!validMediaId(b.id)||m.date<s.arrival||m.date>s.departure||(b.id>49960&&b.id<=50000&&!s.released)||m.real&&(!m.available||!m.previewReady)&&!(s.choices[b.id]?.identified&&b.field==='identified'&&!b.value))throw Error('Media unavailable');if(!mediaAllowed(s,m))throw Error('Private session or hire is locked');if(b.field==='identified'){c.identified=!!b.value;if(!c.identified){c.selected=false;c.file=false;c.prints=0;s.products=s.products.filter(p=>p.mediaId!==b.id)}}else{if(!c.identified)throw Error('Identify media first');if(b.field==='rating')c.rating=Math.max(0,Math.min(5,+b.value));if(b.field==='selected'){if(activeUltimate(s)&&isPackagePhoto(m))throw Error('Photos are included in the Ultimate Package. Change the package to select individually.');if(m.event===portraitEvent||isHirePaid(m))throw Error('This media is already paid and cannot be purchased again');if(isPackagePhoto(m)){let f=standardFormat(c);c.file=!!b.value;c.prints=b.value?f.prints:0;c.selected=c.file||c.prints>0}else c.selected=!!b.value;}if(b.field==='edit'&&m.kind==='photo')c.edit=TPSGuestEdits.normalize(b.edit)}s.choices[b.id]=c}
async function offlineApi(path,b){let d=offlineData(),p=path.split('?')[0],person=staffSession?requireEmployee(d):null;function track(s){if(!person)return;let detail=p==='staffdeal'&&!b.remove&&s.staffDeal?`Suggested ${money(s.staffDeal.suggestedExtra??s.staffDeal.extra)} · Agreed ${money(s.staffDeal.extra)} · Saving ${money(s.staffDeal.saving)} · ${s.staffDeal.priceSource==='manual'?'Manual price':'Suggested price'}`:'';if(['freegift','manualgift'].includes(p)&&!b.remove){let g=p==='freegift'?s.freeGift:s.manualGift;detail=freeGiftCatalogue[g.giftId].name+' · image '+g.mediaId+(g.reason?' · '+g.reason:'')}let a=addAudit(d,person,staffActionLabel(p,b),s,detail);s.lastStaffAction=a;if(p==='stage'&&b.status==='Demo completed'&&s.completedOrder)s.completedOrder.completedBy=staffSnapshot(person);if(p==='staffdeal'&&s.staffDeal)s.staffDeal.acceptedBy=staffSnapshot(person)}if(p==='health')return {version:'0.6.46-pilot',today:brisbaneToday(),media:50000};if(p==='start'){let surname=surnameClean(b.surname);if(!surname||surname.length>100||!b.arrival||!b.departure||b.arrival>b.departure)throw Error('Enter a surname and valid dates');let id;do{id='stay-'+secureRandom()}while(d.stays[id]);let s=offlineNew(surname,b.arrival,b.departure,id);if(b.arrivalInferred===true)s.arrivalInferred=true;s.mediaMode=mediaStatus().enabled?'published':'sample';s.departureTime=normalBoatTime(b.departureTime);s.orderNumber=nextOrderNumber(d);d.stays[id]=s;offlineWrite(d);return Object.assign({token:id},offlineState(s))}if(p==='resume'){let key=surnameKey(b.surname),pin=String(b.pin??'').trim();if(!key||!validPin(pin))throw Error('Enter the surname and PIN');let matches=Object.values(d.stays).filter(s=>!recordClosed(s)&&surnameKey(s.surname)===key&&s.pin===guestPinDigest(s.surname,pin));if(matches.length!==1)throw Error('Surname and PIN do not match a unique saved stay');let s=matches[0];return Object.assign({token:s.id},offlineState(s))}let s=d.stays[token];if(!s)throw Error('Start or resume a stay');if(p==='state')return offlineState(s);if(recordClosed(s))throw Error('This record has been cancelled or archived. Please ask staff for assistance.');if(p==='reopenorder'){if(!canGuestEdit(s))throw Error(s.staffReviewStartedAt?'This order is being reviewed by staff. Please ask at the front desk.':'This order is no longer available for guest editing.');s.status='Editing order';s.stage=7;delete s.resumeStage;s.version++;offlineWrite(d);return offlineState(s)}if(p!=='media'&&(s.status==='Demo completed'||(!staffSession&&isFinalStay(s))))throw Error('This selection is already complete.');if(p==='savepin'&&guestEditing(s))throw Error('Finish selection again to send your updated order to the front desk.');if(p==='savepin'){let pin=String(b.pin??'');if(!validPin(pin))throw Error('Choose exactly four digits');if(pin!==String(b.confirm??''))throw Error('PINs do not match');if(Object.values(d.stays).some(other=>other.id!==s.id&&!recordClosed(other)&&surnameKey(other.surname)===surnameKey(s.surname)&&other.pin===guestPinDigest(other.surname,pin)))throw Error('That PIN is already used with this surname. Choose another.');s.pin=guestPinDigest(s.surname,pin);if(!['Ready for staff','Demo completed'].includes(s.status))s.status=Object.entries(s.future).some(([e,v])=>isFutureActivity(e)&&futureStatus(v)!=='No')?'Waiting for more photos':'Saved for later';s.version++;track(s);offlineWrite(d);return offlineState(s)}if(p==='portraitunlock'){if(s.mediaMode==='published')throw Error('Please ask an authorised staff member to link your portrait session.');let booking=b.code==='7284'?'today':b.code==='7285'&&s.released?'tomorrow':'';if(!isMorganDemo(s)||surnameKey(b.surname)!==surnameKey(s.surname)||!booking)throw Error('No private session matches this surname and access code');s.portraitAccess=[...new Set([...(s.portraitAccess||[]),booking])];track(s);offlineWrite(d);return offlineState(s)}if(p==='hireunlock'){if(s.mediaMode==='published')throw Error('Private camera hire access is not connected to this pilot.');let id=b.code==='6382'?7:b.code==='6383'?15:0;if(!isMorganDemo(s)||surnameKey(b.surname)!==surnameKey(s.surname)||!id)throw Error('No private hire matches this surname and reference');s.hireAccess=[...new Set([...(s.hireAccess||[]),id])];track(s);offlineWrite(d);return offlineState(s)}if(p==='media'){let q=new URLSearchParams(path.split('?')[1]),rows=[],scope=q.get('scope'),min=+(q.get('rating')||0);let days=recentDates(s),recentSet=new Set(days);let ids=scope==='library'?(s.mediaMode==='published'?mediaIds():Array.from({length:50000},(_,i)=>i+1)):Object.keys(s.choices).map(Number);for(let id of ids){if(id>49960&&id<=50000&&!s.released)continue;let m=realDescriptorIfNeeded(id,s),c=s.choices[id]||offlineChoice();if(scope==='library'&&(!recentSet.has(m.date)||m.date<s.arrival||m.date>s.departure))continue;if(!mediaAllowed(s,m))continue;if(scope==='library'&&(!eventDisplay[m.event]||([portraitEvent,hireEvent].includes(m.event)&&q.get('event')!==m.event)))continue;if(scope!=='library'&&!c.identified)continue;if(scope==='purchase'&&!c.selected&&!(activeUltimate(s)&&isPackagePhoto(m)))continue;if((q.get('kind')&&q.get('kind')!==m.kind)||c.rating<min||['event','date','session','photographer'].some(k=>q.get(k)&&q.get(k)!==m[k]))continue;rows.push(Object.assign(m,c,activeUltimate(s)&&isPackagePhoto(m)?{selected:true}:{}))}rows.sort((a,b)=>(q.get('sort')==='rating'?b.rating-a.rating:0)||b.date.localeCompare(a.date)||a.id-b.id);let total=rows.length,page=Math.max(0,Math.min(+(q.get('page')||0),Math.ceil(total/60)-1));return {rows:rows.slice(page*60,page*60+60),page,total,pageSize:60,filterInfo:s.mediaMode==='published'?mediaFilters(s):null}}if(p==='freegift'||p==='manualgift'){applyComplimentaryGift(s,d,p,b,person)}else if(p==='staffdeal'){if(!person||!staff||stage!==8||s.status==='Demo completed')throw Error('Staff access required');if(b.remove){delete s.staffDeal}else{let q=dealProposal(s);if(b.accept!==true||!q||validDeal(s))throw Error('No eligible offer');s.staffDeal={...agreedDealPrice(q,b.agreedCharge===undefined?q.extra.toFixed(2):b.agreedCharge),acceptedAt:new Date().toISOString()}}}else if(p==='printbundle'){if(!activeUltimate(s)||!['included','double'].includes(b.bundle))throw Error('Invalid print offer');let x=printConfig(s),q=printOrder(s);if(b.bundle==='double'&&q.restricted)throw Error('For larger groups, please ask our team for a print upgrade quote.');if(b.bundle==='included'&&q.count>q.people)throw Error('Remove some prints before reducing the allowance.');x.bundle=b.bundle;setPrintConfig(s,x)}else if(p==='printsize'){if(!activeUltimate(s)||!Object.hasOwn(printSizes(),b.size))throw Error('Invalid print choice');if(b.size!=='6×4″'&&printOrder(s).restricted)throw Error('For larger groups, please ask our team for a print upgrade quote.');let x=printConfig(s);x.size=b.size;setPrintConfig(s,x)}else if(p==='printqty'){if(!activeUltimate(s)||!standardPhotos(s).includes(b.id)||![1,-1].includes(b.delta))throw Error('Invalid print choice');let x=printConfig(s),q=printOrder(s),n=(x.lines[b.id]||0)+b.delta;if(n<0||b.delta>0&&q.count>=q.limit)throw Error('Print allowance reached');if(n)x.lines[b.id]=n;else delete x.lines[b.id];setPrintConfig(s,x)}else if(p==='wallau'){if(!b.confirmed&&s.products.some(p=>wallProduct(p.name)))throw Error('Remove wall art before changing delivery eligibility.');s.wallAU=!!b.confirmed}else if(p==='editbatch'){if(!Array.isArray(b.edits)||!b.edits.length)throw Error('Invalid edit batch');let next={...s,choices:{...s.choices}},undo=[];for(let a of b.edits){let id=a.id,m=offlineMedia(id);if(!s.choices[id]?.identified||m.kind!=='photo'||!mediaAllowed(s,m))throw Error('No eligible media selected');let e=TPSGuestEdits.normalize(a.edit,true);undo.push({id,edit:editValues(s.choices[id])});offlineApplyChoice(next,{id,field:'edit',edit:e})}s.choices=next.choices;s.undoEdits=undo}else if(p==='editundo'){if(!s.undoEdits?.length)throw Error('No previous edit to undo');let next={...s,choices:{...s.choices}};for(let a of s.undoEdits){if(s.choices[a.id]?.identified&&mediaAllowed(s,offlineMedia(a.id)))offlineApplyChoice(next,{id:a.id,field:'edit',edit:a.edit})}s.choices=next.choices;delete s.undoEdits}else if(p==='format'){if(!['digital','print','mix'].includes(b.format))throw Error('Invalid item format');s.formatPreference=b.format}else if(p==='item'||p==='itembatch'){let old=standardCounts(s).items,next={...s,choices:{...s.choices}},ids=p==='item'?[b.id]:[...new Set(b.ids||[])];if(!ids.length||!['file','print'].includes(b.kind))throw Error('Choose eligible photos first.');for(let id of ids){let value=b.kind==='file'?(p==='item'||b.value!==undefined?!!b.value:true):(p==='item'||b.delta!==undefined?b.delta:1);if(b.kind==='print'&&![1,-1].includes(value))throw Error('Invalid item format');applyStandardItem(next,id,b.kind,value)}validateAllowance(next,old);s.choices=next.choices}else if(p==='change'){let old=standardCounts(s).items;offlineApplyChoice(s,b);validateAllowance(s,old)}else if(p==='batch'){if(!Array.isArray(b.ids)||!['identified','selected','rating'].includes(b.field))throw Error('Invalid batch action');let next={...s,choices:{...s.choices}};for(let id of new Set(b.ids))offlineApplyChoice(next,{id,field:b.field,value:b.value});validateAllowance(next,standardCounts(s).items);s.choices=next.choices}else if(p==='stage'){if(b.status==='Demo completed'&&!staff)throw Error('Staff access required');if(['Demo completed','Ready for staff'].includes(b.status)){let issue=lastOrderIssue(s);if(issue)throw Error(issue);verifyComplimentaryGifts(s);}if(['Demo completed','Ready for staff'].includes(b.status)&&standardIncomplete(s))throw Error('Choose all package items or change your package before continuing.');if(b.status==='Demo completed'&&activeUltimate(s)&&printOrder(s).needsStaffQuote)throw Error('For larger groups, please ask our team for a print upgrade quote.');if(b.status==='Demo completed'&&activeUltimate(s)&&printOrder(s).count!==printOrder(s).limit)throw Error('Choose all included prints before completing the order.');if(b.status==='Demo completed'&&activeUltimate(s)&&!b.ultimateVerified)throw Error('Please confirm group numbers and photograph eligibility before completing the order.');if(b.rememberStage){if(s.stage>0)s.resumeStage=s.stage}else{delete s.resumeStage} s.stage=Math.max(0,Math.min(9,b.stage));if(b.status==='Ready for staff'&&!s.submittedAt)s.submittedAt=new Date().toISOString();if(b.status==='Demo completed'){const accepted=validDeal(s);s.completedOrder={lastOrderOverride:s.lastOrderOverride?{...s.lastOrderOverride}:null,freeGifts:complimentaryGiftRows(s).map(g=>({...g})),departureTime:s.departureTime||'',photoIds:standardPhotos(s).filter(id=>activeUltimate(s)||standardFormat(s.choices[id]).file||accepted?.ids.includes(id)),standardPrints:activeUltimate(s)?[]:standardLines(s).filter(l=>l.prints).map(l=>({id:l.id,size:'6×8″',n:l.prints})),staffDeal:accepted?{...accepted}:null,printOrder:printOrder(s),products:s.products.filter(p=>mediaAllowed(s,offlineMedia(p.mediaId))).map(p=>({...p,chargedPrice:productCost(p,s)})),giftDelivery:giftShipping(s),selectedVideoIds:Object.keys(s.choices).map(Number).filter(id=>s.choices[id].identified&&s.choices[id].selected&&offlineMedia(id).kind==='video'&&offlineMedia(id).event!==hireEvent),total:quote(),completedAt:new Date().toISOString()}}if(b.status)s.status=b.status}else if(p==='departuretime'){let t=normalBoatTime(b.departureTime);if(t!==(s.departureTime||''))delete s.lastOrderOverride;s.departureTime=t}else if(p==='future'){if(!ev.includes(b.event)||!['No','Maybe','Yes'].includes(b.status))throw Error('Invalid future activity choice');s.future[b.event]=b.status;}else if(p==='release')s.released=true;else if(p==='package'){if(b.count>0&&!offlineState(s).stats.packagePhotos)throw Error('No eligible standard photos in this stay');if(!Number.isInteger(b.count)||b.count<0)throw Error('Invalid package');if(b.count>0&&standardCounts(s).items>b.count)throw Error('Remove some items before choosing a smaller package.');s.package=b.count;s.ultimate=null;delete s.ultimatePrints;}else if(p==='ultimate'){if(b.clear){s.ultimate=null;delete s.ultimatePrints;}else{let u={adults:Number(b.adults),children:Number(b.children),infants:Number(b.infants)};if(!offlineState(s).stats.packagePhotos)throw Error('No eligible standard photos in this stay');if(Object.values(u).some(n=>!Number.isInteger(n)||n<0||n>99)||!ultimatePeople(u)||!b.confirmed)throw Error('Enter group numbers and confirm everyone is included');if(JSON.stringify(s.ultimate)!==JSON.stringify(u))delete s.ultimatePrints;s.ultimate=u;s.package=0;}}else if(p==='product'){if(b.remove)s.products=s.products.filter(v=>v.id!==b.remove);else{if(wallProduct(b.name)&&!s.wallAU)throw Error('Confirm Australian delivery before adding wall art.');if(!s.choices[b.mediaId]?.identified||!mediaAllowed(s,offlineMedia(b.mediaId))||offlineMedia(b.mediaId).kind!=='photo'||!products[b.name])throw Error('Choose an identified photo');let design=wallTiers[b.name]&&b.wallDesign?wallGeometry({...offlineMedia(b.mediaId),...s.choices[b.mediaId]},b.name,frameColours[b.wallDesign.frame]?b.wallDesign.frame:'black',Object.prototype.hasOwnProperty.call(matColours,b.wallDesign.matboard)?b.wallDesign.matboard:'white'):null;s.products.push({id:String(Date.now())+Math.random(),name:b.name,mediaId:b.mediaId,price:products[b.name],...(giftCatalogue[b.name]?{giftFulfilment:{mode:giftCatalogue[b.name].fulfilment,turnaround:giftCatalogue[b.name].leadTime,shipping:giftCatalogue[b.name].shipping}}:{}),...(design?{wallDesign:design}:{})})}}else throw Error('Unknown demo operation');if(!offlineState(s).stats.packagePhotos){s.package=0;s.ultimate=null;delete s.ultimatePrints;}if(s.staffDeal&&s.staffDeal.signature!==dealSignature(s))delete s.staffDeal;s.version++;track(s);offlineWrite(d);return offlineState(s)}


// TPS Memories server-only bridge. No arbitrary command execution or client state uploads.
render=()=>{};load=async()=>{};toast=()=>{};resetFinder=()=>{};showStaffDesk=()=>{token='';stay=null;stats={};stage=0};
const pilotVersion='0.8.8';
const pilotApiProtocol='tps-memories-pilot-v1';
const readOnlyOps=new Set(['state','media']);
const guestOps=new Set(['start','resume','state','media','savepin','savekeep','reopenorder','portraitunlock','hireunlock','freegift','printbundle','printsize','printqty','wallau','editbatch','editundo','format','item','itembatch','change','batch','stage','departuretime','future','release','package','ultimate','product']);
const staffOps=new Set([...guestOps,'staffdeal','manualgift']);
function setContext(ctx){
 let d=offlineData();staffIdentity=ctx.identity?{...ctx.identity}:null;staffSession=!!staffIdentity;staff=staffSession;
 if(staffSession&&!currentEmployee(d)){let e=Error('Staff session expired. Sign in again.');e.code='SESSION';throw e}
 token=ctx.record||'';stay=d.stays[token]||null;stats=stay?offlineState(stay).stats:{};stage=stay?stay.stage:0;
 eventDisplay={...displayDefaults,...(d.eventDisplay||{})};offerSettings={...offerDefaults,...(d.offerSettings||{})};today=brisbaneToday();
}
function cleanStay(s,privileged=false){if(!s)return null;let a=JSON.parse(JSON.stringify(s));a.pin=s.pin?'0000':'';if(!privileged){delete a.fulfilment;delete a.lastStaffAction;delete a.staffDeal;delete a.archivedBy;delete a.cancelledBy;delete a.archiveReason;delete a.cancellationReason;if(a.completedOrder){delete a.completedOrder.staffDeal;delete a.completedOrder.completedBy;}}return a}
function cleanPerson(p){if(!p)return null;let {pinHash,...a}=p;return {...a,pinHash:pinHash?'configured':''}}
function snapshot(ctx){
 let d=offlineData(),p=ctx.identity&&d.employeeRegistry.people.find(x=>x.id===ctx.identity.id&&x.revision===ctx.identity.revision&&employeeActive(x)),isStaff=!!p;
 let list=isStaff?Object.values(d.stays).filter(s=>!s.archivedAt||p.role==='admin'):ctx.record&&d.stays[ctx.record]?[d.stays[ctx.record]]:[];
 let people=isStaff?(p.role==='admin'?d.employeeRegistry.people:[p]).map(cleanPerson):[];
 let realMedia={};for(let s of list){if(s.mediaMode!=='published')continue;for(let id of Object.keys(s.choices||{}).map(Number)){if(id<1000001||!s.choices[id]?.identified)continue;let m=realDescriptor(id,s);if(mediaAllowed(s,m))realMedia[id]=m;}}
 return {currentRecord:ctx.record||'',mediaState:mediaStatus(),realMedia,mediaSettings:isStaff&&p.role==='admin'?d.mediaSettings||mediaDefaults:undefined,anchor:d.anchor,eventDisplay:{...displayDefaults,...d.eventDisplay},offerSettings:{...offerDefaults,...d.offerSettings},freeGiftSettings:d.freeGiftSettings||null,employeeRegistry:{people},staffAudit:isStaff?(p.role==='admin'?d.staffAudit:d.staffAudit.filter(a=>a.orderId&&list.some(s=>s.id===a.orderId))):[],stays:Object.fromEntries(list.map(s=>[s.id,cleanStay(s,isStaff)])),identity:p?{id:p.id,revision:p.revision}:null,networkSettings:isStaff&&p.role==='admin'?(d.networkSettings||{}):undefined,serverTime:new Date().toISOString(),today:brisbaneToday()};
}
function cleanResult(r,ctx){if(r?.stay)return {...r,stay:cleanStay(r.stay,!!ctx.identity)};return r}
function validateRequest(op,b){
 if(!b||typeof b!=='object'||Array.isArray(b))throw Error('Invalid request');
 if(op==='start'){
  // No arrival is collected by the new kiosk. Preserve actual dates on legacy clients.
  const inferred=b.arrival===undefined||b.arrival===null||b.arrival==='';
  if(inferred){
   const today=brisbaneToday(),m=mediaStatus();
   b.arrival=addDays(today,-(m.enabled?Math.max(1,Math.min(31,m.days||7)):8)+1);
   if(typeof b.departure!=='string'||b.departure<today||b.departure>addDays(today,366))throw Error('Choose a departure date from today onward.');
  }
  b.arrivalInferred=inferred;
  for(let k of ['arrival','departure'])if(typeof b[k]!=='string'||!/^\d{4}-\d\d-\d\d$/.test(b[k])||!Number.isFinite(Date.parse(b[k]+'T00:00:00Z'))||new Date(b[k]+'T00:00:00Z').toISOString().slice(0,10)!==b[k])throw Error('Enter valid dates');if(b.arrival>b.departure||(!inferred&&Date.parse(b.departure)-Date.parse(b.arrival)>366*86400000))throw Error('Check the stay dates')}
 if(op==='change'&&!['identified','selected','rating'].includes(b.field))throw Error('Invalid choice');
 if(['change','batch'].includes(op)&&b.field==='rating'&&(!Number.isInteger(Number(b.value))||Number(b.value)<0||Number(b.value)>5))throw Error('Invalid rating');
 if(op==='package'&&(!Number.isInteger(b.count)||b.count<0||b.count>20000))throw Error('Invalid package');
 if(op==='stage'){if(stay?.mediaMode==='published'&&b.status==='Demo completed')throw Error('Real-media fulfilment is not enabled in this pilot. Do not mark a paid order complete.');if(!Number.isInteger(b.stage)||b.stage<0||b.stage>9||!['','Ready for staff','Demo completed',undefined].includes(b.status))throw Error('Invalid stage');if(b.status&&b.stage!==8)throw Error('Invalid order stage');if(b.stage===8&&!staffSession&&b.status!=='Ready for staff')throw Error('Submit the order for staff');if(b.status==='Demo completed'&&(!staffSession||!stay||stay.status!=='Ready for staff'||stage!==8))throw Error('Open a submitted order before completing');}
 for(let k of ['ids','edits'])if(b[k]!==undefined&&(!Array.isArray(b[k])||b[k].length>1000))throw Error('Selection too large');
 for(let k of ['id','mediaId'])if(b[k]!==undefined&&(!Number.isInteger(Number(b[k]))||!validMediaId(b[k])))throw Error('Invalid media identifier');
 if(op==='itembatch'&&b.ids.some(id=>!Number.isInteger(id)||!validMediaId(id)))throw Error('Invalid media identifier');
}
async function pilotDispatch(ctx,path,b,expected){
 setContext(ctx);let op=path.split('?')[0],d=offlineData(),r={};
 if(path.length>2048||!/^[-a-z]+(?:\?|$)/.test(path))throw Error('Invalid operation');
 if(op==='health')return {result:{version:pilotVersion,protocol:pilotApiProtocol,today:brisbaneToday(),media:mediaStatus().enabled?mediaStatus().ready:50000,sample:!mediaStatus().enabled},snapshot:snapshot(ctx)};
 if(op==='snapshot')return {result:{},snapshot:snapshot(ctx)};
 if(op==='staff-login'){if(staffSession)throw Error('Already signed in');let p=await authenticateStaff(b.pin,b.adminOnly===true);ctx.identity={id:p.id,revision:p.revision};ctx.returnRecord=ctx.record;ctx.record='';staffSession=true;staff=true;r={employee:cleanPerson(p)};}
 else if(op==='staff-lock'){if(staffSession){let p=requireEmployee(d);addAudit(d,p,'Signed out');offlineWrite(d)}ctx.identity=null;ctx.record=ctx.returnRecord||'';ctx.returnRecord='';setContext(ctx);r=stay?{...offlineState(stay),token:stay.id}:{};}
 else if(op==='leave'){if(!staffSession){ctx.record='';token='';stay=null;}r={};}
 else if(op==='staff-back'){requireEmployee(d);ctx.record='';r={};}
 else if(op==='staff-open'){let p=requireEmployee(d),s=requireRecord(d,String(b.id),p);if(s.status==='Editing order'&&b.confirm!==true)throw Error('Confirm takeover of the guest order');await openDeskRecord(s.id);ctx.record=s.id;r={...offlineState(offlineData().stays[s.id]),token:s.id};}
 else if(op==='staff-employee-save'){requireAdmin(d);await saveEmployee(b);ctx.identity={...staffIdentity};r={};}
 else if(op==='staff-employee-delete'){requireAdmin(d);deleteEmployee(String(b.id));r={};}
 else if(op==='staff-record-action'){requireEmployee(d);await confirmRecordAction(b);if(ctx.record===b.recordId)ctx.record='';r={};}
 else if(op==='staff-gift-settings'){requireAdmin(d);saveFreeGiftSettings(b);r={};}
 else if(op==='staff-event-settings'){let p=requireAdmin(d);let next={};for(let k of ev){if(typeof b[k]!=='boolean')throw Error('Invalid event settings');next[k]=b[k]}d.eventDisplay=next;eventDisplay=next;addAudit(d,p,'Changed event display');offlineWrite(d);}
 else if(op==='staff-offer-settings'){let p=requireAdmin(d),next={};for(let k of Object.keys(offerDefaults)){let n=Number(b[k]);if(!Number.isFinite(n)||n<0||n>(k.endsWith('Discount')?100:999)||(k==='maxPrintGroup'&&!Number.isInteger(n)))throw Error('Invalid offer setting');next[k]=n}d.offerSettings=next;offerSettings=next;addAudit(d,p,'Changed offer settings');offlineWrite(d);}

 else if(op==='staff-media-status'){requireAdmin(d);r={settings:d.mediaSettings||mediaDefaults,status:mediaAdmin()};}
 else if(op==='staff-media-settings'){let p=requireAdmin(d);d.mediaSettings=mediaSettingsValidate(b,d.networkSettings||{});addAudit(d,p,'Changed published-media settings',null,d.mediaSettings.enabled?(d.mediaSettings.allowManual?'Finished-media scanning enabled including manually added files':'Published-media scanning enabled'):'Published-media scanning paused');offlineWrite(d);r={settings:d.mediaSettings};}
 else if(op==='staff-media-scan'){requireAdmin(d);r={requested:true};}
 else if(op==='staff-portrait-list'){requireEmployee(d);if(!stay||stay.mediaMode!=='published'||recordClosed(stay))throw Error('Open a published-media guest collection first.');r={portraits:mediaAdmin().portraits.filter(x=>x.date>=stay.arrival&&x.date<=stay.departure),linked:stay.portraitKeys||[]};}
 else if(op==='staff-portrait-link'){let p=requireEmployee(d);if(!stay||stay.mediaMode!=='published'||recordClosed(stay)||isFinalStay(stay)||stay.status==='Demo completed'||expected!==stay.version)throw Error('Open an editable guest collection first.');if(b.confirm!==true)throw Error('Verify the guest identity and confirm.');let match=mediaAdmin().portraits.find(x=>x.key===b.key&&x.date>=stay.arrival&&x.date<=stay.departure);if(!match)throw Error('The portrait session is not available for these stay dates.');let s=d.stays[stay.id];s.portraitKeys=[...new Set([...(s.portraitKeys||[]),match.key])];s.stage=0;s.version++;addAudit(d,p,'Linked private portrait session',s,match.folder);offlineWrite(d);r=offlineState(s);}
 else if(op==='staff-network-settings'){
  let p=requireAdmin(d),next={};let keys=['mediaRoot','orderRoot','printRoot','updateRoot','backupRoot'];
  for(let k of keys){let v=String(b[k]||'').trim().replace(/[/]/g,'\\').replace(/\\+$/,'');if(v&&(!/^\\\\[^\\]+\\[^\\]+(?:\\[^\\]+)*$/.test(v)||v.length>240||v.split('\\').some(part=>part==='.'||part==='..'||/[<>:"|?*]/.test(part)||/[. ]$/.test(part))))throw Error('Use a full UNC path, such as \\\\NAS\\Memories\\Media.');next[k]=v;}
  let paths=keys.filter(k=>next[k]).map(k=>[k,next[k].toLowerCase()]);
  for(let i=0;i<paths.length;i++)for(let j=i+1;j<paths.length;j++){let a=paths[i][1],c=paths[j][1];if(a===c||a.startsWith(c+'\\')||c.startsWith(a+'\\'))throw Error('Each folder must be separate. Do not place outputs or updates inside original media.');}
  if(d.mediaSettings?.enabled)mediaSettingsValidate({...d.mediaSettings,confirmReadOnly:true},next);d.networkSettings=next;addAudit(d,p,'Changed pilot network path settings',null,'Configuration only; no network file access');offlineWrite(d);
 }
 else if(op==='staff-collect-order'){
  let p=requireEmployee(d),s=d.stays[stay?.id],upsell=b.mode==='all';
  if(b.mode!==undefined&&!['ordered','all'].includes(b.mode))throw Error('Invalid collection mode.');
  if(!s||s.mediaMode!=='published'||recordClosed(s)||expected!==s.version||!(upsell?recordCanCollectAll(s):s.status==='Ready for staff'))throw Error('Open the current live guest record before collecting originals.');
  let lines,manifest,at=new Date(),folder=orderFolderName(s,p,at);
  if(upsell){
   folder+=' - ALL IDENTIFIED';
   lines=Object.keys(s.choices).map(Number).filter(id=>s.choices[id].identified).map(id=>{
    let m=offlineMedia(id);if(!m.real||!m.available||!mediaAllowed(s,m))throw Error('An identified original is unavailable or not authorised. Refresh the media library and review the guest collection.');
    return {id,filename:m.filename,fulfilment:'Staff collection only',event:m.event};
   });
   manifest=['TPS MEMORIES — STAFF COLLECTION ONLY — NOT FOR DELIVERY','Order / collection: '+orderReference(s),'Prepared by: '+p.name,'All identified originals (including unpurchased files). Do not release or send this folder to the guest.','No payment or fulfilment status changed.','',...lines.map(l=>l.filename+' · '+l.event)].join('\r\n');
  }else{
   let a=sheetData(s);lines=a.lines;
   if(!lines.length||lines.some(l=>l.fulfilment.startsWith('HOLD ·')))throw Error('Resolve held items and select ordered files first.');
   manifest=collectManifest(s,p,{at:at.toISOString(),name:folder,items:collectItems(s)}).replace('OFFLINE PREVIEW — sample filenames; verify originals and payment before fulfilment.','LIVE ORDER COPIES — verify payment before release.');
  }
  let copied=await collectLiveOrder({folder,lines,manifest,portraitKeys:s.portraitKeys||[],orderRoot:d.networkSettings?.orderRoot||'',upsell});
  s.version++;addAudit(d,p,upsell?'Collected all identified originals':'Collected order originals',s,(upsell?'STAFF COLLECTION ONLY · ':'')+copied.files+' SHA-256 verified copies · '+copied.folder);offlineWrite(d);r={...offlineState(s),collection:copied};
 }
 else if(op==='staff-fulfilment'){
  let p=requireEmployee(d),s=d.stays[stay?.id];
  if(!s||s.mediaMode!=='published'||recordClosed(s)||s.status!=='Ready for staff'||expected!==s.version)throw Error('Open the current submitted live order.');
  if(b.confirm!==true)throw Error('Explicit staff confirmation required.');
  let action=b.action,a=sheetData(s),at=new Date().toISOString();
  if(!a.lines.length||a.lines.some(l=>l.fulfilment.startsWith('HOLD ·')))throw Error('Resolve the order items before confirming.');
  let f=s.fulfilment||{};
  if(action==='paid'){
   if(f.paidAt)throw Error('Payment already confirmed.');
   if(standardIncomplete(s)||activeUltimate(s)&&(printOrder(s).needsStaffQuote||printOrder(s).count!==printOrder(s).limit))throw Error('Confirm all ordered package items before payment.');
   f={paidAt:at,paidBy:staffSnapshot(p),sheet:JSON.parse(JSON.stringify(a)),digitalRequired:a.lines.some(l=>l.fulfilment==='File delivery'),productionRequired:a.lines.some(l=>l.fulfilment!=='File delivery')};
   addAudit(d,p,'Payment confirmed externally',s,sheetAmount(a.total));
  }else{
   if(!f.paidAt)throw Error('Confirm payment at the counter first.');
   if(action==='sent'&&f.digitalRequired&&!f.sentAt){f.sentAt=at;f.sentBy=staffSnapshot(p);addAudit(d,p,'Digital delivery confirmed',s);}
   else if(action==='printed'&&f.productionRequired&&!f.printedAt){f.printedAt=at;f.printedBy=staffSnapshot(p);addAudit(d,p,'Print and product fulfilment confirmed',s);}
   else throw Error('This fulfilment step is not outstanding.');
  }
  s.fulfilment=f;s.version++;
  if(f.paidAt&&(!f.digitalRequired||f.sentAt)&&(!f.productionRequired||f.printedAt)){
   s.archivedAt=at;s.archivedBy=staffSnapshot(p);s.archiveReason='Payment confirmed and all applicable fulfilment completed';s.archivedPreviousStatus=s.status;
   addAudit(d,p,'Order automatically archived',s,s.archiveReason);ctx.record='';r={archived:true};
  }else r=offlineState(s);
  offlineWrite(d);
 }
 else if(op==='staff-print-audit'){let p=requireEmployee(d),s=requireRecord(d,String(b.id),p);addAudit(d,p,'Opened order print dialog',s,'Pilot A4 worksheet');offlineWrite(d);}
 else if(op==='lastorder-override'){if(!stay||expected!==stay.version)throw stale();await approveLastOrder(b);r=offlineState(offlineData().stays[ctx.record]);}
 else {
  if(!(staffSession?staffOps:guestOps).has(op))throw Error('Operation not available');
  if(['start','resume'].includes(op)){if(staffSession)throw Error('Return to the guest screen first');}
  else if(!stay)throw Error('Start or resume a stay');
  if(!['start','resume'].includes(op)&&!readOnlyOps.has(op)&&expected!==stay.version)throw stale();
  if(stay?.fulfilment?.paidAt&&!readOnlyOps.has(op))throw Error('Paid orders are locked. Check with the manager before changing a paid order.');
  validateRequest(op,b);
  if(op==='savekeep'){if(!stay.pin||recordClosed(stay)||isFinalStay(stay)||guestEditing(stay))throw Error('Choose a PIN or finish the order');let s=d.stays[ctx.record];s.status=Object.entries(s.future).some(([e,v])=>isFutureActivity(e)&&futureStatus(v)!=='No')?'Waiting for more photos':'Saved for later';s.version++;offlineWrite(d);r=offlineState(s)}
  else r=await offlineApi(path,b);
  if(op==='start'||op==='resume')ctx.record=r.token;
 }
 return {result:cleanResult(r,ctx),snapshot:snapshot(ctx),identity:ctx.identity,record:ctx.record,returnRecord:ctx.returnRecord||''};
}
function stale(){let e=Error('This collection changed on another computer. Refresh and review before making changes.');e.code='CONFLICT';return e}
async function initialize(pin){
 let d=offlineData();if(d.pilotSetupComplete)return;
 if(!validPin(pin))throw Error('Choose an independent four-digit pilot administrator PIN');
 d.employeeRegistry.salt=secureRandom()+secureRandom();for(let p of d.employeeRegistry.people){p.pinHash='';p.active=false;p.revision=(p.revision||0)+1;delete p.lastLoginAt;p.source='Pending pilot setup'}
 let admin=d.employeeRegistry.people.find(p=>p.id==='emp-steve');admin.role='admin';admin.active=true;admin.pinHash=await employeePinHash(pin,d.employeeRegistry.salt);admin.source='Dedicated pilot administrator';d.pilotSetupComplete=true;addAudit(d,admin,'Initialized isolated pilot');offlineWrite(d)
}
globalThis.pilotEngine={dispatch:pilotDispatch,initialize,hasSetup:()=>!!offlineData().pilotSetupComplete,snapshot,raw:()=>offlineRead(),setRaw:offlineWrite};
})();
