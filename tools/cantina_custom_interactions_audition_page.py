"""Build a local playable audition with exact character labels and source receipts."""
import argparse,html,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('directory',type=Path);a=p.parse_args();d=json.loads((a.directory/'audition.json').read_text());h=html.escape
names={'HANSOLO':'Han Solo','PRINCESSLEIA':'Princess Leia','VADER':'Darth Vader','OLDBENKENOBI':'Old Ben'}
new=not set(d['references']).issubset({'VADER','OLDBENKENOBI'});title='Han and Leia — voice audition' if new else 'Cantina voice audition'
sections=[]
for i in range(0,len(d['generatedEntries']),3):
 rows=d['generatedEntries'][i:i+3];lines=''.join('<li><b>'+h(names.get(r['speaker'],r['speaker']))+'</b><p>'+h(r['text'])+'</p><audio controls preload="none" src="'+h(r['file'])+'"></audio></li>' for r in rows)
 sections.append('<section><h2>Conversation '+str(i//3+1)+'</h2><audio controls preload="none" src="generated-exchange-'+str(i//3+1)+'.mp3"></audio><ol>'+lines+'</ol></section>')
refs=''.join('<p><b>'+h(names.get(k,k))+'</b> · '+h(v['production'])+' · '+str(round(v['excerptSeconds'],2))+'s reference · <a href="'+h(v['board'])+'">source board</a><br><code>'+h(v['sourceSha256'])+'</code></p>' for k,v in d['references'].items())
settings=d['engine']['settings'];classic=''
if (a.directory/'vader-classic-waiting.mp3').exists():classic='<section><h2>Original Vader sample</h2><audio controls preload="none" src="vader-classic-waiting.mp3"></audio><p>Original recording, separate from generated speech.</p></section>'
notice='New voice audition only — not enabled in the companion.' if new else 'Selected character references — natural speech timing.'
page='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+h(title)+'</title><style>body{margin:30px auto;max-width:900px;padding:20px;background:#101925;color:#e9f0f5;font:17px/1.5 system-ui}section{background:#203147;border:1px solid #3b5470;border-radius:12px;padding:22px;margin:22px 0}audio{width:100%}li{padding:10px 0}li p{margin:5px 0}code{font-size:10px;overflow-wrap:anywhere}a{color:#a4dcff}details{font-size:13px}</style><h1>'+h(title)+'</h1><p>'+notice+'</p><p>Original custom dialogue generated locally with Chatterbox. Natural speed throughout; no time stretching or playback-rate changes. '+str(d.get('turnGapSeconds',0))+'s silence between speakers. Judge the character voice and pacing; automated word checks do not establish resemblance.</p>'+classic+''.join(sections)+'<details><summary>References and generation settings</summary>'+refs+'<p>Chatterbox '+h(d['engine']['version'])+' · seed '+str(d['engine']['seed'])+' · exaggeration '+str(settings['exaggeration'])+' · CFG '+str(settings['cfg_weight'])+' · temperature '+str(settings['temperature'])+'</p></details><script>document.addEventListener("play",e=>document.querySelectorAll("audio").forEach(a=>{if(a!==e.target)a.pause()}),true)</script></html>'
(a.directory/'index.html').write_text(page,encoding='utf8');print(str(a.directory/'index.html'))
