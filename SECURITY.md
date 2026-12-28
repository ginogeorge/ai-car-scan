# Security

This repository is a template. It contains no credentials, phone addresses, VINs, plates or real scans.

- Your config, scans, screenshots and approvals stay in `my-scans/` and `approval.json`, which git ignores. Screenshots can show a VIN: crop them before sharing.
- Turn on Wireless debugging only on a network you trust, and turn it off after each scan. A paired computer has wide access to the phone.
- `carscan.phone` guards only its own taps. It is not a sandbox for adb.
- `tools/privacy_scan.py` runs in CI and fails on IPs, e-mail addresses and tokens; pass `--denylist` with a private list of your own names to check those too.
- If you find something sensitive committed here, please open an issue without quoting the value, or contact the author through [ginojohn.com](https://ginojohn.com/contact).
