local F=import 'LrFileUtils'
local P=import 'LrPathUtils'
local C={}
function C.key(p)return P.standardizePath(p):gsub('[/\\]+$',''):gsub('\\','/'):lower()end
function C.overlap(a,b)a=C.key(a);b=C.key(b);return a==b or a:sub(1,#b+1)==b..'/' or b:sub(1,#a+1)==a..'/' end
function C.read(root)
 local file=P.child(root,'TPS-THREE-CONNECTION.tsv');local a=F.fileAttributes(file)
 if F.exists(file)~='file' or not a or a.fileSize>32768 then error('Prepare the three-copy connection in TPS Setup first.')end
 local s=F.readFile(file);if not s or s:find('[\r%z]')or s:sub(-1)~='\n' then error('Incomplete TPS connection')end
 local working,original=s:match('^TPS%-THREE%-CONNECTION%-1\nWORKING\t([^\n\t]+)\nORIGINAL\t([^\n\t]+)\nEND\n$')
 if not working or not P.isAbsolute(working)or not P.isAbsolute(original)or C.key(working)~=C.key(root)or C.overlap(working,original)or F.exists(original)~='directory' then error('Unsafe three-copy connection')end
 return {originals=working,working=working,finished=working,protectedOriginal=original}
end
return C
