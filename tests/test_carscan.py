import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "examples")]
from carscan import record, setup  # noqa: E402
from carscan.mask import has_vin, mask, mask_lines  # noqa: E402
from carscan.phone import Phone, Refused  # noqa: E402
from fake_phone import APP, FakePhone  # noqa: E402

VIN = "1ABCD23E4FG567890"  # invented  privacy-ok
SAMPLE = json.loads((ROOT / "examples/sample_scan.json").read_text(encoding="utf-8"))


class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)

    def phone(self, **kw):
        fake = FakePhone(**kw)
        return fake, Phone(APP, run=fake, log=str(self.dir / "used.jsonl"), car="Example car")

    def yes(self, *buttons):
        return {"id": 1, "car": "Example car", "approved_by": "me", "buttons": list(buttons)}

    def quiet(self, fn, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = fn(argv)
        return code, out.getvalue()


class Mask(Case):
    def test_vin_and_plate(self):
        self.assertEqual(mask(f"VIN: {VIN}."), "VIN: [VIN].")
        self.assertEqual(mask("License plate: ABC 123"), "License plate: [PLATE]")
        self.assertEqual(mask_lines(["Plate number", "ABC 123", "P0128"]), ["Plate number", "[PLATE]", "P0128"])
        self.assertEqual(mask("License plate ABC123"), "License plate [PLATE]")
        self.assertEqual(mask("License plate: MYCAR"), "License plate: [PLATE]")
        self.assertEqual(mask("VIN" + VIN), "VIN[VIN]")
        self.assertTrue(has_vin({"a": ["x\n" + VIN]}))

    def test_ordinary_text_passes(self):
        for t in ("P0128 coolant", "12345678901234567", "intake template 3 of 4", "ABCDEFGHJKLMNPRST"):
            self.assertEqual(mask(t), t)


class Link(Case):
    def test_read_button_is_tapped_in_its_middle(self):
        fake, p = self.phone()
        p.tap("read codes")
        self.assertEqual(fake.sent, ["tap 500 50"])

    def test_nothing_sent_when_locked_unknown_or_elsewhere(self):
        for kw in ({"locked": True}, {"lock_known": False}, {"front": "com.example.mail"}, {"front": APP + ".other"},
                   {"leaves_before_tap": True}):
            fake, p = self.phone(**kw)
            for act in (lambda: p.tap("Read codes"), p.scroll):
                with self.subTest(kw), self.assertRaises(Refused):
                    act()
            self.assertEqual(fake.sent, [])

    def test_changing_buttons_need_approval(self):
        for label in ("Clear codes", "Erase DTC", "Active Test", "Actuation", "Reset", "Special function", "Coding", "Update",
                      "Firmware upgrade", "Buy now", "OK", "Yes", "Start", "Confirm", "Log in", "Programming", "ON", "Continue",
                      "Proceed", "Next", "Engage", "Purge", "Launch", "Throttle learning", "DPF regen", "Wipe codes", "btn_clear",
                      "Cl\u200bear codes", "Anything new"):
            fake, p = self.phone(screen=[(label, True)])
            with self.subTest(label), self.assertRaises(Refused):
                p.tap(label)
            self.assertEqual(fake.sent, [])

    def test_reading_buttons_do_not(self):
        for label in ("Read codes", "Live data", "Freeze frame", "Auto scan", "Engine", "Back", "Readiness", "ECU information"):
            fake, p = self.phone(screen=[(label, True)])
            with self.subTest(label):
                p.tap(label)
                self.assertEqual(len(fake.sent), 1)

    def test_approval_is_exact_and_used_once(self):
        fake, p = self.phone()
        for bad in (self.yes("Active test"), dict(self.yes("Clear codes"), approved_by=""), dict(self.yes("Clear codes"), car="")):
            with self.assertRaises(Refused):
                p.tap("Clear codes", approval=bad)
        p.tap("Clear codes", approval=self.yes("Clear codes"))
        with self.assertRaises(Refused):
            p.tap("Clear codes", approval=self.yes("Clear codes"))
        self.assertEqual(len(fake.sent), 1)

    def test_safety_screen_refused_even_with_approval(self):
        for title in ("ABS", "Airbag (SRS)", "Brake system", "Electronic Steering", "Anti-lock", "EPB", "Traction control", "Seat-belt", "Wheel speed"):
            fake, p = self.phone(screen=[(title, False), ("Clear codes", True)])
            with self.subTest(title), self.assertRaises(Refused):
                p.tap("Clear codes", approval=self.yes("Clear codes"))
            self.assertEqual(fake.sent, [])

    def test_clear_all_refused_even_with_approval(self):
        for label in ("Clear All DTCs", "Erase all codes", "Clear everything", "Global clear", "Quick erase", "Wipe all"):
            fake, p = self.phone(screen=[(label, True)])
            with self.subTest(label), self.assertRaises(Refused):
                p.tap(label, approval=self.yes(label))
            self.assertEqual(fake.sent, [])

    def test_ok_on_a_clear_all_dialog_is_refused(self):
        fake, p = self.phone(screen=[("Clear all fault codes in all systems?", False), ("OK", True)])
        with self.assertRaises(Refused):
            p.tap("OK", approval=self.yes("OK"))
        self.assertEqual(fake.sent, [])

    def test_text_over_a_button_counts(self):
        xml = ('<hierarchy><node text="" content-desc="Back" clickable="true" bounds="[0,0][100,100]"/>'
               '<node text="Clear codes" content-desc="" clickable="false" bounds="[0,0][100,100]"/></hierarchy>')
        fake, p = self.phone()
        fake.xml = lambda: xml
        for act in (lambda: p.tap("Back"), lambda: p.tap(xy=(50, 50))):
            with self.assertRaises(Refused):
                act()
        self.assertEqual(fake.sent, [])

    def test_config_cannot_make_a_change_read_only(self):
        fake = FakePhone(screen=[("Example brand", True)])
        p = Phone(APP, run=fake, read_buttons=["Example brand", "Clear codes"])
        p.tap("Example brand")
        fake.screen = [("Clear codes", True)]
        with self.assertRaises(Refused):
            p.tap("Clear codes")
        self.assertEqual(len(fake.sent), 1)

    def test_a_system_name_is_a_choice_on_a_changing_screen(self):
        for title, label in (("Clear codes", "All systems"), ("Select system to reset", "Engine"), ("Injector coding: enter value", "5"),
                             ("Steering mode coding", "Normal"), ("Clear codes", "Example brand")):
            fake = FakePhone(screen=[(title, False), (label, True), ("Back", True)])
            p = Phone(APP, run=fake, read_buttons=["Example brand"])
            with self.subTest(title), self.assertRaises(Refused):
                p.tap(label)
            self.assertEqual(fake.sent, [])
            p.tap("Back")

    def test_split_clear_all_is_refused_with_approval(self):
        for screen in ([("All systems", False), ("Clear codes", True)], [("Clear codes in 12 systems", False), ("OK", True)], [("Full clear", True)]):
            fake, p = self.phone(screen=screen)
            label = screen[-1][0]
            with self.subTest(label), self.assertRaises(Refused):
                p.tap(label, approval=self.yes(label))
            self.assertEqual(fake.sent, [])

    def test_a_blank_icon_does_not_borrow_a_label(self):
        fake, p = self.phone()
        fake.xml = lambda: ('<hierarchy><node text="Engine" content-desc="" clickable="true" bounds="[0,0][1000,100]">'
                            '<node text="" content-desc="" clickable="true" bounds="[900,0][1000,100]"/></node></hierarchy>')
        with self.assertRaises(Refused):
            p.tap(xy=(950, 50))
        p.tap("Engine")
        self.assertEqual(fake.sent, ["tap 500 50"])

    def test_start_scan_can_be_added(self):
        fake = FakePhone(screen=[("Start scan", True)])
        with self.assertRaises(Refused):
            Phone(APP, run=fake).tap("Start scan")
        Phone(APP, run=fake, read_buttons=["Start scan"]).tap("Start scan")
        self.assertEqual(len(fake.sent), 1)

    def test_bad_approvals(self):
        fake, p = self.phone()
        good = self.yes("Clear codes")
        for bad in ([], "yes", dict(good, buttons=None), dict(good, id=None), dict(good, approved_by=None), dict(good, car="Other car")):
            with self.subTest(bad), self.assertRaises(Refused):
                p.tap("Clear codes", approval=bad)
        p.tap("Clear codes", approval=good)
        with self.assertRaises(Refused):
            p.tap("Clear codes", approval=dict(good, note="edited"))
        self.assertEqual(len(fake.sent), 1)

    def test_a_new_id_is_a_new_approval(self):
        fake, p = self.phone()
        for n in (1, 2):
            p.tap("Clear codes", approval=dict(self.yes("Clear codes"), id=n))
        self.assertEqual(len(fake.sent), 2)

    def test_unlabelled_and_repeated_buttons(self):
        fake, p = self.phone(screen=[("", True), ("Engine", True), ("Engine", True)])
        for act in (lambda: p.tap(xy=(10, 10)), lambda: p.tap("Engine"), lambda: p.tap("Missing")):
            with self.assertRaises(Refused):
                act()
        self.assertEqual(fake.sent, [])

    def test_position_tap_reads_the_button_under_it(self):
        fake, p = self.phone()
        with self.assertRaises(Refused):
            p.tap(xy=(500, 250))
        p.tap(xy=(500, 50))
        self.assertEqual(fake.sent, ["tap 500 50"])

    def test_text_is_masked_and_package_checked(self):
        _, p = self.phone(screen=[(VIN, False), ("P0128", False)])
        self.assertEqual(p.text(), ["[VIN]", "P0128"])
        for name in ("", "scanner", 'com.x"; input tap 1 1; "', "com.x/*"):
            with self.assertRaises(Refused):
                Phone(name)

    def test_shot(self):
        _, p = self.phone()
        p.shot(str(self.dir / "s" / "a.png"))
        self.assertTrue((self.dir / "s" / "a.png").exists())


class Record(Case):
    def bad(self, **change):
        s = copy.deepcopy(SAMPLE)
        s.update(change)
        return record.problems(s)

    def test_sample_passes(self):
        self.assertEqual(record.problems(SAMPLE), [])

    def test_fails_closed(self):
        code = SAMPLE["codes"][0]
        for change in ({"car": ""}, {"car": VIN}, {"systems": []}, {"not_known": []}, {"not_known": [""]}, {"not_known": "Cause"}, {"codes": None},
                       {"proven_cause": "Thermostat"}, {"proven_cause": "Thermostat", "proof": "I think so"},
                       {"readings": [{"name": "Coolant", "value": None, "source": "screen"}]},
                       {"codes": [dict(code, code="P01")]}, {"codes": [dict(code, status=["maybe"])]}, {"codes": [dict(code, status=[])]},
                       {"readings": [{"name": "Coolant", "value": "158 F"}]}, {"tests": [{"name": "Fan", "value": "", "source": "screen"}]}):
            with self.subTest(change):
                self.assertTrue(self.bad(**change))

    def test_proof_points_to_a_test(self):
        self.assertEqual(self.bad(proven_cause="Fan", proof="Cooling fan commanded on"), [])

    def test_maker_codes_accepted(self):
        for c in ("P0128", "B1A7711", "C111A00", "U0100"):
            self.assertEqual(self.bad(codes=[dict(SAMPLE["codes"][0], code=c)]), [])

    def test_safety_codes_come_first(self):
        s = copy.deepcopy(SAMPLE)
        s["codes"].append({"code": "B0001", "system": "Airbag", "meaning": "Example", "status": ["history"]})
        for text in (record.report(s), record.handout(s)):
            self.assertLess(text.index("B0001"), text.index("P0128"))
            self.assertIn("professional", text.split("P0128")[0])
        self.assertNotIn("Have a professional", record.handout(SAMPLE))

    def test_pages_say_what_is_not_known(self):
        for text in (record.report(SAMPLE), record.handout(SAMPLE)):
            self.assertIn("Which part is at fault", text)
            self.assertIn("Climate control", text)

    def test_compare(self):
        old, new = copy.deepcopy(SAMPLE), copy.deepcopy(SAMPLE)
        new["codes"] = []
        self.assertEqual(record.compare(old, new)["gone (not proof of a repair)"], [("Engine", "P0128")])
        new["systems"][0]["answered"] = False
        r = record.compare(old, new)
        self.assertEqual((r["gone (not proof of a repair)"], r["not rechecked"]), ([], [("Engine", "P0128")]))

    def test_command_line(self):
        out = str(self.dir / "r")
        sample = str(ROOT / "examples/sample_scan.json")
        self.assertEqual(self.quiet(record.main, ["report", sample, "--out", out])[0], 0)
        self.assertEqual(len(list(Path(out).iterdir())), 2)
        self.assertEqual(self.quiet(record.main, ["report", sample, "--out", out])[0], 1)
        broken = self.dir / "b.json"
        broken.write_text("[]", encoding="utf-8")
        self.assertEqual(self.quiet(record.main, ["check", str(broken)])[0], 1)


class Setup(Case):
    base = {"car": "Family car", "mode": "screenshots", "app": "Example app", "units": "US", "runner": "just me"}

    def test_writes_plan_and_never_overwrites(self):
        out = self.dir / "my-scans"
        setup.write(self.base, str(out))
        self.assertNotIn("adb", (out / "SCAN_PLAN.md").read_text(encoding="utf-8"))
        for folder in (out, self.dir / "public"):
            with self.assertRaises(ValueError):
                setup.write(self.base, str(folder))

    def test_connected_plan(self):
        setup.write(dict(self.base, mode="connected", package=APP), str(self.dir / "my-scans-2"))
        plan = (self.dir / "my-scans-2/SCAN_PLAN.md").read_text(encoding="utf-8")
        self.assertIn("Turn Wireless debugging off", plan)
        self.assertIn(str(self.dir / "my-scans-2").replace("\\", "/") + "/config.json", plan)
        self.assertNotIn("my-scans/", plan)
        self.assertNotIn("{", plan)

    def test_refuses(self):
        for change in ({"mode": "connected"}, {"mode": "magic"}, {"app": ""}, {"car": VIN}):
            with self.subTest(change), self.assertRaises(ValueError):
                setup.validate(dict(self.base, **change))


class Skills(unittest.TestCase):
    def test_every_skill_has_a_name_and_description(self):
        for f in (ROOT / "agents/car-scan/skills").glob("*/SKILL.md"):
            head = f.read_text(encoding="utf-8").split("---")[1]
            self.assertIn(f"name: {f.parent.name}\n", head)
            self.assertIn("description: ", head)


if __name__ == "__main__":
    unittest.main()
