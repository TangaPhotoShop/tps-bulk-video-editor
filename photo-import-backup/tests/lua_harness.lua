-- Simulated Lightroom SDK tests. These do not replace an Adobe runtime field test.
local p={}
local function parent(s)return s:match('^(.*)/[^/]+$') end
local function leaf(s)return s:match('([^/]+)$') end
local fs={};local dirs={['/']=true,['/b1']=true,['/b2']=true,['/cache']=true,['/finished']=true,['/b1/'..EVENT]=true}
local source='/b1/'..EVENT
for i,name in ipairs(NAMES) do fs[source..'/'..name]=string.rep(string.char(96+i),700) end
fs[source..'/TPS-LRC-READY.tsv']=READY_BODY
fs['/b1/TPS-LRC-CONNECTION.tsv']='TPS-LRC-CONNECTION-1\nORIGINALS\t/b1\nFINISHED\t/finished\nPROTECTED\t/b1\nPROTECTED\t/b2\nPROTECTED\t/cache\nEND\n'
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
local Tasks={pcall=pcall,startAsyncTask=function(fn)fn()end,yield=function()end}
local prefs={autoRoot='/b1',autoCatalogue='/catalog/test.lrcat',sourceRoot='/b1',finishedRoot='/finished',autoEnabled=true,preset_ATV='PRESET-ATV'}
local existing={};local added={};local catPath='/catalog/test.lrcat'
local catalog={}
function catalog:getPath()return catPath end
function catalog:getTargetPhotos()return selected end
function catalog:findPhotoByPath(s)return existing[s]end
function catalog:addPhoto(s,_,__,___,preset)
 local photo={getRawMetadata=function(_,k)assert(k=='path');return s end}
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
function import(name)
 local mocks={LrTasks=Tasks,LrDialogs=Dialogs,LrFileUtils=F,LrPathUtils=P,LrPrefs={prefsForPlugin=function()return prefs end},LrApplication=App,LrExportSession=ExportSession,LrProgressScope=Progress}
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
assert(C.read('/b1').finished=='/finished')
local item=R.marker(source);assert(item.count==3 and item.entries[3].name==NAMES[3])
local files=R.files(item);assert(#files==3 and leaf(files[3])==NAMES[3])
-- Gapped camera numbers and collision suffixes are accepted without renaming.
fs[source..'/EXTRA.JPG']='x';fail(function()R.files(item)end);fs[source..'/EXTRA.JPG']=nil
local original=fs[source..'/'..NAMES[1]];fs[source..'/'..NAMES[1]]='short';fail(function()R.files(item)end);fs[source..'/'..NAMES[1]]=original
local body=fs[source..'/TPS-LRC-READY.tsv'];fs[source..'/TPS-LRC-READY.tsv']=body:sub(1,-4);fail(function()R.marker(source)end);fs[source..'/TPS-LRC-READY.tsv']=body
fs[source..'/test.tpspartial']='unfinished';fail(function()R.files(item)end);fs[source..'/test.tpspartial']=nil
local conn=fs['/b1/TPS-LRC-CONNECTION.tsv'];fs['/b1/TPS-LRC-CONNECTION.tsv']=conn:gsub('FINISHED\t/finished','FINISHED\t/b2');fail(function()C.read('/b1')end);fs['/b1/TPS-LRC-CONNECTION.tsv']=conn
local list=A.scan('/b1');assert(#list==1)
A.running=true
existing[files[1]]={getRawMetadata=function()return files[1]end}
local done,n,e=A.importEvent(catalog,item,preset);assert(done and n==2 and e==1 and #added==2)
assert(added[1].preset=='PRESET-ATV' and added[2].preset=='PRESET-ATV')
local again,n2,e2=A.importEvent(catalog,item,preset);assert(again and n2==0 and e2==3 and #added==2)
-- Existing catalogue photographs never receive the activity preset again.
catPath='/catalog/other.lrcat';local wrong=A.importEvent(catalog,item,preset);assert(not wrong);catPath=prefs.autoCatalogue
selected={existing[files[1]],existing[files[3]]}
local function export()messages={};dofile(PLUGIN_DIR..'/Export.lua');return messages[#messages]end
broken=true;local msg=export();assert(msg.kind=='critical' and not F.exists('/finished/'..EVENT));broken=false
cancel=true;msg=export();assert(msg.kind=='critical' and not F.exists('/finished/'..EVENT));cancel=false
wrongRender=true;msg=export();assert(msg.kind=='critical' and not F.exists('/finished/'..EVENT));wrongRender=false
selected={existing[files[1]],existing[files[1]]};msg=export();assert(msg.kind=='critical')
selected={existing[files[1]],existing[files[3]]};msg=export();assert(msg.kind=='info',msg.text)
assert(fs['/finished/'..EVENT..'/'..NAMES[1]] and fs['/finished/'..EVENT..'/'..NAMES[3]])
assert(not fs['/finished/'..EVENT..'/'..NAMES[2]])
assert(fs[source..'/'..NAMES[1]]==original and fs[source..'/'..NAMES[3]]==string.rep('c',700))
msg=export();assert(msg.kind=='critical' and msg.text:find('already exists'))
os.rename=realRename
print('Lightroom SDK simulation PASS: explicit filenames, malformed/incomplete marker rejection, preset-once, catalogue binding, cancelled/failed exports, staged publication, exact filenames, selected-only exports, no overwrite.')
