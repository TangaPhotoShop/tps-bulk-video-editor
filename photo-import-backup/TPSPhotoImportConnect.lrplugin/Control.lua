-- Rendering precedes reset; a journal keeps the old Develop settings until commit/recovery.
local M=require 'Common'
local C=require 'Connection'
local R=require 'Ready'
local App=import 'LrApplication'
local F=import 'LrFileUtils'
local P=import 'LrPathUtils'
local D=import 'LrDialogs'
local H=import 'LrHttp'
local Tasks=import 'LrTasks'
local Develop=import 'LrDevelopController'
local View=import 'LrApplicationView'
local Session=import 'LrExportSession'
local Progress=import 'LrProgressScope'
local X={}
function X.call(op,fields,names)
 local base=os.getenv('LOCALAPPDATA');if not base then error('Windows LOCALAPPDATA is unavailable')end
 local descriptor=P.child(P.child(base,'TPSPhotoImportThreeCopyTEST'),'three-controller.tsv')
 local s=F.readFile(descriptor)or''
 local url,token=s:match('^TPS%-THREE%-CONTROL%-1\n(http://127%.0%.0%.1:8891/control)\n([a-f0-9]+)\n$')
 if not url or #token~=64 then error('Open the new TPS three-copy app and keep it running.')end
 local body=op..'\n'
 for k,v in pairs(fields or{})do v=tostring(v);if v:find('[\r\n\t%z]')then error('Invalid control field')end;body=body..k..'\t'..v..'\n'end
 for _,v in ipairs(names or{})do body=body..'NAME\t'..v..'\n'end
 local reply=H.post(url,body,{{field='Content-Type',value='text/plain; charset=utf-8'},{field='X-TPS-Control',value=token}},45)
 if type(reply)~='string'or reply:sub(1,3)~='OK\n' then error(type(reply)=='string' and reply:gsub('^ERROR\n','')or'TPS control service unavailable; keep recovery data.')end
 local result={};for k,v in reply:sub(4):gmatch('([A-Z]+)\t([^\n]+)\n')do result[k]=v end;return result
end
local function restoreSettings(catalog,pending)
 local result=catalog:withWriteAccessDo('TPS recover previous Develop settings',function()
  for _,x in ipairs(pending.photos)do local p=catalog:findPhotoByPath(x.path);if not p then error('Recovery photo is missing from this catalogue')end;p:applyDevelopSettings(x.settings,'TPS recovered edits')end
 end,{timeout=10})
 if result~='executed'then error('Catalogue is busy. Run Recover again.')end
end
local function resetPhotos(catalog,photos)
 View.switchToModule('develop');Tasks.sleep(0.5)
 for _,photo in ipairs(photos)do
  catalog:setSelectedPhotos(photo,{photo});Tasks.sleep(0.3)
  if catalog:getTargetPhoto()~=photo then error('Lightroom selection changed; replacement stopped')end
  Develop.resetAllDevelopAdjustments();Tasks.sleep(0.3)
  local s=photo:getDevelopSettings()
  -- Custom JPEG defaults must not apply the baked exposure/crop twice.
  for _,k in ipairs({'Exposure2012','Contrast2012','Highlights2012','Shadows2012','Whites2012','Blacks2012','Clarity2012','Texture','Dehaze','Vibrance','Saturation','StraightenAngle','CropAngle','IncrementalTemperature','IncrementalTint'})do
   if type(s[k])=='number'and math.abs(s[k])>0.00001 then error('Lightroom reset has non-neutral JPEG defaults ('..k..'). Set neutral JPEG defaults, then retry.')end
  end
  if s.HasCrop==true or s.CropTop and s.CropTop~=0 or s.CropLeft and s.CropLeft~=0 or s.CropBottom and s.CropBottom~=1 or s.CropRight and s.CropRight~=1 then error('Lightroom crop did not reset; replacement stopped')end
  for _,k in ipairs({'GradientBasedCorrections','CircularGradientBasedCorrections','PaintBasedCorrections','RetouchAreas','MaskGroupBasedCorrections'})do if type(s[k])=='table'and next(s[k])then error('Local Lightroom adjustments did not reset; replacement stopped')end end
 end
end
function X.recover()
 local pending=M.prefs.pendingReplace
 if not pending then
  local photos=App.activeCatalog():getTargetPhotos();if #photos<1 then error('Select a photo from the interrupted event first')end
  local event=P.leafName(P.parent(photos[1]:getRawMetadata('path')));local tx=X.call('PENDING',{EVENT=event})
  if tx.STATE=='NONE'then D.message('TPS recovery','No interrupted replacement for this event.','info');return end
  -- Before reset, a lost PREPARE reply has no saved settings and can still be rolled back.
  if tx.STATE~='PREPARED'and tx.STATE~='WAITING_FOR_RECOVERY'then error('Use the original Lightroom catalogue/workstation to recover its saved Develop settings.')end
  X.call('ABORT',{EVENT=event,TX=tx.TX});D.message('TPS recovery','Temporary export cleared. Working files were kept.','info');return
 end
 local catalog=App.activeCatalog();if C.key(catalog:getPath())~=C.key(pending.catalog)then error('Open the original TPS catalogue to recover its saved Develop settings.')end
 local state=X.call('STATUS',{EVENT=pending.event,TX=pending.tx})
 if state.STATE=='COMMITTING'then local finished=X.call('COMMIT',{EVENT=pending.event,TX=pending.tx});if finished.STATE~='COMPLETE'then error('Publication is not complete; keep recovery settings and retry.')end
 elseif state.STATE~='COMPLETE'then X.call('ABORT',{EVENT=pending.event,TX=pending.tx});restoreSettings(catalog,pending)end
 M.prefs.pendingReplace=nil
 D.message('TPS recovery','Recovery completed. Temporary rollback files cleared.','info')
