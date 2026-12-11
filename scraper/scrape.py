"""Scraper dla „Nie każdy musi być inżynierem”.

Pobiera listę tematów prac inżynierskich WE PB i zapisuje do public/data/:
  - topics.json  – aktualny stan wszystkich tematów
  - events.json  – zdarzenia: zmiana statusu wolny → zajęty ("taken") i nowe tematy ("added")
  - series.json  – liczba wolnych/zajętych tematów w czasie (tylko gdy się zmienia)

Pliki zmieniają się tylko przy realnej zmianie danych, żeby nie generować pustych commitów
(i niepotrzebnych deployów na Vercelu). Tylko biblioteka standardowa.

    python scraper/scrape.py
    python scraper/scrape.py --html plik.html   # test na zapisanej stronie
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

URL = ("https://we.pb.edu.pl/studenci/organizacja-toku-studiow/prace-i-egzaminy-dyplomowe/"
       "tematy-prac-inzynierskich-termin-zlozenia-pracy-koniec-semestru-zimowego-2027-2028/")
DATA = Path(__file__).resolve().parent.parent / "public" / "data"


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def to_utc(iso: str) -> str:
    d = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return d.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def fetch(url: str, retries: int = 3) -> str:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (thesis-topic-tracker)",
                                                       "Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Nie udało się pobrać strony: {last}")


_BLOCK_END = re.compile(r"(?i)<br\s*/?>|</p>|</li>|</ol>|</ul>|</h\d>|</div>")


def to_text(fragment: str) -> str:
    s = re.sub(r"\s+", " ", fragment)
    s = re.sub(r"(?i)<li[^>]*>", "\n• ", s)
    s = _BLOCK_END.sub("\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\xa0", " ")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in s.split("\n")]
    return "\n".join(ln for ln in lines if ln).strip()


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().casefold()


def parse(page: str) -> list[dict]:
    m = re.search(r'<div class="row content">(.*?)<footer', page, re.S)
    content = m.group(1) if m else page
    topics, department, seen = [], "", {}
    for mm in re.finditer(r"<h2[^>]*>(.*?)</h2>|<details[^>]*>(.*?)</details>", content, re.S):
        if mm.group(1) is not None:
            department = to_text(mm.group(1))
            continue
        t = parse_topic(mm.group(2), department)
        seen[t["key"]] = seen.get(t["key"], 0) + 1
        if seen[t["key"]] > 1:
            t["key"] = f"{t['key']}#{seen[t['key']]}"
        topics.append(t)
    return topics


def parse_topic(inner: str, department: str) -> dict:
    sm = re.search(r"<summary[^>]*>(.*?)</summary>", inner, re.S)
    summary = sm.group(1) if sm else ""
    tpd_i = summary.find('<span class="tpd">')
    head, tpd = (summary[:tpd_i], summary[tpd_i:]) if tpd_i >= 0 else (summary, "")

    status_m = re.search(r'<span class="tzz">(.*?)</span>', head, re.S)
    status_raw = to_text(status_m.group(1)).strip("() ").strip() if status_m else ""
    full_title = to_text(re.sub(r'<span class="tzz">.*?</span>', "", head, flags=re.S))
    nm = re.match(r"^\s*(\d+)\s*[.)]\s*(.*)$", full_title, re.S)
    number = int(nm.group(1)) if nm else None
    title = (nm.group(2) if nm else full_title).strip()
    taken = bool(status_raw) or 'class="tz"' in head

    fields = {}
    for part in re.split(r"(?i)<br\s*/?>", tpd):
        lm = re.search(r"<i>(.*?)</i>(.*)", part, re.S)
        if lm:
            fields[to_text(lm.group(1)).rstrip(":").strip().lower()] = to_text(lm.group(2))

    key = hashlib.sha1(norm(department + "|" + title).encode()).hexdigest()[:12]
    return {
        "key": key,
        "number": number,
        "title": title,
        "department": department,
        "supervisor": fields.get("opiekun pracy", ""),
        "kierunek": fields.get("kierunek", ""),
        "rodzaj": fields.get("rodzaj pracy", ""),
        "taken": taken,
        "status": status_raw or ("temat zajęty" if taken else "wolny"),
    }


def make_event(kind: str, t: dict, ts: str, detected_at: str) -> dict:
    """kind: "taken" (wolny → zajęty) albo "added" (nowy temat na liście)."""
    return {"type": kind, "ts": ts, "detected_at": detected_at, "key": t["key"], "number": t["number"],
            "title": t["title"], "supervisor": t["supervisor"], "department": t["department"],
            "kierunek": t["kierunek"], "rodzaj": t["rodzaj"], "status": t["status"]}


def load(name: str, default):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def save(name: str, obj) -> None:
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", help="użyj zapisanego pliku HTML zamiast pobierania")
    ap.add_argument("--data", help="inny katalog danych (testy)")
    a = ap.parse_args()
    global DATA
    if a.data:
        DATA = Path(a.data)
    DATA.mkdir(parents=True, exist_ok=True)

    page = Path(a.html).read_text(encoding="utf-8") if a.html else fetch(URL)
    topics = parse(page)
    now = utcnow()
    pm = re.search(r'article:modified_time"\s+content="([^"]+)"', page)
    page_modified = to_utc(pm.group(1)) if pm else None

    state = load("topics.json", None)
    if not topics:
        print("Nie znaleziono tematów – pomijam (strona zmieniła strukturę albo jest niedostępna).")
        return 2
    if state and len(topics) < 0.5 * len(state["topics"]):
        print(f"Podejrzany spadek liczby tematów ({len(state['topics'])} → {len(topics)}) – pomijam.")
        return 2

    events = load("events.json", [])
    when = now
    series = load("series.json", [])

    if state is None:
        # pierwszy przebieg: wszystko, co już zajęte, trafia do „zajętych przed obserwacją”
        state = {"source": URL, "tracking_since": now, "taken_before_tracking": [t["key"] for t in topics if t["taken"]]}
        print(f"Stan początkowy: {len(topics)} tematów, {sum(t['taken'] for t in topics)} zajętych.")
    else:
        prev = {t["key"]: t for t in state["topics"]}
        # Godzina zdarzenia: ostatnia edycja strony wydziału, jeśli nastąpiła po ostatnio zapisanym stanie
        # (dokładniejsze niż moment wykrycia, bo harmonogram GitHuba bywa mocno opóźniony).
        if page_modified and state.get("updated_at", "") < page_modified <= now:
            when = page_modified
        for t in topics:
            p = prev.get(t["key"])
            if p is None:
                kind = "added"
                print(f"NOWY: {t['number']}. {t['title']} ({t['supervisor']}) [{t['status']}]")
            elif not p["taken"] and t["taken"]:
                kind = "taken"
                print(f"ZAJĘTY: {t['number']}. {t['title']} ({t['supervisor']})")
            else:
                continue
            events.append(make_event(kind, t, when, now))

    old_topics = state.get("topics")
    state["topics"] = topics
    free = sum(not t["taken"] for t in topics)
    point = {"ts": when, "free": free, "taken": len(topics) - free, "total": len(topics)}
    if not series or any(series[-1][k] != point[k] for k in ("free", "taken", "total")):
        series.append(point)
        save("series.json", series)

    if old_topics != topics:
        state["updated_at"] = now
        save("topics.json", state)
        save("events.json", events)
        print(f"Zapisano zmiany. Wolnych: {free}/{len(topics)}.")
    else:
        print(f"Brak zmian. Wolnych: {free}/{len(topics)}.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
