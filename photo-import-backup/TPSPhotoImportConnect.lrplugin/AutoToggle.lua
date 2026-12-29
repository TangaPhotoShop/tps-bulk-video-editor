local M=require 'Common'
local A=require 'AutoImport'
local Dialogs=import 'LrDialogs'
M.task('TPS automatic import',function()
  if not M.prefs.autoRoot or not M.prefs.autoCatalogue then error('Configure automatic import first.') end
  if M.prefs.autoEnabled then
    M.prefs.autoEnabled=false
    Dialogs.message('Automatic import paused','Any current short catalogue batch may finish. Queued verified events remain available; no files are removed.','info')
  else
    if Dialogs.confirm('Resume automatic import?','Watch the configured root and central catalogue. Existing edits are preserved. Ensure automatic XMP writeback remains OFF.','Resume','Cancel')~='ok' then return end
    M.prefs.autoEnabled=true;A.start()
    Dialogs.message('Automatic import resumed','Pending verified events will be checked on the next scan.','info')
  end
end)
