"""The scan record: one JSON file per scan, checked before anything is written from it.

  python -m carscan.record check   scan.json
  python -m carscan.record report  scan.json --out my-scans/reports     report.md and handout.md
  python -m carscan.record compare old.json new.json                    what is new, gone or still there

Fails closed: a code with an odd format, a reading without a source, a VIN, a "proven" cause without the test that
proved it, a missing code list, or an empty "not known" list all stop the report.
"""
import argparse
import json
import os
import re
import sys

from .mask import has_vin, mask
from .phone import SAFETY

CODE = re.compile(r"^[PCBU][0-3][0-9A-F]{3}([0-9A-F]{2})?$")
STATUS = ("active", "stored", "pending", "permanent", "history")
SOURCES = ("screen", "calculated", "seen or heard", "record", "reference", "inference")
WARNING = "A code names a symptom or a circuit, not the part to buy. This is not advice from a mechanic."


def is_safety(code):
    return code["code"].startswith("C") or bool(SAFETY.search(code.get("system", "") + " " + code.get("meaning", "")))


def problems(scan):
    bad = []
    if not isinstance(scan, dict):
        return ["the record must be one JSON object"]
    for key in ("systems", "codes", "not_known"):
        if not isinstance(scan.get(key), list):
            bad.append(f"{key} must be a list" + (" (use [] only when the scan really found none)" if key == "codes" else ""))
    if bad:
        return bad
    for key in ("car", "date", "app"):
        if not str(scan.get(key, "")).strip():
            bad.append(f"{key} is missing")
    if has_vin(scan):
        bad.append("a full VIN is in the record: use a nickname")
    if not scan.get("systems"):
        bad.append("list the systems scanned, with answered true or false")
    for s in scan.get("systems", []):
        if not s.get("name") or not isinstance(s.get("answered"), bool):
            bad.append("every system needs a name and answered true or false")
    for c in scan.get("codes", []):
        if not CODE.match(c.get("code", "")):
            bad.append(f"code {c.get('code')!r} is not in a known format")
        if not c.get("status") or any(s not in STATUS for s in c["status"]):
            bad.append(f"{c.get('code')}: status must be one or more of {', '.join(STATUS)}")
        if not c.get("system") or not c.get("meaning"):
            bad.append(f"{c.get('code')}: system and meaning are needed")
    for group in ("freeze_frame", "readings", "tests"):
        for r in scan.get(group, []):
            if not r.get("name") or not str(r.get("value") if r.get("value") is not None else "").strip():
                bad.append(f"{group}: every row needs a name and a value")
            if r.get("source") not in SOURCES:
                bad.append(f"{group}: {r.get('name')!r} needs a source ({', '.join(SOURCES)})")
    if scan.get("proven_cause") and scan.get("proof") not in [r.get("name") for r in scan.get("tests", []) if r.get("name")]:
        bad.append("proven_cause needs proof: the name of the row under tests that showed it")
    if not scan["not_known"] or any(not isinstance(n, str) or not n.strip() for n in scan["not_known"]):
        bad.append("not_known is empty: say what the scan did not show")
    return bad


def ordered(codes):
    rank = {"active": 0, "permanent": 1, "pending": 2, "stored": 3, "history": 4}
    return sorted(codes, key=lambda c: (not is_safety(c), min(rank[s] for s in c["status"]), c["code"]))


def cell(text):
    return mask(str(text)).replace("|", "/").replace("\n", " ")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] +
                     ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows])


def rows(scan, group):
    return [(r["name"], r["value"], r.get("when", ""), r["source"]) for r in scan.get(group, [])]


def bullets(items):
    return "\n".join("- " + cell(i) for i in items)


def code_table(scan):
    return table(["First", "Code", "System", "Meaning", "Status"],
                 [("Professional" if is_safety(c) else "", c["code"], c["system"], c["meaning"], ", ".join(c["status"]))
                  for c in ordered(scan["codes"])])


def quiet(scan):
    return [s["name"] for s in scan["systems"] if not s["answered"]]


def safety_line(scan):
    if any(is_safety(c) for c in scan.get("codes", [])):
        return "**Brake, airbag, steering or chassis codes are present. Have a professional check them before relying on the car.**\n"
    return ""


