# BloodLink

A small tool that matches a hospital blood need against a registry of
registered donors — and returns a ranked contact list, or says plainly
when no compatible donor exists.

## The problem

When a hospital needs blood urgently, staff often have to phone around
individual donors one by one, working out from memory who has a
compatible blood type, who lives close enough, and who is due to donate
again. That is slow when minutes matter, and guessing wrong about blood
type compatibility is dangerous.

BloodLink does the checking: it takes the blood type needed, the units
required, the town and the urgency, and returns the compatible donors
nearest to the hospital, in order.

## How matching works

1. **ABO/Rh compatibility.** Only donors whose blood type is safe for
   the patient are listed, using the full compatibility table:

   | Patient | Can receive from |
   | --- | --- |
   | O- | O- |
   | O+ | O-, O+ |
   | A- | O-, A- |
   | A+ | O-, O+, A-, A+ |
   | B- | O-, B- |
   | B+ | O-, O+, B-, B+ |
   | AB- | O-, A-, B-, AB- |
   | AB+ | O-, O+, A-, A+, B-, B+, AB-, AB+ |

   In short: **O- is the universal donor** (it can be given to anyone),
   **AB+ is the universal recipient** (it can receive from anyone), and
   **Rh-negative patients can only receive Rh-negative blood**.

2. **Donor eligibility.** A donor is listed only if they are flagged
   available and their last donation was at least 56 days ago (the
   standard whole-blood donation interval).

3. **Distance.** Nearer donors rank first. Distances come from a small
   built-in table of **approximate demo values** between a handful of
   Nigerian towns (Keffi, Abuja, Lafia, Jos, Kaduna, Kano, Lagos,
   Ibadan, Enugu, Port Harcourt). Same town = 0 km; a pair not in the
   table is treated as far away rather than guessed. These are rough
   road-distance estimates for ranking only — not surveyed figures,
   and not for navigation or logistics.

4. **Urgency ordering.** A critical need searches everywhere (no
   distance cap); urgent caps at 400 km; routine caps at 150 km, so
   local donors are contacted first for non-urgent needs. Among donors
   at the same distance, the one who last donated longest ago ranks
   first.

**Honest failures, not invented donors.** If no compatible, eligible
donor exists, the tool says so and does not pad the list. If the units
requested exceed the compatible donors available, it reports the
shortfall. Each donor gives one unit per match.

## Install

No dependencies — Python 3.10+ standard library only.

```bash
git clone https://github.com/CyberObiX/bloodlink.git
cd bloodlink
```

## Run

**Command line — the built-in example:**

```bash
python cli.py --example
```

**Command line — your own need:**

```bash
python cli.py --blood-type A+ --units 2 --location Keffi --urgency urgent
```

**Command line — JSON output:**

```bash
python cli.py --blood-type O- --units 1 --location Abuja --urgency critical --json
```

**Command line — list the registered (DEMO) donors:**

```bash
python cli.py --list-donors
```

**Web UI:**

```bash
python app.py
# open http://127.0.0.1:8004
```

## Example

```bash
$ python cli.py --example

Need: 2 unit(s) of A+ in Keffi (urgent)
============================================================
1. Yakubu Danladi (DEMO) — O+
   Town: Keffi (0 km away, approx.)
   Phone (DEMO): 0800-000-0012
   Last donation: 2026-05-18
2. Adaeze Okafor (DEMO) — O+
   Town: Keffi (0 km away, approx.)
   Phone (DEMO): 0800-000-0001
   Last donation: 2026-09-01

Covered: 2/2 unit(s).

Note: all donors listed are fictional DEMO records. Verify every
donor's blood type and consent before use.
```

And a need that cannot be met:

```bash
$ python cli.py --blood-type AB- --units 5 --location "Port Harcourt" --urgency routine

Need: 5 unit(s) of AB- in Port Harcourt (routine)
============================================================
NO MATCH — no compatible, eligible donor found.

Warnings:
  ! No compatible, eligible donor found for blood type AB- near
    Port Harcourt. Do not invent a donor — contact the nearest blood
    bank or hospital blood service instead.
  ! 1 compatible donor(s) exist but are not eligible right now
    (unavailable or donated too recently).

Shortfall: 5 unit(s) not covered.
```

## Project structure

```
bloodlink/
├── matcher.py             # matching engine (compatibility, ranking)
├── cli.py                 # command-line interface
├── app.py                 # web UI (stdlib http.server, port 8004)
├── data/
│   └── donors.json        # DEMO donor registry (fictional)
└── tests/
    └── test_matcher.py
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## What this cannot do

- **The donor data is fictional demo data.** Every name is marked
  DEMO and every phone number is an obviously fake `0800-000-XXXX`
  number. No real person is listed, and no listed donor can actually
  be contacted.
- **This is not connected to any hospital or blood bank.** It has no
  live donor list, no hospital system behind it, and no way to verify
  a donor's blood type, health, or consent.
- **Real use needs real registered donors** — with verified blood
  types, recorded consent, health screening, and a way to keep
  donation dates and availability up to date. A matching tool is not
  a substitute for a blood bank's own screening and cross-matching.
- Distances are approximate demo values between a few towns, for
  ranking only.
- The tool does not check a donor's health, haemoglobin, or fitness
  to donate on the day — that is a clinical decision, made by the
  blood bank.

## License

MIT — see [LICENSE](LICENSE).
