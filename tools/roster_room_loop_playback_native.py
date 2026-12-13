"""Original clip-time leaf offline; never loads a game DLL into the process."""
from roster_room_loop_playback_probe import *
import struct

class LoopTimeCPU(FullSourceCPU):
 def __init__(self):
  super().__init__();self.ranges.append((0x13ec400,0x13ec6ed))
 def sample_time(self,normalized,start,stop,offset=0,loop=True,speed=1,quantization_rate=0):
  # Win64 float ABI: XMM0..3; then loop, speed, phase*, cycle*, sample rate.
  reg=self.reg;vm=self.uc;self.last=[]
  for i in range(16):vm.reg_write(getattr(reg,'UC_X86_REG_XMM'+str(i)),0)
  vm.reg_write(reg.UC_X86_REG_MXCSR,0x1f80);vm.reg_write(reg.UC_X86_REG_RSP,self.stack)
  self.bytes(self.stack,struct.pack('<Q',self.stop)+bytes(0x80));phase=self.ram+0x300010;cycle=phase+16
  self.floats(phase,[0]);self.floats(cycle,[0])
  for i,value in enumerate([normalized,start,stop,offset]):vm.reg_write(getattr(reg,'UC_X86_REG_XMM'+str(i)),struct.unpack('<I',struct.pack('<f',value))[0])
  self.bytes(self.stack+0x28,struct.pack('<Q',int(loop)));self.floats(self.stack+0x30,[speed]);self.bytes(self.stack+0x38,struct.pack('<QQ',phase,cycle));self.floats(self.stack+0x48,[quantization_rate])
  vm.emu_start(self.base+0x13ec400,self.stop,count=10000)
  if vm.reg_read(reg.UC_X86_REG_RIP)!=self.stop:raise ValueError('Native time leaf did not return')
  scalar=lambda address:struct.unpack('<f',vm.mem_read(address,4))[0]
  return dict(sourceTime=struct.unpack('<f',struct.pack('<I',vm.reg_read(reg.UC_X86_REG_XMM0)&0xffffffff))[0],phase=scalar(phase),cycle=scalar(cycle))

def main():
 import random
 p=NativePE('UnityPlayer.dll');cpu=LoopTimeCPU();cases=read(OUT/'source/native-time-cases.json');random_=random.Random(1432)
 for i in range(256):
  inputs=dict(normalized=f(random_.uniform(0,2**19)) if i%4==0 else f(random_.uniform(0,8)),start=f(random_.uniform(0,3)),stop=f(random_.uniform(4,18)),offset=f(random_.uniform(0,1.7)),loop=bool(i%2),speed=1,quantization_rate=0);cases.append(dict(inputs=inputs,native=cpu.sample_time(**inputs)))
 for normalized in [0,.125,.9999999403953552,1,1.0000001192092896,2.75]:
  for loop in [False,True]:
   inputs=dict(normalized=normalized,start=2,stop=5,offset=.2,loop=loop,speed=1,quantization_rate=0);cases.append(dict(inputs=inputs,native=cpu.sample_time(**inputs)))
 for row in cases:
  i=row['inputs'];n,a,b,o=map(f,[i['normalized'],i['start'],i['stop'],i['offset']]);x=f(n+o);cycle=math.trunc(x) if i['loop'] else 0;phase=f(x-cycle) if i['loop'] else max(0,min(1,n));ported=dict(sourceTime=f(f(f(b-a)*phase)+a),phase=phase,cycle=float(cycle));actual=cpu.sample_time(**i)
  if actual!=row['native'] or actual!=ported:raise ValueError('Original forward unquantized leaf differs '+str(row))
 cpu.ranges.append((0xb99a70,0xb99b72));cpu.blocks.clear();cpu.call(0xb99a70,0xffffffff,0xffffffff,0xffffffff,0,0,0,0,0,0,0)
 gate=dict(loopBlendAndMirrorFalse=True,returnedWithoutPoseCorrection=True,executedBlocks=[hex(x) for x in sorted(cpu.blocks)],scope='Original B99A70 early return with both correction flags false. Original B9A4BF obtains loop-correction flag from clip+952 gated by runtime loop; serialization 13CE644 maps m_LoopBlend to clip+952. Not a complete Animator execution.')
 write(OUT/'source/native-time-proof.json',dict(engineSha256=sha(p.raw),cases=cases,maxUlpError=0,branch='Forward direction, no mirror, unquantized rate=0 only; parent state-clock composition is separate.',poseGate=gate,code=[block(p,a,b) for a,b in [(0x13ec400,0x13ec6ed),(0xb99670,0xb9973e),(0xb9a4ac,0xb9a4d7),(0xb99a70,0xb99b72),(0x13ce619,0x13ce66f),(0x13f1f83,0x13f2056)]]));print(json.dumps(dict(cases=len(cases),maxUlpError=0,poseGate=gate)))
if __name__=='__main__':main()
