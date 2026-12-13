"""Reconcile all native base definitions without equating event rows with collectibles."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('source',type=Path);a=p.parse_args();raw=a.source.read_bytes();source=json.loads(raw);assert source['verified'] and source['sourceSha256']=='74acc1c9cbaf5a3310dae415282b5f4faf43a115bdd1debf7ba3bb2fcc5a12f8'
old=json.loads((ROOT/'assets/roster/catalogue.json').read_text())['units'];native={};aliases={};pending=[];candidates=[]
manual={'FOTF_VADER':'VADER','AWAKENEDREY':'REY','GLE_AWAKENEDREY':'REY','GLAHSOKA_GLAHSOKAEVENT':'GLAHSOKATANO','GLLEIA_GLE_INHERIT':'GLLEIA','GRIEVOUS_MARQUEE':'GRIEVOUS'}
for key,row in source['byId'].items():
 native[key]={'id':key,'type':row['type'],'name':row['name'],'unitPrefab':row['unitPrefab'],'categories':row['categories'],'variantCount':len(row['variants']),'recordSha256s':[v['recordSha256'] for v in row['variants']]}
 if row['type']!=1 or key in old:continue
 event=key in manual or any(t in key for t in ['_EVENT','_GLE','_JKL','_SPEEDERBIKERAID','_RADDUS','_JGEVENT','_PROVING_GROUNDS','_JOURNEY','_MARQUEE','_LEGACYEVENT','_MUDDY','FOTF_','AWAKENEDREY'])
 canonical=manual.get(key)
 if not canonical:
  matches=[k for k,v in old.items() if v['type']==1 and key.startswith(k+'_') and 'selftag_'+k.lower() in row['categories']]
  canonical=max(matches,key=len) if matches else None
 fake=any(c.startswith('selftag_fake') for c in row['categories'])
 if event and canonical and not fake:
  aliases[key]={'dialogueIdentity':canonical,'kind':'speederbike-event-alias' if 'SPEEDERBIKE' in key else 'event-or-transformed-alias','evidence':{'nativeId':key,'selfTags':[c for c in row['categories'] if c.startswith('selftag_')],'unitPrefab':row['unitPrefab'],'recordSha256s':native[key]['recordSha256s']},'scope':'Authored dialogue identity only. Never substitute models, rigs, clips, ownership or account instances.'}
 elif key in ['BIBFORTUNA','ASAJVENTRESS_BOUNTYHUNTER']:
  candidates.append(key)
 else:pending.append({'definition':key,'obtainableTag':'any_obtainable' in row['categories'],'reason':'Native event/NPC/transformed identity not proven equivalent to an authored persona; no invented relationship or speaker substitution.'})
result={'schema':'cantina-native-identity-audit/v1','sourceSha256':source['sourceSha256'],'projectionSha256':hashlib.sha256(raw).hexdigest(),'sourceDescription':'Full installed native base definitions; the primary filename mentions ships but includes characters. Rarity records grouped by base ID.','counts':{'nativeBaseDefinitions':len(native),'nativeCharacterDefinitions':sum(r['type']==1 for r in native.values()),'nativeShips':sum(r['type']==2 for r in native.values()),'meshCataloguePersonas':sum(v['type']==1 for v in old.values()),'additionalCharacterDefinitions':sum(r['type']==1 and k not in old for k,r in native.items()),'provenDialogueAliases':len(aliases),'additionalAuthoredCandidates':len(candidates),'unresolvedEventOrNpcDefinitions':len(pending)},'definitions':native,'dialogueAliases':aliases,'additionalAuthoredCandidates':candidates,'pending':pending,'collectibility':'any_obtainable is not proof of a distinct collectible persona. Actual ownership is exclusively the parent confirmed roster proof.'}
out=ROOT/'assets/cantina-custom-interactions/native-definitions.json';out.write_text(json.dumps(result,separators=(',',':')),encoding='utf8');print(json.dumps({'counts':result['counts'],'additionalCandidates':candidates,'pending':pending},indent=2))
