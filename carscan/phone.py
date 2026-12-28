"""A guarded link to one scanner app on an Android phone, through adb (Android Debug Bridge).

Every read and tap first checks that the phone is unlocked and that the scanner app is in front. A tap also reads
the screen and works out which button it would press:

- a button whose words are all on the read-only list (READ below, plus `read_buttons` in your config) is pressed;
- a system name, a status word, a number or a label from your config is a choice, not a read, when the screen also shows
  a changing word: "Engine" under "Clear codes" needs approval;
- anything else, including a button with no readable text, needs an approval file the person wrote, naming that button;
- on a screen that mentions brakes, airbags or steering, those other buttons are refused even with an approval, and
  so is anything that clears or resets "all", because it would wipe those systems' codes too.

These checks protect only taps made through this file. adb itself gives wide access to the phone.

  python -m carscan.phone front                      which app is in front (use it to fill in the config)
  python -m carscan.phone text                       the screen's text, with VIN and plate masked
  python -m carscan.phone shot codes1                a screenshot in my-scans/shots (NOT masked)
  python -m carscan.phone tap "Read codes"           tap the button with that text
  python -m carscan.phone tap "Clear codes" --approval approval.json
  python -m carscan.phone scroll                     one page down
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET

from .mask import PLATE_LABEL, mask, mask_lines

PACKAGE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
# Buttons that only read or move between pages. Whole labels, lower case. Anything else needs a yes.
READ = {
    "read codes", "read fault codes", "read trouble codes", "read dtcs", "read dtc", "fault codes", "trouble codes", "codes",
    "stored codes", "pending codes", "permanent codes", "view codes", "code list", "freeze frame", "view freeze frame",
    "freeze frame data", "live data", "data stream", "read data stream", "readiness", "i/m readiness", "monitor status",
    "ecu information", "module information", "vehicle information", "read ecu information", "auto scan", "automatic scan",
    "full scan", "quick scan", "system scan", "health report", "scan", "diagnostics", "diagnosis", "control unit",
    "obd ii", "obdii", "obd2", "report", "reports", "view report", "details", "view details", "more details",
    "engine", "transmission", "climate control", "body", "instrument cluster", "all systems", "system list", "menu", "home",
    "back", "cancel", "exit", "dismiss", "previous", "search", "list", "graph",
    "stored", "pending", "permanent", "history", "pass", "passed", "fault", "normal", "no fault", "no codes",
}
# Words that never count as read-only, even when someone adds them to the config.
CHANGES = re.compile(
    r"(clear|eras|delet|remov|wipe|reset|restor|default|initiali|learn|match|adapt|calibrat|cod(?:ing|er)\b|recod|program|flash|"
    r"updat|upgrad|firmware|download|install|buy|purchas|pay\b|subscri|log\s?in|sign\s?in|activ(?:e\s+test|at)|actuat|bi-?direction|"
    r"command|regen|bleed|retract|regist|proceed|apply|perform|execut|confirm|agree|accept|allow|start(?!\s+scan\b)|run\b|\bok\b|\byes\b|"
    r"\bon\b|\boff\b|unlock|enabl|disabl)", re.I)
WIPES = re.compile(r"clear|eras|delet|remov|wipe|reset", re.I)
# Labels that are read-only by themselves, but are a choice on a screen that changes something.
PICKS = {"engine", "transmission", "climate control", "body", "instrument cluster", "all systems", "control unit",
         "stored", "pending", "permanent", "history", "pass", "passed", "fault", "normal", "no fault", "no codes"}
EVERY = re.compile(r"\b(all|every\w*|global|entire|whole|full|systems)\b", re.I)
ALL = re.compile(r"\b(all|every\w*|global|entire|whole|quick|vehicle|car)\b", re.I)
COUNT = re.compile(r"^(\d+|\d+\s+(codes?|faults?|dtcs?)|[pcbu][0-3][0-9a-f]{3}([0-9a-f]{2})?)$")
SAFETY = re.compile(
    r"\b(abs|ebd|esc|esp|epb|tcs|vsc|vsa|dsc|eps|srs|sbc|adas|brak\w*|anti-?\s?lock\w*|traction|stability|wheel\s+speed|air\s?-?bag\w*|"
    r"supplemental|restraint\w*|occupant|seat\s?-?belts?|pretension\w*|crash|collision|steering)\b", re.I)


def plain(label):
    """Lower case, with hidden characters and underscores gone."""
    visible = "".join(c for c in str(label) if unicodedata.category(c) != "Cf")
    return re.sub(r"[\s_]+", " ", visible).strip().lower()


class Refused(Exception):
    """The guard said no. Nothing was tapped."""


def adb(*args, timeout=20):
    exe = os.environ.get("CARSCAN_ADB", "adb")
    try:
        p = subprocess.run([exe, *args], capture_output=True, timeout=timeout)
    except FileNotFoundError:
        raise Refused("adb is not installed or not on the PATH")
    except subprocess.TimeoutExpired:
        raise Refused("the phone did not answer in time")
    if p.returncode:
        raise Refused("adb failed: " + p.stderr.decode(errors="replace").strip()[:200])
    return p.stdout


class Phone:
    def __init__(self, package, run=adb, log=None, car="", read_buttons=()):
        if not PACKAGE.match(package or ""):
            raise Refused("set the scanner app's package name first (python -m carscan.phone front)")
        self.package, self.run, self.log, self.car = package, run, log, plain(car)
        self.read = READ | {plain(b) for b in read_buttons}

    # what is in front, and is the phone locked
    def state(self):
        out = self.run("shell", "dumpsys window").decode(errors="replace")
        lock = re.search(r"isKeyguardShowing=(true|false)", out)
        focus = re.search(r"mCurrentFocus=Window\{[^}]*?\s([A-Za-z][\w.]*)/", out)
        return (None if lock is None else lock.group(1) == "true"), (focus.group(1) if focus else None)

    def check(self):
        locked, front = self.state()
        if locked is None:
            raise Refused("can't tell whether the phone is locked")
        if locked:
            raise Refused("the phone is locked")
        if front != self.package:
            raise Refused("the scanner app is not in front")

    def nodes(self):
        self.check()
        raw = self.run("exec-out", "uiautomator dump /dev/tty", timeout=30).decode("utf-8", errors="replace")
        a, b = raw.find("<hierarchy"), raw.find("</hierarchy>")
        if a < 0 or b < 0:
            raise Refused("the screen can't be read as text; take a screenshot instead")
        xml = raw[a:b + 12]
        if "<!" in xml:
            raise Refused("unexpected content in the screen text")
        try:
            root = ET.fromstring(xml)
        except ET.ParseError:
            raise Refused("the screen text is incomplete; try again")
        found = []

        def walk(node):
            """Return the readable text under this node, and record every node that has a position."""
            own = [node.get(k, "").strip() for k in ("text", "content-desc")]
            texts = [t for t in dict.fromkeys(own) if t]
            for child in node:
                texts += walk(child)
            m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", node.get("bounds", ""))
            if m:
                found.append({"box": tuple(map(int, m.groups())), "texts": texts, "own": [t for t in own if t],
                              "tap": node.get("clickable") == "true"})
            return texts

        walk(root)
        return found

    def text(self):
        seen = []
        for n in self.nodes():
            own = list(dict.fromkeys(n["own"]))
            if len(own) > 1 and any(PLATE_LABEL.search(o) for o in own):
                seen.append("[PLATE]")  # one item holds both the label and the value
            else:
                seen += own
        return mask_lines(seen)

    @staticmethod
    def under(nodes, x, y):
        """All the text at this point: the smallest control there, and anything drawn over or under it."""
        here = [n for n in nodes if n["box"][0] <= x < n["box"][2] and n["box"][1] <= y < n["box"][3]]
        taps = sorted((n for n in here if n["tap"]), key=lambda n: (n["box"][2] - n["box"][0]) * (n["box"][3] - n["box"][1]))
        words = [w for n in here for w in n["own"]] + (taps[0]["texts"] if taps else [])
        if taps:
            a, b, c, d = taps[0]["box"]
            if not any(n["own"] and a <= n["box"][0] and b <= n["box"][1] and n["box"][2] <= c and n["box"][3] <= d for n in nodes):
                words.append(f"(no label at {x},{y})")
        return list(dict.fromkeys(words))

    def find(self, nodes, label):
        """The middle of the one button that reads exactly this."""
        hits = {n["box"] for n in nodes if plain(label) in [plain(t) for t in n["own"]]}
        if not hits:
            raise Refused(f'no button reads "{label}" on this screen')
        if len(hits) > 1:
            raise Refused(f'"{label}" appears more than once; open the right screen or pick a unique label')
        x1, y1, x2, y2 = hits.pop()
        return (x1 + x2) // 2, (y1 + y2) // 2

    def reads_only(self, words):
        return bool(words) and all(
            (plain(w) in self.read or COUNT.match(plain(w))) and not CHANGES.search(plain(w)) for w in words)

    def tap(self, label=None, xy=None, approval=None):
        nodes = self.nodes()
        x, y = self.find(nodes, label) if label is not None else map(int, xy)
        words = self.under(nodes, x, y)
        name = " | ".join(words) if words else f"{x},{y}"
        screen = [plain(t) for n in nodes for t in n["own"]]
        pick = any(plain(w) in PICKS or plain(w) not in READ for w in words)
        if not self.reads_only(words) or (pick and any(CHANGES.search(t) for t in screen)):
            what = f'"{name}"' if words else f"an unlabelled button at {name}"
            if any(SAFETY.search(t) for t in screen):
                raise Refused(f"{what} on a screen about brakes, airbags or steering: leave it to a professional")
            if any(WIPES.search(t) and ALL.search(t) for t in screen) or (
                    any(WIPES.search(t) for t in screen) and any(EVERY.search(t) for t in screen)):
                raise Refused(f"{what} on a screen that can clear everything: that would wipe brake and airbag codes too")
            self.spend(approval, name, what)
        self.send(f"input tap {x} {y}")
        return " | ".join(mask_lines(words)) or name

    def spend(self, approval, name, what):
        """One approval, written by the person, allows each named button once."""
        if approval is None:
            raise Refused(f"{what} is not read-only on this screen: it needs the person's approval file naming it")
        if not isinstance(approval, dict) or not isinstance(approval.get("buttons"), list):
            raise Refused("the approval file is not in the right format")
        number, who, car = (str(approval.get(k) or "").strip() for k in ("id", "approved_by", "car"))
        if not (number and who and car):
            raise Refused("the approval must have an id, who approved it and the car")
        if plain(car) != self.car:
            raise Refused("the approval is for a different car")
        if plain(name) not in [plain(b) for b in approval["buttons"]]:
            raise Refused(f"the approval does not name {what}")
        if not self.log:
            raise Refused("no log to record the approval in")
        used = []
        if os.path.exists(self.log):
            with open(self.log, encoding="utf-8") as f:
                used = [json.loads(line)["key"] for line in f if line.strip()]
        key = hashlib.sha256(json.dumps([number, plain(name)]).encode()).hexdigest()
        if key in used:
            raise Refused(f"approval {number} for {what} was already used: a new yes needs a new id")
        os.makedirs(os.path.dirname(os.path.abspath(self.log)), exist_ok=True)
        with open(self.log, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"key": key, "id": mask(number), "button": mask(name), "time": time.strftime("%Y-%m-%d %H:%M:%S")}) + "\n")

    def send(self, command):
        """Check lock and front app again in the same phone command, just before the touch."""
        script = ("f=$(dumpsys window | grep -E 'mCurrentFocus=|isKeyguardShowing='); case \"$f\" in "
                  "*isKeyguardShowing=true*) echo LOCKED;; *isKeyguardShowing=false*) case \"$f\" in "
                  f"*\" {self.package}/\"*) {command} && echo DONE;; *) echo NOTFRONT;; esac;; *) echo UNKNOWN;; esac")
        out = self.run("shell", script).decode(errors="replace").strip()
        if out != "DONE":
            raise Refused(f"stopped just before the touch: {out or 'no answer'}")

    def scroll(self):
        self.check()
        size = re.search(r"(\d+)x(\d+)\s*$", self.run("shell", "wm size").decode(errors="replace").strip())
        if not size:
            raise Refused("can't read the screen size")
        w, h = map(int, size.groups())
        self.send(f"input swipe {w // 2} {h * 7 // 10} {w // 2} {h * 3 // 10} 900")

    def shot(self, path):
        self.check()
        png = self.run("exec-out", "screencap -p", timeout=30)
        if not png.startswith(b"\x89PNG"):
            raise Refused("no picture came back")
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Guarded link to one scanner app on an Android phone.")
    ap.add_argument("--config", default="my-scans/config.json")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("front")
    sub.add_parser("text")
    sub.add_parser("scroll")
    sub.add_parser("shot").add_argument("name")
    t = sub.add_parser("tap")
    t.add_argument("label", nargs="?")
    t.add_argument("--at", nargs=2, type=int, metavar=("X", "Y"))
    t.add_argument("--approval")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "front":
            out = adb("shell", "dumpsys window").decode(errors="replace")
            m = re.search(r"mCurrentFocus=Window\{[^}]*?\s([A-Za-z][\w.]*)/", out)
            print(m.group(1) if m else "no app in front (is the phone unlocked?)")
            return 0
        if not os.path.exists(a.config):
            raise Refused("no config yet: run python -m carscan.setup")
        with open(a.config, encoding="utf-8") as f:
            cfg = json.load(f)
        folder = os.path.dirname(os.path.abspath(a.config))
        phone = Phone(cfg.get("package", ""), log=os.path.join(folder, "approvals_used.jsonl"), car=cfg.get("car", ""),
                      read_buttons=cfg.get("read_buttons", []))
        if a.cmd == "text":
            print("\n".join(phone.text()))
        elif a.cmd == "scroll":
            phone.scroll()
        elif a.cmd == "shot":
            if not re.match(r"^[\w-]+$", a.name):
                raise Refused("use letters, numbers, - and _ in the picture name")
            path = os.path.join(folder, "shots", a.name + ".png")
            phone.shot(path)
            print(path, "(not masked: may show the VIN)")
        else:
            if (a.label is None) == (a.at is None):
                raise Refused("give a button text, or --at X Y")
            approval = None
            if a.approval:
                with open(a.approval, encoding="utf-8") as f:
                    approval = json.load(f)
            print("tapped:", phone.tap(a.label, a.at, approval))
        return 0
    except (Refused, ValueError, OSError, AttributeError, TypeError, KeyError) as e:
        print("REFUSED:", mask(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
