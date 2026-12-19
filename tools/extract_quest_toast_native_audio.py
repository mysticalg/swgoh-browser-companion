"""Pinned native quest-toaster audio extraction; original packages remain read-only.

Writes only assets/quest-toast-native/audio and work/quest-toast-native/audio.
No game/account requests. See docs/quest-toast-native-audio.md for decoder setup.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT/'assets/quest-toast-native/audio'
WORK = ROOT/'work/quest-toast-native/audio'
SOURCE = Path(r'C:/Users/drhoo/AppData/Local/Temp/Electronic Arts/SWGoH/Progressive/Audio')
PINS = {
    'wwise.audio_data.pck':'b09468d1442d3c1c327f32afa8c9b104e3cbf37048c5b62c536313cfd5cbe150',
    'wwise.audio_sharedUI.pck':'747249a8f0e854d6128f0c18412a55efdb948b583222f49f5fb9649408857d34',
    'wwise.audio_Init.pck':'55bb74019ec3b5ae7a4c325a979f567f8246f9cc983b4b9b202c6c65688e2af9',
}
TOOL_PINS = {
    'wwiser':'f4ba1368895adab285f27fa37b142e5da805bcc6fb77e8daba282dac65d89411',
    'vgmstream':'10fb0691538d3133f0115a071f89775fc99f32210b7e5991cfc3c2869247e4b2',
}


def sha(raw): return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    path = path.resolve()
    if not any(path.is_relative_to(p.resolve()) for p in (OUTPUT, WORK)):
        raise ValueError('Output outside reserved audio paths')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def pck_entries(raw):
    if raw[:4] != b'AKPK': raise ValueError('Not a Wwise package')
    header_size, version, lang_size, bank_size, stream_size, external_size = struct.unpack_from('<6I',raw,4)
    if version != 1: raise ValueError('Unknown package version')
    at = 28+lang_size; records = []
    for kind, size in (('bank',bank_size),('streamed',stream_size),('external',external_size)):
        end = at+size
        if end > len(raw) or size < 4: raise ValueError('Invalid package table bounds')
        count = struct.unpack_from('<I', raw, at)[0]
        if size != 4+count*20: raise ValueError('Unexpected package entry layout')
        for index in range(count):
            oid, block, length, start, language = struct.unpack_from('<5I',raw,at+4+index*20)
            offset = block*start
            if offset < header_size+8 or offset+length > len(raw): raise ValueError('Package member outside file')
            records.append({'kind':kind,'id':oid,'offset':offset,'size':length,'blockSize':block,'language':language})
        at=end
    if at != header_size+8: raise ValueError('Package header not completely consumed')
    return records


def inspect_bank(raw):
    at=0; objects={}; version=None
    while at+8 <= len(raw):
        tag=raw[at:at+4]; size=struct.unpack_from('<I',raw,at+4)[0]; end=at+8+size
        if end>len(raw): raise ValueError('Bank chunk outside member')
        if tag==b'BKHD': version=struct.unpack_from('<I',raw,at+8)[0]
        if tag==b'HIRC':
            count=struct.unpack_from('<I',raw,at+8)[0];cursor=at+12
            for _ in range(count):
                kind,length,oid=struct.unpack_from('<BII',raw,cursor)
                if length<4 or cursor+5+length>end or oid in objects: raise ValueError('Invalid HIRC record')
                payload=raw[cursor+9:cursor+5+length]
                objects[oid]={'type':kind,'offset':cursor,'payload':payload}
                cursor+=5+length
            if cursor!=end: raise ValueError('Incomplete HIRC parse')
        at=end
    if at!=len(raw) or version!=150: raise ValueError('Only fully bounded version150 banks supported')
    return objects


def embedded_media(raw):
    at=0; entries=[]; data_start=None; data_size=0
    while at+8<=len(raw):
        tag=raw[at:at+4];size=struct.unpack_from('<I',raw,at+4)[0];end=at+8+size
        if end>len(raw):raise ValueError('Chunk outside bank')
        if tag==b'DIDX':
            if size%12:raise ValueError('Invalid DIDX size')
            entries=[struct.unpack_from('<3I',raw,at+8+i) for i in range(0,size,12)]
        if tag==b'DATA':data_start=at+8;data_size=size
        at=end
    result={}
    for mid,offset,size in entries:
        if data_start is None or offset+size>data_size:raise ValueError('DIDX media outside DATA')
        result[mid]={'bankOffset':data_start+offset,'size':size,'dataRelativeOffset':offset,
                     'bytes':raw[data_start+offset:data_start+offset+size]}
    return result


def dump_json(path, value): write(path,(json.dumps(value,indent=2,allow_nan=False)+'\n').encode())


def read_float_wav(raw):
    if raw[:4]!=b'RIFF' or raw[8:12]!=b'WAVE':raise ValueError('Not RIFF/WAVE')
    at=12;fmt=None;data=None
    while at+8<=len(raw):
        kind=raw[at:at+4];size=struct.unpack_from('<I',raw,at+4)[0];start=at+8;end=start+size
        if end>len(raw):raise ValueError('WAV chunk exceeds file')
        if kind==b'fmt ':
            tag,channels,rate,byte_rate,align,bits=struct.unpack_from('<HHIIHH',raw,start)
            if tag==0xfffe:
                if size<40:raise ValueError('Short extensible WAV format')
                tag=struct.unpack_from('<H',raw,start+24)[0]
            fmt={'tag':tag,'channels':channels,'sampleRate':rate,'blockAlign':align,'bits':bits}
        if kind==b'data':data=raw[start:end]
        at=end+(size%2)
    if fmt is None or data is None or fmt['tag']!=3 or fmt['bits']!=32 or fmt['blockAlign']!=fmt['channels']*4:
        raise ValueError('Expected IEEE float32 WAV')
    if len(data)%fmt['blockAlign']:raise ValueError('Partial WAV frame')
    values=struct.unpack('<'+'f'*(len(data)//4),data)
    if not values or not all(math.isfinite(x) for x in values):raise ValueError('Invalid float PCM')
    return {**fmt,'frames':len(data)//fmt['blockAlign']},data,values


def run(command):
    result=subprocess.run([str(x) for x in command],capture_output=True,text=True,check=True,timeout=90)
    return result.stdout


def xml_records(path, wanted, ancestors=True):
    """Keep only requested objects and potential routing ancestors, never all bank XML."""
    records={}; rtpc_defaults={}
    for _,element in ET.iterparse(path,events=('end',)):
        if element.tag!='object':continue
        if element.get('name')=='RTPCRamping':
            fields={f.get('name'):dict(f.attrib) for f in element.iter('field')}
            if 'RTPC_ID' in fields:rtpc_defaults[int(fields['RTPC_ID']['value'])]=fields
        sid=element.find("field[@name='ulID']")
        if sid is None or element.find("field[@name='eHircType']") is None:continue
        oid=int(sid.get('value'));kind=element.get('name')
        if oid in wanted or (ancestors and kind in ('CAkActorMixer','CAkBus','CAkAuxBus','CAkLayerCntr')):
            properties=[]
            for obj in element.iter('object'):
                if obj.get('name')!='AkPropBundle':continue
                pid=obj.find("field[@name='pID']");value=obj.find("field[@name='pValue']")
                if pid is not None and value is not None:
                    label=re.search(r'\[([^]]+)\]',pid.get('valuefmt',''))
                    properties.append({'id':int(pid.get('value')),'name':label.group(1) if label else None,
                        'value':float(value.get('value')),'propertyOffset':int(pid.get('offset')),
                        'valueOffset':int(value.get('offset'))})
            records[oid]={'id':oid,'type':kind,'fields':[dict(f.attrib) for f in element.iter('field')],
                          'properties':properties}
        element.clear()
    return records,rtpc_defaults


def one(node,name,default=0):
    values=[f['value'] for f in node['fields'] if f['name']==name]
    if len(values)>1:raise ValueError('Ambiguous field '+name+' in '+str(node['id']))
    return int(values[0]) if values else default


def prop(node,name,default=0):
    values=[p['value'] for p in node['properties'] if p['name']==name]
    if len(values)>1:raise ValueError('Ambiguous property '+name)
    return values[0] if values else default


def ancestors_of(oid,nodes):
    result=[];seen=set();cursor=oid
    while cursor:
        if cursor in seen:raise ValueError('Cycle in ancestor routing')
        seen.add(cursor);node=nodes[cursor];result.append(node)
        cursor=one(node,'DirectParentID') or one(node,'OverrideBusId')
    return result


def build(source,wwiser,vgmstream):
    for name,path in (('wwiser',wwiser),('vgmstream',vgmstream)):
        if sha(path.read_bytes())!=TOOL_PINS[name]:raise ValueError('Decoder/parser version differs: '+name)
    original_cues=ROOT/'assets/quest-toast-native/sound-cues.json'
    events=json.loads(original_cues.read_text())['events']
    sources=[];banks={};raw_objects={};bank_entries={};xml_paths={};conflicts=set()
    for name,digest in PINS.items():
        path=source/name;raw=path.read_bytes()
        if sha(raw)!=digest:raise ValueError('Pinned native source differs: '+str(path))
        entries=pck_entries(raw);entry=next(e for e in entries if e['kind']=='bank')
        bank=raw[entry['offset']:entry['offset']+entry['size']];objects=inspect_bank(bank)
        banks[name]=bank;bank_entries[name]=entry
        sources.append({'name':name,'path':str(path),'sha256':digest,'bytes':len(raw),
                        'bank':entry,'bankSha256':sha(bank),'wwiseVersion':150})
        for oid,obj in objects.items():
            if oid in raw_objects and obj['payload']!=raw_objects[oid]['payload']:
                conflicts.add(oid)
                continue
            if oid not in raw_objects:raw_objects[oid]={**obj,'source':name}
    wanted=set(); event_refs={}
    for event in events:
        eid=event['id'];payload=raw_objects[eid]['payload']
        if raw_objects[eid]['type']!=4 or payload[0]!=1 or len(payload)!=5:
            raise ValueError('Expected exactly one Event action')
        action=struct.unpack_from('<I',payload,1)[0];a=raw_objects[action]
        if a['type']!=3:raise ValueError('Event action target is not an action')
        action_type,target=struct.unpack_from('<HI',a['payload'])
        if action_type not in (0x0403,0x0103):raise ValueError('Unsupported action semantics')
        event_refs[eid]={'actionId':action,'actionType':action_type,'targetId':target}
        wanted.update((eid,action,target))
    # The media bank contains no needed routing objects; parse only definition and Init banks.
    for name in ('wwise.audio_data.pck','wwise.audio_Init.pck'):
        bnk=WORK/'scratch'/f'{name}.bnk';write(bnk,banks[name]);stem=bnk.with_suffix('')
        run([sys.executable,wwiser,bnk,'-d','xml','-dn',stem]);xml_paths[name]=Path(str(stem)+'.xml')
    nodes={};defaults={}
    for name,path in xml_paths.items():
        found,rtpc=xml_records(path,wanted);defaults.update(rtpc)
        for oid,node in found.items():node['source']=name;nodes[oid]=node
    needed_children={int(f['value']) for oid in wanted if nodes[oid]['type']=='CAkLayerCntr'
                     for f in nodes[oid]['fields'] if f['name']=='ulChildID'}
    for name,path in xml_paths.items():
        found,_=xml_records(path,needed_children,ancestors=False)
        for oid,node in found.items():node['source']=name;nodes[oid]=node
    # Retain exactly the event/action/target/child/parent/bus closure.
    closure=set();queue=list(wanted|needed_children)
    while queue:
        oid=queue.pop()
        if not oid or oid in closure:continue
        closure.add(oid);node=nodes[oid]
        queue.extend(one(node,k) for k in ('DirectParentID','OverrideBusId'))
    for oid in closure:
        if oid in conflicts:raise ValueError('Conflicting required HIRC ID: '+str(oid))
        obj=raw_objects[oid];node=nodes[oid]
        node['nativePayloadHex']=obj['payload'].hex();node['nativePayloadSha256']=sha(obj['payload'])
        node['bankRelativeRecordOffset']=obj['offset']
        node['packageRelativeRecordOffset']=obj['offset']+bank_entries[obj['source']]['offset']
    for ref in event_refs.values():
        action=nodes[ref['actionId']]
        if one(action,'idExt')!=ref['targetId'] or one(action,'ulActionType')!=ref['actionType']:
            raise ValueError('Native action bytes and WWiser fields disagree')
    used_rtpc={int(f['value']) for oid in closure for f in nodes[oid]['fields'] if f['name']=='RTPCID'}
    graph={'sourceParser':'wwiser v20260808','objects':[nodes[oid] for oid in sorted(closure)],
           'rtpcDefaults':{str(k):defaults[k] for k in used_rtpc if k in defaults},
           'scope':'Only exact toaster event/action/container/sound/ancestor/bus closure; field offsets are bank-relative'}
    manifest={'schema':1,'sources':sources,
        'unrelatedDuplicateHircIds':sorted(conflicts),
        'immutableVisualCueFile':{'path':'../sound-cues.json','sha256':sha(original_cues.read_bytes())},
        'tools':{'wwiser':{'version':'v20260808','sha256':TOOL_PINS['wwiser'],
                           'url':'https://github.com/bnnm/wwiser/releases/download/v20260808/wwiser.pyz'},
                 'vgmstream':{'version':'r2168','exeSha256':TOOL_PINS['vgmstream'],
                     'archiveSha256':'692d45070852a35c1fa42726aa3c9de528e44eec925d37d99b1074256b99a229',
                     'url':'https://github.com/vgmstream/vgmstream/releases/download/r2168/vgmstream-win64.zip'}},
        'events':[],'media':[],'outputs':[],
        'gaps':['Dry media decoding is verified; native Wwise HPF mapping, HDR mixing and live RTPC/user volume are not baked into WAVs or claimed as browser parity. No game/account settings were read.',
                'Configured graph and timeline offsets are verified, not a measured native speaker-output recording.']}
    def output(relative,data):
        write(OUTPUT/relative,data);manifest['outputs'].append({'path':relative,'sha256':sha(data),'bytes':len(data)})
    output('.gitattributes',b'*.json text eol=lf\n*.html text eol=lf\n*.wem binary\n*.wav binary\n.gitattributes text eol=lf\n')
    output('graph-evidence.json',(json.dumps(graph,indent=2)+'\n').encode())
    sound_ids=set()
    for event in events:
        ref=event_refs[event['id']];target=nodes[ref['targetId']]
        children=[int(f['value']) for f in target['fields'] if f['name']=='ulChildID'] if target['type']=='CAkLayerCntr' else [target['id']]
        if not children or any(nodes[s]['type']!='CAkSound' for s in children):raise ValueError('Non-sound/unresolved leaf')
        leaves=[]
        for sid in children:
            node=nodes[sid];chain=ancestors_of(sid,nodes)
            gains=[{'nodeId':n['id'],'volumeDb':prop(n,'Volume'),'busVolumeDb':prop(n,'BusVolume')} for n in chain]
            static_db=sum(g['volumeDb']+g['busVolumeDb'] for g in gains)
            pitch=sum(prop(n,'Pitch') for n in chain);loop=int(prop(node,'Loop',1));mid=one(node,'sourceID')
            leaves.append({'soundId':sid,'mediaId':mid,'layerOffsetSeconds':0,
                'leafVolumeDb':prop(node,'Volume'),'staticHierarchyGainDb':static_db,
                'staticHierarchyLinearGain':10**(static_db/20),'gainContributors':gains,
                'pitchCents':pitch,'playbackRate':2**(pitch/1200),'highPassParameter':prop(node,'HPF'),
                'lowPassParameter':prop(node,'LPF'),'nativeLoopCount':loop,'looping':loop!=1,
                'ancestorNodeIds':[n['id'] for n in chain],
                'actionDelayMs':prop(nodes[ref['actionId']],'DelayTime'),
                'initialDelayMs':prop(node,'InitialDelay')})
            if ref['actionType']==0x0403:sound_ids.add(sid)
        manifest['events'].append({'name':event['name'],'id':event['id'],**ref,
            'operation':'play' if ref['actionType']==0x0403 else 'stop',
            'layers':leaves,'timelineUses':event['uses'],
            'note':'No separate media: stops the same sound instance used by progress-start' if ref['actionType']==0x0103 else
                   'Simultaneous layer container' if len(children)>1 else 'Single sound'})
    media=embedded_media(banks['wwise.audio_sharedUI.pck'])
    for mid in sorted({one(nodes[s],'sourceID') for s in sound_ids}):
        item=media[mid];raw=item['bytes'];raw_path=f'raw/{mid}.wem';pcm_path=f'pcm/{mid}.wav'
        if raw[:4]!=b'RIFF':raise ValueError('Expected native Wwise RIFF media')
        output(raw_path,raw)
        metadata=json.loads(run([vgmstream,'-I','-m',OUTPUT/raw_path]))
        (OUTPUT/pcm_path).parent.mkdir(parents=True,exist_ok=True)
        run([vgmstream,'-i','-W','4','-o',OUTPUT/pcm_path,OUTPUT/raw_path])
        pcm=(OUTPUT/pcm_path).read_bytes()
        fmt,samples,values=read_float_wav(pcm)
        frames=fmt['frames'];rate=fmt['sampleRate'];channels=fmt['channels']
        if (frames,rate,channels)!=(metadata['numberOfSamples'],metadata['sampleRate'],metadata['channels']):
            raise ValueError('Decoded WAV differs from decoder metadata')
        peak=max(abs(x) for x in values); rms=math.sqrt(sum(x*x for x in values)/len(values))
        manifest['outputs'].append({'path':pcm_path,'sha256':sha(pcm),'bytes':len(pcm)})
        manifest['media'].append({'id':mid,'rawPath':raw_path,'pcmPath':pcm_path,
            'source':'wwise.audio_sharedUI.pck','sourceBankOffset':item['bankOffset'],
            'sourcePackageOffset':item['bankOffset']+bank_entries['wwise.audio_sharedUI.pck']['offset'],
            'sourceDataRelativeOffset':item['dataRelativeOffset'],'sourceBytes':item['size'],'originalMediaSha256':sha(raw),
            'decoderMetadata':metadata,'wav':{'encoding':'IEEE float32 little-endian','sampleRate':rate,'channels':channels,
                'frames':frames,'duration':frames/rate,'pcmSha256':sha(samples),'peak':peak,'rms':rms},
            'processing':'vgmstream -i -W 4: original rate/channels, one source pass, float32 avoids PCM16 clipping; no normalization/gain/filter/pitch baked in'})
    # Static local player for dry media only. No network calls or automatic audible playback.
    rows=''.join(f'<li>Original media {m["id"]}: {m["wav"]["duration"]:.6f}s — '
        f'<audio controls preload="none" src="{m["pcmPath"]}"></audio></li>' for m in manifest['media'])
    html='<!doctype html><meta charset="utf-8"><title>Native quest-toaster dry media</title><h1>Native quest-toaster audio</h1><p>Original decoded media, one pass. Gain, pitch, HPF, loop and layer metadata are in manifest.json. These controls play dry sources, not a Wwise event mix.</p><ul>'+rows+'</ul><p>Progress-end is a Stop action; intro/outro share one media file; completion has three layers.</p>'
    output('preview.html',html.encode())
    dump_json(OUTPUT/'manifest.json',manifest)
    dump_json(WORK/'extraction-receipt.json',{'eventCount':len(events),'playEvents':4,'stopEvents':1,
        'uniqueMedia':len(manifest['media']),'allMediaRecovered':True,'graphNodes':len(closure),
        'manifestSha256':sha((OUTPUT/'manifest.json').read_bytes()),
        'visualCueSha256Unchanged':sha(original_cues.read_bytes()),
        'nativeSourcesReadOnly':True,'sourcePackages':list(PINS)})
    print(json.dumps({'events':len(events),'media':len(manifest['media']),'graphNodes':len(closure),'wavDurations':{m['id']:m['wav']['duration'] for m in manifest['media']}}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inspect',action='store_true')
    p.add_argument('--source',type=Path,default=SOURCE)
    p.add_argument('--wwiser',type=Path,default=WORK/'tool-runtime/wwiser.pyz')
    p.add_argument('--vgmstream',type=Path,default=WORK/'tool-runtime/vgmstream/vgmstream-cli.exe');args=p.parse_args()
    if args.inspect:
        path=SOURCE/'wwise.audio_data.pck';raw=path.read_bytes()
        entry=next(e for e in pck_entries(raw) if e['kind']=='bank')
        bank=raw[entry['offset']:entry['offset']+entry['size']]
        write(WORK/'scratch/quest-source.bnk',bank)
        print(json.dumps({'path':str(path),'sha256':sha(raw),'entry':entry,'hircObjects':len(inspect_bank(bank))}))
        raw=(SOURCE/'wwise.audio_sharedUI.pck').read_bytes();entry=next(e for e in pck_entries(raw) if e['kind']=='bank')
        media=embedded_media(raw[entry['offset']:entry['offset']+entry['size']])
        for mid in (29994940,1021069278,869024121,422387771,200517878):
            write(WORK/f'scratch/wem/{mid}.wem',media[mid]['bytes'])
    else:build(args.source,args.wwiser,args.vgmstream)
