"""Read-only pinned IL2CPP/native home-camera and environment evidence probe."""
import argparse,hashlib,json,re,struct
from pathlib import Path
from cantina_modern_engine_globals_probe import NativePE as ReadOnlyPE
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work/cantina-modern-home-state'
GAME=Path('C:/Program Files/EA Games/SWGoH')
sha=lambda raw:hashlib.sha256(raw).hexdigest()

class NativePE(ReadOnlyPE):
    def __init__(self,name='GameAssembly.dll',unwind=True):
        import pefile,capstone
        expected={'GameAssembly.dll':'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6','UnityPlayer.dll':'3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324'}
        if name not in expected:raise ValueError('Unapproved source')
        self.path=GAME/name;self.raw=self.path.read_bytes()
        if sha(self.raw)!=expected[name]:raise ValueError('Native source changed')
        self.pe=pefile.PE(data=self.raw,fast_load=True)
        if unwind:self.pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXCEPTION']])
        self.base=self.pe.OPTIONAL_HEADER.ImageBase;self.md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);self.md.detail=True
        self.functions=[(e.struct.BeginAddress,e.struct.EndAddress) for e in getattr(self.pe,'DIRECTORY_ENTRY_EXCEPTION',[])];self.starts=[a for a,b in self.functions]

def dump(path,value):
    if not path.resolve().is_relative_to(WORK.resolve()):raise ValueError('Outside owned evidence')
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((json.dumps(value,indent=2)+'\n').encode())

class Metadata:
    def __init__(self):
        self.path=GAME/'SWGoH_Data/il2cpp_data/Metadata/global-metadata.dat';self.raw=self.path.read_bytes()
        if sha(self.raw)!='9218503a79be217b31f544fc04a100470f6656f67348a9b85f775280c331a2fb':raise ValueError('Original metadata changed')
        h=struct.unpack_from('<95I',self.raw);self.s=[h[i:i+3] for i in range(2,95,3)]
    def string(self,index):
        p=self.s[2][0]+index;return self.raw[p:self.raw.index(0,p)].decode('utf8')
    def type(self,i):
        p=self.s[19][0]+i*82;name,ns=struct.unpack_from('<2I',self.raw,p);fs,ms=struct.unpack_from('<2i',self.raw,p+26);mc,_,fc=struct.unpack_from('<3H',self.raw,p+58)
        image=None
        for j in range(self.s[20][2]):
            off=self.s[20][0]+j*36;ni=struct.unpack_from('<i',self.raw,off)[0];start,count=struct.unpack_from('<2H',self.raw,off+8)
            if start<=i<start+count:image=self.string(ni);break
        return {'index':i,'name':self.string(name),'namespace':self.string(ns),'image':image,'fieldStart':fs,'fieldCount':fc,'methodStart':ms,'methodCount':mc}
    def methods(self,i,pe=None):
        t=self.type(i);rows=[];module=None
        if pe:
            off=pe.raw.find(t['image'].encode()+b'\0');rva=pe.pe.get_rva_from_offset(off);needle=struct.pack('<Q',pe.base+rva);at=pe.raw.find(needle)
            if off<0 or at<0:raise ValueError('Original code module missing')
            count=struct.unpack_from('<I',pe.raw,at+8)[0];array=struct.unpack_from('<Q',pe.raw,at+16)[0]-pe.base
            module={'name':t['image'],'rva':hex(pe.pe.get_rva_from_offset(at)),'methodCount':count,'methodPointerArrayRva':hex(array)}
        for index in range(t['methodStart'],t['methodStart']+t['methodCount']):
            p=self.s[5][0]+index*32;token=struct.unpack_from('<I',self.raw,p+20)[0];row={'index':index,'name':self.string(struct.unpack_from('<I',self.raw,p)[0]),'token':hex(token)}
            if pe:
                slot=(token&0xffffff)-1
                if not 0<=slot<count:raise ValueError('Method outside module')
                ptr=struct.unpack('<Q',pe.read(array+slot*8,8))[0];row.update(rva=hex(ptr-pe.base),function=pe.function(ptr-pe.base))
            rows.append(row)
        return {'type':t,'module':module,'methods':rows}

def excerpt(pe,begin,end):
    import capstone
    raw=pe.read(begin,end-begin);instructions=pe.block(begin,end);strings=[]
    for ins in instructions:
        if ins.mnemonic!='lea':continue
        for op in ins.operands:
            if op.type==capstone.CS_OP_MEM and op.mem.base==capstone.x86.X86_REG_RIP:
                target=ins.address+ins.size+op.mem.disp-pe.base
                try:
                    text=pe.read(target,200).split(b'\0')[0].decode('ascii')
                    if '::' in text:strings.append({'instructionRva':hex(ins.address-pe.base),'stringRva':hex(target),'value':text})
                except (ValueError,UnicodeError):pass
    record={'sourcePath':str(pe.path),'sourceSha256':sha(pe.raw),'imageBase':hex(pe.base),'beginRva':hex(begin),'endRva':hex(end),'fileOffset':hex(pe.pe.get_offset_from_rva(begin)),'spanSha256':sha(raw),'bytesHex':raw.hex(),'strings':strings,
        'disassembly':[f'{i.address-pe.base:08x} {i.bytes.hex()} {i.mnemonic} {i.op_str}' for i in instructions]}
    dump(WORK/'native'/f'{pe.path.stem}-{begin:x}-{end:x}.json',record)
    return record

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['types','methods','block']);p.add_argument('values',nargs='*');p.add_argument('--binary',default='GameAssembly.dll');args=p.parse_args();meta=Metadata()
    if args.mode=='types':
        for i in range(meta.s[19][2]):
            t=meta.type(i)
            if re.search(args.values[0],t['name']):print(json.dumps(t))
        return
    pe=NativePE(args.binary)
    if args.mode=='methods':
        for value in args.values:
            record=meta.methods(int(value),pe);dump(WORK/'methods'/f'{value}.json',record);print(json.dumps(record))
    else:
        record=excerpt(pe,int(args.values[0],0),int(args.values[1],0))
        print('\n'.join(record['disassembly']));print('NAMED_ICALLS',record['strings'])

if __name__=='__main__':main()
