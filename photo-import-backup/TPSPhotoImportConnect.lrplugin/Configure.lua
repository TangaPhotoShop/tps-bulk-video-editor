local M=require 'Common'
local C=require 'Connection'
local D=import 'LrDialogs'
M.task('TPS Lightroom connection',function()
  local root=M.chooseFolder('Select the Working (copy 2) parent from TPS Photo Import & Backup Admin',M.prefs.autoRoot)
  if not root then return end
  local c=C.read(root)
  if D.confirm('Use this TPS test connection?','Lightroom working copy 2: '..c.originals..'\nFinished photographs: '..c.finished..'\n\nEdited copies will keep their TPS filenames. Copy 1 originals are protected. Copy 2 is replaced only through TPS Photo tools.','Save','Cancel')~='ok' then return end
  M.prefs.sourceRoot=c.originals;M.prefs.finishedRoot=c.finished
  D.message('TPS connection saved','Configure automatic import and activity presets next. Export approved photographs with TPS: Export edited photographs to Memories.','info')
end)
