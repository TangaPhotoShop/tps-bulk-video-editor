local M=require 'Common'
local A=require 'AutoImport'
local Dialogs=import 'LrDialogs'
M.task('TPS auto import status',function()
  local p=M.prefs
  local text=(p.autoEnabled and 'ENABLED' or 'PAUSED / NOT CONFIGURED')..'\n'..A.status
    ..'\n\nOriginal folder: '..(p.autoRoot or 'Not configured')
    ..'\nCatalogue: '..(p.autoCatalogue or 'Not configured')
    ..'\nEvents waiting: '..tostring(A.pending)
    ..'\nLatest import: '..(A.last~='' and A.last or p.autoLatest or 'None')
  if #A.issues>0 then text=text..'\n\nNeeds attention:\n'..table.concat(A.issues,'\n') end
  Dialogs.message('TPS automatic import status',text,'info')
end)
