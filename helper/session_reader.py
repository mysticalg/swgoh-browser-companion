"""Read-only, local-only investigation of the user-authorized SWGoH session.
Never writes or prints session values. No remote requests, injection or modification.
Build-specific: SWGoH 0.41.1 / GameAssembly metadata v39.
"""
import ctypes as C, ctypes.wintypes as W, struct, json, time
K=C.WinDLL('kernel32',use_last_error=True)
PTR=C.c_size_t
class PROCESSENTRY32W(C.Structure):
 _fields_=[('dwSize',W.DWORD),('cntUsage',W.DWORD),('th32ProcessID',W.DWORD),('th32DefaultHeapID',PTR),('th32ModuleID',W.DWORD),('cntThreads',W.DWORD),('th32ParentProcessID',W.DWORD),('pcPriClassBase',W.LONG),('dwFlags',W.DWORD),('szExeFile',W.WCHAR*260)]
class MODULEENTRY32W(C.Structure):
 _fields_=[('dwSize',W.DWORD),('th32ModuleID',W.DWORD),('th32ProcessID',W.DWORD),('GlblcntUsage',W.DWORD),('ProccntUsage',W.DWORD),('modBaseAddr',PTR),('modBaseSize',W.DWORD),('hModule',W.HMODULE),('szModule',W.WCHAR*256),('szExePath',W.WCHAR*260)]
class MEMORY_BASIC_INFORMATION(C.Structure):
 _fields_=[('BaseAddress',PTR),('AllocationBase',PTR),('AllocationProtect',W.DWORD),('PartitionId',W.WORD),('RegionSize',PTR),('State',W.DWORD),('Protect',W.DWORD),('Type',W.DWORD)]
K.CreateToolhelp32Snapshot.argtypes=[W.DWORD,W.DWORD];K.CreateToolhelp32Snapshot.restype=W.HANDLE
K.Process32FirstW.argtypes=[W.HANDLE,C.POINTER(PROCESSENTRY32W)];K.Process32NextW.argtypes=K.Process32FirstW.argtypes
K.Module32FirstW.argtypes=[W.HANDLE,C.POINTER(MODULEENTRY32W)];K.Module32NextW.argtypes=K.Module32FirstW.argtypes
K.CloseHandle.argtypes=[W.HANDLE]
K.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];K.OpenProcess.restype=W.HANDLE
K.ReadProcessMemory.argtypes=[W.HANDLE,PTR,C.c_void_p,PTR,C.POINTER(PTR)];K.ReadProcessMemory.restype=W.BOOL
K.VirtualQueryEx.argtypes=[W.HANDLE,PTR,C.POINTER(MEMORY_BASIC_INFORMATION),PTR];K.VirtualQueryEx.restype=PTR
def process():
 snap=K.CreateToolhelp32Snapshot(2,0);p=PROCESSENTRY32W();p.dwSize=C.sizeof(p);ok=K.Process32FirstW(snap,C.byref(p))
 while ok:
  if p.szExeFile.lower()=='swgoh.exe':K.CloseHandle(snap);return p.th32ProcessID
  ok=K.Process32NextW(snap,C.byref(p))
 K.CloseHandle(snap);raise RuntimeError('SWGoH is not running')
class Reader:
 def __init__(self):
  self.pid=process();self.handle=K.OpenProcess(0x410,False,self.pid)
  if not self.handle:raise RuntimeError('Read-only process access unavailable')
  snap=K.CreateToolhelp32Snapshot(0x18,self.pid);m=MODULEENTRY32W();m.dwSize=C.sizeof(m);ok=K.Module32FirstW(snap,C.byref(m));self.base=None
  while ok:
   if m.szModule.lower()=='gameassembly.dll':self.base=m.modBaseAddr;break
   ok=K.Module32NextW(snap,C.byref(m))
  K.CloseHandle(snap)
  if not self.base:raise RuntimeError('GameAssembly not loaded')
 def close(self):K.CloseHandle(self.handle)
 def read(self,addr,n):
  if not addr or n>16*1024*1024:return b''
  buf=C.create_string_buffer(n);done=PTR();K.ReadProcessMemory(self.handle,addr,buf,n,C.byref(done));return buf.raw[:done.value]
 def u64(self,addr):
  b=self.read(addr,8);return struct.unpack('<Q',b)[0] if len(b)==8 else 0
 def string(self,addr):
  b=self.read(addr,24)
  if len(b)<24:return ''
  length=struct.unpack_from('<i',b,16)[0]
  if not 0<length<8192:return ''
  return self.read(addr+20,length*2).decode('utf-16le','replace')
 def cstring(self,addr):return self.read(addr,128).split(b'\0')[0].decode('utf8','replace')
 def find(self,klass,maxbytes=3*1024**3):
  pattern=struct.pack('<Q',klass);addr=0;scanned=0;found=[]
  while addr<0x7fff00000000:
   mbi=MEMORY_BASIC_INFORMATION();n=K.VirtualQueryEx(self.handle,addr,C.byref(mbi),C.sizeof(mbi))
   if not n:break
   base=mbi.BaseAddress;size=mbi.RegionSize
   if mbi.State==0x1000 and mbi.Type==0x20000 and mbi.Protect in (4,8,0x40,0x80):
    for offset in range(0,size,4*1024*1024):
     data=self.read(base+offset,min(size-offset,4*1024*1024));scanned+=len(data);pos=0
     while True:
      pos=data.find(pattern,pos)
      if pos<0:break
      if (base+offset+pos)%8==0:found.append(base+offset+pos)
      pos+=8
     if scanned>maxbytes:return found,scanned
   addr=base+size
  return found,scanned
 def sessions(self):
  # RIP-relative type reference used by AuthEADPSucceeded, verified via Capstone.
  klass=self.u64(self.base+0x58bae80)
  name=self.cstring(self.u64(klass+0x10))
  if name!='AuthenticationDO':raise RuntimeError('Build-specific class reference did not validate')
  candidates,scanned=self.find(klass);sessions=[]
  for addr in candidates:
   data=self.read(addr,0x48)
   if len(data)<0x48:continue
   authid=self.string(struct.unpack_from('<Q',data,0x18)[0]);token=self.string(struct.unpack_from('<Q',data,0x20)[0])
   if authid and token and len(authid)<256 and len(token)>16:
    rpc=self.u64(addr+0x30);endpoint=self.string(self.u64(rpc+0x18)) if rpc else ''
    sessions.append(dict(address=addr,authid=authid,token=token,endpoint=endpoint))
  return sessions,scanned
if __name__=='__main__':
 start=time.time()
 try:
  r=Reader();sessions,scanned=r.sessions();r.close()
  print(json.dumps(dict(running=True,classVerified=True,sessionCandidates=len(sessions),sessionAvailable=bool(sessions),endpointAvailable=any(s['endpoint'] for s in sessions),scannedMiB=round(scanned/1024**2),seconds=round(time.time()-start,2))))
 except Exception as e:print(json.dumps(dict(available=False,error=str(e))))
