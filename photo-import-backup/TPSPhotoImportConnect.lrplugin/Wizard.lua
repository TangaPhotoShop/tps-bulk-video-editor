local M=require 'Common'
local C=require 'Connection'
local A=require 'AutoImport'
local W=require 'WizardAck'
local F=import 'LrFileUtils'
local P=import 'LrPathUtils'
local App=import 'LrApplication'
local D=import 'LrDialogs'
M.task('TPS guided setup',function()
 local state=W.root();if not state then error('Click Prepare automatically in the TPS setup wizard first.')end
 local root=F.readFile(P.child(state,'wizard-originals.txt')):gsub('[\r\n]+$','')
 local c=C.read(root);local catalogue=App.activeCatalog():getPath()
 local list=A.scan(root)
 if D.confirm('Connect this Lightroom catalogue?',
 'Catalogue: '..catalogue..'\nVerified originals: '..root..'\nFinished photos: '..c.finished..'\n\nTurn OFF automatic XMP writeback in Catalogue Settings first. Existing presets are kept; unmapped activities will import as shot. '..#list..' existing verified events can be imported. Existing catalogue photographs retain their edits.',
 'XMP is off — connect','Cancel')~='ok'then return end
 for _,code in ipairs(M.codes)do if not M.prefs['preset_'..code]or M.prefs['preset_'..code]==''then M.prefs['preset_'..code]='__TPS_NONE__'end end
 A.configure(root,catalogue,true);M.prefs.sourceRoot=c.originals;M.prefs.finishedRoot=c.finished;A.start()
 W.write('wizard-lrc.tsv',{originals=root,catalogue=catalogue,finished=c.finished})
 D.message('TPS connected','Return to the TPS wizard and run the sample import. Lightroom will watch this folder automatically.','info')
end)
