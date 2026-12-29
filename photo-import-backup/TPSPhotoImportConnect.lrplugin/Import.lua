local M=require 'Common'
local R=require 'Ready'
local C=require 'Connection'
local A=require 'AutoImport'
local App=import 'LrApplication'
local D=import 'LrDialogs'
local P=import 'LrPathUtils'
M.task('TPS import verified event',function()
  local folder=M.chooseFolder('Choose a fully verified TPS Backup 1 event',M.prefs.autoRoot)
  if not folder then return end
  local c=C.read(P.parent(folder))
  local item=R.marker(folder)
  if not item then error('No completed TPS three-copy handoff for this event') end
  local preset,reason=A.preset(item.code)
  if reason then error(reason) end
  if D.confirm('Import '..item.event,tostring(item.count)..' verified TPS JPEGs will be added by reference. Existing catalogue photographs keep their edits.','Import','Cancel')~='ok' then return end
  local catalog=App.activeCatalog()
  if not M.prefs.autoCatalogue or R.key(catalog:getPath())~=R.key(M.prefs.autoCatalogue) then error('Configure automatic import for this catalogue first') end
  local done,added,existing=A.importEvent(catalog,item,preset)
  if not done then error('Lightroom busy or paused; enable automatic import and retry') end
  local ledger={};if type(M.prefs.autoLedger)=='table' then for k,v in pairs(M.prefs.autoLedger) do ledger[k]=v end end
  ledger[item.job]='done';M.prefs.autoLedger=ledger;M.prefs.autoLatest=folder
  D.message('TPS import complete',added..' added; '..existing..' already catalogued.','info')
end)
