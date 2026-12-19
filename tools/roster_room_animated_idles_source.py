"""Read-only imports and original native scalar sampler for all-roster idle export.
No imported entrypoint is called. Bytecode writing and numerical worker threads
are disabled before importing the immutable actor helpers.
"""
import os,sys,json,hashlib,struct,math,subprocess,bisect
from pathlib import Path
sys.dont_write_bytecode=True
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','UV_THREADPOOL_SIZE']:os.environ[key]='1'
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'assets/roster-room-animated-idles';WORK=ROOT/'work/roster-room-animated-idles'
ACTOR=Path('C:/Users/drhoo/Documents/Codex/2026-12-12/swgoh-cantina-patrons')
PIN='4ce3db146ef686a6695f0ac9c78a9cdb4db70d52';BASE='7bab30c93a72fa258127ab6b4a6bbe4451f1f323'
sha=lambda raw:hashlib.sha256(raw).hexdigest()
def dump(path,value):
    if not any(path.resolve().is_relative_to(p.resolve()) for p in [OUT,WORK]):raise ValueError('Outside owned idle paths')
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((json.dumps(value,separators=(',',':'),allow_nan=False)+'\n').encode())
def read(path):return json.loads(path.read_bytes())
IMPORTS=['extract_cantina_assets.py','export_roster_models.py','export_native_idles.py','export_roster_room_source_evidence.py','roster_room_source_evidence_pose.py','roster_room_pose_gaps_recover.py','export_cantina_mandalorian_grounded.py','export_cantina_mandalorian_locomotion.py','export_cantina_mandalorian_slow_walk.py','roster_room_pose_remaining15_native.py']
def verify_imports():
    result={}
    for name in IMPORTS:
        path='tools/'+name;original=subprocess.check_output(['git','-C',str(ACTOR),'show',PIN+':'+path]);current=(ACTOR/path).read_bytes()
        if original.replace(b'\r\n',b'\n')!=current.replace(b'\r\n',b'\n'):raise ValueError('Immutable helper differs from pinned commit beyond Git newline conversion: '+path)
        result[path]={'workingBytesSha256':sha(current),'gitBlobSha256':sha(original),'commit':PIN,'onlyGitNewlinesMayDiffer':True}
    return result
IMPORT_PINS=verify_imports()
sys.path.insert(0,str(ACTOR/'tools'));sys.path.insert(0,str(ACTOR/'work/python'));sys.path.insert(0,str(ACTOR/'work/cantina-mandalorian-grounded/python'))
import numpy as np
import roster_room_pose_gaps_recover as source
from export_roster_room_source_evidence import glb,node_worlds
from export_cantina_mandalorian_slow_walk import SlowWalkCPU
from roster_room_pose_remaining15_native import normalization_port,matrix_port
def f(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def tree_sha(t):return sha(json.dumps(t,sort_keys=True).encode())
def stream_channels(clip):
    s=clip['m_MuscleClip']['m_Clip']['data']['m_StreamedClip'];count=s['curveCount']+s.get('discreteCurveCount',0);channels=[[] for _ in range(count)];raw=struct.pack('<'+'I'*len(s['data']),*s['data']);at=0
    while at<len(raw):
        time,n=struct.unpack_from('<fi',raw,at);at+=8
        if n<0 or at+n*20>len(raw):raise ValueError('Streamed source bounds')
        for _ in range(n):
            index,*c=struct.unpack_from('<i4f',raw,at);at+=20
            if not 0<=index<count:raise ValueError('Streamed source index')
            channels[index].append([time,*c])
    return channels
def scalar_sample(clip,channels,time):
    data=clip['m_MuscleClip']['m_Clip']['data'];s=data['m_StreamedClip'];values=[];time=f(time)
    for i,keys in enumerate(channels):
        valid=[k for k in keys if k[0]<=time]
        if not valid:raise ValueError('No authored sparse interval for channel '+str(i))
        t,a,b,c,d=valid[-1]
        if i>=s['curveCount']:v=d
        else:
            dt=f(time-t);v=f(a*dt);v=f(v+b);v=f(v*dt);v=f(v+c);v=f(v*dt);v=f(v+d)
        values.append(v)
    d=data['m_DenseClip'];w=d['m_CurveCount']
    if w:
        x=f(f(time-d['m_BeginTime'])*d['m_SampleRate']);index=math.trunc(x);alpha=f(x-index);n=d['m_FrameCount'];a=max(0,min(n-1,index));b=max(0,min(n-1,index+1));arr=d['m_SampleArray']
        values.extend(f(arr[a*w+k]+f(f(arr[b*w+k]-arr[a*w+k])*alpha)) for k in range(w))
    return values+data['m_ConstantClip']['data']
class FullSourceCPU(SlowWalkCPU):
    """Same pinned body oracle plus original BB7B50/BB7DC0 sparse code.
    The 20-byte/channel cache is populated only by original sparse cache code.
    """
    def __init__(self):
        super().__init__();self.ranges.append((0xbb7b50,0xbb7fc4))
    def scalar_context(self,clip):
        data=clip['m_MuscleClip']['m_Clip']['data'];s=data['m_StreamedClip'];plain={'m_MuscleClip':{'m_Clip':{'data':{**data,'m_StreamedClip':{'curveCount':0,'discreteCurveCount':0,'data':[]}}}}}
        super().dense_context(plain)
        self.vector(self.clip_buffer,s['data'],4,lambda p,v:self.bytes(p,struct.pack('<I',v)))
        curve,discrete=s['curveCount'],s.get('discreteCurveCount',0);self.bytes(self.clip_buffer+0x10,struct.pack('<HH',curve,discrete));cache=self.allocate((curve+discrete)*20);self.pointer(self.sample_cache,cache);self.bytes(self.sample_cache+8,struct.pack('<HH',curve,discrete));self.floats(self.sample_cache+0xc,[-math.inf]);self.ints(self.sample_cache+0x10,[0]);self.sample_count+=curve+discrete;self.sample_values=self.allocate(self.sample_count*4);self.pointer(self.sample_out,self.sample_values)
    def reset_context(self):
        self.bytes(self.ram+0x1000,bytes(0x2ff000));self.next=self.ram+0x1000;self.goal_audits=[];self.blocks.clear()
def finite_clip_payload(clip):
    data=clip['m_MuscleClip']['m_Clip']['data'];s=data['m_StreamedClip'];return {'streamWords':s['data'],'streamCount':s['curveCount'],'discreteCount':s.get('discreteCurveCount',0),'dense':data['m_DenseClip'],'constant':data['m_ConstantClip']['data']}
