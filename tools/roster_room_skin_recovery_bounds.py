"""Independent original per-bone bounds check for every recovered single-index skin."""
from roster_room_skin_recovery_source import *
import gzip
def main():
 audit=read(WORK/'serialized-audit.json');cat=read(OUT/'catalogue.json');proofs=[]
 for key,record in cat['models'].items():
  receipt=read(OUT/record['skinReceiptFile'])
  for m in receipt['sourceSkinInputs']:
   raw=gzip.decompress((OUT/m['file']).read_bytes());pos=np.frombuffer(raw,dtype='<f4',count=m['vertices']*3).reshape(-1,3);j=np.frombuffer(raw,dtype='<u4',offset=m['vertices']*24);a=next(x for x in audit['cases'][key]['meshes'] if x['meshPathId']==m['meshPathId']);rows=[]
   for index in np.unique(j):
    B=np.array(m['bones'][int(index)]['originalBindMatrix']).reshape(4,4,order='F');p=(B@np.column_stack([pos[j==index],np.ones(np.count_nonzero(j==index))]).T).T[:,:3];box=a['bonesAABB'][int(index)];lo=[box['m_Min'][v] for v in 'xyz'];hi=[box['m_Max'][v] for v in 'xyz'];err=max(float(np.max(np.abs(p.min(0)-lo))),float(np.max(np.abs(p.max(0)-hi))))
    if err>2e-7:raise ValueError('Recovered assignment disagrees with original bone AABB '+key+' '+m['renderer'])
    rows.append(dict(boneIndex=int(index),vertices=len(p),error=err,decodedMin=p.min(0).tolist(),decodedMax=p.max(0).tolist(),sourceMin=lo,sourceMax=hi))
   proofs.append(dict(modelKey=key,renderer=m['renderer'],meshPathId=m['meshPathId'],bones=rows))
 dump(WORK/'bone-aabb-proof.json',dict(method='Original serialized per-bone AABB vs recovered single-index assignment and original bindPose*rawMeshPositions; independent original bounds',meshes=proofs,maxError=max(r['error'] for p in proofs for r in p['bones'])))
 cat['engineSha256']='3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324';cat['nativeBranchFile']='source/native-branch.json';cat['nativeBranchSha256']=sha((OUT/cat['nativeBranchFile']).read_bytes());cat['baseIdlePlayerSha256']=sha((ROOT/'assets/roster-room-animated-idles/player.mjs').read_bytes());cat['boneBoundsProofSha256']=sha((WORK/'bone-aabb-proof.json').read_bytes());dump(OUT/'catalogue.json',cat);print('47 meshes original bone AABB max error',max(r['error'] for p in proofs for r in p['bones']),flush=True)
if __name__=='__main__':main()
