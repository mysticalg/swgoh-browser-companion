import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "helper"))

from protocol import decode, field, first, text
import gac_enrollment_admission as admission


def unit(base, uid, level=85, tier=13, stars=7):
    return field(1, uid) + field(2, base + ":SEVEN_STAR") + field(8, stars) + field(9, level) + field(19, tier)


def initial_with_roster(*units):
    return {2: [field(3,85)], 5: [field(1, b"".join(units))]}


def event(event_id="event-a", instance_id="instance-1", start=1500, end=5000, joined=False, criteria=b"", status=2, display_start=100):
    instance = field(1, instance_id) + field(2, start) + field(3, end) + field(4, display_start) + field(14, int(joined))
    if criteria:
        instance += field(10, criteria)
    return {1: [field(1, event_id) + field(7, 10) + field(12, status) + field(27, '4zone_3v3_ga2_c3s1') + field(10, instance)]}


def native_status(identity="event-a:instance-1", joined=False, state=1, current=1):
    match = field(8, current) + field(11, state)
    return {4: [field(1, identity) + field(2, match) + field(3, current) + field(5, int(joined))]}


class GacEnrollmentAdmissionTests(unittest.TestCase):
    def test_canonical_identity_keeps_parent_event_and_child_instance_separate(self):
        candidates = admission.event_instances(event("event-a", "instance-1"), now=1000)
        other = admission.event_instances(event("event-b", "instance-2"), now=1000)
        self.assertEqual(candidates[0]["joinId"], "event-a:instance-1")
        self.assertEqual(candidates[0]["statusId"], "event-a:instance-1")
        self.assertIsNotNone(admission.status_for(native_status(), candidates[0]))
        self.assertIsNone(admission.status_for(native_status(), other[0]))
        self.assertIsNone(admission.status_for({4: [field(1, "instance-1")]}, candidates[0]))

    def test_join_request_uses_canonical_status_id_and_translated_game_event_type(self):
        candidate = admission.event_instances(event("event-a", "child-7"), now=1000)[0]
        request = decode(admission.join_request(candidate))
        self.assertEqual(text(request, 1), "event-a:child-7")
        self.assertEqual(first(request, 5), 10)

    def test_raw_or_mismatched_join_identity_is_rejected_before_rpc(self):
        candidate = admission.event_instances(event(), now=1000)[0]
        for value in ("instance-1", dict(candidate,joinId="instance-1"),dict(candidate,statusId="other:instance-1")):
            with self.subTest(value=value),self.assertRaises(ValueError):admission.join_request(value)

    def test_absent_status_cannot_prove_an_open_native_enrollment_window(self):
        candidate = admission.event_instances(event(), now=1000)[0]
        result = admission.assess(candidate, status_response={4: []}, initial=initial_with_roster(unit("PADMEAMIDALA", "u1")), profile={"serverTime": 1000})
        self.assertFalse(result["eligible"])
        self.assertIn('canonical native tournament status is absent', result['reason'])
        self.assertFalse(result["statusPresent"])

    def test_status_joined_is_authoritative_and_does_not_join_again(self):
        candidate = admission.event_instances(event(), now=1000)[0]
        result = admission.assess(candidate, native_status(joined=True), profile={"serverTime": 1000})
        self.assertTrue(result["eligible"])
        self.assertEqual(result["action"], "already-joined")

    def test_stale_timing_and_phase_are_blocked(self):
        for payload, reason in ((event(start=2000,display_start=2000), "not started"), (event(end=900), "ended")):
            candidate = admission.event_instances(payload)[0]
            result = admission.assess(candidate, now=1000)
            self.assertFalse(result["eligible"])
            self.assertIn(reason, result["reason"])
        candidate = admission.event_instances(event(), now=1000)[0]
        candidate["saveDeadline"] = 900
        result = admission.assess(candidate, now=1000)
        self.assertIn("deadline", result["reason"])
        result = admission.assess(candidate, native_status(state=2), now=1000)
        self.assertIn("deadline", result["reason"])
        candidate["saveDeadline"] = 0
        result = admission.assess(candidate, native_status(state=2), now=1000)
        self.assertIn("enrollment/setup", result["reason"])

    def test_status_without_current_match_is_not_treated_as_pre_join(self):
        candidate = admission.event_instances(event(), now=1000)[0]
        result = admission.assess(candidate, {4: [field(1, "event-a:instance-1") + field(5, 0)]}, now=1000)
        self.assertFalse(result["eligible"])
        self.assertIn("current match", result["reason"])

    def test_omitted_native_event_status_defaults_to_locked(self):
        response = event()
        native = decode(response[1][0])
        del native[12]
        candidate = admission.event_instances({1:[b''.join(field(k,v) for k,values in native.items() for v in values)]},now=1000)[0]
        result = admission.assess(candidate,now=1000)
        self.assertFalse(result['eligible'])
        self.assertIn('not unlocked',result['reason'])

    def test_entry_category_and_gp_are_checked_from_authoritative_data(self):
        category = field(1, "affiliation_republic") + field(4, 1) + field(6, 1) + field(12, 1000)
        candidate = admission.event_instances(event(criteria=category), now=1000)[0]
        with self.subTest("missing gp"):
            result = admission.assess(candidate, initial=initial_with_roster(unit("PADMEAMIDALA", "u1")), profile={"serverTime": 1000})
            self.assertFalse(result["eligible"])
            self.assertIn("Galactic Power", result["reason"])
        with self.subTest("criteria met"):
            result = admission.assess(candidate, native_status(), initial=initial_with_roster(unit("PADMEAMIDALA", "u1")), profile={"serverTime": 1000, "highestGalacticPower": 2000})
            self.assertTrue(result["eligible"])

    def test_unsupported_criteria_are_blocked_without_guessing(self):
        criteria = field(17, 1)
        candidate = admission.event_instances(event(criteria=criteria), now=1000)[0]
        result = admission.assess(candidate, initial=initial_with_roster(unit("PADMEAMIDALA", "u1")), profile={"serverTime": 1000})
        self.assertFalse(result["eligible"])
        self.assertIn("ability", result["reason"])

    def test_missing_mandatory_unit_is_blocked(self):
        criteria = field(13, field(1, "HAN SOLO"))
        candidate = admission.event_instances(event(criteria=criteria), now=1000)[0]
        result = admission.assess(candidate, initial=initial_with_roster(unit("PADMEAMIDALA", "u1")), profile={"serverTime": 1000})
        self.assertFalse(result["eligible"])
        self.assertIn("mandatory", result["reason"])


if __name__ == "__main__":
    unittest.main()

