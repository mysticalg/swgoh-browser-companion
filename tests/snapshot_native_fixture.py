import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import protocol,account_updates,smart_snapshot as local,smart,farming
from protocol import field,decode,first,account_snapshot,confirmed_account_snapshot

NOW=1797200000
IDENTIFIER=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'mission')

class NativeFixture(protocol.Session):
 """Independent tiny server: raw protobuf replies, never a real account."""
 def __init__(self):
  self.server_time=NOW;self.wallet=2000;self.stored={1:100,3:100,5:100,6:100}
  self.counts={};self.calls=[];self.quest=0;self.claimed=False;self.level=85;self.options={}
 def player(self):
  return field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Fixture')+b''.join(field(4,field(1,k)+field(2,NOW)+field(3,100)+field(4,360)+field(6,n-100)) for k,n in self.stored.items())
 def initial(self):
  return {1:[b'fixture-id'],2:[self.player()],5:[field(9,field(1,2)+field(2,self.wallet))],21:[field(1,'fixture-quest')+field(2,self.quest)+field(3,10)+field(4,int(self.claimed))],33:[field(1,farming.REFILL_CAPS[k])+field(3,n)+field(5,0) for k,n in self.counts.items()],62:[field(1,IDENTIFIER)+field(2,7)]}
 def rpc(self,service,method,payload=b''):
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='GetInitialData':return copy.deepcopy(self.initial())
  if method=='GetEvents':return {}
  if method=='RefreshEnergy':
   kind=first(decode(payload),1,1);price=100 if kind==5 else 50
   self.wallet-=price;self.stored[kind]+=120;self.counts[kind]=self.counts.get(kind,0)+1
   if self.options.get('timeout'):raise TimeoutError('Fixture response lost')
   if self.options.get('unknown'):return {99:[b'unsupported']}
   delta=field(2,field(1,field(1,2)+field(2,price)))
   if self.options.get('mismatch'):self.wallet-=1
   # The response lacks the cap update: local purchase-count prediction is
   # required for the next quota/price check, independently of server state.
   return {2:[self.player()],3:[delta]}
  if method=='ClaimChallenge':
   self.claimed=True;return {1:[field(1,b'')]}
  if method=='BattleStart':return {1:[field(1,1)+field(10,1)],5:[self.player()]}
  if method=='BattleFinish':
   self.quest+=1
   update=field(1,field(1,'fixture-quest')+field(2,self.quest)+field(3,10))
   self._last_rpc_updates=[field(2,7)+field(3,update)]
   if self.options.get('noQuestPush'):self._last_rpc_updates=[]
   if self.options.get('levelup'):self.level+=1
   return {1:[field(1,b'')],4:[self.player()]}
  raise RuntimeError('Unexpected fixture action '+method)
 def enrich_profile(self,profile):return profile

