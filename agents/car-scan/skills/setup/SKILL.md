---
name: setup
description: "Guided first-time setup for reading a car with a scanner app and AI: asks six questions one at a time (car nickname, screenshots or connected phone, scanner app, package name, units, who runs it), then writes a private my-scans folder with a config and a step-by-step plan. Use for 'set up the car scanner', 'help me start', or when there is no my-scans folder yet."
---

# Setup

1. Run `python -m carscan.setup --questions` from the repo root and use those questions. If `my-scans/` already has files, ask whether to continue with it or use a new folder whose name starts with `my-scans`, such as `--out my-scans-2` (git keeps those private); then use that folder in every later command, with `carscan.phone --config <folder>/config.json`. Never overwrite it.
2. Ask **one question per message**, with the reason in one sentence. Suggest screenshots for a first scan. Never fill in an answer for the person; take a default only when they say so.
3. Connected only: the person turns on Wireless debugging (home Wi-Fi, never public) and types the pairing code themselves. With the scanner app open, `python -m carscan.phone front` prints its package name. Confirm it with them.
4. Never ask for or repeat a VIN, plate, pairing code or password. If one is pasted, leave it out.
5. Show all answers in a short table and wait for a yes. Save them in `answers.local.json` (git ignores it) and run `python -m carscan.setup --answers answers.local.json`. On `NOT SET UP`, ask that question again.
6. Open `my-scans/SCAN_PLAN.md` and walk through step 1 only.
