"""Pin the two newly exposed cycle boundaries without changing their admission."""
from roster_room_skin_recovery_source import *
def main():
 result={}
 for key in ['hondo_gl','mazkanata']:
  s,basis,prior=own_source(key);ptr,states=source.select_clip(s,prior);clip=ptr.read_typetree();index,avatar_ids=source.resolution_index(s,set(),set());rows=[]
  for b in clip['m_ClipBindingConstant']['genericBindings']:
   wanted=key=='hondo_gl' and b['path']==3716940616 or key=='mazkanata' and b['typeID']==25
   if not wanted:continue
   matches=list(index.get(b['path'],{}).values());target=matches[0][0] if len(matches)==1 else None;renderers=[]
   if target:
    tid=int(target['transformPathId']);go=s['trs'][tid].m_GameObject.m_PathID
    for o in s['objects']:
     if o.type.name not in ['MeshRenderer','SkinnedMeshRenderer']:continue
     r=o.read()
     if r.m_GameObject.m_PathID!=go:continue
     renderers.append(dict(pathId=str(o.path_id),name=r.m_GameObject.read().m_Name,sourceClass=o.type.name,treeSha256=tree_sha(o.read_typetree()),sourceEnabled=bool(r.m_Enabled)))
   rows.append(dict(binding=b,sourceTarget=target,sourceRenderers=renderers,avatarSkeletonSlotIndices=[i for i,v in enumerate(s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID']) if v==b['path']],avatarTosPaths=[p for crc,p in s['avatar']['m_TOS'] if crc==b['path']]))
  result[key]=dict(modelSha256=basis['modelSha256'],sourceBundleSha256=basis['sourceBundleSha256'],clipPathId=str(ptr.m_PathID),clipTreeSha256=tree_sha(clip),clipName=clip['m_Name'],avatarTreeSha256=tree_sha(s['avatar']),controllerTreeSha256=tree_sha(s['actor'].m_Controller.read_typetree()),states=[{k:v for k,v in st.items() if k!='raw'} for st in states],bindings=rows,decision='Weights recovered; cycle remains rejected. No channel dropped and no missing renderer/target substituted.')
 dump(WORK/'pending-cycle-boundaries.json',result)
if __name__=='__main__':main()
