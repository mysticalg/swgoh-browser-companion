import struct,re
p=r'C:\Program Files\EA Games\SWGoH\SWGoH_Data\il2cpp_data\Metadata\global-metadata.dat';b=open(p,'rb').read();h=struct.unpack_from('<95I',b);secs=[(h[i],h[i+1]) for i in range(2,95,3)]
so,sl=secs[2]; stringmap={}
for m in re.finditer(rb'[ -~]{1,}',b[so:so+sl]): stringmap[m.start()]=m.group().decode('utf8','replace')
def txt(i):return stringmap.get(i,'')
methods=secs[5];types=secs[19]; method_to_type={}
for ti in range(types[1]//82):
 off=types[0]+ti*82
 name=txt(struct.unpack_from('<I',b,off)[0]);ms,mc=struct.unpack_from('<II',b,off+48)
 if mc and ms<methods[1]//32:
  for mi in range(ms,min(ms+mc,methods[1]//32)):method_to_type[mi]=(ti,name)
for mi in range(methods[1]//32):
 off=methods[0]+mi*32;name=txt(struct.unpack_from('<I',b,off)[0])
 if any(x.lower() in name.lower() for x in ('guild','updateguild','createexchange','memberrequest','description')):
  ti,tn=method_to_type.get(mi,(-1,''));print(mi,name,ti,tn,'raw',struct.unpack_from('<8I',b,off))
