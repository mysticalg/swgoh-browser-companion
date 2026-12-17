import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "helper"))
from account_checklist import FORMAT, update, validate


class AccountChecklistTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.row = {"name": "Alpha", "allyCode": "123456789"}
        self.list = {"format": FORMAT, "accounts": [self.row]}
        self.file = self.root / "account-list-v1.json"

    def test_keeps_first_on_duplicate(self):
        update(self.root, "merge", self.list)
        other = dict(self.row, name="Different")
        result = update(self.root, "merge", dict(self.list, accounts=[other, other]))
        self.assertEqual(result, self.list)

    def test_rejects_other_fields_and_malformed_codes(self):
        update(self.root, "merge", self.list)
        for row in [dict(self.row, extra="invalid"), dict(self.row, allyCode="legacy"),
                    dict(self.row, name="bad\nname"), None, dict(self.row, allyCode="999")]:
            with self.assertRaises(ValueError):
                update(self.root,"merge",dict(self.list, accounts=[row]))
        self.assertEqual(update(self.root, "read"), self.list)

    def test_envelope_and_limits(self):
        for value in [None, {}, dict(self.list,other=True), dict(self.list,accounts=[self.row]*101)]:
            with self.assertRaises(ValueError):
                validate(value)

    def test_clear_only_deletes_checklist(self):
        other=self.root/"unrelated.json"
        other.write_text("safe")
        update(self.root, "merge", self.list)
        update(self.root,"clear")
        self.assertFalse(self.file.exists())
        self.assertEqual(other.read_text(),"safe")
        self.assertEqual(update(self.root, "read")["accounts"], [])

if __name__=="__main__":
    unittest.main()
