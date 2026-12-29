local M=require 'Common'
local LrApplication=import 'LrApplication'
local LrDialogs=import 'LrDialogs'
local LrBinding=import 'LrBinding'
local LrView=import 'LrView'
local LrFunctionContext=import 'LrFunctionContext'
M.task('TPS event presets',function()
  LrFunctionContext.callWithContext('TPS presets',function(context)
    local f=LrView.osFactory()
    local props=LrBinding.makePropertyTable(context)
    local items={{title='Not configured (auto import waits)',value=''},{title='Import as shot — no preset',value='__TPS_NONE__'}}
    for _, folder in ipairs(LrApplication.developPresetFolders()) do
      for _, preset in ipairs(folder:getDevelopPresets()) do
        items[#items+1]={title=folder:getName()..' / '..preset:getName(),value=preset:getUuid()}
      end
    end
    local labels={ATV='ATV Quad Bikes',SAND='Desert Safari',DOL='Dolphin Feeding',SUN='Sunset Photos',PORT='Family Portraits',WHALE='Whale Watching'}
    local controls={}
    for _, code in ipairs(M.codes) do
      props[code]=M.prefs['preset_'..code] or ''
      controls[#controls+1]=f:row{
        f:static_text{title=labels[code] or code,width=145},
        f:popup_menu{items=items,value=LrView.bind(code),width=350},
      }
    end
    local spec={bind_to_object=props}
    for _, row in ipairs(controls) do spec[#spec+1]=row end
    local contents=f:column(spec)
    local result=LrDialogs.presentModalDialog{title='TPS Memories event presets',contents=contents,actionVerb='Save mappings'}
    if result=='ok' then for _, code in ipairs(M.codes) do M.prefs['preset_'..code]=props[code] end end
  end)
end)
