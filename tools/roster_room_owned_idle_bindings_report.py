"""Bounded two-case handoff inventory and checksums, own paths only."""
from roster_room_owned_idle_bindings_source import *
def main():
 catalogue=read(OUT/'catalogue.json');rows={}
 for key,record in catalogue['models'].items():
  r=read(OUT/record['file']);p=read(OUT/record['proofFile']);rows[key]=dict(definitions=r['definitions'],modelSha256=r['modelSha256'],clipName=r['clipName'],clipId=r['clipPathId'],avatarPathId=r['avatarPathId'],controllerPathId=r['controllerPathId'],sourceTime=r['sourceTime'],generic=not r['humanoid'],avatarSlots=len(p['avatarSlots']),matchedGraphSlots=len(p['avatarGraph']['matchedSlots']),sourceGraphAnchor=p['avatarGraph']['root'],absentSourceTargets=len(p['unboundAvatarSlots']),retainedUnboundChannels=len(r['unboundChannels']),maxWeightedError=r['proof']['maxWeightedReplayError'],maxDisplacement=r['proof']['maxVertexDisplacement'],startEndWeightedDisplacement=r['proof']['samples'][-1]['maxVertexDisplacementFromStart'],limits=r['limitations'])
 files={p.relative_to(OUT).as_posix():dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in OUT.rglob('*') if p.is_file() and p.name not in ['manifest.json','.gitattributes']}
 dump(OUT/'manifest.json',dict(schema='roster-owned-idle-binding-manifest/1',baseCommit='c3b8b0e6962dae6e836c8281b92e4b8475ec7fc9',files=files,models=rows,dependencies=PINS,coverage=dict(requested=2,sourceCyclesReady=2,live214ScopeRemeasured=False),runtime='Parent-injected immutable 5a store/player and original weighted-skin adapter; no new renderer/mixer/clock/provider'))
 print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
