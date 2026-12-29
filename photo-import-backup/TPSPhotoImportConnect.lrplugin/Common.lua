local LrTasks = import 'LrTasks'
local LrDialogs = import 'LrDialogs'
local LrFileUtils = import 'LrFileUtils'
local LrPathUtils = import 'LrPathUtils'
local LrPrefs = import 'LrPrefs'
local M = {}
M.prefs = LrPrefs.prefsForPlugin()
M.codes = {'ATV','SAND','DOL','SUN','PORT','WHALE','GROUP','OTHER'}
M.defaults = {ATV='TPS ATV', SAND='TPS Desert', DOL='TPS Dolphin', SUN='TPS Sunset', PORT='TPS Portraits', WHALE='TPS Whale'}
function M.task(title, fn)
  LrTasks.startAsyncTask(function()
    local ok, err = LrTasks.pcall(fn)
    if not ok then LrDialogs.message(title, tostring(err), 'critical') end
  end)
end
function M.chooseFolder(title, initial)
  local chosen = LrDialogs.runOpenPanel{
    title=title, prompt='Choose folder', canChooseFiles=false, canChooseDirectories=true,
    allowsMultipleSelection=false, canCreateDirectories=false, initialDirectory=initial
  }
  if chosen then return chosen[1] end
end
function M.eventCode(name)
  local code = name:match('^%d%d%-%a%a%a%-%d%d%d%d%-(%a+)%-')
  if not code then return nil end
  code=code:upper()
  for _, v in ipairs(M.codes) do if v==code then return code end end
end
function M.safeName(name)
  return name and #name>0 and #name<=180 and not name:find('[\\/:*?"<>|%c]') and not name:find('[%. ]$') and name~='.' and name~='..'
end
function M.jpeg(name) return name:lower():match('%.jpe?g$') ~= nil end
function M.inboxAllowed(p) return false end
return M
