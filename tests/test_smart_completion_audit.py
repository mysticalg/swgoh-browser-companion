import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_smart_completion import audit


CODES = [str(123456780 + index) for index in range(8)]


def fixture():
    before = dict(operationProgress=dict(id="prior-run"),questSnapshots={})
    after = dict(operationProgress=dict(id="new-run",startedAt=101,elapsedSeconds=1,running=False),
                 multiRun=dict(path="/api/action/smart.run",running=False,accounts=[dict(allyCode=code,ok=True,result={},crystalsSpent=0,crystalLimit=1000) for code in CODES]),
                 questSnapshots={code:dict(allyCode=code,syncedAt=102,snapshotRevision="native-read-2",objectives=[]) for code in CODES})
    return before, after


class SmartCompletionAuditTests(unittest.TestCase):
    def test_all_eight_and_final_saved_quest_states_are_required(self):
        before, after = fixture()
        result = audit(before, after, CODES, 100)
        self.assertTrue(result["runFinished"])
        self.assertTrue(result["allQuestsVerifiedComplete"])
        del after["questSnapshots"][CODES[0]]
        result = audit(before, after, CODES, 100)
        self.assertTrue(result["executionSucceeded"])
        self.assertFalse(result["allQuestsVerifiedComplete"])

    def test_missing_duplicate_extra_and_running_accounts_never_pass(self):
        before, valid = fixture()
        for mutate in (lambda x:x["multiRun"]["accounts"].pop(),
                       lambda x:x["multiRun"]["accounts"].append(x["multiRun"]["accounts"][0]),
                       lambda x:x["multiRun"]["accounts"].append(dict(allyCode="999999999",ok=True)),
                       lambda x:x["multiRun"].update(running=True)):
            after = copy.deepcopy(valid)
            mutate(after)
            self.assertFalse(audit(before, after, CODES, 100)["runFinished"])

    def test_previous_status_card_and_stale_snapshot_are_insufficient(self):
        before, after = fixture()
        before["operationProgress"]["id"] = "new-run"
        self.assertFalse(audit(before, after, CODES, 100)["runFinished"])
        before["operationProgress"]["id"] = "prior-run"
        after["questSnapshots"][CODES[0]]["syncedAt"] = 99
        self.assertFalse(audit(before, after, CODES, 100)["allQuestsVerifiedComplete"])

    def test_warning_without_top_level_error_is_failed_execution(self):
        before, after = fixture()
        after["multiRun"]["accounts"][0]["result"] = dict(stageFailures=[dict(activity="Farming",reason="undefined emit")])
        result = audit(before, after, CODES, 100)
        self.assertTrue(result["runFinished"])
        self.assertFalse(result["executionSucceeded"])

    def test_mid_run_snapshot_budget_overrun_and_pass_gate_do_not_prove_completion(self):
        before, after = fixture()
        after["questSnapshots"][CODES[0]]["syncedAt"] = 101.5
        self.assertFalse(audit(before, after, CODES, 100)["allQuestsVerifiedComplete"])
        after["questSnapshots"][CODES[0]]["syncedAt"] = 102
        after["questSnapshots"][CODES[0]]["objectives"] = [dict(id="premium",claimed=False,passGated=True)]
        self.assertFalse(audit(before, after, CODES, 100)["allQuestsVerifiedComplete"])
        after["multiRun"]["accounts"][0]["crystalsSpent"] = 1001
        self.assertFalse(audit(before, after, CODES, 100)["executionSucceeded"])

    def test_unclaimed_quest_and_saved_progress_are_reported_honestly(self):
        before, after = fixture()
        quest = dict(id="quest-a",current=1,target=2,claimed=False)
        before["questSnapshots"][CODES[0]] = dict(objectives=[quest])
        after["questSnapshots"][CODES[0]]["objectives"] = [dict(quest,current=2)]
        result = audit(before, after, CODES, 100)
        self.assertFalse(result["allQuestsVerifiedComplete"])
        self.assertEqual(result["accounts"][0]["savedProgress"], [dict(questId="quest-a",before=1,after=2,kind="saved-counter")])
        self.assertEqual(result["accounts"][0]["remainingQuests"][0]["id"], "quest-a")

    def test_empty_expected_set_and_missing_submission_time_are_rejected(self):
        before, after = fixture()
        with self.assertRaises(ValueError):audit(before, after, [], 100)
        with self.assertRaises(ValueError):audit(before, after, CODES, 0)

    def test_private_error_text_is_redacted(self):
        before, after = fixture()
        after["multiRun"]["accounts"][0]["error"] = "token=SECRET https://private-endpoint/SECRET"
        result = audit(before, after, CODES, 100)
        self.assertNotIn("SECRET", str(result))


if __name__ == "__main__":
    unittest.main()
