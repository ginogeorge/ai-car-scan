# AI car scan, from a plug-in scanner to a page for your mechanic

[![tests](https://github.com/ginogeorge/ai-car-scan/actions/workflows/tests.yml/badge.svg)](https://github.com/ginogeorge/ai-car-scan/actions/workflows/tests.yml) ![license](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-blue) ![commercial license](https://img.shields.io/badge/commercial%20license-available-green)

A Claude Code plugin and a few small Python scripts for reading a car with the scanner app you already have. The scanner and its app talk to the car. Claude reads the app, keeps the record, looks up the codes and writes one page for your mechanic that says what was tested and what is still not known.

It is the public, generic version of a hobby project. The write-up: **[ginojohn.com/ai-car-scan](https://ginojohn.com/ai-car-scan)**.

> For general information only, not repair or safety advice. The sample car, codes and readings here are invented. See [Use at your own risk](#use-at-your-own-risk).

```mermaid
flowchart LR
    C[Car] -- OBD-II --> S[Scanner]
    S -- Bluetooth --> A[Phone app]
    A -- screenshots --> K[Claude]
    A -- adb, guarded --> K
    K --> R{Scan record<br/>checked, fails closed}
    R --> H[Report and<br/>mechanic's page]
```

## Try it in one minute

```bash
python examples/demo.py
```

Runs the whole flow on a stand-in phone and an invented car, and shows the main refusals: a clear with no approval, a used approval, a brake screen, the wrong app, a locked phone. Python 3.11+, nothing to install.

## Set it up

Clone or download the repo, then:

```bash
claude --plugin-dir agents/car-scan
```

and type `/car-scan:setup`. It asks six questions, one at a time. Without AI: `python -m carscan.setup`.

| Skill | What it does |
|---|---|
| `/car-scan:setup` | Six questions in, a private `my-scans/` folder and a plan out |
| `/car-scan:scan` | A read-only scan, from your screenshots or over the phone link |
| `/car-scan:test-part` | One part test, after an approval you write yourself |
| `/car-scan:handout` | The report, the mechanic's page, and a before-and-after comparison |

**Start with screenshots.** They work with any scanner app and need no phone link. The connected mode needs an Android phone (11 or later) and [adb](https://developer.android.com/tools/adb).

## What the scripts enforce

| Script | What it refuses |
|---|---|
| [`carscan/phone.py`](carscan/phone.py) | Any read or tap when the phone is locked or another app is in front. Any button that isn't on its [read-only list](carscan/phone.py), or has no readable text, without an approval naming it. Those buttons on a screen that mentions brakes, airbags or steering, or that offers to clear everything, even with one |
| [`carscan/record.py`](carscan/record.py) | A report from a record with a VIN, an unknown code format, a reading with no source, a "proven" cause that doesn't point to a recorded test, a missing code list, or nothing listed as not known |
| [`carscan/mask.py`](carscan/mask.py) | Hides full VINs and labelled plates in screen text. **Screenshots are not masked** |

Expect it to refuse harmless buttons too. Press those yourself, or add the exact label to `read_buttons` in your config. Add only labels you know just read: the script can't tell that "Engage" isn't one. Labels with words like clear, reset or update are never accepted there.

**What they don't do:** adb gives wide access to a phone, and these checks cover only taps sent through `carscan.phone`. The approval is a file you write, not a lock. It reads English words on the screen: it can't see a label that sits beside a button or a pop-up whose text is elsewhere on the screen, it can't tell that a button clears everything if the screen doesn't say so, and it can miss a brake or airbag screen that uses other words. A VIN split by spaces isn't masked. So read the screen before every tap. Keep your AI tool's own permission prompts on.

## Run the tests

```bash
python -m unittest discover -s tests
python tools/privacy_scan.py .
```

## Status

A reference template, not a product. The scripts are tested against a stand-in phone, not a real one. A private, earlier version of the phone link was used with one scanner app on one Android phone; yours may draw its screens differently. If the app's screen can't be read as text, use screenshots.

## Use at your own risk

- Sample code with no warranty of any kind; see [LICENSE](LICENSE).
- A scan is not an inspection. Brake, airbag, seat belt and steering faults belong with a professional. Don't clear a code to make a light go away.
- A flashing engine light, a red warning light or a fuel smell: stop, and don't drive on it.
- Part tests make things move. Park with the parking brake on, in the open air, and keep hands, hair and clothing clear.
- Scan only a car you own or have permission to work on.
- These are my own views, not those of any employer or client. I'm not affiliated with Anthropic, Google, any scanner maker or any car maker.

## About

Built by **Gino John**: program and operations leader who designs AI automation for real businesses. [ginojohn.com](https://ginojohn.com) · [Get in touch](https://ginojohn.com/contact)

## License

- **Free** for personal use, study, research, hobby projects and noncommercial organizations, under the [PolyForm Noncommercial License 1.0.0](LICENSE).
- **Commercial use** needs a commercial license from me. See [COMMERCIAL-LICENSE.md](COMMERCIAL-LICENSE.md).
