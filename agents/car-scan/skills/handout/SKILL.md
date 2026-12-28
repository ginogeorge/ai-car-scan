---
name: handout
description: "Write the scan report and a one-page handout for a mechanic from a checked scan record, or compare two scans before and after a repair. Puts brake and airbag codes first and says what is not known. Use for 'make a page for my mechanic', 'write the report', 'what changed since the last scan', 'did the repair work'."
---

# The page for your mechanic

1. `python -m carscan.record check my-scans/scan_<date>.json`. On FAIL, fix the record. Never edit the output to get round it.
2. `python -m carscan.record report my-scans/scan_<date>.json` writes `report.md` and `handout.md` files in `my-scans/reports/`.
3. Read both. Every line must trace to the record. No VIN, plate, name, address or price.
4. After a repair: `python -m carscan.record compare <old>.json <new>.json`. "Gone" isn't proof of a repair: it needs normal driving and another scan. "Not rechecked" means that system didn't answer this time.
5. The person reads the page and gives it to the mechanic themselves. Never send it to anyone.
