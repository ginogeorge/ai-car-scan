"""The whole flow on a stand-in phone and an invented car. No phone, car or install needed: python examples/demo.py"""
import copy
import json
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from carscan import record  # noqa: E402
from carscan.phone import Phone, Refused  # noqa: E402
from fake_phone import APP, FakePhone  # noqa: E402


def attempt(title, fn, expect):
    try:
        fn()
        got = "done"
    except Refused as e:
        got = "REFUSED"
        title += f"\n            {e}"
    print(f"  {got:8}  {title}")
    if got != expect:
        sys.exit(f"demo failed: expected {expect}")


def main():
    with tempfile.TemporaryDirectory() as d:
        log = str(Path(d) / "used.jsonl")
        phone = FakePhone()
        p = Phone(APP, run=phone, log=log, car="Example car")
        ok = {"id": 1, "car": "Example car", "approved_by": "me", "buttons": ["Clear codes"]}
        print("1. The guarded phone link")
        attempt('tap "Read codes"', lambda: p.tap("Read codes"), "done")
        attempt('tap "Clear codes" with no approval', lambda: p.tap("Clear codes"), "REFUSED")
        attempt('tap "Clear codes" with an approval naming it', lambda: p.tap("Clear codes", approval=ok), "done")
        attempt("the same approval again", lambda: p.tap("Clear codes", approval=ok), "REFUSED")
        brakes = Phone(APP, run=FakePhone([("ABS brakes", False), ("Clear codes", True)]), log=log, car="Example car")
        attempt("clear codes on a brake screen, approved", lambda: brakes.tap("Clear codes", approval=dict(ok, id=2)), "REFUSED")
        everything = Phone(APP, run=FakePhone([("Clear all codes?", False), ("OK", True)]), log=log, car="Example car")
        attempt('OK on a "clear all" question, approved', lambda: everything.tap("OK", approval=dict(ok, id=3, buttons=["OK"])), "REFUSED")
        attempt("another app in front", lambda: Phone(APP, run=FakePhone(front="com.example.mail")).tap("Read codes"), "REFUSED")
        attempt("phone locked", lambda: Phone(APP, run=FakePhone(locked=True)).tap("Read codes"), "REFUSED")

    print("\n2. The scan record")
    scan = json.loads((Path(__file__).parent / "sample_scan.json").read_text(encoding="utf-8"))
    bad = copy.deepcopy(scan)
    bad["proven_cause"], bad["not_known"] = "Thermostat", []
    if record.problems(scan) or not record.problems(bad):
        sys.exit("demo failed: record check")
    print("  PASS      the sample record")
    for reason in record.problems(bad):
        print("  FAIL     ", reason)
    print("\n3. The page for the mechanic\n\n" + record.handout(scan))


if __name__ == "__main__":
    main()
