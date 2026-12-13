"""Bounded offline execution of original keyword score/remap/lookups, no DLL load."""
import sys,struct,json,hashlib,random
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'tools')]
from native_default_vertex_streams_native import CPU,Image
from unicorn.x86_const import UC_X86_REG_RAX
OUT=ROOT/'assets/cantina-modern-matcap-tint';WORK=ROOT/'work/cantina-modern-matcap-tint'
def dump(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
class KeywordCPU(CPU):
 def __init__(self,image):
  super().__init__(image)
  self.allowed=[(0x632c40,0x6330cb),(0x650ea0,0x650fd8),(0x650fe0,0x65116c),(0x634580,0x6346bb),(0x632040,0x632310),(0x632830,0x632990)]
  self.hooks[self.base+0x12c1370]=lambda:self.ret() # no-contention read lock; no selection data mocked
 def bitset(self,indices,size=23):
  assert 0<=size<=128 and all(0<=n<size for n in indices)
  p=self.alloc(40);self.q(p+0x20,size)
  for start in [0,64]:self.q(p+8+start//8,sum(1<<(n-start) for n in set(indices) if start<=n<start+64))
  return p
 def bits(self,p,size=23):
  lo=self.ptr(p+8);hi=self.ptr(p+16);return [i for i in range(size) if ((lo if i<64 else hi)>>(i%64))&1]
 def table(self,variants,permutation):
  obj=self.alloc(0x400);a=self.alloc(len(variants)*40);outputs=self.alloc(len(variants)*8);self.q(obj+0x28,a);self.q(obj+0x38,len(variants));self.q(obj+8,outputs);self.q(obj+0x300,1);self.u.mem_write(obj+0x38e,b'\1') # skip program compilation, not selection
  for i,v in enumerate(variants):
   b=self.bitset([permutation[k] for k in v['keywordIndices']]);self.u.mem_write(a+i*40,bytes(self.u.mem_read(b,40)));self.q(outputs+i*8,0xface0000+i)
  return obj
 def lookup(self,obj,indices,kind):
  request=self.bitset(indices);result=self.alloc(4);self.d(result,0xabababab);self.q(obj+0x300,1);pointer=self.call(0x650fe0 if kind=='exact' else 0x650ea0,obj,request,result);index=struct.unpack('<i',self.u.mem_read(result,4))[0];assert pointer==(0 if index<0 else 0xface0000+index);return index
def main():
 source=json.loads((OUT/'selection-source.json').read_bytes());image=Image();cpu=KeywordCPU(image);n=len(source['shader']['keywordNames']);saved=[source['shader']['keywordNames'].index(k) for k in source['material']['validKeywords']];traces=[]
 # Score both native capability branches; neither branch value asserts the live CPU.
 flag=0x632c92+0x1c30528
 for hardware in [0,1]:
  cpu.u.mem_write(cpu.base+flag,bytes([hardware]))
  for stage,s in source['stages'].items():
   for permutation in [list(range(n)),list(reversed(range(n)))]:
    obj=cpu.table(s['variants'],permutation)
    requests=[('saved-six/no-green',saved),('entire-keyword-set-empty',[])]+[(f'green-{a}-{b}',saved+[a,b]) for a in [6,7] for b in [8,9]]+[('both-primary-keywords',saved+[6,7,8])]
    for name,request in requests:
     mapped=[permutation[k] for k in request];exact=cpu.lookup(obj,mapped,'exact');closest=cpu.lookup(obj,mapped,'closest');scores=[]
     for v in s['variants']:
      actual=cpu.call(0x632c40,cpu.bitset(mapped),cpu.bitset([permutation[k] for k in v['keywordIndices']]));actual=struct.unpack('<i',struct.pack('<I',actual&0xffffffff))[0];expected=len(set(request)&set(v['keywordIndices']))-16*len(set(v['keywordIndices'])-set(request));assert actual==expected;scores.append(actual)
     expectedIndex=max(range(len(scores)),key=lambda i:scores[i]);assert closest==expectedIndex
     traces.append(dict(stage=stage,name=name,popcountFlag=hardware,permutation=permutation,requestSourceIndices=request,exactOrdinal=exact,closestOrdinal=closest,closestBlobIndex=s['variants'][closest]['blobIndex'],bestScore=scores[closest],tiedOrdinals=[i for i,s in enumerate(scores) if s==scores[closest]],scoreComparisonCount=len(scores)))
 # A real input boundary: reversing the runtime table changes the winner of the
 # four-way no-green tie. Serialized order is not silently asserted to be live.
 for hardware in [0,1]:
  cpu.u.mem_write(cpu.base+flag,bytes([hardware]))
  for stage,s in source['stages'].items():
   variants=list(reversed(s['variants']));obj=cpu.table(variants,list(range(n)));exact=cpu.lookup(obj,saved,'exact');closest=cpu.lookup(obj,saved,'closest');scores=[]
   for v in variants:
    actual=cpu.call(0x632c40,cpu.bitset(saved),cpu.bitset(v['keywordIndices']));actual=struct.unpack('<i',struct.pack('<I',actual&0xffffffff))[0];expected=len(set(saved)&set(v['keywordIndices']))-16*len(set(v['keywordIndices'])-set(saved));assert actual==expected;scores.append(actual)
   traces.append(dict(stage=stage,name='saved-six/reversed-runtime-order',popcountFlag=hardware,permutation=list(range(n)),requestSourceIndices=saved,variantOrderBlobIndices=[v['blobIndex'] for v in variants],exactOrdinal=exact,closestOrdinal=closest,closestBlobIndex=variants[closest]['blobIndex'],bestScore=scores[closest],tiedOrdinals=[i for i,s in enumerate(scores) if s==scores[closest]],scoreComparisonCount=len(scores)))
 # Original remap handles a permutation and sentinel0xffff. No zero->default-group injection.
 remaps=[]
 for mapping in [list(range(n)),list(reversed(range(n))),[0xffff if i in [6,7,8,9] else i for i in range(n)]]:
  p=cpu.alloc(0x28);a=cpu.alloc(n*2);cpu.u.mem_write(a,struct.pack('<'+'H'*n,*mapping));cpu.q(p,a);cpu.q(p+0x20,n)
  for request in [[],saved,saved+[6,9]]:
   out=cpu.bitset([],n);cpu.call(0x634580,p,cpu.bitset(request,n),out);actual=cpu.bits(out,n);expected=sorted({mapping[k] for k in request if mapping[k]!=0xffff});assert actual==expected;remaps.append(dict(mapping=mapping,input=request,output=actual))
 ranges={'score':(0x632c40,0x6330cb),'closest':(0x650ea0,0x650fd8),'exact':(0x650fe0,0x65116c),'remap':(0x634580,0x6346bb),'resize':(0x632040,0x632310),'strict-selector':(0x64f130,0x64f1ec),'fallback-callsite':(0x652152,0x65217e),'exact-callsite':(0x651a0e,0x651a62)}
 code={}
 for label,(start,end) in ranges.items():
  data=image.mem[start:end];code[label]=dict(startRva=hex(start),endRva=hex(end),sha256=hashlib.sha256(data).hexdigest(),bytesHex=data.hex());(WORK/(label+'.asm')).write_text(image.disasm(start,end),encoding='utf8',newline='\n')
 descriptor=image.mem[0x215fe20:0x215fe40];stringRva=struct.unpack_from('<Q',descriptor,8)[0]-image.base;option=image.mem[stringRva:image.mem.index(b'\0',stringRva)].decode();assert option=='strict-shader-variant-matching' and descriptor[24]==0
 dump(OUT/'native-code.json',dict(unityPlayerSha256=hashlib.sha256(image.raw).hexdigest(),imageBase=hex(image.base),ranges=code,strictOption=dict(name=option,descriptorRva='0x215fe20',descriptorHex=descriptor.hex(),nameRva=hex(stringRva),nativeDescriptorDefaultByte=descriptor[24],meaning='Original config descriptor default only, not an assertion about initialized TLS/global state or launch/runtime overrides.'),hooks=[dict(rva='0x12c1370',role='No-contention read-lock acquisition only; no native keyword/score/iteration data mocked')],context=['Constructed bounded bitsets and runtime tables from original serialized shader indices.','Empty unsupported-cache; program-compilation-suppression field set. Native returned table pointers are synthetic sentinels.','This executes remap/score/exact/closest only, not whole material serialization/global merging/runtime table construction or active draw state.']))
 dump(OUT/'native-traces.json',dict(schema='cantina-modern-matcap-tint-native/1',selectionSourceSha256=hashlib.sha256((OUT/'selection-source.json').read_bytes()).hexdigest(),traces=traces,remaps=remaps,scoreComparisons=sum(t['scoreComparisonCount'] for t in traces)))
 print(json.dumps(dict(traces=len(traces),scoreComparisons=sum(t['scoreComparisonCount'] for t in traces),remaps=len(remaps),baseline=[dict(stage=t['stage'],blob=t['closestBlobIndex'],score=t['bestScore']) for t in traces if t['name']=='saved-six/no-green' and t['popcountFlag']==0 and t['permutation'][0]==0])))
if __name__=='__main__':main()
