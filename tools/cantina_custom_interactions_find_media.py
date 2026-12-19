"""Resolve exact traced media IDs in installed PCKs, read-only, no guessed speakers."""
import argparse,hashlib,json,mmap,subprocess,sys,wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from extract_native_audio import package_entries,bank_media
sha=lambda b:hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser();p.add_argument('--traces',type=Path,required=True);p.add_argument('--names',required=True);p.add_argument('--audio',type=Path,default=Path.home()/'AppData/Local/Temp/Electronic Arts/SWGoH/Progressive/Audio');p.add_argument('--output',type=Path,required=True);p.add_argument('--vgmstream',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
traces=[t for t in json.loads(a.traces.read_text())['traces'] if any(n.lower() in t['eventName'].lower() for n in a.names.split(','))];wanted={mid for t in traces for mid in t['mediaIds']};found={}
for source in sorted(a.audio.glob('*.pck')):
 with source.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
  try:
   for mid,language,ext,raw in package_entries(data):
    if ext!='wem' or mid not in wanted:continue
    if mid in found and found[mid]['bytes']>=len(raw):continue
    file=a.output/(str(mid)+'.wem');file.write_bytes(raw);found[mid]={'mediaId':mid,'language':language,'bytes':len(raw),'mediaSha256':sha(raw),'package':source.name,'packageSha256':sha(data)}
  except ValueError:continue
for mid,row in found.items():
 source=a.output/(str(mid)+'.wem');wav=source.with_suffix('.wav');subprocess.run([str(a.vgmstream),'-o',str(wav),str(source)],capture_output=True,check=True,timeout=30)
 with wave.open(str(wav)) as f:row.update(duration=f.getnframes()/f.getframerate(),sampleRate=f.getframerate(),channels=f.getnchannels(),wavSha256=sha(wav.read_bytes()))
result={'schema':'cantina-resolved-native-media/v1','traces':traces,'media':found,'missing':sorted(wanted-set(found))};(a.output/'media-receipts.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps({'media':found,'missing':result['missing']},indent=2))
