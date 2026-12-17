"""Export cached soundboard clips with conservative UnitDef identity mappings."""
import argparse,hashlib,json,shutil,urllib.parse,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MAPPINGS={
 'sw-vader':(['VADER'],'character-armored-original-trilogy'),
 'sw-ben':(['OLDBENKENOBI'],'character-old-ben'), 'sw-ben-2':(['OLDBENKENOBI'],'character-old-ben-ghost'),
 'sw-obiwan':(['GENERALKENOBI','JEDIMASTERKENOBI'],'character-adult-prequel-kenobi'),
 'sw-yoda':(['GRANDMASTERYODA','HERMITYODA'],'character-yoda'),
 'sw-r2d2':(['R2D2_LEGENDARY'],'character-r2d2'), 'sw-c3po':(['C3POLEGENDARY'],'character-c3po'),
 'sw-chewbacca':(['CHEWBACCALEGENDARY','SMUGGLERCHEWBACCA','CLONEWARSCHEWBACCA','YOUNGCHEWBACCA'],'character-chewbacca-vocalizations'),
 'sw-luke':(['LUKESKYWALKER','COMMANDERLUKESKYWALKER','JEDIKNIGHTLUKE','STORMTROOPERLUKE'],'character-young-adult-luke'),
 'sw-hansolo':(['HANSOLO','HOTHHAN','STORMTROOPERHAN','SMUGGLERHAN'],'character-adult-han'),
 'sw-leia':(['PRINCESSLEIA','HOTHLEIA','GLLEIA','BOUSHH','LEIAJEDITRAINING'],'character-adult-leia'),
 'sw-ackbar':(['ADMIRALACKBAR'],'character-ackbar'), 'sw-jabba':(['JABBATHEHUTT'],'character-jabba'),
 'sw-bobafett':(['BOBAFETT'],'character-original-trilogy-boba'),
 'sw-jawas':(['JAWA','JAWAENGINEER','JAWASCAVENGER','CHIEFNEBIT','DATHCHA'],'species-jawa'),
 'sw-tusken':(['TUSKENRAIDER','TUSKENCHIEFTAIN','TUSKENHUNTRESS','TUSKENSHAMAN','URORRURRR'],'species-tusken'),
 # These boards identify the Trandoshan species, and the catalogue has the
 # named Trandoshan bounty hunter Bossk. Keep the scope explicit: this is a
 # species/game-performance pool, not a claim that every generic clip is a
 # film-recording of Bossk.
 'swjkja-trandoshan':(['BOSSK'],'species-trandoshan-game-performance'),
 'swobi-trandoshan':(['BOSSK'],'species-trandoshan-prequel-performance'),
 'sw-tarkin':(['GRANDMOFFTARKIN'],'character-tarkin'), 'sw-stormtrooper':(['STORMTROOPER'],'class-imperial-stormtrooper'),
 'sw-snowtrooper':(['SNOWTROOPER'],'class-imperial-snowtrooper'), 'sw-ig88':(['IG88'],'character-ig88'),
 'sw-lando':(['ADMINISTRATORLANDO','UNDERCOVERLANDO'],'character-adult-lando'), 'sw-lobot':(['LOBOT'],'character-lobot'),
 'sw-ewoks':(['CHIEFCHIRPA','EWOKELDER','EWOKSCOUT','LOGRAY','PAPLOO','TEEBO','WICKET','PRINCESSKNEESAA'],'species-ewok'),
 # Empire at War uses the singular board slug, but these are the same
 # anonymous Ewok vocalizations. Keep them in the species pool rather than
 # pretending an individual Ewok identity was proven by the source board.
 'sweaw-ewok':(['CHIEFCHIRPA','EWOKELDER','EWOKSCOUT','LOGRAY','PAPLOO','TEEBO','WICKET','PRINCESSKNEESAA'],'species-ewok-empire-at-war'),
 'sw-wampa':(['WAMPA'],'species-wampa'), 'sw-gg':(['GRIEVOUS'],'character-grievous'),
 'sw-battledroids':(['B1BATTLEDROIDV2','B1MERCDROID','STAP'],'class-b1-battle-droid'),
 'sw-wedge':(['WEDGEANTILLES'],'character-wedge-game-performance'), 'sw-mace':(['MACEWINDU','JEDIMASTERMACEWINDU'],'character-mace'),
 'sw-jarjar':(['JARJARBINKS'],'character-jarjar'), 'sw-katarn':(['KYLEKATARN'],'character-kyle-game-performance'),
 'sw-bobafett-2':(['BOBAFETT'],'character-adult-boba-game-performance'),
 'sw-anakin':(['ANAKINKNIGHT','GENERALSKYWALKER','LORDVADER'],'character-adult-unarmored-anakin-prequel-performance'),
 'swobi-droideka':(['DROIDEKA'],'class-droideka-game-performance'),
 'sweaw-probot':(['IMPERIALPROBEDROID'],'class-imperial-probe-droid-game-performance'),
 # Adult prequel Anakin stays separate from armored Vader; young Han/Lando
 # likewise never inherit their older film performance pools.
}
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=ROOT/'work/cantina-custom-interactions/audio/online-collection');p.add_argument('--output',type=Path,default=ROOT/'assets/cantina-custom-interactions/audio');a=p.parse_args();d=json.loads((a.source/'catalogue.json').read_text());characters=json.loads((ROOT/'assets/roster/catalogue.json').read_text())['units'];out=[];a.output.mkdir(parents=True,exist_ok=True);folder=a.output/'classic';folder.mkdir(exist_ok=True)
for clip in d['clips']:
 if clip['label'].lower().startswith('stop sound') or clip['sourceURL'].endswith('/1-st.mp3') or clip['collectionCharacter']=='Ewoks' and not clip['label'].isdecimal():continue
 board=urllib.parse.urlsplit(clip['board']).path.rstrip('/').split('/')[-1];mapping=MAPPINGS.get(board);file=a.source/'classic'/clip['file']
 if not mapping and clip['collectionCharacter'] in ['R2-D2','Chewbacca','Jabba The Hutt','Jawa','Tusken Raider','Tusken King']:
  fallback={'R2-D2':'sw-r2d2','Chewbacca':'sw-chewbacca','Jabba The Hutt':'sw-jabba','Jawa':'sw-jawas','Tusken Raider':'sw-tusken','Tusken King':'sw-tusken'}[clip['collectionCharacter']]
  definitions,scope=MAPPINGS[fallback];mapping=(definitions,scope+'-alternate-original-game-performance')
 row={**clip,'status':'indexed','definitions':[],'mappingReviewed':False,'autoDialogueEligible':False}
 if mapping:
  definitions,scope=mapping;row.update(definitions=[x for x in definitions if characters.get(x,{}).get('type')==1],identityScope=scope,mappingReviewed=True,runtimeMapping='explicit-board-identity',mappingEvidence=clip['board'],mappingQualifications='Board identifies the voice; species/class pools do not assert a specific named individual. No transcript/canonical scene claim unless separately verified.')
 if 'sister' in clip['label'].lower() and 'i am' in clip['label'].lower():row.update(mappingReviewed=False,sourceKind='soundboard-edit',runtimeMapping='edited-joke-excluded-from-character-pool')
 if file.exists():
  raw=file.read_bytes();row.update(status='cached',sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw));shutil.copyfile(file,folder/clip['file'])
 if board=='sw-vader' and clip['sourceURL'].endswith('/waiting.mp3'):
  row.update(transcript="I've been waiting for you, Obi-Wan.",transcriptStatus='verified',production='Star Wars: A New Hope (Episode IV)',scene='Death Star duel greeting',transcriptEvidence={'method':'Installed offline faster-whisper plus matching original film line','reference':'2026-12-13 audition source verification'},autoDialogueEligible=True,listenerDefinitions=['OLDBENKENOBI'])
  if file.exists():row['duration']=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(file)],text=True))
 out.append(row)
