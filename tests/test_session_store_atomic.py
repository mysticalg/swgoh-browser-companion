"""Atomic helper writers, with every native vault read/write replaced in memory."""
import ast,copy,sys,threading,types,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import session_store_windows as store

CODE='227215368'
OLD=dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='fixture-id',token='fixture-old')
NEW=dict(OLD,token='fixture-new')


class AtomicStoreTests(unittest.TestCase):
 def test_same_record_is_a_noop_and_different_record_is_never_replaced(self):
  for existing,outcome in ((None,'created'),(OLD,'already-saved'),(NEW,'different')):
   with self.subTest(outcome=outcome),patch.object(store,'_read',return_value=existing) as read,patch.object(store,'_save_unlocked') as save:
    self.assertEqual(store.save_if_absent(OLD,CODE,'Fixture'),outcome)
    read.assert_called_once_with(store.ACCOUNT_PREFIX+CODE)
    if existing is None:save.assert_called_once_with(OLD,CODE,'Fixture')
    else:save.assert_not_called()
 def test_newer_link_in_progress_wins_before_recovery_reads_the_slot(self):
  memory={};entered=threading.Event();release=threading.Event();attempted=threading.Event();done=threading.Event();results=[];errors=[]
  def write(record,code,name):
   if record==NEW:
    entered.set()
    if not release.wait(2):raise AssertionError('Fixture link timeout')
   memory[code]=copy.deepcopy(record)
  def link():
   try:store.save(NEW,CODE,'New link')
   except BaseException as error:errors.append(error)
  def recover():
   attempted.set()
   try:results.append(store.save_if_absent(OLD,CODE,'Recovery'))
   except BaseException as error:errors.append(error)
   finally:done.set()
  with patch.object(store,'_read',side_effect=lambda target:copy.deepcopy(memory.get(CODE))),patch.object(store,'_save_unlocked',side_effect=write):
   first=threading.Thread(target=link);second=threading.Thread(target=recover)
   first.start()
   try:
    self.assertTrue(entered.wait(2));second.start();self.assertTrue(attempted.wait(2));self.assertFalse(done.wait(.05))
   finally:release.set();first.join(2);second.join(2)
  self.assertEqual(errors,[]);self.assertFalse(first.is_alive());self.assertFalse(second.is_alive());self.assertEqual(results,['different']);self.assertEqual(memory[CODE],NEW)
 def test_link_arriving_after_atomic_absence_read_runs_after_recovery_and_stays_newest(self):
  memory={};entered=threading.Event();release=threading.Event();attempted=threading.Event();done=threading.Event();results=[];errors=[];writes=[]
  def read(target):
   entered.set()
   if not release.wait(2):raise AssertionError('Fixture recovery timeout')
   return copy.deepcopy(memory.get(CODE))
  def write(record,code,name):memory[code]=copy.deepcopy(record);writes.append(copy.deepcopy(record))
  def recover():
   try:results.append(store.save_if_absent(OLD,CODE,'Recovery'))
   except BaseException as error:errors.append(error)
  def link():
   attempted.set()
   try:store.save(NEW,CODE,'New link')
   except BaseException as error:errors.append(error)
   finally:done.set()
  with patch.object(store,'_read',side_effect=read),patch.object(store,'_save_unlocked',side_effect=write):
   first=threading.Thread(target=recover);second=threading.Thread(target=link)
   first.start()
   try:
    self.assertTrue(entered.wait(2));second.start();self.assertTrue(attempted.wait(2));self.assertFalse(done.wait(.05))
   finally:release.set();first.join(2);second.join(2)
  self.assertEqual(errors,[]);self.assertFalse(first.is_alive());self.assertFalse(second.is_alive());self.assertEqual(results,['created']);self.assertEqual(writes,[OLD,NEW]);self.assertEqual(memory[CODE],NEW)
 def test_forget_uses_the_same_writer_lock_and_reload_preserves_its_identity(self):
  class Lock:
   held=False
   def __enter__(self):self.held=True
   def __exit__(self,*args):self.held=False
  lock=Lock()
  with patch.object(store,'_write_lock',lock),patch.object(store,'_forget_unlocked',side_effect=lambda code:self.assertTrue(lock.held)) as forget:
   store.forget(CODE);forget.assert_called_once_with(CODE)
  module=ast.parse(Path(store.__file__).read_text());guard=next(node for node in module.body if isinstance(node,ast.If) and '_write_lock' in ast.unparse(node.test))
  lock=object();environment=dict(_write_lock=lock,threading=types.SimpleNamespace(RLock=lambda:(_ for _ in ()).throw(AssertionError('Existing lock replaced'))))
  exec(compile(ast.Module(body=[guard],type_ignores=[]),'<fixture-preserved-store-lock>','exec'),environment)
  self.assertIs(environment['_write_lock'],lock)


if __name__=='__main__':unittest.main()
