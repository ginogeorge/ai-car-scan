"""A stand-in phone, so the demo and tests run without a phone or a car. Every screen is invented."""
from html import escape

APP = "com.example.scanner"
MENU = [("Read codes", True), ("Live data", True), ("Clear codes", True), ("Active test", True)]


class FakePhone:
    def __init__(self, screen=MENU, front=APP, locked=False, lock_known=True, leaves_before_tap=False):
        self.screen, self.front, self.locked = screen, front, locked
        self.lock_known, self.leaves = lock_known, leaves_before_tap
        self.sent = []

    def xml(self):
        rows = []
        for i, (text, click) in enumerate(self.screen):
            rows.append(f'<node text="{escape(text)}" content-desc="" clickable="{str(click).lower()}" bounds="[0,{i * 100}][1000,{i * 100 + 100}]"/>')
        return "<?xml version='1.0'?><hierarchy rotation=\"0\">" + "".join(rows) + "</hierarchy>UI hierchary dumped to: /dev/tty"

    def __call__(self, *args, timeout=0):
        cmd = args[-1]
        if cmd == "dumpsys window":
            lock = f"isKeyguardShowing={str(self.locked).lower()}\n" if self.lock_known else ""
            return f"{lock}mCurrentFocus=Window{{a1b2 u0 {self.front}/{self.front}.Main}}\n".encode()
        if cmd.startswith("uiautomator"):
            return self.xml().encode()
        if cmd == "wm size":
            return b"Physical size: 1000x2000\n"
        if cmd.startswith("screencap"):
            return b"\x89PNG fake"
        if "input " in cmd:
            if self.locked:
                return b"LOCKED\n"
            if self.leaves or f'*" {self.front}/"*' not in cmd:
                return b"NOTFRONT\n"
            self.sent.append(cmd.split("input ")[1].split(" &&")[0])
            return b"DONE\n"
        raise AssertionError("unexpected command: " + cmd)
