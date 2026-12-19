"""Capture ONLY an explicitly requested running-game account into an encrypted renewal."""
import argparse,json,sys,uuid
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'helper'),str(Path(__file__).resolve().parent)]
from protocol import Session
from private_session_store import validate
from prepare_private_migration import seal,require_stopped

def Reader():
 # Import Windows process access only for an explicitly requested capture.
 from session_reader import Reader as NativeReader
 return NativeReader()


def prepare(target,public_key):
 require_stopped();r=Reader()
 try:candidates,_=r.sessions()
 finally:r.close()
 for candidate in candidates:
  try:
   record=validate({k:candidate[k] for k in ('endpoint','authid','token')})
   s=Session(record)
   if not s.active():continue
   p=s.account(compact=True)
   if str(p.get('allyCode'))!=target['allyCode'] or p.get('name')!=target['name']:continue
   return seal({'schema':1,'kind':'single-account-renewal','renewalId':uuid.uuid4().hex,'account':{**target,'session':record}},public_key)
  except Exception:continue
 raise ValueError('No active running-game session matches the requested account. Sign into that account in the official game first.')

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--target',required=True);parser.add_argument('--public-key',required=True);parser.add_argument('--output',required=True);a=parser.parse_args()
 target=json.loads(Path(a.target).read_text());assert set(target)=={'allyCode','name'}
 envelope=prepare(target,Path(a.public_key).read_bytes());Path(a.output).write_text(json.dumps(envelope));print(json.dumps({'confirmedRequestedAccount':True,'encryptedEnvelopeWritten':True,'gameMutations':0}))
if __name__=='__main__':main()
