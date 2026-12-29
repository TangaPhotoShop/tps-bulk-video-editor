local P=import 'LrPathUtils'
local F=import 'LrFileUtils'
local M={}
function M.root()
 local base=os.getenv('LOCALAPPDATA');if not base then return nil end
 local root=P.child(base,'TPSPhotoImportBackupLRCTest1')
 if F.exists(P.child(root,'wizard-originals.txt'))~='file' then return nil end
 return root
end
function M.write(name,values)
 local root=M.root();if not root then return end
 local path=P.child(root,name);local tmp=path..'.tmp'
 local h=io.open(tmp,'wb');if not h then return end
 h:write('TPS-WIZARD-1\n')
 for k,v in pairs(values)do
  v=tostring(v);if v:find('[\r\n\t]')then h:close();return end
  h:write(k,'\t',v,'\n')
 end
 h:close();os.remove(path);os.rename(tmp,path)
end
return M
