local M=require 'Common'
local A=require 'AutoImport'
local C=require 'Connection'
local App=import 'LrApplication'
local Dialogs=import 'LrDialogs'
M.task('TPS configure automatic import',function()
  if A.busy then error('Wait for the current Lightroom event to finish before changing settings.') end
  local root=M.chooseFolder('Choose the TPS Photo Import & Backup BACKUP 1 parent folder',M.prefs.autoRoot or M.prefs.originalParent)
  if not root then return end
  local connection=C.read(root)
  local catalog=App.activeCatalog():getPath()
  local items=A.scan(root)
  local answer=Dialogs.confirm('Enable automatic TPS import?',
    'Original folder: '..root..'\nCatalogue: '..catalog..'\n'..#items..' verified event folder(s) are already present.\n\nBefore enabling, turn OFF Automatically write changes into XMP in Lightroom Catalogue Settings > Metadata. Keep the catalogue on this central editing PC only.\n\nNew photos will use the activity preset. Existing catalogue photos will not be re-edited. Exports remain manual.',
    'Watch NEW events only','Cancel','Include existing verified events')
  if answer=='cancel' then return end
  if answer=='other' and Dialogs.confirm('Include existing events?',tostring(#items)..' verified event folder(s) may be imported. Use only the intended test or production catalogue.','Include verified events','Cancel')~='ok' then return end
  A.configure(root,catalog,answer=='other')
  M.prefs.sourceRoot=connection.originals;M.prefs.finishedRoot=connection.finished
  A.start()
  Dialogs.message('TPS automatic import enabled','Event preset mappings must be configured. Unmapped activities wait instead of importing without the correct preset. Check TPS: Auto import status. Lightroom Classic must remain open.','info')
end)
