"""Read-only AKPK/BNK extraction from the game's progressive audio cache."""
import argparse,hashlib,json,struct
from pathlib import Path

DEFAULT_AUDIO=Path.home()/'AppData/Local/Temp/Electronic Arts/SWGoH/Progressive/Audio'

def package_entries(data):
    if data[:4]!=b'AKPK':raise ValueError('Not a Wwise AKPK package')
    header,flag,langs,banks,sounds=struct.unpack_from('<6I',data)[1:]
    if flag!=1:raise ValueError('Unsupported package byte order')
    external=struct.unpack_from('<I',data,24)[0] if langs+banks+sounds+16<header else 0
    at=(28 if external else 24)+langs
    for length,extension in [(banks,'bnk'),(sounds,'wem'),(external,'wem')]:
        if not length:continue
        count=struct.unpack_from('<I',data,at)[0];width=(length-4)//count if count else 0;start=at+4
        if count and width not in (20,24):raise ValueError('Unsupported package entry width')
        for i in range(count):
            row=start+i*width
            if width==20:identifier,block,size,offset,language=struct.unpack_from('<5I',data,row)
            else:identifier,block,size,offset,language=struct.unpack_from('<IIQII',data,row)
            offset*=block or 1
            if offset+size>len(data):raise ValueError('Package entry outside file')
            yield identifier,language,extension,data[offset:offset+size]
        at+=length

def bank_chunks(data):
    at=0
    while at+8<=len(data):
        kind=data[at:at+4];size=struct.unpack_from('<I',data,at+4)[0]
        if at+8+size>len(data):raise ValueError('Bank chunk outside file')
        yield kind,data[at+8:at+8+size];at+=8+size

def bank_media(data):
    chunks=dict(bank_chunks(data));index=chunks.get(b'DIDX',b'');payload=chunks.get(b'DATA',b'')
    for at in range(0,len(index),12):
        identifier,offset,size=struct.unpack_from('<III',index,at)
        if offset+size>len(payload):raise ValueError('Media outside DATA chunk')
        yield identifier,payload[offset:offset+size]

def bank_objects(data):
    hierarchy=dict(bank_chunks(data)).get(b'HIRC',b'')
    if not hierarchy:return
    count=struct.unpack_from('<I',hierarchy)[0];at=4
    for _ in range(count):
        kind,size=struct.unpack_from('<BI',hierarchy,at);at+=5
        if size<4 or at+size>len(hierarchy):raise ValueError('HIRC object outside bank')
        yield kind,struct.unpack_from('<I',hierarchy,at)[0],hierarchy[at+4:at+size];at+=size

def fnv_name(name):
    result=2166136261
    for value in name.lower().encode():result=((result*16777619)^value)&0xffffffff
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('packages',nargs='+');parser.add_argument('--output',type=Path,default=Path('work/native-audio'));args=parser.parse_args()
    for name in args.packages:
        path=DEFAULT_AUDIO/('wwise.audio_'+name+'.pck');destination=args.output/name;destination.mkdir(parents=True,exist_ok=True);events=[];files=[]
        for identifier,language,extension,payload in package_entries(path.read_bytes()):
            target=destination/f'{identifier}.{extension}';target.write_bytes(payload)
            files.append(dict(id=identifier,language=language,extension=extension,bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest()))
            if extension!='bnk':continue
            for media_id,media in bank_media(payload):
                target=destination/f'{media_id}.wem'
                if not target.exists() or target.stat().st_size<len(media):target.write_bytes(media)
            events.extend(identifier for kind,identifier,_ in bank_objects(payload) if kind==4)
        (destination/'manifest.json').write_text(json.dumps(dict(package=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),files=files,events=events),indent=2),encoding='utf-8')
        print(json.dumps(dict(package=name,events=len(events),media=len(list(destination.glob('*.wem'))))),flush=True)

if __name__=='__main__':main()
