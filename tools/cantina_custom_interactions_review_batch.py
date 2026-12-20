"""Admit bounded natural speech after exact offline ASR and signal checks.
User approval covers selected voice references/settings, not invented canon.
"""
import argparse,hashlib,json,re,shutil
from pathlib import Path
from cantina_custom_interactions_publish import publish
SHA=lambda b:hashlib.sha256(b).hexdigest()
def main(a):
 root=a.root;audio=root/'audio';d=json.loads((a.batch/'audition.json').read_text());checks=json.loads((a.batch/'audio-checks.json').read_text());trans={r['id']:r for r in json.loads((a.batch/'transcription.json').read_text())};base=json.loads((a.base_manifest or audio/'dialogue-audio-manifest.json').read_text());delivery=json.loads((audio/'delivery-settings.json').read_text())
 assert checks['passed'] and delivery['approval']['approved'] is True and d['engine']['settings']==delivery['generationSettings']
 assert d['engine']['postprocess']['tempo']==1 and d['engine']['postprocess']['timeStretch'] is False
 refs={r['speaker']:r['reference']['sourceSha256'] for r in base['entries'] if r.get('kind')=='original-generated-dialogue'}
 admitted=[];pending=[];norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
 for row in d['generatedEntries']:
  assert row['reference']['sourceSha256']==refs[row['speaker']] and row['duration']==row['unprocessedDuration'] and not row.get('pacingApplied')
  data=(a.batch/row['file']).read_bytes();assert SHA(data)==row['sha256']
  text=trans[row['id']];assert text['expected']==row['text']
  if not text['exactWordMatch'] or norm(text['expected'])!=norm(text['actual']):pending.append({'id':row['id'],'speaker':row['speaker'],'text':row['text'],'reason':'ASR word mismatch','actual':text['actual']});continue
  if any(old['status']=='ready' and (old['speaker'],old['text'])==(row['speaker'],row['text']) for old in base['entries']):continue
  target=audio/'generated'/row['file'];target.parent.mkdir(parents=True,exist_ok=True)
  if target.exists():assert target.read_bytes()==data
  else:shutil.copyfile(a.batch/row['file'],target)
  admitted.append({**row,'status':'ready','userApproved':True,'approval':{'scope':'Previously selected character reference voices/settings; ongoing updates authorized','voiceApproval':delivery['approval']},'qualityReview':{'mode':'offline automated signal and exact-word transcription','asr':text,'listeningReview':'not independently verified','timeStretch':False},'file':'generated/'+row['file'],'textHash':SHA(row['text'].encode()),'voiceMode':'speech'})
 replaced={(r['speaker'],r['text']) for r in admitted};combined={**base,'entries':[r for r in base['entries'] if (r['speaker'],r['text']) not in replaced]+admitted};a.work.mkdir(parents=True,exist_ok=True);manifest=a.work/'next-dialogue-manifest.json';manifest.write_text(json.dumps(combined,indent=2)+'\n');receipt=publish(root,a.output,manifest)
 report={'schema':'cantina-audio-batch-review/v1','generated':len(d['generatedEntries']),'admitted':len(admitted),'pending':pending,'newAudio':[{'id':r['id'],'file':r['file'],'sha256':r['sha256'],'duration':r['duration'],'speaker':r['speaker'],'text':r['text']} for r in admitted],'publicationRevision':receipt['revision'],'reviewLimitation':'ASR/signal checks do not prove accent/timbre quality; same user-selected reference/settings retained.'};(a.work/'review.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'admitted':len(admitted),'pending':len(pending),'revision':receipt['revision']}))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--base-manifest',type=Path);p.add_argument('--batch',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True);main(p.parse_args())
