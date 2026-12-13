"""Small bounded scan of the original endpoint-pair consumers, not all disassembly."""
from roster_room_loop_playback_probe import *
def main():
 import capstone
 p=NativePE('UnityPlayer.dll');bounds=set()
 for s in p.pe.sections:
  if not s.Characteristics&0x20000000:continue
  code=s.get_data();at=0
  while True:
   at=code.find(b'\x38\x09\x00\x00',at)
   if at<0:break
   rva=s.VirtualAddress+at;at+=1;bound=p.function(rva)
   if bound and 0xb00000<=bound[0]<=0x1400000:bounds.add(bound)
 refs=[]
 for a,b in sorted(bounds):
  ins=list(p.block(a,b));hits=[i for i in ins if any(o.type==capstone.CS_OP_MEM and o.mem.disp==0x938 for o in i.operands)]
  if hits:
   retained=a in [0x13ec6f0,0x13ec8b0,0xbb4810,0xb99795];refs.append(dict(function=[hex(a),hex(b)],hits=[hex(i.address-p.base) for i in hits],retainedConnectedExcerpt=retained))
   if retained:write(WORK/f'endpoint-consumer-{a:x}.json',block(p,a,b))
 write(WORK/'endpoint-consumers.json',refs);print(json.dumps(refs))
if __name__=='__main__':main()
