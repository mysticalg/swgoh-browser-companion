import struct,re
p=r'C:\Program Files\EA Games\SWGoH\SWGoH_Data\il2cpp_data\Metadata\global-metadata.dat'
b=open(p,'rb').read(); h=struct.unpack_from('<95I',b)
# sections are offset/count pairs after magic/version; inspect triples used by repo
secs=[(h[i],h[i+1]) for i in range(2,95,3)]
# string data is section 2 in existing tools
strbase=h[8]
def txt(i):
 if i<0 or strbase+i>=len(b):return ''
 e=b.find(b'\0',strbase+i)
 return b[strbase+i:e].decode('utf8','replace')
print('sections',len(secs),'stringbase',strbase)
# find methods; repo evidence says method index *32 at section 5
methods=secs[5]
types=secs[19]
# type first name index, methodStart at byte 48; fields count etc around 48
method_to_type={}
for ti in range(types[1]//82):
 off=types[0]+ti*82
 if off+56>len(b):break
 name=txt(struct.unpack_from('<I',b,off)[0])
 ms,mc=struct.unpack_from('<II',b,off+48)
 if mc and ms<methods[1]//32:
  for mi in range(ms,ms+mc): method_to_type[mi]=(ti,name)
for mi in range(methods[1]//32):
 off=methods[0]+mi*32
 name=txt(struct.unpack_from('<I',b,off)[0])
 if any(x.lower() in name.lower() for x in ('guild','updateguild','createexchange','memberrequest','description')):
  ti,tn=method_to_type.get(mi,(-1,'')); print(mi,name,ti,tn, 'raw',struct.unpack_from('<8I',b,off))