end
function X.run(restore)
 if M.prefs.pendingReplace then error('Use TPS: Recover interrupted replacement first.')end
 local catalog=App.activeCatalog()
 if not M.prefs.autoCatalogue or C.key(catalog:getPath())~=C.key(M.prefs.autoCatalogue)then error('Open the configured TPS editing catalogue first')end
 local c=C.read(M.prefs.autoRoot);local photos=catalog:getTargetPhotos()
 if #photos<1 or #photos>9999 then error('Select 1–9999 working photographs from one event')end
 local event,folder,names,map=nil,nil,{},{}
 for _,p in ipairs(photos)do
  local source=p:getRawMetadata('path');local parent=P.parent(source);local name=P.leafName(source)
  if p:getRawMetadata('isVirtualCopy') or not M.safeName(name)or not M.jpeg(name)or C.key(P.parent(parent))~=C.key(c.working)then error('Select physical JPEG photographs from TPS copy 2 only')end
  if folder and C.key(folder)~=C.key(parent)then error('Select one event at a time')end
  if map[name:lower()]then error('Duplicate or virtual copy selected')end
  folder=parent;event=P.leafName(parent);names[#names+1]=name;map[name:lower()]=true
 end
 R.files(assert(R.marker(folder),'Missing verified working manifest'))
 local title=restore and'Start again from original?'or'Export & replace working files?'
 local detail=restore and'The selected working photos and Lightroom adjustments will be reset to the protected originals. They leave Memories until edited and exported again.'or'The selected edits will be baked into copy 2, using the same filenames. Applied Lightroom adjustments will then be cleared. To undo later, use Start again from original.'
 if D.confirm(title,detail..'\n\n'..#photos..' photo(s). Copies 1 and 3 remain originals.',restore and'Start again from original'or'Export & replace','Cancel')~='ok'then return end
 local stage,tx=nil,nil
 local ok,why=Tasks.pcall(function()
  if not restore then
   stage=X.call('ALLOCATE').STAGE;local render=P.child(stage,'new');local progress=Progress{title='TPS rendering selected edits'}
   local session=Session{photosToExport=photos,exportSettings={LR_format='JPEG',LR_jpeg_quality=1,LR_export_colorSpace='sRGB',LR_size_doConstrain=false,LR_outputSharpeningOn=false,LR_useWatermark=false,LR_renamingTokensOn=false,LR_export_destinationType='specificFolder',LR_export_destinationPathPrefix=render,LR_export_useSubfolder=false,LR_collisionHandling='skip'}}
   local count,seen=0,{}
   for _,rendition in session:renditions{progressScope=progress,stopIfCanceled=true}do
    if progress:isCanceled()then error('Export cancelled')end
    local rendered,file=rendition:waitForRender();if not rendered then error('Render failed: '..tostring(file))end
    local name=P.leafName(rendition.photo:getRawMetadata('path'))
    if seen[name:lower()]or not map[name:lower()]or C.key(P.parent(file))~=C.key(render)then error('Unexpected Lightroom rendition')end
    local target=P.child(render,name)
    if file~=target then
     -- Case-only rename uses an intermediate filename on Windows.
     local tmp=P.child(render,'TPS-rename-'..count..'.tmp');assert(os.rename(file,tmp));assert(os.rename(tmp,target))
    end
    seen[name:lower()]=true;count=count+1
   end
   progress:done();if count~=#photos then error('Incomplete render; working files kept')end
  end
  local prepared=X.call(restore and'RESTORE'or'PREPARE',{EVENT=event,STAGE=stage},names);tx=prepared.TX;stage=prepared.STAGE
  local pending={tx=tx,event=event,catalog=catalog:getPath(),photos={}}
  for _,p in ipairs(photos)do pending.photos[#pending.photos+1]={path=p:getRawMetadata('path'),settings=p:getDevelopSettings()}end
  M.prefs.pendingReplace=pending
  resetPhotos(catalog,photos)
  local applied=X.call('APPLY',{EVENT=event,TX=tx});if applied.STATE~='APPLIED'then error('Replacement was interrupted; restore previous Develop settings before continuing.')end
  local finished=X.call('COMMIT',{EVENT=event,TX=tx});if finished.STATE~='COMPLETE'then error('Publication did not complete; keep recovery settings.')end
  M.prefs.pendingReplace=nil
 end)
 if not ok then
  if tx then
   local recovered,err=Tasks.pcall(X.recover)
   if not recovered then error(tostring(why)..'\n\nRecovery pending: '..tostring(err)..'\nKeep TPS and this catalogue. Use Recover interrupted replacement.')end
  elseif stage then
   -- If PREPARE reply was lost, recovery must inspect the event instead of discarding its stage.
   local pendingOk,pending=Tasks.pcall(X.call,'PENDING',{EVENT=event})
   if pendingOk and pending.STATE~='NONE'then Tasks.pcall(X.call,'ABORT',{EVENT=event,TX=pending.TX})else Tasks.pcall(X.call,'CLEAN',{STAGE=stage})end
  end
  error(why)
 end
 catalog:setSelectedPhotos(photos[1],photos)
 require('WizardAck').write(restore and'wizard-restore.tsv'or'wizard-export.tsv',{event=event,folder=folder,count=#photos})
 D.message(restore and'Original restored'or'Working photos updated',restore and'The selected copy 2 files are original again. Edit and export when ready.'or'The selected copy 2 files were replaced and approved for Memories. Check the image in Develop and in Memories.','info')
end
return X
