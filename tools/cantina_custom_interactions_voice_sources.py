"""Read-only native voice discovery. Never assign a speaker from a filename alone."""
import argparse,hashlib,json,sys,subprocess,io,xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from extract_native_audio import package_entries,bank_media,bank_objects,fnv_name

def sha(b):return hashlib.sha256(b).hexdigest()
def inspect(args):
 import UnityPy
 out=args.output;out.mkdir(parents=True,exist_ok=True)
 records=[]
 keys=args.models.split(',') if args.models!='all' else sorted(set(json.loads((Path(__file__).resolve().parents[1]/'assets/roster-room-source-evidence/source/primary-bindings.json').read_text()).values()))
 for key in keys:
  paths=list((args.cache/('char_'+key+'_pre')).rglob('__data'))
  if not paths:continue
  path=max(paths,key=lambda p:p.stat().st_mtime);env=UnityPy.load(str(path));found=[]
  for obj in env.objects:
   if obj.type.name not in ('MonoBehaviour','AnimationClip'):continue
   try:tree=obj.read_typetree()
   except Exception:continue
   if obj.type.name=='AnimationClip':
    if tree.get('m_Events'):found.append({'pathId':str(obj.path_id),'type':obj.type.name,'name':tree.get('m_Name'),'events':tree['m_Events']})
   else:found.append({'pathId':str(obj.path_id),'type':obj.type.name,'tree':tree})
  strings=[]
  def walk(v):
   if isinstance(v,dict):
    for x in v.values():walk(x)
   elif isinstance(v,list):
    for x in v:walk(x)
   elif isinstance(v,str) and (v.startswith(('Play_','PLAY_','Stop_','VO_'))):strings.append(v)
  walk(found)
  records.append({'model':key,'sourceBundle':str(path),'sha256':sha(path.read_bytes()),'objects':found,'audioNames':sorted(set(strings))})
  print(json.dumps({'model':key,'eventObjects':len(found),'audioNames':sorted(set(strings))}),flush=True)
 packages=[]
 for name in ['sharedVO','VO_Placeholder']:
  p=args.audio/('wwise.audio_'+name+'.pck')
  if not p.exists():continue
  entries=[]
  for identifier,language,ext,raw in package_entries(p.read_bytes()):
   row={'id':identifier,'language':language,'extension':ext,'bytes':len(raw),'sha256':sha(raw)}
   if ext=='bnk':row.update(media=[{'id':mid,'bytes':len(b),'sha256':sha(b)} for mid,b in bank_media(raw)],events=[oid for kind,oid,b in bank_objects(raw) if kind==4])
   entries.append(row)
  packages.append({'package':p.name,'sha256':sha(p.read_bytes()),'entries':entries})
 (out/'native-voice-discovery.json').write_text(json.dumps({'schema':'cantina-voice-discovery/v1','models':records,'packages':packages,'admission':'Unassigned until exact native event/object/media chain and clean speech review exist.'},indent=2),encoding='utf8')
 print(json.dumps({'packages':[(p['package'],len(p['entries'])) for p in packages]}))
 if args.bank_xml:
  nodes={}
  # wwiser's combined dump may concatenate multiple root elements.
  xml=b'<banks>'+args.bank_xml.read_bytes()+b'</banks>'
  for _,element in ET.iterparse(io.BytesIO(xml),events=('end',)):
   if element.tag!='object' or not element.get('name','').startswith('CAk'):continue
   field=element.find("field[@name='ulID']")
   if field is None:continue
   fields=[dict(f.attrib) for f in element.iter('field') if f.get('value')]
   nodes[int(field.get('value'))]={'type':element.get('name'),'fields':fields}
   element.clear()
  names=sorted({name for m in records for name in m['audioNames'] if name.lower().startswith('play_vo')});traces=[]
  for name in names:
   eid=fnv_name(name);seen=set();queue=[eid];media=set()
   while queue:
    oid=queue.pop()
    if oid in seen or oid not in nodes:continue
    seen.add(oid)
    for f in nodes[oid]['fields']:
     if f['name'] in ('ulActionID','ulChildID','ulTargetID','idExt'):queue.append(int(f['value']))
     if f['name']=='sourceID':media.add(int(f['value']))
   traces.append({'eventName':name,'eventId':eid,'eventFound':eid in nodes,'objectIds':sorted(seen),'mediaIds':sorted(media),'nodes':{str(i):nodes[i] for i in sorted(seen)}})
  if args.vgmstream:
   wanted={mid for t in traces for mid in t['mediaIds']};media_dir=out/'reference-candidates';media_dir.mkdir(exist_ok=True)
   for identifier,language,ext,raw in package_entries((args.audio/'wwise.audio_sharedVO.pck').read_bytes()):
    if ext!='wem' or identifier not in wanted:continue
    source=media_dir/(str(identifier)+'.wem');source.write_bytes(raw);wav=source.with_suffix('.wav')
    subprocess.run([str(args.vgmstream),'-o',str(wav),str(source)],capture_output=True,check=True,timeout=30)
   for t in traces:
    t['decoded']=[{'mediaId':mid,'wavSha256':sha((media_dir/(str(mid)+'.wav')).read_bytes())} for mid in t['mediaIds'] if (media_dir/(str(mid)+'.wav')).exists()]
  (out/'native-event-media-traces.json').write_text(json.dumps({'schema':'cantina-voice-source-traces/v1','bankXmlSha256':sha(args.bank_xml.read_bytes()),'traces':traces},indent=2),encoding='utf8')
  print(json.dumps({'voiceEvents':len(traces),'mappedEvents':sum(bool(t['mediaIds']) for t in traces),'uniqueMedia':len({mid for t in traces for mid in t['mediaIds']})}),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--cache',type=Path,default=Path.home()/'AppData/LocalLow/Unity/Electronic Arts_SWGoH');p.add_argument('--audio',type=Path,default=Path.home()/'AppData/Local/Temp/Electronic Arts/SWGoH/Progressive/Audio');p.add_argument('--models',default='vader,ahsoka,han,obiwanep4,luke_ep4');p.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'work/cantina-custom-interactions/audio');p.add_argument('--bank-xml',type=Path);p.add_argument('--vgmstream',type=Path);inspect(p.parse_args())
