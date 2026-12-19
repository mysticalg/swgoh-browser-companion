"""Independent off-grid native idle evaluations for the bounded GPU review."""
from roster_room_skin_recovery_export import *
def main():
 source.mesh_arrays=recovered_arrays;body=FullSourceCPU();pipeline=NativePipeline();names=read(ACTOR/'work/roster-room-source-evidence/binding-names.json');cat=read(OUT/'catalogue.json')
 for key in ['000','captainrex','wrecker_s3','raccoon']:
  if cat['models'][key]['status']!='source-cycle-ready':raise ValueError('Review case not ready '+key)
  s,basis,prior=own_source(key);old._basis=basis;_,doc,access=glb(ACTOR/'assets/cantina/avatars'/f'{key}.glb');bindings=old.mapping(s,basis,doc);skins,_,_,rigid=source.source_skins(s,basis);evaluate,_=fixture(s,basis,doc,access,bindings,skins,rigid);ptr,states=source.select_clip(s,prior);clip=ptr.read_typetree();frames=[]
  for phase in [.113,.357,.719]:
   t=clip['m_MuscleClip']['m_StartTime']+(clip['m_MuscleClip']['m_StopTime']-clip['m_MuscleClip']['m_StartTime'])*phase;local=source_locals(s,clip,states,t,body,pipeline,names);v,e=evaluate(local)
   frames.append(dict(sourceTime=t,sourceTransformIds=[str(i) for i in sorted(local)],matrices=[x for i in sorted(local) for x in local[i].reshape(16,order='F').tolist()],expectedRecoveredSkins=copy.deepcopy(old._recovery_evaluations[-1]),maxNumericalError=e))
  dump(WORK/'review-inputs'/f'{key}.json',dict(modelSha256=basis['modelSha256'],clipTreeSha256=tree_sha(clip),method='Own native full scalar/body evaluation at off-grid phases .113/.357/.719, separate from baked playback frames',frames=frames));print(key,flush=True)
if __name__=='__main__':main()
