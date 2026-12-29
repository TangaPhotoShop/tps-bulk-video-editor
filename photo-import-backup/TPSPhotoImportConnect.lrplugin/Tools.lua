local M=require 'Common'
local D=import 'LrDialogs'
local V=import 'LrView'
M.task('TPS simple photo tools',function()
 local f=V.osFactory()
 local choice=D.presentModalDialog{title='TPS photo tools — selected working photos',contents=f:column{
  f:static_text{title='Copy 1 = protected originals. Copy 2 = Lightroom + Memories. Copy 3 = Dropbox originals.'},
  f:static_text{title='Export & replace updates copy 2. Start again restores copy 2 from copy 1.'},
 },actionVerb='Export & replace',otherVerb='Start again from original',cancelVerb='Cancel'}
 if choice=='ok'then require('Control').run(false)elseif choice=='other'then require('Control').run(true)end
end)
