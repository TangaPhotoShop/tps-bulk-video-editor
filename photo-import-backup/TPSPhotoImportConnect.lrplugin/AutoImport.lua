-- Background auto-import is opt-in, catalogue-bound and limited to verified TPS Import & Backup events.
local M=require 'Common'
local R=require 'Ready'
local C=require 'Connection'
local F=import 'LrFileUtils'
local P=import 'LrPathUtils'
local App=import 'LrApplication'
local Tasks=import 'LrTasks'
local A={running=false,busy=false,generation=0,status='Automatic import is not configured',last='',pending=0,issues={}}
local prefs=M.prefs
local NONE='__TPS_NONE__'
local MAX_ISSUES=6
local function issue(list,text) if #list<MAX_ISSUES then list[#list+1]=text end end
local function copy(t)local n={};if type(t)=='table' then for k,v in pairs(t) do n[k]=v end end;return n end
local function modern()
  local v=App.versionTable()
  return v and (v.major>12 or (v.major==12 and v.minor>=5))
end
local function activeCatalogue()
  local c=App.activeCatalog();return c,c and c:getPath() or nil
end
function A.scan(root)
  if not root or F.exists(root)~='directory' then error('Original photo import folder unavailable. Waiting for network.') end
  local connection=C.read(root)
  local items,problems={},{}
  local ids={}
  for folder in F.directoryEntries(root) do
    if F.exists(folder)=='directory' and R.key(P.parent(folder))==R.key(root) and M.eventCode(P.leafName(folder)) then
      local ok,item=Tasks.pcall(R.marker,folder)
      if ok and item then
        if ids[item.job] then ids[item.job].duplicate=true;item.duplicate=true end
        ids[item.job]=item;items[#items+1]=item
      elseif not ok then issue(problems,P.leafName(folder)..': '..tostring(item)) end
    end
  end
  local eligible={}
  for _,x in ipairs(items) do
    if x.duplicate then issue(problems,x.event..': duplicate job marker; skipped') else eligible[#eligible+1]=x end
  end
  table.sort(eligible,function(a,b) if a.created==b.created then return a.event<b.event end return a.created<b.created end)
  return eligible,problems
end
function A.configure(root,catalogPath,includeExisting)
  if A.busy then error('Wait for the current event to finish or pause first.') end
  if not modern() then error('Automatic preset-on-import needs Lightroom Classic 12.5 or newer. Manual import remains available.') end
  if not root or not P.isAbsolute(root) or F.exists(root)~='directory' or M.eventCode(P.leafName(root)) or M.inboxAllowed(root) then error('Choose the parent WORKING PHOTO IMPORT folder, not an event, Lightroom inbox, or SD card.') end
  if not catalogPath or catalogPath=='' then error('Open the intended Lightroom catalogue first.') end
  A.busy=true
  local ok,list=Tasks.pcall(A.scan,root)
  A.busy=false
  if not ok then error(list) end
  local same=prefs.autoRoot and prefs.autoCatalogue and R.key(prefs.autoRoot)==R.key(root) and R.key(prefs.autoCatalogue)==R.key(catalogPath)
  local ledger=same and copy(prefs.autoLedger) or {}
  for _,x in ipairs(list) do
    if includeExisting then
      if ledger[x.job]=='ignored' then ledger[x.job]=nil end
    elseif not ledger[x.job] then ledger[x.job]='ignored' end
  end
  prefs.autoEnabled=false
  prefs.autoRoot=root;prefs.autoCatalogue=catalogPath;prefs.autoLedger=ledger
  if not same then prefs.autoLatest=nil end
  prefs.autoEnabled=true
  A.status='Watching for verified photo events'
  A.issues={};A.pending=0
  return #list
end
function A.preset(code)
  local want=prefs['preset_'..code]
  if want==NONE then return false end
  if not want or want=='' then return nil,'No preset mapped for '..code..'. Configure event presets, or explicitly choose Import as shot.' end
  for _,pf in ipairs(App.developPresetFolders()) do for _,p in ipairs(pf:getDevelopPresets()) do
    if p:getUuid()==want then return p end
  end end
  return nil,'Mapped preset for '..code..' is missing. Reconfigure event presets.'
end
function A.importEvent(catalog,item,preset)
  local files=R.files(item)
  if not prefs.autoRoot or R.key(P.parent(item.folder))~=R.key(prefs.autoRoot) then error('Event is outside configured TPS Working copy 2') end
  local added,existing=0,0
  -- Short transactions keep photo selection and user editing undisturbed. A preset UUID is passed
  -- atomically on addPhoto (Lightroom Classic 12.5+), and is NEVER applied to an existing photo.
  for i=1,#files,25 do
    local _,path=activeCatalogue()
    if not A.running or not prefs.autoEnabled or not path or R.key(path)~=R.key(prefs.autoCatalogue) then return false,added,existing end
    local a,e=0,0
    local result=catalog:withWriteAccessDo('TPS auto import '..item.event,function()
      local _,current=activeCatalogue()
      if not A.running or not prefs.autoEnabled or not current or R.key(current)~=R.key(prefs.autoCatalogue) then error('Auto import paused or catalogue changed') end
      for k=i,math.min(i+24,#files) do
        local file=files[k]
        if catalog:findPhotoByPath(file) then e=e+1 else
          if F.exists(file)~='file' then error('Original photo unavailable: '..P.leafName(file)) end
          local photo
          if preset then photo=catalog:addPhoto(file,nil,nil,nil,preset:getUuid()) else photo=catalog:addPhoto(file) end
          if not photo then error('Unable to add '..P.leafName(file)) end
          a=a+1
        end
      end
    end,{timeout=2})
    if result~='executed' then return false,added,existing end
    added=added+a;existing=existing+e
    Tasks.yield()
  end
  require('WizardAck').write('wizard-import.tsv',{event=item.event,folder=item.folder,count=#files})
  return true,added,existing
end
function A.tick()
  if not A.running or A.busy then return end
  if not prefs.autoEnabled then A.status='Paused / disabled';return end
  if not modern() then A.status='Requires Lightroom Classic 12.5 or newer';return end
  local catalog,catPath=activeCatalogue()
  if not catPath or not prefs.autoCatalogue or R.key(catPath)~=R.key(prefs.autoCatalogue) then A.status='Waiting for the configured central Lightroom catalogue';return end
  A.busy=true
  local ok,err=Tasks.pcall(function()
    local list,issues=A.scan(prefs.autoRoot)
    local ledger=copy(prefs.autoLedger);A.pending=0
    for _,x in ipairs(list) do if not ledger[x.job] then A.pending=A.pending+1 end end
    for _,x in ipairs(list) do
      if not ledger[x.job] and A.running and prefs.autoEnabled then
        local preset,reason=A.preset(x.code)
        if reason then issue(issues,x.event..': '..reason) else
          A.status='Importing '..x.event
          local success,complete,added,existing=Tasks.pcall(A.importEvent,catalog,x,preset)
          if not success then issue(issues,x.event..': '..tostring(complete))
          elseif complete then
            ledger[x.job]='done';prefs.autoLedger=copy(ledger)
            prefs.autoLatest=x.folder
            A.last=x.event..' · '..added..' added; '..existing..' already catalogued · '..(preset and preset:getName() or 'Import as shot')
            A.pending=math.max(0,A.pending-1)
            break -- one event per pass; no surprise selection changes or publish.
          else issue(issues,x.event..': paused or Lightroom busy; retrying');break end
        end
      end
    end
    A.issues=issues
    if not prefs.autoEnabled then A.status='Paused'
    elseif A.pending>0 then A.status='Watching · '..A.pending..' event(s) waiting'
    else A.status='Watching · no new verified events' end
  end)
  A.busy=false
  if not ok then A.status=tostring(err) end
end
function A.start()
  if A.running then return end
  A.running=true;A.generation=A.generation+1;local generation=A.generation
  Tasks.startAsyncTask(function()
    while A.running and generation==A.generation do
      local ok,err=Tasks.pcall(A.tick)
      if not ok then A.busy=false;A.status=tostring(err) end
      Tasks.sleep(15)
    end
  end)
end
function A.stop() A.running=false;A.generation=A.generation+1 end
return A
