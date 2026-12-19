"""Original installed single-index bone-weight branch, offline private VM only."""
from roster_room_skin_recovery_source import *
from roster_room_pose_remaining15_native import image,disasm
from export_cantina_mandalorian_grounded import NativeMathOracle
import unicorn as uc
SIZES={0:4,1:2,2:1,3:1,4:2,5:2,6:1,7:1,8:2,9:2,10:4,11:4}
def stream_layout(channels,count):
 rows=[];offset=0
 for s in range(1+max(c['stream'] for c in channels)):
  active=[(i,c) for i,c in enumerate(channels) if c['stream']==s and c['dimension']&15];stride=sum((c['dimension']&15)*SIZES[c['format']] for i,c in active);mask=sum(1<<i for i,c in active);rows.append(dict(channelMask=mask,offset=offset,stride=stride));offset=(offset+count*stride+15)&~15
 return rows
def decode_single_index(tree):
 v=tree['m_VertexData'];channels=v['m_Channels'];n=v['m_VertexCount'];streams=stream_layout(channels,n)
 if len(channels)!=14 or channels[12]['dimension']!=0 or channels[13]['dimension']!=1 or channels[13]['format']!=10:raise ValueError('Not the proven original implicit-single-weight layout')
 c=channels[13];s=streams[c['stream']]
 if c['offset']!=0 or s['channelMask']!=0x2000 or s['stride']!=4:raise ValueError('Not the proven dedicated UInt32 index stream')
 if tree['m_VariableBoneCountWeights']['m_Data'] or tree['m_CompressedMesh']['m_Weights']['m_NumItems'] or tree['m_StreamData']['size']:raise ValueError('Additional compressed/variable/external skin source requires a separate decoder')
 raw=bytes(v['m_DataSize']);at=s['offset']
 if at+n*4>len(raw):raise ValueError('Truncated original index bytes')
 indices=np.frombuffer(raw,dtype='<u4',count=n,offset=at).copy().reshape(n,1)
 if indices.max(initial=0)>=len(tree['m_BindPose']):raise ValueError('Original bone index outside original bind table')
 return indices,np.ones((n,1),dtype='<f4'),streams,dict(offset=at,bytes=n*4,sha256=sha(raw[at:at+n*4]),format=10,dimension=1,encoding='original UInt32 index + native implicit IEEE754 weight 1.0; no quantization/remapping')
class OriginalSingleWeightCPU:
 def __init__(self):
  self.c=NativeMathOracle();c=self.c
  for handle in list(c.uc._callbacks):c.uc.hook_del(handle)
  self.blocks=set();self.stubs=[]
  def audit(vm,address,size,_):
   rva=address-c.base;self.blocks.add(rva)
   if rva==0x1c4cba0:
    # ABI memcpy-family helper only; no native allocator or OS callback.
    dest=vm.reg_read(c.reg.UC_X86_REG_RCX);value=vm.reg_read(c.reg.UC_X86_REG_RDX)&255;n=vm.reg_read(c.reg.UC_X86_REG_R8)
    if n>100000 or not c.ram<=dest<dest+n<c.ram+0x300000:raise ValueError('memset outside private fixture')
    c.bytes(dest,bytes([value])*n);sp=vm.reg_read(c.reg.UC_X86_REG_RSP);ret=struct.unpack('<Q',vm.mem_read(sp,8))[0];vm.reg_write(c.reg.UC_X86_REG_RAX,dest);vm.reg_write(c.reg.UC_X86_REG_RSP,sp+8);vm.reg_write(c.reg.UC_X86_REG_RIP,ret);self.stubs.append(dict(function='memset',value=value,bytes=n));return
   if not any(lo<=rva<hi for lo,hi in [(0x135cf40,0x135d174),(0x4cd7c0,0x4cdde0),(0xa2820,0xa28f5)]):raise RuntimeError('Original skin proof left bounded ranges '+hex(rva))
  c.uc.hook_add(uc.UC_HOOK_BLOCK,audit)
 def decode(self,tree):
  indices,weights,streams,receipt=decode_single_index(tree);c=self.c;c.bytes(c.ram+0x1000,bytes(0x2ff000));c.next=c.ram+0x1000;self.blocks.clear();self.stubs=[];n=len(indices);mesh=c.allocate(0x100);data=c.allocate(0x200);raw=bytes(tree['m_VertexData']['m_DataSize']);vp=c.allocate(len(raw));c.bytes(vp,raw)
  def ptr(p,v):c.bytes(p,struct.pack('<Q',v))
  ptr(mesh+0x28,data)
  for i,ch in enumerate(tree['m_VertexData']['m_Channels']):c.bytes(data+8+i*4,bytes([ch['stream'],ch['offset'],ch['format'],ch['dimension']]))
  for i,s in enumerate(streams):c.bytes(data+0x40+i*12,struct.pack('<III',s['channelMask'],s['offset'],s['stride']))
  c.ints(data+0x78,[n]);ptr(data+0xa0,vp)
  c.call(0xa2860,mesh,13);dimension=c.uc.reg_read(c.reg.UC_X86_REG_RAX);c.call(0xa2870,mesh,13);fmt=c.uc.reg_read(c.reg.UC_X86_REG_RAX)
  if dimension!=1 or fmt!=10:raise ValueError('Original native attribute getters differ')
  counts=c.allocate(n);out=c.allocate(n*8);cv=c.allocate(0x20);wv=c.allocate(0x20)
  for p,target in [(cv,counts),(wv,out)]:ptr(p,target);ptr(p+0x10,0);ptr(p+0x18,(n+16)*2)
  c.call(0x135cf40,mesh,cv,wv);native_counts=bytes(c.uc.mem_read(counts,n));native=bytes(c.uc.mem_read(out,n*8));expected=b''.join(struct.pack('<fI',1.,int(i[0])) for i in indices)
  if native_counts!=bytes([1])*n or native!=expected:raise ValueError('Native original index/implicit weight differs')
  return dict(vertices=n,nativePairSha256=sha(native),nativeCountsSha256=sha(native_counts),sourceIndexReceipt=receipt,blocks=[hex(v) for v in sorted(self.blocks)],stubs=self.stubs,bitExact=True)
def proof():
 raw,pe=image();ranges=[]
 for name,lo,hi in [('Registered original bone-weight array bridge',0xa42f0,0xa43e3),('Original dimension/format getters',0xa2860,0xa287d),('Original one/two/four weight dispatch and single-index expansion',0x135cf40,0x135d174),('Original raw/cached bone buffer layout decoder',0x4cd7c0,0x4cdde0)]:
  b=raw[pe.get_offset_from_rva(lo):pe.get_offset_from_rva(hi)];ranges.append(dict(name=name,startRva=hex(lo),endRva=hex(hi),sha256=sha(b),assembly=disasm(raw,pe,lo,len(b))))
 return dict(engineSha256=sha(raw),ranges=ranges,meaning='Channel13 dimension1 and UInt32 format10 with no channel12 weights: native buffer directly references original index stream; GetAllBoneWeights writes float1 and original per-vertex index. Not all vertices mapped to bone0.',fixtureBoundary='Native mesh in-memory descriptor reconstructed from original serialized channels/stream offsets; no game Mesh allocator invoked. Only memset ABI is stubbed, retaining its original value/count arguments.')
