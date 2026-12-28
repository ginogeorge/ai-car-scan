# car-scan plugin for Claude Code

| Skill | What it does |
|---|---|
| `/car-scan:setup` | Asks six questions, one at a time, then writes your private `my-scans/` folder and plan |
| `/car-scan:scan` | Reads the scan from your screenshots or over the phone link, read-only, into a checked record |
| `/car-scan:test-part` | Plans one part test, waits for your written approval, and records the result |
| `/car-scan:handout` | Writes the report and the page for your mechanic, and compares two scans |

Start it from the repo folder:

```
claude --plugin-dir agents/car-scan
```

The skills run the scripts in `carscan/`. Taps made through `carscan.phone` are checked there, not only in the skill text. adb itself is not restricted, so keep Claude's own permission prompts on for other adb commands.
