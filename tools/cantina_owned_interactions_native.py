"""Bounded original streamed/dense sampler, and original target Avatar execution.

No game process is launched. Only pinned installed engine math in a private VM.
"""
import sys,struct,math,json
from pathlib import Path
sys.dont_write_bytecode=True
from export_cantina_mandalorian_slow_walk import SlowWalkCPU
from roster_room_pose_gaps_recover import streamed
ROOT=Path(__file__).resolve().parents[1]

def f(x):return struct.unpack('<f',struct.pack('<f',x))[0]

class SocialCPU(SlowWalkCPU):
    def __init__(self):
        super().__init__()
        # Exact no-call scalar/SIMD polynomial cache preparation/evaluation.
        self.ranges.extend([(0xbb7b50,0xbb7dc0),(0xbb7dc0,0xbb7fc4)])
    def sample_context(self,clip):
        d=clip['m_MuscleClip']['m_Clip']['data'];s=d['m_StreamedClip'];dense=d['m_DenseClip'];constants=d['m_ConstantClip']['data']
        count=s['curveCount']+s.get('discreteCurveCount',0)
        self.clip_buffer=self.allocate(0x50)
        self.vector(self.clip_buffer,s['data'],4,lambda p,v:self.bytes(p,struct.pack('<I',v)))
        self.bytes(self.clip_buffer+0x10,struct.pack('<HH',s['curveCount'],s.get('discreteCurveCount',0)))
        self.ints(self.clip_buffer+0x18,[dense['m_FrameCount'],dense['m_CurveCount']]);self.floats(self.clip_buffer+0x20,[dense['m_SampleRate'],dense['m_BeginTime']])
        self.vector(self.clip_buffer+0x28,dense['m_SampleArray'],4,lambda p,v:self.floats(p,[v]));self.vector(self.clip_buffer+0x38,constants,4,lambda p,v:self.floats(p,[v]))
        self.sample_cache=self.allocate(0x20);self.pointer(self.sample_cache,self.allocate(max(1,count)*20));self.bytes(self.sample_cache+8,struct.pack('<HH',s['curveCount'],count));self.floats(self.sample_cache+12,[-math.inf]);self.ints(self.sample_cache+24,[len(constants)])
        self.sample_time=self.allocate(16);self.sample_count=count+dense['m_CurveCount']+len(constants);self.sample_values=self.allocate(self.sample_count*4);self.sample_out=self.allocate(8);self.pointer(self.sample_out,self.sample_values)

def port_sample(clip,time):
    """Independent float32 port of BB7DC0 cache + BB7B50 Horner + BB78F0."""
    time=f(time);d=clip['m_MuscleClip']['m_Clip']['data'];s=d['m_StreamedClip'];last={}
    for frame in streamed(clip):
        if frame['time']<=time:
            for key in frame['keys']:last[key['index']]=(frame['time'],key['coeff'])
    result=[]
    for i in range(s['curveCount']+s.get('discreteCurveCount',0)):
        t,c=last[i];delta=f(time-t)
        # Discrete channels use original last coefficient directly.
        value=f(f(c[0]*delta)+c[1]);value=f(f(value*delta)+c[2]);value=f(f(value*delta)+c[3])
        result.append(c[3] if i>=s['curveCount'] else value)
    dense=d['m_DenseClip'];x=f(f(time-dense['m_BeginTime'])*dense['m_SampleRate']);i=math.trunc(x);a=f(x-i);n=dense['m_FrameCount'];w=dense['m_CurveCount'];arr=dense['m_SampleArray']
    first=max(0,min(n-1,i));second=max(0,min(n-1,i+1))
    result.extend(f(arr[first*w+k]+f(f(arr[second*w+k]-arr[first*w+k])*a)) for k in range(w))
    return result+d['m_ConstantClip']['data']

def pose_input(clip,values,time):
    names=json.loads((ROOT/'work/roster-room-source-evidence/binding-names.json').read_text());slot=0;scalars={};muscles=[0.]*95;direct=[]
    for b in clip['m_ClipBindingConstant']['genericBindings']:
        width=(4 if b['attribute']==2 else 3) if b['typeID']==4 else 1;v=values[slot:slot+width];slot+=width
        if b['typeID']==95 and b['customType']==8:
            info=names[str(b['attribute'])];scalars[info['name']]=v[0]
            if info['muscleIndex']>=0:muscles[info['muscleIndex']]=v[0]
        elif b['typeID']==4:direct.append(dict(binding=b,value=v))
        else:raise ValueError('Unsupported original channel semantics')
    if slot!=len(values):raise ValueError('Scalar binding count mismatch')
    vector=lambda name,width=3:{c:scalars.get(name+'.'+c,1 if c=='w' else 0) for c in 'xyzw'[:width]}
    return dict(time=time,body=dict(t=vector('RootT'),q=vector('RootQ',4),s=dict(x=1,y=1,z=1)),goals=[dict(t=vector(n+'T'),q=vector(n+'Q',4),s=dict(x=1,y=1,z=1)) for n in ['LeftFoot','RightFoot','LeftHand','RightHand']],muscles=muscles,direct=direct)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');args=p.parse_args()
    if args.check:
        cpu=SocialCPU();count=0
        for path in sorted((ROOT/'assets/cantina-owned-interactions/source/clips').glob('*.json')):
            clip=json.loads(path.read_text());cpu.sample_context(clip);duration=clip['m_MuscleClip']['m_StopTime']
            for time in [0,.001,.125,.33333334,duration*.4,duration,duration*.1,0]:
                a=cpu.dense_sample(time);b=port_sample(clip,time)
                if struct.pack('<'+'f'*len(a),*a)!=struct.pack('<'+'f'*len(b),*b):raise AssertionError((path.name,time,[(i,x,y) for i,(x,y) in enumerate(zip(a,b)) if x!=y][:5]))
                count+=len(a)
            print(path.stem,'exact',flush=True)
        print('Native scalar comparisons',count)