retained={r['file'] for r in out if r['status']=='cached'}
for old in folder.glob('*.mp3'):
 if old.name not in retained and len(old.stem)==64 and all(c in '0123456789abcdef' for c in old.stem):old.unlink()
coverage={'sourceBoards':d['boards'],'indexedSamples':len(out),'cachedSamples':sum(r['status']=='cached' for r in out),'mappedSamples':sum(r['mappingReviewed'] for r in out),'mappedCharacters':len({x for r in out if r['mappingReviewed'] for x in r['definitions']}),'ewokSamples':sum(r.get('identityScope')=='species-ewok' for r in out),'voiceboxReadySamples':sum(r['status']=='cached' and r['mappingReviewed'] for r in out),'failedBoards':d['boardFailures']}
manifest={'schema':'cantina-classic-voicebox/v1','sourceIndex':d['sourceIndex'],'clips':out,'coverage':coverage,'delivery':'Private static files. Original recordings are ignored by Git. This manifest does not deploy or enable main click handlers.'};(a.output/'classic-manifest.json').write_text(json.dumps(manifest,separators=(',',':')),encoding='utf8');print(json.dumps(coverage,indent=2))
dialogue=[{'id':c['id'],'speaker':definition,'text':c['transcript'],'file':'classic/'+c['file'],'sha256':c['sha256'],'status':'ready','duration':c['duration'],'kind':'original-recording','sourceURL':c['sourceURL']} for c in out if c['status']=='cached' and c['autoDialogueEligible'] and c.get('duration') for definition in c['definitions']]
approved=a.output/'generated-manifest.json'
if approved.exists():dialogue += [e for e in json.loads(approved.read_text())['entries'] if e.get('status')=='ready' and e.get('userApproved')]
(a.output/'dialogue-audio-manifest.json').write_text(json.dumps({'schema':'cantina-dialogue-audio/v1','entries':dialogue},indent=2),encoding='utf8')
