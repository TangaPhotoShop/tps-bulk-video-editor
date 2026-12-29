-- Explicit TPS filenames; no sequential renumbering and no SD/cache access.
local M=require 'Common'
local F=import 'LrFileUtils'
local P=import 'LrPathUtils'
local R={}
function R.key(p) return P.standardizePath(p):gsub('[/\\]+$',''):gsub('\\','/'):lower() end
local function read(p)
  if F.exists(p)~='file' then return nil end
  local a=F.fileAttributes(p)
  if not a or not a.fileSize or a.fileSize<1 or a.fileSize>4000000 then error('Invalid TPS ready manifest size') end
  local s=F.readFile(p)
  if type(s)~='string' or #s~=a.fileSize or s:find('\r') or s:find('%z') or s:sub(-1)~='\n' then error('Incomplete TPS ready manifest') end
  return s
end
function R.marker(folder)
  if F.exists(P.child(folder,'.TPS-TRANSACTION.json')) then error('TPS replacement is pending recovery') end
  local event=P.leafName(folder)
  local code=M.eventCode(event)
  if not M.safeName(event) or not code then return nil end
  local body=read(P.child(folder,'TPS-LRC-READY.tsv'))
  if not body then return nil end
  local lines={};for line in body:gmatch('([^\n]*)\n') do lines[#lines+1]=line end
  local function value(index,label)
    local prefix=label..'\t';local line=lines[index] or ''
    local v=line:sub(#prefix+1)
    if line:sub(1,#prefix)~=prefix or v=='' or v:find('\t') then error('Malformed TPS '..label..' record') end
    return v
  end
  if lines[1]~='TPS-THREE-LRC-1' or value(2,'EVENT')~=event then error('Wrong TPS ready manifest event/schema') end
  local job=value(3,'JOB');if not job:match('^TPSIMP%-%w[%w%-]*$') or #job>100 then error('Invalid TPS job identity') end
  local created=value(4,'CREATED');if not created:match('^%d%d%d%d%-%d%d%-%d%dT') then error('Invalid creation date') end
  local count=tonumber(value(5,'COUNT'))
  if not count or count%1~=0 or count<1 or count>9999 or #lines~=count+7 or lines[#lines]~='END\t'..count then error('Incomplete TPS ready manifest') end
  local sdSource=value(6,'SOURCE');if not P.isAbsolute(sdSource) then error('Invalid original source path') end
  local entries,seen={},{}
  for i=1,count do
    local name,size,hash=lines[i+6]:match('^FILE\t([^\t]+)\t(%d+)\t([a-f0-9]+)$')
    if not name or not M.safeName(name) or not M.jpeg(name) or name:sub(1,#event+1)~=event..'-' or #hash~=64 or seen[name:lower()] then error('Invalid or duplicate ready photograph') end
    local suffix=name:sub(#event+2):gsub('%.[^.]+$','')
    if not suffix:match('^%d+$') and not suffix:match('^%d+%-%d+$') then error('Invalid camera file number') end
    size=tonumber(size);if not size or size<1 or size>9007199254740991 then error('Invalid photograph size') end
    seen[name:lower()]=true;entries[#entries+1]={name=name,size=size,sha256=hash}
  end
  return {event=event,folder=folder,code=code,job=job,count=count,created=created,entries=entries,body=body,sdSource=sdSource}
end
function R.files(item)
  local files,expected={},{}
  local current=R.marker(item.folder)
  if not current or current.body~=item.body then error('TPS verification marker changed; wait and retry') end
  for _,entry in ipairs(item.entries) do expected[entry.name:lower()]=entry end
  local count=0
  for file in F.files(item.folder) do
    local name=P.leafName(file)
    if name:lower():match('%.tpspartial$') then error('Incomplete TPS copy is still present') end
    if M.jpeg(name) then
      local entry=expected[name:lower()]
      if not entry or name~=entry.name then error('Unexpected photograph in verified TPS event') end
      count=count+1
    end
  end
  if count~=item.count then error('TPS verified photograph count differs from the event folder') end
  for _,entry in ipairs(item.entries) do
    local file=P.child(item.folder,entry.name)
    local a=F.fileAttributes(file)
    if F.exists(file)~='file' or not a or a.fileSize~=entry.size or R.key(P.parent(file))~=R.key(item.folder) then error('Verified TPS original missing or changed: '..entry.name) end
    files[#files+1]=file
  end
  return files
end
return R
