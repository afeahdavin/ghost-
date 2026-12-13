import datetime
import html
import json
import os
import subprocess
import time
import urllib.request

OUT_DIR = r"E:\ghost\deliverables\man-utd"
DOC = os.path.join(OUT_DIR, "Man Utd vs Coventry - LIVE.doc")
HTML = os.path.join(OUT_DIR, "Man Utd vs Coventry - LIVE.html")
TXT = os.path.join(OUT_DIR, "Man Utd vs Coventry - LIVE.txt")
CONVERTER = os.path.join(OUT_DIR, "html_to_doc.ps1")
ERR = os.path.join(OUT_DIR, "live_poller_error.txt")
URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"

MAX_MINUTES = 240
POLL_SECONDS = 30

NEWS = [
    "KICK-OFF DELAYED - match not suspended.",
    "Around 80-100+ fans, some masked, blockaded the Manchester United team bus at the Carrington training ground.",
    "The protest was aimed at the club's ownership - the Glazer family and Sir Jim Ratcliffe.",
    "Players and staff could not leave; minibuses were turned back twice.",
    "Mauricio Pochettino was seen negotiating with protesters and police at the gate.",
    "Greater Manchester Police attended to protect the site and allow a peaceful protest.",
    "Coventry City arrived at Old Trafford and were on the pitch; United were not.",
    "Club statement: \"Due to unforeseen circumstances, today's kick-off is delayed.\"",
    "Premier League rules: once a team arrives, there is a guaranteed prep window of up to 55 minutes, then a revised kick-off is confirmed.",
]


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def find_event(data):
    for e in data.get("events", []):
        name = e.get("name", "")
        if "Coventry" in name and "Manchester United" in name:
            return e
    return None


def parse(e):
    c = e["competitions"][0]
    status = e.get("status", {})
    t = status.get("type", {})
    state = t.get("state", "")
    detail = t.get("detail", "")
    clock = status.get("displayClock", "")

    home = away = None
    for comp in c.get("competitors", []):
        entry = {
            "name": comp.get("team", {}).get("displayName", ""),
            "score": comp.get("score", ""),
        }
        if comp.get("homeAway") == "home":
            home = entry
        else:
            away = entry

    events = []
    for d in c.get("details", []):
        team = d.get("team", {}).get("displayName", "")
        clock_v = d.get("clock", {}).get("displayValue", "")
        kind = d.get("type", {}).get("text", "")
        who = ", ".join(
            a.get("displayName", "") for a in d.get("athletesInvolved", []) if a.get("displayName")
        )
        text = d.get("text", "")
        parts = [p for p in [clock_v, kind, who, team, text] if p]
        line = " - ".join([p for p in [clock_v, kind] if p])
        extra = " | ".join([p for p in [who, team, text] if p])
        if extra:
            line = f"{line}: {extra}" if line else extra
        if line:
            events.append(line.strip())

    return {
        "state": state,
        "status_name": t.get("name", ""),
        "detail": detail,
        "short": t.get("shortDetail", ""),
        "clock": clock,
        "home": home,
        "away": away,
        "events": events,
    }


def score_line(s):
    h = s["home"] or {"name": "Home", "score": "?"}
    a = s["away"] or {"name": "Away", "score": "?"}
    return f"{h['name']} {h['score']} - {a['score']} {a['name']}"


def status_line(s):
    if s.get("status_name") == "STATUS_DELAYED" or s.get("short") == "Delay":
        return "KICK-OFF DELAYED - team bus blocked by fan protest at Carrington"
    if s["state"] == "in":
        return f"LIVE {s['clock']} - {s['detail']}"
    if s["state"] == "post":
        return f"FULL TIME - {s['detail']}"
    return s["detail"] or "Pre-match"


def write_txt(entries):
    with open(TXT, "w", encoding="utf-8") as f:
        f.write("MANCHESTER UNITED vs COVENTRY CITY - LIVE TEXT UPDATES\n")
        f.write("Premier League - Old Trafford - 5 Dec 2026\n")
        f.write("=" * 55 + "\n\n")
        f.write("NEWS - WHY KICK-OFF WAS DELAYED\n")
        f.write("-" * 55 + "\n")
        for n in NEWS:
            f.write(f"- {n}\n")
        f.write("\n" + "=" * 55 + "\n")
        f.write("LIVE LOG\n")
        f.write("-" * 55 + "\n")
        for ts, line in entries:
            f.write(f"[{ts}] {line}\n")


def write_doc(entries, latest):
    news_rows = "\n".join(f"<li>{html.escape(n)}</li>" for n in NEWS)
    rows = "\n".join(
        f"<p style='margin:2px 0'><b>[{html.escape(ts)}]</b> {html.escape(line)}</p>"
        for ts, line in entries
    )
    doc = f"""<html><head><meta charset="utf-8">
<style>
body {{ font-family: Calibri, Arial, sans-serif; font-size: 11pt; }}
h1 {{ font-size: 18pt; color: #b00000; }}
h2 {{ font-size: 13pt; }}
.small {{ color: #555; font-size: 9pt; }}
</style></head><body>
<h1>Manchester United vs Coventry City</h1>
<p class="small">Premier League &bull; Old Trafford &bull; 5 December 2026 &bull; 15:00 GMT</p>
<h2>{html.escape(status_line(latest))}</h2>
<p style="font-size:14pt"><b>{html.escape(score_line(latest))}</b></p>
<hr>
<h2>News: why kick-off was delayed</h2>
<ul>
{news_rows}
</ul>
<hr>
<h2>Live log</h2>
{rows}
<hr>
<p class="small">Auto-updated by Ghost. Last update: {datetime.datetime.now().strftime('%H:%M:%S')}</p>
</body></html>"""
    tmp = HTML + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(doc)
    try:
        os.replace(tmp, HTML)
    except PermissionError:
        try:
            os.remove(tmp)
        except OSError:
            pass


def main():
    started = time.time()
    entries = []
    seen_events = set()
    last_status_sig = None
    while True:
        try:
            data = fetch()
            ev = find_event(data)
            if ev is None:
                raise RuntimeError("match event not found")
            snap = parse(ev)
            ts = datetime.datetime.now().strftime("%H:%M")
            changed = False

            status_sig = (status_line(snap), score_line(snap))
            if status_sig != last_status_sig:
                entries.append((ts, f"{status_line(snap)} | {score_line(snap)}"))
                last_status_sig = status_sig
                changed = True

            for ev_line in snap["events"]:
                if ev_line not in seen_events:
                    seen_events.add(ev_line)
                    entries.append((ts, "   " + ev_line))
                    changed = True

            if changed:
                write_txt(entries)
                write_doc(entries, snap)

            if snap["state"] == "post":
                try:
                    subprocess.run(
                        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                         "-File", CONVERTER, "-Html", HTML, "-Doc", DOC],
                        check=False, timeout=180,
                    )
                except Exception:
                    pass
                break
        except Exception as exc:
            try:
                with open(ERR, "a", encoding="utf-8") as f:
                    f.write(f"{datetime.datetime.now().isoformat()} {exc}\n")
            except OSError:
                pass
        if (time.time() - started) / 60 > MAX_MINUTES:
            break
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