def report(scan):
    parts = [f"# Car scan: {cell(scan['car'])}, {cell(scan['date'])}", f"App: {cell(scan['app'])}. {WARNING}", safety_line(scan)]
    parts += ["## Codes", code_table(scan) if scan.get("codes") else "No codes found."]
    if quiet(scan):
        parts.append("**No answer from:** " + cell(", ".join(quiet(scan))) + ". That is not the same as no fault.")
    for title, group in (("Snapshot when the code set", "freeze_frame"), ("Readings", "readings"), ("Tests", "tests")):
        if scan.get(group):
            parts += [f"## {title}", table(["What", "Value", "When", "Source"], rows(scan, group))]
    if scan.get("proven_cause"):
        parts += ["## Cause", f"{cell(scan['proven_cause'])}. Proof: {cell(scan['proof'])}"]
    elif scan.get("possible_causes"):
        parts += ["## Possible causes, cheapest check first (not proven)", bullets(scan["possible_causes"])]
    parts += ["## Not known", bullets(scan["not_known"])]
    if scan.get("next_check"):
        parts += ["## Next check", cell(scan["next_check"])]
    return "\n\n".join(p for p in parts if p) + "\n"


def handout(scan):
    cause = f"{scan['proven_cause']} (proof: {scan['proof']})" if scan.get("proven_cause") else "Not proven"
    one = [("When it set", "; ".join(f"{r['name']}: {r['value']}" for r in scan.get("freeze_frame", [])) or "Not captured"),
           ("Tests done", "; ".join(f"{r['name']}: {r['value']}" for r in scan.get("tests", [])) or "None"),
           ("Readings", "; ".join(f"{r['name']}: {r['value']}" for r in scan.get("readings", [])) or "None"),
           ("No answer from", ", ".join(quiet(scan)) or "All listed systems answered"),
           ("Cause", cause),
           ("Not known", "; ".join(scan["not_known"])),
           ("Suggested next check", scan.get("next_check") or "Not known")]
    return "\n\n".join(p for p in [
        f"# For the mechanic: {cell(scan['car'])}, {cell(scan['date'])}", safety_line(scan),
        code_table(scan) if scan.get("codes") else "No codes found.",
        table(["On the page", "Detail"], one), "Please test before replacing a part. " + WARNING] if p) + "\n"


def compare(old, new):
    a, b = ({(c["system"], c["code"]) for c in s.get("codes", [])} for s in (old, new))
    silent = {s["name"] for s in new["systems"] if not s["answered"]}
    checked = {s["name"] for s in new["systems"] if s["answered"]}
    gone = a - b
    return {"new": sorted(b - a), "still there": sorted(a & b),
            "gone (not proof of a repair)": sorted(x for x in gone if x[0] in checked),
            "not rechecked": sorted(x for x in gone if x[0] in silent or x[0] not in checked)}


def load(path):
    with open(path, encoding="utf-8") as f:
        scan = json.load(f)
    bad = problems(scan)
    if bad:
        raise ValueError(f"{path}:\n  - " + "\n  - ".join(bad))
    return scan


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check a scan record and write the report and the mechanic's page.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").add_argument("scan")
    r = sub.add_parser("report")
    r.add_argument("scan")
    r.add_argument("--out", default="my-scans/reports")
    c = sub.add_parser("compare")
    c.add_argument("old")
    c.add_argument("new")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "compare":
            for title, items in compare(load(a.old), load(a.new)).items():
                print(f"{title}: " + (", ".join(f"{code} ({system})" for system, code in items) or "none"))
            return 0
        scan = load(a.scan)
        if a.cmd == "check":
            print("PASS:", len(scan.get("codes", [])), "codes,", len(quiet(scan)), "systems without an answer")
            return 0
        os.makedirs(a.out, exist_ok=True)
        stem = re.sub(r"[^\w-]+", "_", f"{scan['date']}_{scan['car']}")
        paths = {n: os.path.join(a.out, f"{stem}_{n}.md") for n in ("report", "handout")}
        for p in paths.values():
            if os.path.exists(p):
                raise ValueError(f"{p} already exists: change the date or the car nickname, or move the old file")
        for name, make in (("report", report), ("handout", handout)):
            with open(paths[name], "w", encoding="utf-8", newline="\n") as f:
                f.write(make(scan))
            print("wrote", paths[name])
        return 0
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as e:
        print("FAIL:", mask(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
