"""Apply the user's explicit selection of revised audition Conversation 1."""
import argparse,hashlib,json,shutil,urllib.request,wave,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
p=argparse.ArgumentParser();p.add_argument('audition',type=Path);a=p.parse_args();d=json.loads((a.audition/'audition.json').read_text());checks=json.loads((a.audition/'audio-checks.json').read_text());assert checks['passed']
audio=ROOT/'assets/cantina-custom-interactions/audio';selected=d['generatedEntries'][:3];generated=audio/'generated';generated.mkdir(exist_ok=True);refs=audio/'references';refs.mkdir(exist_ok=True)
assert d['engine'].get('postprocess',{}).get('tempo',1)==1 and not d['engine'].get('postprocess',{}).get('timeStretch'), 'Time-stretched auditions cannot be enabled'
assert all(not r.get('pacingApplied') and r['identity'].get('additionalTempo',1)==1 for r in selected), 'Time-stretched clips cannot be enabled'
approval={'approved':True,'date':'2026-12-13','revision':3,'conversation':1,'userInstruction':'Use Conversation 1 voices; do not use time stretching at all','rejectedConversation':2,'rejectionReason':'Conversation 2 sounded bad and time-stretched','scope':'Conversation 1 dialogue and character reference voices, newly synthesized at natural speed. All tempo alterations prohibited.'}
entries=[]
for row in selected:
 source=a.audition/row['file'];assert sha(source.read_bytes())==row['sha256'];shutil.copyfile(source,generated/row['file'])
 entries.append({**row,'status':'ready','userApproved':True,'approval':approval,'textHash':sha(row['text'].encode()),'file':'generated/'+row['file'],'voiceMode':'speech'})
delivery={'schema':'cantina-dialogue-delivery/v1','approval':approval,'generationSettings':d['engine']['settings'],'seed':41,'locale':'en','baseTempo':1,'timeStretchAllowed':False,'playbackRate':1,'turnGapSeconds':.8,'qualityPolicy':'Natural generation timing only. Regenerate or improve references if a line is rushed; never time-stretch, respeed, or alter playback rate. Conversation 2 is excluded.'}
write(audio/'delivery-settings.json',delivery);write(audio/'generated-manifest.json',{'schema':'cantina-dialogue-audio/v1','entries':entries,'approval':approval})
voices=json.loads((audio/'voices.json').read_text());voices.update(fullBatchApproved=True,liveGeneratedSpeechEnabled=True,approval=approval,delivery=delivery)
for speaker,reference in d['references'].items():
 ref=refs/(speaker.lower()+'-approved-v2.wav');original=refs/(speaker.lower()+'-approved-v2-source.mp3')
 if not original.exists():
  with urllib.request.urlopen(reference['url'],timeout=30) as response:original.write_bytes(response.read())
 assert sha(original.read_bytes())==reference['sourceSha256'];subprocess.run(['ffmpeg','-v','error','-y','-i',str(original),'-t','10','-ac','1','-ar','24000',str(ref)],check=True)
 # The same verified MP3 decoded by another installed FFmpeg can have a
 # different WAV container header. Record the ACTUAL generated reference hash.
 voices['profiles'][speaker].update(status='ready',version=2,speechReviewed=True,reference=str(ref.relative_to(ROOT)).replace('\\','/'),referenceSha256=sha(ref.read_bytes()),approvedAuditionReferenceSha256=reference['referenceSha256'],referenceTransform='Same verified original MP3; local FFmpeg mono 24kHz WAV; actual file hash retained',identityEvidence={'kind':'online-character-sample','definition':speaker,'sourceURL':reference['url'],'boardURL':reference['board'],'production':reference['production'],'characterIdentity':reference['identity']},approval=approval,delivery=delivery)
 voices['profiles'][speaker].pop('reason',None)
write(audio/'voices.json',voices)
status=json.loads((audio/'audition-status.json').read_text());status.update(generatedAuditionLines=15,liveReadyGeneratedLines=len(entries),fullBatchApproved=True,currentRevision=3,selectedConversation=1,approval=approval,timeStretchAllowed=False);write(audio/'audition-status.json',status)
classic=json.loads((audio/'dialogue-audio-manifest.json').read_text());classic['entries']=[e for e in classic['entries'] if e.get('kind')=='original-recording']+entries;write(audio/'dialogue-audio-manifest.json',classic);write(audio/'manifest.json',classic)
print(json.dumps({'approvedConversation':1,'readyGeneratedLines':len(entries),'voices':list(d['references']),'turnGapSeconds':.8}))
