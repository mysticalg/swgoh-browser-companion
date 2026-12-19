"""Bounded, read-only original binary references; outputs only this milestone."""
import sys,os,json,hashlib,struct,re
from pathlib import Path
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-loop-playback';OUT=ROOT/'assets/roster-room-loop-playback'
sys.path.insert(0,str(ROOT/'tools'))
from roster_room_animated_idles_source import *
from cantina_modern_home_state_probe import NativePE
WORK=ROOT/'work/roster-room-loop-playback';OUT=ROOT/'assets/roster-room-loop-playback'
def write(p,v):
 if not any(p.resolve().is_relative_to(x.resolve()) for x in [WORK,OUT]):raise ValueError('Outside new namespace')
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((json.dumps(v,indent=2,allow_nan=False)+'\n').encode())
def calls(pe,target):
 result=[]
 for s in pe.pe.sections:
  if not s.Characteristics&0x20000000:continue
  code=s.get_data();offsets=np.flatnonzero(np.frombuffer(code,dtype='u1')==0xe8)
  for offset in offsets:
   i=int(offset)
   if i+5>len(code):continue
   if s.VirtualAddress+i+5+struct.unpack_from('<i',code,i+1)[0]!=target:continue
   address=s.VirtualAddress+i;bound=pe.function(address)
   if bound and any(ins.address-pe.base==address and ins.mnemonic=='call' for ins in pe.block(*bound)):result.append(dict(callRva=hex(address),function=[hex(x) for x in bound]))
 return result
def block(pe,a,b):return dict(startRva=hex(a),endRva=hex(b),sha256=sha(pe.read(a,b-a)),instructions=[f'{i.address-pe.base:x} {i.mnemonic} {i.op_str}' for i in pe.block(a,b)])
def main():
 pe=NativePE('UnityPlayer.dll');strings=[]
 for match in re.finditer(rb'[\x20-\x7e]{5,180}\x00',pe.raw):
  value=match.group()[:-1].decode()
  if any(k in value.lower() for k in ['loopblend','looppose','loop pose','wraptime','looptime','get_islooping','wrapmode']):strings.append(dict(fileOffset=match.start(),rva=hex(pe.pe.get_rva_from_offset(match.start())),value=value))
 refs=calls(pe,0xbb75f0);write(WORK/'native-candidates.json',dict(engineSha256=sha(pe.raw),samplerCallers=refs,strings=strings));print(json.dumps(dict(samplerCallers=refs,strings=strings)))
 for ref in refs:
  a,b=[int(v,16) for v in ref['function']]
  if a in [0xb99670,0x13f1eb0]:write(WORK/f'UnityPlayer-{a:x}.json',block(pe,a,b))
if __name__=='__main__':main()
