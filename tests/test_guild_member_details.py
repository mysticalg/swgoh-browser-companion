import unittest

import guild_management as gm
from protocol import decode,field,text,first


def member(identity,role=2,nucleus=True):
 return field(1,identity)+field(4,role)+(field(21,'nucleus-'+identity) if nucleus else b'')


def preview(identity,name,level=85):
 return field(1,name)+field(2,level)+field(5,identity)+field(6,'nucleus-'+identity)


class Session:
 def __init__(self,rows,previews=(),profiles=None):
  self.value=decode(field(1,field(1,'guild')+field(2,'Guild'))+b''.join(field(2,row) for row in rows))
  self._initial={1:[b'self']};self.server_time=100;self.previews=previews;self.profiles=profiles or {};self.calls=[]
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method,decode(payload)))
  if method=='GetBatchNucleusPlayerPreview':return {1:list(self.previews)}
  if method=='GetPlayerArenaProfile':
   identity=text(decode(payload),1)
   return self.profiles.get(identity,{})
  raise AssertionError('Unexpected game method '+method)
 def read(self):return gm.member_details(self,self.value,gm.management(self,self.value))


class GuildMemberDetailsTests(unittest.TestCase):
 def test_batch_maps_by_ids_not_response_order_and_preserves_roles(self):
  s=Session([member('self',3),member('leader',4),member('other')],
            [preview('other','Same name',64),preview('leader','Guild Leader',85),preview('self','Same name',65)])
  m=s.read();rows={row['playerId']:row for row in m['members']}
  self.assertEqual([(rows[k]['name'],rows[k]['level']) for k in ('self','leader','other')],
                   [('Same name',65),('Guild Leader',85),('Same name',64)])
  self.assertFalse(m['canEdit']);self.assertTrue(rows['self']['isSelf'])
  self.assertEqual(rows['self']['memberLevel'],3);self.assertEqual(rows['leader']['memberLevel'],4)
  self.assertEqual(m['memberDetailsUnavailable'],0)
  self.assertEqual([method for _,method,_ in s.calls],['GetBatchNucleusPlayerPreview'])
  self.assertCountEqual(s.calls[0][2][1],[b'nucleus-self',b'nucleus-leader',b'nucleus-other'])

 def test_legacy_missing_nucleus_uses_small_profile_read_and_exact_identity(self):
  s=Session([member('self',nucleus=False)],profiles={'self':{1:[b'Player'],2:[40],4:[b'self']}})
  row=s.read()['members'][0]
  self.assertEqual((row['name'],row['level']),('Player',40))
  self.assertEqual(s.calls,[('PlayerRpc','GetPlayerArenaProfile',{1:[b'self'],3:[1]})])

 def test_mismatched_or_conflicting_previews_cannot_label_another_member(self):
  for previews in ([preview('other','Wrong')[:-len(field(6,'nucleus-other'))]+field(6,'nucleus-self')],
                   [preview('self','First'),preview('self','Conflicting')]):
   with self.subTest(previews=previews):
    s=Session([member('self')],previews,{'self':{1:[b'Wrong again'],2:[85],4:[b'other']}})
    m=s.read();self.assertEqual(m['members'][0]['name'],'')
    self.assertIsNone(m['members'][0]['level']);self.assertEqual(m['memberDetailsUnavailable'],1)

 def test_omitted_profile_uses_only_its_own_fallback(self):
  s=Session([member('self'),member('other')],[preview('self','Self',19)],
            {'other':{1:[b'Other'],2:[22],4:[b'other']}})
  rows={row['playerId']:row for row in s.read()['members']}
  self.assertEqual((rows['other']['name'],rows['other']['level']),('Other',22))
  self.assertEqual([text(request,1) for _,method,request in s.calls if method=='GetPlayerArenaProfile'],['other'])

 def test_existing_complete_native_member_details_need_no_player_requests(self):
  s=Session([member('self')+field(2,'Known')+field(3,85)])
  self.assertEqual(s.read()['members'][0]['name'],'Known');self.assertEqual(s.calls,[])

 def test_zero_or_invalid_level_remains_unknown_without_losing_a_valid_name(self):
  s=Session([member('self')],[preview('self','Named',0)])
  m=s.read();self.assertEqual(m['members'][0]['name'],'Named')
  self.assertIsNone(m['members'][0]['level']);self.assertEqual(m['memberDetailsUnavailable'],1)

 def test_display_name_does_not_grant_leader_controls(self):
  s=Session([member('self',2)],[preview('self','Leader',85)])
  m=s.read();self.assertFalse(m['canEdit']);self.assertEqual(m['memberRole'],'Member')
