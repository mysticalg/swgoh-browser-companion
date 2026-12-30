"""Independently compare a new public revision with qualified consumed inputs."""
import argparse,gzip,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,text
from native_game_data import Native
import coliseum_data_qualification as q

TABLES=(2,3,8,9,10,14,19,20,33,35,56,63,4023,4024,4025,4026)
BOSSES=('DRYAX','TERENTATEK','PIRATEATST')

def digest_rows(rows):return q._digest([r.hex() for r in rows])

def build(cache,current,manifest,protos):
 shared=q._load('coliseum-pirateatst-qualification.json.gz');segment=manifest['segment']
 if segment not in shared['segments']:raise ValueError('The prior shared source segment is unknown')
 if manifest['metadataVersion']==shared['metadataVersion']:raise ValueError('A distinct current source is required')
 if [r['prior'] for r in manifest['sources']]!=shared['segments'][segment]['sources']:raise ValueError('Prior source chain changed')
 old={};new={}
 for item in manifest['sources']:
  before=(cache/item['prior']['file']).read_bytes();after=(current/item['file']).read_bytes()
  for raw,record in ((before,item['prior']),(after,item)):
   if len(raw)!=record['length'] or hashlib.sha256(raw).hexdigest()!=record['sha256']:raise ValueError('Public source digest changed')
  old.update(decode(before));new.update(decode(after))
 table_checks={}
 for tag in TABLES:
  a,b=old[tag],new[tag]
  if tag==63:a,b=sorted(a),sorted(b) # Definition membership is keyed, not list order.
  if a!=b:raise ValueError('A shared combat table changed: '+str(tag))
  table_checks[str(tag)]=dict(equal=True,sha256=digest_rows(b),rows=len(b))
 native=Native(protos)
 def nodes(wire):
  campaign=next(native.message('Campaign',r) for r in wire[4001] if text(decode(r),1)=='ERA')
  return {n['id']:n for m in campaign['campaignMap'] if m['id']=='COLISEUM' for g in m['campaignNodeDifficultyGroup'] for n in g['campaignNode']}
 old_nodes,new_nodes=nodes(old),nodes(new);bosses={}
 for boss in BOSSES:
  prior=q.boss_catalogue(boss,shared['metadataVersion'])
  checks={}
  for tag,label,ids in ((1,'units',set(prior['compiledChecks']['unit'])|set(prior['loanedChecks']['units'])),
                         (17,'gear',set(prior['statChecks']['gearData'])),
                         (21,'effects',set(prior['compiledChecks']['effect']))):
   a={text(decode(r),1):r for r in old[tag]};b={text(decode(r),1):r for r in new[tag]}
   checked={}
   for identity in sorted(ids):
    if identity not in a or identity not in b or a[identity]!=b[identity]:raise ValueError('Consumed '+label+' changed: '+identity)
    checked[identity]=hashlib.sha256(b[identity]).hexdigest()
   checks[label]=checked
  a={m['id']:m for m in old_nodes[boss]['campaignNodeMission']};b={m['id']:m for m in new_nodes[boss]['campaignNodeMission']}
  missions={}
  for identity in q.playable_missions(boss):
   if a[identity]!=b[identity]:raise ValueError('Full supported native mission changed: '+boss+'/'+identity)
   missions[identity]=q._digest(b[identity])
  bosses[boss]=dict(priorProofSha256=q._digest(prior),comparisons=checks,fullMissions=missions)
 return dict(schema=1,metadataVersion=manifest['metadataVersion'],priorMetadataVersion=shared['metadataVersion'],
  segment=segment,priorSharedProofSha256=q._digest(shared),sourceTables=table_checks,bosses=bosses,
  segments={segment:dict(sources=[{k:r[k] for k in ('file','length','sha256')} for r in manifest['sources']],
                       sourceGameplaySha256=q._digest(dict(tables=table_checks,bosses=bosses)))})

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('cache',type=Path);parser.add_argument('current',type=Path);parser.add_argument('protos',type=Path);args=parser.parse_args()
 result=build(args.cache,args.current,json.loads((args.current/'current-source-comparison.json').read_text()),args.protos)
 out=Path(__file__).resolve().parents[1]/'helper/coliseum-current-source-continuity.json.gz'
 out.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
 print(json.dumps(dict(metadata=result['metadataVersion'],tables=len(result['sourceTables']),bosses={k:dict(missions=len(v['fullMissions']),compared={name:len(rows) for name,rows in v['comparisons'].items()}) for k,v in result['bosses'].items()})))
