---
name: test-part
description: "Plan and run one actuation test (active test) of a non-safety part such as a cooling fan, purge valve or intake flap motor, or one clear-and-reread of an engine code, only after the person's written approval for that exact button. Use for 'test the motor', 'is this part really bad', 'run an active test', 'does the code come back'."
---

# Test one part

A test asks the car's computer to move something. It's the only skill here that changes anything.

## Never
Brakes, ABS, airbags, seat belts, steering, stability control, fuel pump, starter, throttle, windows, doors or anything that moves the car. Leave those to a professional. `carscan.phone` also refuses anything but reading on screens that mention brakes, airbags or steering, but it can't recognise every risky part: you must.

## 1. Before asking
- The scan record is complete and says PASS. Clearing wipes the freeze frame and readiness, so everything is saved first.
- Look up what the part does, what will move and where. If you can't find it, don't test it.
- Write down what each result would mean, before running it: nothing happens (is the test supported? fuse, relay, wiring, motor or a jam); it runs but the sensor doesn't change; it runs and the sensor follows.

## 2. Ask
Tell the person in one message: the exact button, what will move, engine state (normally key ON, engine off), what clearing erases, and what they should listen or look for. Parked, parking brake on, in the open air, hands, hair and clothing clear, nobody else near the car.

Also name the button that stops the test, such as `Off`, and have the person ready to press it on the phone.

**The person writes `approval.json`, never you:**
```json
{"id": 1, "car": "Family car", "approved_by": "me", "buttons": ["Cooling fan on", "Off"]}
```
Each named button is allowed once. A second run needs a new yes and a new `id`. The car must match the config. Clear one system at a time; any screen that offers to clear everything is refused, because that would wipe brake and airbag codes too.

## 3. Run
Read the sensor, then `python -m carscan.phone tap "<button>" --approval approval.json`, then read the sensor again. In screenshots mode the person presses the button. Stop at once on any surprise.

Ask what they saw or heard. "Test successful" in the app only means the car accepted the command, and a click can come from another part.

## 4. Record
Add it under `tests` in the scan record with its source, update `not_known` and `possible_causes`, and run `python -m carscan.record check`. After a clear, read the codes again: back at once means the fault is present now; gone doesn't mean repaired.

Fill `proven_cause` only when a test or inspection showed it, and put the name of that row under `tests` in `proof`.
