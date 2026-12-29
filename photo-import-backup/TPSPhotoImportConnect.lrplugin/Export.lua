local M=require 'Common'
local R=require 'Ready'
local C=require 'Connection'
local App=import 'LrApplication'
local D=import 'LrDialogs'
local F=import 'LrFileUtils'
local P=import 'LrPathUtils'
local Session=import 'LrExportSession'
local Progress=import 'LrProgressScope'
M.task('TPS export to Memories',function()
  if not M.prefs.sourceRoot or not M.prefs.finishedRoot then error('Configure the TPS Lightroom connection first') end
  local c=C.read(M.prefs.sourceRoot)
  if C.key(c.finished)~=C.key(M.prefs.finishedRoot) then error('Finished path has changed. Explicitly configure the TPS connection again.') end
  if not M.prefs.autoCatalogue or C.key(App.activeCatalog():getPath())~=C.key(M.prefs.autoCatalogue) then error('Open the configured TPS editing catalogue before exporting') end
  local photos=App.activeCatalog():getTargetPhotos()
  if #photos<1 or #photos>9999 then error('Select 1–9999 approved edited JPEG photographs from one verified event') end
  local folder,event,names=nil,nil,{}
  local selected={}
  for _,photo in ipairs(photos) do
    local source=photo:getRawMetadata('path')
    if not source or F.exists(source)~='file' then error('Original photograph is unavailable') end
    local parent=P.parent(source);local name=P.leafName(source)
    if not M.safeName(name) or not M.jpeg(name) or C.key(P.parent(parent))~=C.key(c.originals) then error('Export only verified TPS Backup 1 event photographs') end
    if folder and C.key(folder)~=C.key(parent) then error('Export one event at a time') end
    folder=parent;event=P.leafName(parent)
    if selected[name:lower()] then error('Select only one version of each photograph; duplicate or virtual copy detected') end
    selected[name:lower()]=true;names[photo]=name
  end
  local item=R.marker(folder);if not item then error('TPS verification handoff is missing') end
  if C.overlap(c.finished,item.sdSource) then error('Finished photo root overlaps the SD/source folder') end
  local valid={};for _,file in ipairs(R.files(item)) do valid[P.leafName(file):lower()]=true end
  for name in pairs(selected) do if not valid[name] then error('Selected photograph is outside the verified TPS manifest') end end
  local dest=P.child(c.finished,event)
  if F.exists(dest) then error('This finished event already exists. Test exports never overwrite a published event; retain it and use a new test event.') end
  if D.confirm('Export finished photographs to TPS Memories?',#photos..' selected photographs from '..event..'\n\nFull-resolution sRGB JPEG copies, with exactly the same filenames. TPS Memories will pick up the finished event if its direct Lightroom intake is enabled.','Export approved photos','Cancel')~='ok' then return end
  -- Staging is on the destination volume, under a non-event name. Memories cannot
  -- discover renditions until the entire event directory is renamed into place.
  local stagingParent=P.child(c.finished,'.TPS-LRC-STAGING')
  F.createDirectory(stagingParent)
  local batch=F.chooseUniqueFileName(P.child(stagingParent,'TPS-'..os.date('%Y%m%d-%H%M%S')..'-'..tostring(math.random(100000,999999))))
  F.createDirectory(batch)
  local render=P.child(batch,'render');local ready=P.child(batch,'finished')
  F.createDirectory(render);F.createDirectory(ready)
  if F.exists(ready)~='directory' or F.exists(render)~='directory' then error('Cannot create an isolated export staging folder') end
  local progress=Progress{title='Rendering approved TPS photographs'}
  local session=Session{photosToExport=photos,exportSettings={
    LR_format='JPEG',LR_jpeg_quality=1,LR_export_colorSpace='sRGB',LR_size_doConstrain=false,
    LR_outputSharpeningOn=false,LR_useWatermark=false,LR_renamingTokensOn=false,
    LR_export_destinationType='specificFolder',LR_export_destinationPathPrefix=render,
    LR_export_useSubfolder=false,LR_collisionHandling='skip',
  }}
  local count=0;local results={}
  for _,rendition in session:renditions{progressScope=progress,stopIfCanceled=true} do
    if progress:isCanceled() then error('Export cancelled. Incomplete staging is hidden from Memories.') end
    local ok,file=rendition:waitForRender()
    if not ok then error('Render failed; nothing published: '..tostring(file)) end
    local name=names[rendition.photo]
    if not name or results[name:lower()] or C.key(P.parent(file))~=C.key(render) or not M.jpeg(P.leafName(file)) then error('Unexpected export rendition; nothing published') end
    local a=F.fileAttributes(file)
    if not a or not a.fileSize or a.fileSize<1 then error('Empty export rendition; nothing published') end
    local target=P.child(ready,name)
    if F.exists(target) then error('Export filename collision') end
    local moved,why=os.rename(file,target)
    if not moved then error('Could not retain exact TPS filename: '..tostring(why)) end
    results[name:lower()]=true;count=count+1
  end
  if progress:isCanceled() or count~=#photos then error('Incomplete export; no finished event published') end
  -- Recheck both the connection and collision immediately before atomic promotion.
  local current=C.read(M.prefs.sourceRoot)
  if C.key(current.finished)~=C.key(c.finished) then error('Connection changed during export; nothing published') end
  if F.exists(dest) then error('Another export published this event first; existing event kept') end
  local ok,why=os.rename(ready,dest)
  if not ok then error('Finished event not published: '..tostring(why)) end
  require('WizardAck').write('wizard-export.tsv',{event=event,folder=dest,count=count})
  progress:done()
  D.message('Finished photographs exported',count..' photographs published to:\n'..dest..'\n\nTPS Memories direct Lightroom intake normally needs 60+ seconds for stable scans and previews. The SD card, local safety cache and both backups were not modified.','info')
end)
