local M=require 'Common'
local R=require 'Ready'
local App=import 'LrApplication'
local Dialogs=import 'LrDialogs'
M.task('TPS latest imported event',function()
  local folder=M.prefs.autoLatest
  if not folder then error('No automatic import completed yet. Use TPS: Auto import status.') end
  local catalog=App.activeCatalog()
  if not M.prefs.autoCatalogue or R.key(catalog:getPath())~=R.key(M.prefs.autoCatalogue) then error('Open the configured central catalogue.') end
  local item=R.marker(folder)
  if not item then error('The latest event folder is no longer available.') end
  local selected={}
  for _,path in ipairs(R.files(item)) do local photo=catalog:findPhotoByPath(path);if photo then selected[#selected+1]=photo end end
  if #selected==0 then error('The event is not in the catalogue.') end
  local source=catalog:getFolderByPath(folder)
  if source then catalog:setActiveSources({source}) end
  catalog:setSelectedPhotos(selected[1],selected)
  Dialogs.message('Latest imported event',item.event..'\n'..#selected..' photos selected. Make adjustments, then use TPS: Export edited photographs.','info')
end)
