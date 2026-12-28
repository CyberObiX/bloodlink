"""Web UI for BloodLink (standard library only).

Run:
    python app.py            # serves on http://127.0.0.1:8004
    python app.py --port 8080

A hospital fills in the blood need; the page returns the ranked list of
compatible, eligible donors from the DEMO registry. Everything runs
locally; nothing is sent anywhere. All donor data is fictional DEMO
data — no real people, no real phone numbers, no connection to any
hospital or blood bank.
"""

from __future__ import annotations

import argparse
import html
import urllib.parse
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from matcher import BLOOD_TYPES, URGENCIES, load_donors, match_need

FORM_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>BloodLink — Blood Donor Matching</title>
<style>
body {{ font-family: sans-serif; max-width: 720px; margin: 2em auto; padding: 0 1em; }}
label {{ display: block; margin-top: 1em; font-weight: bold; }}
input, select {{ width: 100%; padding: 0.5em; margin-top: 0.25em; }}
button {{ margin-top: 1em; padding: 0.6em 1.2em; font-size: 1em; }}
.notice {{ background: #fff3cd; border: 1px solid #e6c200; padding: 0.75em; }}
.warning {{ color: #8a0000; }}
li {{ margin-bottom: 0.5em; }}
</style></head>
<body>
<h1>BloodLink</h1>
<p>Match a hospital blood need against registered donors.</p>
<p class="notice"><b>DEMO data:</b> every donor listed here is fictional.
This tool is not connected to any hospital or blood bank. Real use
needs real registered donors, with consent and verified blood types.</p>
<form method="post" action="/">
  <label>Blood type needed
    <select name="blood_type">{blood_options}</select></label>
  <label>Units required <input name="units" type="number" min="1" value="{units}"></label>
  <label>Town where the blood is needed <input name="location" value="{location}"></label>
  <label>Urgency
    <select name="urgency">{urgency_options}</select></label>
  <button type="submit">Find donors</button>
</form>
{result}
</body></html>
"""

RESULT_HTML = """<hr>
<h2>Matched donors</h2>
{matches}
{warnings}
<p><b>Covered:</b> {found}/{units} unit(s).</p>
"""


def _options(values, selected: str) -> str:
    return "".join(
        f'<option value="{html.escape(v)}"'
        f'{" selected" if v == selected else ""}>{html.escape(v)}</option>'
        for v in values
    )


def _render_result(result) -> str:
    if not result.matches:
        matches = (
            '<p class="warning"><b>NO MATCH</b> — no compatible, eligible '
            "donor found. Do not invent a donor; contact the nearest blood "
            "bank or hospital blood service.</p>"
        )
    else:
        items = "".join(
            f"<li><b>{html.escape(m.donor.name)}</b> — "
            f"{html.escape(m.donor.blood_type)}, "
            f"{html.escape(m.donor.town)} "
            f"({m.distance_km} km away, approx.), "
            f"phone (DEMO): {html.escape(m.donor.phone)}, "
            f"last donation {html.escape(m.donor.last_donation)}</li>"
            for m in result.matches
        )
        matches = f"<ol>{items}</ol>"
    warnings = "".join(
        f'<p class="warning">! {html.escape(w)}</p>' for w in result.warnings
    )
    return RESULT_HTML.format(
        matches=matches,
        warnings=warnings,
        found=result.units_found,
        units=result.units,
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _page(self, blood_type: str, units: str, location: str,
              urgency: str, result: str = "") -> str:
        return FORM_HTML.format(
            blood_options=_options(BLOOD_TYPES, blood_type),
            units=html.escape(units),
            location=html.escape(location),
            urgency_options=_options(URGENCIES, urgency),
            result=result,
        )

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        self._send(self._page("A+", "1", "Keffi", "routine"))

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        length = int(self.headers.get("Content-Length", 0))
        fields = urllib.parse.parse_qs(
            self.rfile.read(length).decode("utf-8", "replace"))

        def get(name: str) -> str:
            return fields.get(name, [""])[0].strip()

        blood_type = get("blood_type") or "A+"
        location = get("location") or "Keffi"
        urgency = get("urgency") or "routine"
        try:
            units = max(1, int(get("units") or "1"))
        except ValueError:
            units = 1

        try:
            result = match_need(
                blood_type=blood_type,
                units=units,
                location=location,
                urgency=urgency,
                today=date.today(),
            )
            rendered = _render_result(result)
        except ValueError as exc:
            rendered = (
                f'<p class="warning">Invalid need: {html.escape(str(exc))}'
                "</p>"
            )
        self._send(self._page(
            blood_type, str(units), location, urgency, rendered))


def main() -> None:
    parser = argparse.ArgumentParser(description="BloodLink web UI")
    parser.add_argument("--port", type=int, default=8004)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    # Touch the registry at startup so a broken data file fails fast.
    load_donors()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Serving on http://{args.host}:{args.port} — press Ctrl+C to stop")
    server.serve_forever()


if __name__ == "__main__":
    main()
