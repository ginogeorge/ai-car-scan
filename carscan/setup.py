"""Guided setup: six questions in, a private my-scans folder and a step-by-step plan out.

  python -m carscan.setup                       asks one question at a time
  python -m carscan.setup --questions           prints the questions (for an agent)
  python -m carscan.setup --answers file.json   no questions asked
"""
import argparse
import json
import os
import re
import sys

from .mask import has_vin
from .phone import PACKAGE

QUESTIONS = [
    ("car", "What do you want to call this car?", "A nickname for the reports. Never the VIN or plate.", None, "Family car"),
    ("mode", "How will the AI see the scan?", "Screenshots need no setup. Connected lets the AI work the app over adb (Android only).", ["screenshots", "connected"], "screenshots"),
    ("app", "Which scanner app do you use?", "It goes on the report, so a later scan can be compared.", None, None),
    ("package", "What is the app's package name?", "Connected only: the guard refuses to touch any other app. Open the app, then run: python -m carscan.phone front", None, ""),
    ("units", "Which units?", "Used in the report.", ["US", "metric"], "US"),
    ("runner", "Who runs the steps?", "The plan is written for them.", ["Claude Code", "another agent", "just me"], "Claude Code"),
]


def validate(answers):
    out = {}
    for key, _, _, choices, default in QUESTIONS:
        v = str(answers.get(key) if answers.get(key) is not None else (default or "")).strip()
        if choices and v not in choices:
            raise ValueError(f"{key}: choose one of {', '.join(choices)}")
        if key != "package" and not v:
            raise ValueError(f"{key}: an answer is needed")
        if has_vin(v):
            raise ValueError(f"{key}: that looks like a VIN; use a nickname")
        out[key] = v
    if out["mode"] == "connected" and not PACKAGE.match(out["package"]):
        raise ValueError("package: connected mode needs the app's package name")
    if out["mode"] == "screenshots":
        out["package"] = ""
    return out


def plan(a, folder="my-scans"):
    connect = f"""## 1. Connect the phone
1. Phone: Developer options > Wireless debugging ON, on your home Wi-Fi only (Android 11 or later).
2. Pair once: `adb pair <address>:<pairing port>`. Type the code in yourself.
3. `adb devices`. Not listed? `adb connect <address>:<port>` (a different port from pairing).

**Check:** with the scanner app open, `python -m carscan.phone --config {folder}/config.json text` prints its screen.
""" if a["mode"] == "connected" else """## 1. Take the screenshots
1. Run a full scan in the app. Capture every page of the code list, and the freeze frame if there is one.
2. Crop or cover the VIN and plate.

**Check:** every system in the app's list is in a picture, including the ones that did not answer.
"""
    run = {"Claude Code": "`claude --plugin-dir agents/car-scan`, then `/car-scan:scan`",
           "another agent": "give your agent `agents/car-scan/skills/scan/SKILL.md`",
           "just me": "copy `examples/sample_scan.json` and fill in your own readings"}[a["runner"]]
    off = "\n## 5. Close the door\nTurn Wireless debugging off.\n" if a["mode"] == "connected" else ""
    return f"""# Your scan plan: {a['car']}

Parked, parking brake on, in the open air if the engine runs. You handle the car. A brake or airbag code goes to a professional.

{connect}
## 2. Record the scan
Start with {run}. Save it as `{folder}/scan_<date>.json`.

**Check:** `python -m carscan.record check {folder}/scan_<date>.json` says PASS.

## 3. Write the report and the page for your mechanic
`python -m carscan.record report {folder}/scan_<date>.json --out {folder}/reports`

**Check:** the handout says what is not known.

## 4. After a repair, scan again
`python -m carscan.record compare <old>.json <new>.json`

**Check:** the code stays away after normal driving. Gone right after clearing proves nothing.
{off}"""


def write(answers, out):
    a = validate(answers)
    folder = os.path.basename(os.path.abspath(out))
    if not re.match(r"^my-scans[\w-]*$", folder):
        raise ValueError("the folder name must start with my-scans, so git keeps it private")
    if os.path.isdir(out) and os.listdir(out):
        raise ValueError(f"{out} already has files in it: continue with those, or use --out my-scans-2")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "config.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(a, f, indent=2)
    with open(os.path.join(out, "SCAN_PLAN.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(plan(a, out.replace("\\", "/").rstrip("/")))
    return a


def ask():
    answers = {}
    for key, q, why, choices, default in QUESTIONS:
        if key == "package" and answers.get("mode") != "connected":
            continue
        print(f"\n{q}\n  {why}" + (f"\n  Choices: {', '.join(choices)}" if choices else ""))
        answers[key] = input(f"  [{default or ''}] ").strip() or default
    return answers


def main(argv=None):
    ap = argparse.ArgumentParser(description="Guided setup for the AI car scan.")
    ap.add_argument("--questions", action="store_true")
    ap.add_argument("--answers")
    ap.add_argument("--out", default="my-scans")
    a = ap.parse_args(argv)
    if a.questions:
        print(json.dumps([dict(zip(("key", "question", "why", "choices", "default"), q)) for q in QUESTIONS], indent=2))
        return 0
    try:
        if a.answers:
            with open(a.answers, encoding="utf-8") as f:
                answers = json.load(f)
        else:
            answers = ask()
        write(answers, a.out)
    except (ValueError, OSError, EOFError, AttributeError, TypeError) as e:
        print("NOT SET UP:", e)
        return 1
    print(f"Ready. Open {os.path.join(a.out, 'SCAN_PLAN.md')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
