-- Simulated Lightroom SDK tests. These do not replace an Adobe runtime field test.
local p={}
local function parent(s)return s:match('^(.*)/[^/]+$') end
local function leaf(s)return s:match('([^/]+)$') end
local fs={};local dirs={['/']=true,['/b1']=true,['/b2']=true,['/cache']=true,['/finished']=true,['/b1/'..EVENT]=true}
local source='/b1/'..EVENT
for i,name in ipairs(NAMES) do fs[source..'/'..name]=string.rep(string.char(96+i),700) end
fs[source..'/TPS-LRC-READY.tsv']=READY_BODY
fs['/b1/TPS-THREE-CONNECTION.tsv']='TPS-THREE-CONNECTION-1\nWORKING\t/b1\nORIGINAL\t/b2\nEND\n'
local F={}
function F.exists(s)if fs[s]then return 'file' elseif dirs[s]then return 'directory' end end
function F.fileAttributes(s)if fs[s]then return {fileSize=#fs[s]} end end
function F.readFile(s)return fs[s]end
function F.createDirectory(s)dirs[s]=true;return true end
function F.chooseUniqueFileName(s)local n=0;while F.exists(s..'-'..n)do n=n+1 end;return s..'-'..n end
local function listing(s,kind)
 local list={};for file in pairs(kind=='file' and fs or dirs)do if parent(file)==s then list[#list+1]=file end end;table.sort(list)
 local i=0;return function()i=i+1;return list[i]end
end
function F.files(s)return listing(s,'file')end
function F.directoryEntries(s)return listing(s,'directory')end
local P={standardizePath=function(s)return s end,leafName=leaf,parent=parent,child=function(a,b)return a..'/'..b end,isAbsolute=function(s)return s:sub(1,1)=='/' or s:match('^%a:[/\\]')~=nil or s:sub(1,2)=='\\\\' end}
local messages={};local selected={};local cancel=false;local broken=false;local wrongRender=false
local Dialogs={message=function(title,text,kind)messages[#messages+1]={title=title,text=text,kind=kind}end,confirm=function()return 'ok'end}
local Tasks={pcall=pcall,startAsyncTask=function(fn)fn()end,yield=function()end,sleep=function()end}
local prefs={autoRoot='/b1',autoCatalogue='/catalog/test.lrcat',sourceRoot='/b1',finishedRoot='/finished',autoEnabled=true,preset_ATV='PRESET-ATV'}
local existing={};local added={};local catPath='/catalog/test.lrcat'
local catalog={}
function catalog:getPath()return catPath end
function catalog:getTargetPhotos()return selected end
local target=nil
function catalog:getTargetPhoto()return target end
function catalog:setSelectedPhotos(photo,list)target=photo;selected=list end
function catalog:findPhotoByPath(s)return existing[s]end
function catalog:addPhoto(s,_,__,___,preset)
 local photo={settings={Exposure2012=1},getRawMetadata=function(_,k)if k=='path'then return s end end};function photo:getDevelopSettings()return self.settings end;function photo:applyDevelopSettings(v)self.settings=v end
 existing[s]=photo;added[#added+1]={path=s,preset=preset};return photo
end
function catalog:withWriteAccessDo(_,fn,opts)fn();return 'executed'end
local preset={getUuid=function()return 'PRESET-ATV'end,getName=function()return 'ATV preset'end}
local App={activeCatalog=function()return catalog end,versionTable=function()return {major=13,minor=0}end,developPresetFolders=function()return {{getDevelopPresets=function()return {preset}end}}end}
local function ExportSession(spec)
 assert(spec.exportSettings.LR_useWatermark==false and spec.exportSettings.LR_size_doConstrain==false)
 assert(spec.exportSettings.LR_export_colorSpace=='sRGB')
 return {renditions=function(_,opts)
  local i=0
  return function()
   i=i+1;if i>#spec.photosToExport then return nil end
   local photo=spec.photosToExport[i]
   return i,{photo=photo,waitForRender=function()
    if broken then return false,'Injected rendering error'end
    local name=leaf(photo:getRawMetadata('path')):gsub('%.JPG$','.jpg')
    local output=spec.exportSettings.LR_export_destinationPathPrefix..'/'..name
    if wrongRender then output='/cache/outside.jpg'end
    fs[output]='edited:'..name
    return true,output
   end}
  end
 end}
end
local Progress=function()return {isCanceled=function()return cancel end,done=function()end}end
local tempN=0;local stage=nil;local transaction=nil;local state='NONE';local old={};local originalFiles={};local resetFail=false;local guestBlock=false;local competingAbort=false;local resetCount=0;local prepared=false
for _,name in ipairs(NAMES)do originalFiles[name]=fs[source..'/'..name]end
local realGetenv=os.getenv;os.getenv=function(k)if k=='LOCALAPPDATA'then return '/profile'else return realGetenv(k)end end
fs['/profile/TPSPhotoImportThreeCopyTEST/three-controller.tsv']='TPS-THREE-CONTROL-1\nhttp://127.0.0.1:8891/control\n'..string.rep('a',64)..'\n'
local function clearStage()
 if not stage then return end
 for file in pairs(fs)do if file:sub(1,#stage+1)==stage..'/'then fs[file]=nil end end
 for dir in pairs(dirs)do if dir==stage or dir:sub(1,#stage+1)==stage..'/'then dirs[dir]=nil end end
end
local function readySizes()
 local marker=fs[source..'/TPS-LRC-READY.tsv']
 marker=marker:gsub('(FILE\t([^\t]+)\t)(%d+)',function(prefix,name,size)return prefix..tostring(#fs[source..'/'..name])end)
 fs[source..'/TPS-LRC-READY.tsv']=marker
end
local Http={post=function(url,body,headers,timeout)
 assert(url=='http://127.0.0.1:8891/control'and headers[2].field=='X-TPS-Control')
 local op=body:match('^([^\n]+)');local names={};for n in body:gmatch('NAME\t([^\n]+)')do names[#names+1]=n end
 if op=='ALLOCATE'then tempN=tempN+1;stage='/b1/.TPS-TEMP/'..tempN;dirs[stage]=true;dirs[stage..'/new']=true;dirs[stage..'/old']=true;return 'OK\nSTAGE\t'..stage..'\n'
 elseif op=='PREPARE'or op=='RESTORE'then
  if guestBlock then return 'ERROR\nGuest collection already uses selected photo\n'end
  if op=='RESTORE'then tempN=tempN+1;stage='/b1/.TPS-TEMP/'..tempN;dirs[stage]=true;dirs[stage..'/new']=true;dirs[stage..'/old']=true;for _,name in ipairs(names)do fs[stage..'/new/'..name]=originalFiles[name]end end
  prepared=true;transaction={names=names};state='PREPARED';old={};return 'OK\nTX\ttest-tx\nSTATE\tPREPARED\nSTAGE\t'..stage..'\n'
 elseif op=='APPLY'then
  if competingAbort then state='ROLLED_BACK';prepared=false;return 'OK\nSTATE\tROLLED_BACK\n'end
  assert(resetCount>0 and prepared);for _,name in ipairs(transaction.names)do old[name]=fs[source..'/'..name];fs[stage..'/old/'..name]=old[name];fs[source..'/'..name]=fs[stage..'/new/'..name];fs[stage..'/new/'..name]=nil end;state='APPLIED';return 'OK\nSTATE\tAPPLIED\n'
 elseif op=='COMMIT'then assert(state=='APPLIED');state='COMPLETE';prepared=false;readySizes();clearStage();return 'OK\nSTATE\tCOMPLETE\n'
 elseif op=='STATUS'then return 'OK\nSTATE\t'..state..'\n'
 elseif op=='PENDING'then return 'OK\nSTATE\t'..(prepared and state or'NONE')..'\nTX\ttest-tx\n'
 elseif op=='ABORT'then for name,data in pairs(old)do fs[source..'/'..name]=data end;state='ROLLED_BACK';prepared=false;readySizes();clearStage();return 'OK\nSTATE\tROLLED_BACK\n'
 elseif op=='CLEAN'then clearStage();return 'OK\nSTATE\tCLEANED\n'end
 error('Unexpected controller action '..op)
end}
local Develop={resetAllDevelopAdjustments=function()assert(prepared);resetCount=resetCount+1;target.settings={};if resetFail then error('Injected Lightroom reset failure')end end}
function import(name)
 local mocks={LrTasks=Tasks,LrDialogs=Dialogs,LrFileUtils=F,LrPathUtils=P,LrPrefs={prefsForPlugin=function()return prefs end},LrApplication=App,LrExportSession=ExportSession,LrProgressScope=Progress,LrHttp=Http,LrDevelopController=Develop,LrApplicationView={switchToModule=function()end}}
 if not mocks[name]then error('Unexpected SDK import '..name)end;return mocks[name]
end
local realRename=os.rename
os.rename=function(a,b)
 if F.exists(b)then return nil,'exists'end
 if fs[a]then fs[b]=fs[a];fs[a]=nil;return true end
 if dirs[a]then
  dirs[b]=true;dirs[a]=nil
  local moves={};for file,data in pairs(fs)do if file:sub(1,#a+1)==a..'/'then moves[file]=data end end
  for file,data in pairs(moves)do fs[b..file:sub(#a+1)]=data;fs[file]=nil end
  return true
 end
 return nil,'missing'
end
local function fail(fn)local ok=pcall(fn);assert(not ok,'Expected rejection')end
local R=require 'Ready';local C=require 'Connection';local A=require 'AutoImport'
assert(C.read('/b1').working=='/b1'and C.read('/b1').protectedOriginal=='/b2')
local item=R.marker(source);assert(item.count==3 and item.entries[3].name==NAMES[3])
local files=R.files(item);assert(#files==3 and leaf(files[3])==NAMES[3])
-- Gapped camera numbers and collision suffixes are accepted without renaming.
fs[source..'/EXTRA.JPG']='x';fail(function()R.files(item)end);fs[source..'/EXTRA.JPG']=nil
local original=fs[source..'/'..NAMES[1]];fs[source..'/'..NAMES[1]]='short';fail(function()R.files(item)end);fs[source..'/'..NAMES[1]]=original
local body=fs[source..'/TPS-LRC-READY.tsv'];fs[source..'/TPS-LRC-READY.tsv']=body:sub(1,-4);fail(function()R.marker(source)end);fs[source..'/TPS-LRC-READY.tsv']=body
fs[source..'/test.tpspartial']='unfinished';fail(function()R.files(item)end);fs[source..'/test.tpspartial']=nil
local conn=fs['/b1/TPS-THREE-CONNECTION.tsv'];fs['/b1/TPS-THREE-CONNECTION.tsv']=conn:gsub('ORIGINAL\t/b2','ORIGINAL\t/b1');fail(function()C.read('/b1')end);fs['/b1/TPS-THREE-CONNECTION.tsv']=conn
local list=A.scan('/b1');assert(#list==1)
A.running=true
existing[files[1]]={settings={Exposure2012=2},getRawMetadata=function(_,k)if k=='path'then return files[1]end end,getDevelopSettings=function(self)return self.settings end,applyDevelopSettings=function(self,v)self.settings=v end}
local done,n,e=A.importEvent(catalog,item,preset);assert(done and n==2 and e==1 and #added==2)
assert(added[1].preset=='PRESET-ATV' and added[2].preset=='PRESET-ATV')
local again,n2,e2=A.importEvent(catalog,item,preset);assert(again and n2==0 and e2==3 and #added==2)
-- Existing catalogue photographs never receive the activity preset again.
catPath='/catalog/other.lrcat';local wrong=A.importEvent(catalog,item,preset);assert(not wrong);catPath=prefs.autoCatalogue
selected={existing[files[1]],existing[files[3]]}
local function export()messages={};dofile(PLUGIN_DIR..'/Export.lua');return messages[#messages]end
broken=true;local msg=export();assert(msg.kind=='critical'and fs[source..'/'..NAMES[1]]==original);broken=false
cancel=true;msg=export();assert(msg.kind=='critical');cancel=false
wrongRender=true;msg=export();assert(msg.kind=='critical');wrongRender=false
selected={existing[files[1]],existing[files[1]]};msg=export();assert(msg.kind=='critical')
selected={existing[files[1]],existing[files[3]]};guestBlock=true;msg=export();assert(msg.kind=='critical'and fs[source..'/'..NAMES[1]]==original);guestBlock=false
local saved=existing[files[1]].settings;resetFail=true;msg=export();assert(msg.kind=='critical'and not prefs.pendingReplace and existing[files[1]].settings==saved and fs[source..'/'..NAMES[1]]==original);resetFail=false
selected={existing[files[1]],existing[files[3]]};competingAbort=true;msg=export();assert(msg.kind=='critical'and not prefs.pendingReplace and existing[files[1]].settings==saved and fs[source..'/'..NAMES[1]]==original);competingAbort=false
selected={existing[files[1]],existing[files[3]]};msg=export();assert(msg.kind=='info',msg.text)
assert(fs[source..'/'..NAMES[1]]=='edited:'..NAMES[1]:gsub('%.JPG$','.jpg'))
assert(fs[source..'/'..NAMES[2]]==originalFiles[NAMES[2]])
assert(not prefs.pendingReplace and next(existing[files[1]].settings)==nil)
-- New working bytes have no old exposure/crop adjustments left; re-export stays same-name.
msg=export();assert(msg.kind=='info',msg.text)
messages={};dofile(PLUGIN_DIR..'/Restore.lua');msg=messages[#messages];assert(msg.kind=='info',msg.text)
assert(fs[source..'/'..NAMES[1]]==originalFiles[NAMES[1]]and fs[source..'/'..NAMES[3]]==originalFiles[NAMES[3]])
assert(not prefs.pendingReplace)
os.rename=realRename;os.getenv=realGetenv
print('SDK simulation PASS: copy 2 import, presets once, render failures, reset failure rollback, guest guard, same-name re-export, neutral Develop reset, restore-original button, temporary cleanup. Actual Lightroom requires field testing.')
