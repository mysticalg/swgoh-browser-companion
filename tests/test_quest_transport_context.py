import sys,unittest,socket,urllib.error
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcombat
class Tests(unittest.TestCase):
 def test_finish_transport_is_retained_without_replay_or_claimed_progress(self):
  class Session:
   _initial={}
   def __init__(self):self.calls=[]
   def account(self):return dict(serverTime=1,roster=[],energy=[])
   def rpc(self,service,method,payload):
    self.calls.append((service,method))
    if method=='BattleStart':return {1:[b'entry']}
    error=urllib.error.URLError(socket.gaierror(11001,'secret-host'))
    error.rpc_service=service;error.rpc_method=method;error.rpc_transport_phase='connect-or-send';raise error
  s=Session();row=dict(id='q',parentId='q',description='Win 20 battles with a full squad of Droids',kind='squad-win',requiredBases=[],category='selftag_droid',remaining=19,current=1,target=20,available=True)
  with patch.object(questcombat,'conditions',return_value=[row]),patch.object(questcombat,'battle_plan',return_value=dict(identifier=b'node',squad=b'',id='C01MB:M01:N01:5:Mi01')),patch.object(questcombat,'combined_stats',return_value=b'',create=True),patch.object(questcombat,'win_payload',return_value=b'finish'):
   _,result=questcombat.run(s,dict(maxBattles=10),lambda _:None)
  self.assertEqual(s.calls,[('BattleRpc','BattleStart'),('BattleRpc','BattleFinish')]);failure=result['results'][0]
  self.assertEqual(failure['status'],'battle-unconfirmed');self.assertEqual(failure['request'],'BattleRpc.BattleFinish');self.assertEqual(failure['failurePhase'],'battle criteria submission');self.assertEqual(failure['before'],1);self.assertEqual(failure['transportKind'],'dns-lookup');self.assertNotIn('secret',str(failure));self.assertNotIn('current',failure)
if __name__=='__main__':unittest.main()
