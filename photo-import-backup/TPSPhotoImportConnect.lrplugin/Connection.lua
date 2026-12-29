local F=import 'LrFileUtils'
local P=import 'LrPathUtils'
local C={}
function C.key(p) return P.standardizePath(p):gsub('[/\\]+$',''):gsub('\\','/'):lower() end
function C.overlap(a,b)
  a=C.key(a);b=C.key(b)
  return a==b or a:sub(1,#b+1)==b..'/' or b:sub(1,#a+1)==a..'/'
end
function C.read(root)
  local file=P.child(root,'TPS-LRC-CONNECTION.tsv')
  local a=F.fileAttributes(file)
  if F.exists(file)~='file' or not a or a.fileSize<1 or a.fileSize>32768 then error('Save the Lightroom connection in TPS Photo Import & Backup Admin first.') end
  local body=F.readFile(file)
  if type(body)~='string' or #body~=a.fileSize or body:find('\r') or body:find('%z') or body:sub(-1)~='\n' then error('Incomplete TPS Lightroom connection') end
  local lines={};for line in body:gmatch('([^\n]*)\n') do lines[#lines+1]=line end
  if lines[1]~='TPS-LRC-CONNECTION-1' or lines[#lines]~='END' then error('Incorrect TPS Lightroom connection') end
  local c={protected={}}
  for i=2,#lines-1 do
    local label,value=lines[i]:match('^([A-Z]+)\t([^\t]+)$')
    if not value or not P.isAbsolute(value) then error('Invalid TPS connection path') end
    if label=='ORIGINALS' and not c.originals then c.originals=value
    elseif label=='FINISHED' and not c.finished then c.finished=value
    elseif label=='PROTECTED' then c.protected[#c.protected+1]=value
    else error('Duplicate or unknown TPS connection field') end
  end
  if not c.originals or not c.finished or C.key(c.originals)~=C.key(root) or #c.protected<3 then error('TPS Lightroom connection does not match this original root') end
  for _,path in ipairs(c.protected) do if C.overlap(path,c.finished) then error('Finished photographs overlap protected originals or backups') end end
  if C.overlap(c.originals,c.finished) or F.exists(c.finished)~='directory' then error('Finished photo folder is unavailable or unsafe') end
  return c
end
return C
