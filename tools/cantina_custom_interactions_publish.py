"""Create immutable metadata snapshots; validate admitted MP3s, never overwrite live flat JSONs."""
import argparse,hashlib,json,os
from pathlib import Path
SHA=lambda b:hashlib.sha256(b).hexdigest()
NAMES=['database.json','native-definitions.json','audio/dialogue-audio-manifest.json','audio/classic-manifest.json','audio/delivery-settings.json']
def publish(root,output,manifest=None,database=None):
 overrides={'audio/dialogue-audio-manifest.json':manifest,'database.json':database};payload={name:(overrides.get(name) or root/name).read_bytes() for name in NAMES}
 dialogue=json.loads(payload[NAMES[2]]);classic=json.loads(payload[NAMES[3]]);delivery=json.loads(payload[NAMES[4]])
 assert delivery['timeStretchAllowed'] is False and delivery['baseTempo']==1 and delivery['playbackRate']==1,'Natural timing required'
 media={};ids=[]
 def admit(relative,sha):
  path=(root/relative).resolve();path.relative_to(root.resolve());data=path.read_bytes();assert SHA(data)==sha,'Changed admitted media: '+relative
  if relative in media:assert media[relative]['sha256']==sha
  media[relative]={'path':relative,'sha256':sha,'bytes':len(data)}
 for row in dialogue['entries']:
  if row['status']!='ready':continue
  assert row['id'] not in ids;ids.append(row['id']);assert row['file'] in ['classic/'+row['id']+'.mp3','generated/'+row['id']+'.mp3']
  if row.get('kind')=='original-generated-dialogue':
   assert row.get('userApproved') is True and row['identity']['engine']['postprocess']['tempo']==1 and row['identity']['engine']['postprocess']['timeStretch'] is False and row['duration']==row['unprocessedDuration'],'Unreviewed or altered speech'
  admit('audio/'+row['file'],row['sha256'])
 for row in classic['clips']:
  if row.get('status')=='cached' and row.get('mappingReviewed') is True:
   assert row['file']==row['id']+'.mp3';admit('audio/classic/'+row['file'],row['sha256'])
 revision=SHA(b''.join(name.encode()+b'\0'+payload[name] for name in NAMES));namespace='metadata/'+revision
 paths={name:namespace+'/'+name.replace('audio/','') for name in NAMES}
 receipt={'schema':'cantina-immutable-publication/v1','revision':revision,'metadataPaths':paths,'approvedDialogueIds':ids,'preloadDialogueLimit':min(64,len(ids)),'metadata':[{'path':paths[n],'sha256':SHA(data),'bytes':len(data)} for n,data in payload.items()],'media':list(media.values())}
 for name,data in payload.items():
  target=output/paths[name];target.parent.mkdir(parents=True,exist_ok=True)
  if target.exists():assert target.read_bytes()==data,'Immutable path conflict'
  else:
   with target.open('xb') as f:f.write(data)
 target=output/namespace/'publication.json';data=(json.dumps(receipt,indent=2)+'\n').encode()
 if target.exists():assert target.read_bytes()==data,'Immutable receipt conflict'
 else:
  with target.open('xb') as f:f.write(data)
 return receipt
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--manifest',type=Path);p.add_argument('--database',type=Path);a=p.parse_args();r=publish(a.root,a.output,a.manifest,a.database);print(json.dumps({'revision':r['revision'],'metadata':len(r['metadata']),'media':len(r['media']),'readyDialogue':len(r['approvedDialogueIds'])}))
