"""Lokalny raport wszystkich zmian tematów, odtworzony z historii git (public/data/topics.json).

    python tools/raport_zmian.py            # tworzy tools/raport-zmian.html i otwiera go
    python tools/raport_zmian.py --no-open

Przed uruchomieniem warto zrobić `git pull`, żeby mieć najnowsze dane z GitHuba.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA_PATH = "public/data/topics.json"
OUT = Path(__file__).resolve().parent / "raport-zmian.html"
FIELDS = {"title": "tytuł", "supervisor": "opiekun", "kierunek": "kierunek", "rodzaj": "rodzaj pracy",
          "department": "katedra"}
WARSAW = dt.timezone(dt.timedelta(hours=1))  # grudzień–marzec: CET


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True,
                          encoding="utf-8").stdout


def versions() -> list[tuple[str, dict]]:
    out = []
    for line in git("log", "--reverse", "--format=%H", "--", DATA_PATH).split():
        out.append((line, json.loads(git("show", f"{line}:{DATA_PATH}"))))
    return out


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().casefold()


def diff(old: dict, new: dict) -> list[dict]:
    o = {t["key"]: t for t in old["topics"]}
    n = {t["key"]: t for t in new["topics"]}
    removed = [o[k] for k in o if k not in n]
    added = [n[k] for k in n if k not in o]
    ch = []
    # zmiana tytułu = ten sam opiekun i bardzo podobny tytuł
    for r in list(removed):
        best = max((a for a in added if norm(a["supervisor"]) == norm(r["supervisor"])),
                   key=lambda a: difflib.SequenceMatcher(None, norm(a["title"]), norm(r["title"])).ratio(),
                   default=None)
        if best and difflib.SequenceMatcher(None, norm(best["title"]), norm(r["title"])).ratio() >= 0.75:
            removed.remove(r)
            added.remove(best)
            ch += field_changes(r, best)
    ch += [{"type": "added", "t": a} for a in added]
    ch += [{"type": "removed", "t": r} for r in removed]
    for k in n:
        if k in o:
            ch += field_changes(o[k], n[k])
    return ch


def field_changes(a: dict, b: dict) -> list[dict]:
    out = []
    if a["taken"] != b["taken"] or a["status"] != b["status"]:
        out.append({"type": "taken" if b["taken"] and not a["taken"] else
                    "freed" if a["taken"] and not b["taken"] else "status",
                    "t": b, "old": a["status"], "new": b["status"]})
    for f, label in FIELDS.items():
        if (a.get(f) or "") != (b.get(f) or ""):
            out.append({"type": "field", "field": label, "t": b, "old": a.get(f), "new": b.get(f)})
    return out


def when(state: dict) -> dt.datetime:
    ts = state.get("updated_at") or state.get("tracking_since")
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(WARSAW)


# --------------------------------------------------------------------------- HTML

E = html.escape


def topic_line(t: dict) -> str:
    num = f"{t['number']}. " if t.get("number") is not None else ""
    dep = re.sub(r"^Katerda\b", "Katedra", t.get("department") or "")  # literówka na stronie wydziału
    meta = " · ".join(E(x) for x in (t.get("supervisor"), dep, t.get("kierunek"), t.get("rodzaj")) if x)
    status = "zajęty" if t["taken"] else "wolny"
    return (f'<div class="t"><b>{E(num)}{E(t["title"])}</b> <span class="pill {"tk" if t["taken"] else "fr"}">'
            f'{status}</span><div class="m">{meta}</div></div>')


LABEL = {"added": "🆕 Dodany temat", "removed": "🗑️ Usunięty temat", "taken": "🔒 Zajęty",
         "freed": "🔓 Znów wolny", "status": "🔁 Zmiana statusu", "field": "✏️ Zmiana"}
ORDER = ["added", "removed", "taken", "freed", "status", "field"]
STAT = {"added": "dodanych", "removed": "usuniętych", "taken": "zajętych", "freed": "zwolnionych",
        "status": "innych zmian statusu", "field": "zmian pól"}


def render(vs: list[tuple[str, dict]]) -> tuple[str, list[tuple[dt.datetime, dict]]]:
    steps = []
    for (_, a), (_, b) in zip(vs, vs[1:]):
        c = diff(a, b)
        if c:
            steps.append((when(b), c))
    latest = vs[-1][1]
    all_added = [(w, c["t"]) for w, cs in steps for c in cs if c["type"] == "added"]
    cur = {t["key"]: t for t in latest["topics"]}
    counts = {k: sum(1 for _, cs in steps for c in cs if c["type"] == k) for k in ORDER}

    parts = [f"""<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8">
<title>Raport zmian tematów</title><meta name="viewport" content="width=device-width, initial-scale=1"><style>
:root{{--bg:#fbf8f3;--card:#fff;--ink:#1d1b18;--mut:#6b655c;--line:#e8e2d8;--red:#9d0620;--ok:#12805c}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1a1816;--card:#221f1c;--ink:#efebe4;--mut:#a8a196;--line:#34302b;--red:#f0828f;--ok:#4ade80}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,"Segoe UI",sans-serif}}
.w{{max-width:900px;margin:auto;padding:32px 20px 60px}} h1,h2{{font-family:Georgia,serif}} h1{{margin:0 0 4px}}
.mut{{color:var(--mut);font-size:13px}} .card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 20px;margin:16px 0}}
.stats{{display:flex;flex-wrap:wrap;gap:10px}} .stats div{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 14px}}
.stats b{{font-size:20px;display:block}} .t{{padding:6px 0}} .t+.t{{border-top:1px dashed var(--line)}} .m{{color:var(--mut);font-size:13px}}
.pill{{font-size:11px;padding:1px 7px;border-radius:99px;border:1px solid currentColor;vertical-align:middle}} .tk{{color:var(--red)}} .fr{{color:var(--ok)}}
h3{{font-size:15px;margin:14px 0 4px}} .ch{{padding:6px 0;border-top:1px solid var(--line)}} .ch:first-child{{border:0}}
.d{{font-size:13px}} .d del{{color:var(--red)}} .d ins{{color:var(--ok);text-decoration:none}} .when{{font-size:12px;color:var(--mut)}}
</style></head><body><div class="w">
<h1>Raport zmian tematów prac inżynierskich</h1>
<p class="mut">Odtworzony z historii repozytorium ({len(vs)} zapisanych wersji danych). Obserwacja od
{E(when(vs[0][1]).strftime("%d.%m.%Y %H:%M"))}, ostatni zapis {E(when(latest).strftime("%d.%m.%Y %H:%M"))}.
Godziny to czas edycji strony wydziału albo wykrycia zmiany. Wygenerowano {dt.datetime.now().strftime("%d.%m.%Y %H:%M")}.</p>
<div class="stats">
<div><b>{len(latest["topics"])}</b><span class="mut">tematów teraz</span></div>
<div><b>{sum(not t["taken"] for t in latest["topics"])}</b><span class="mut">wolnych teraz</span></div>
{"".join(f'<div><b>{counts[k]}</b><span class="mut">{STAT[k]}</span></div>' for k in ORDER if counts[k])}
</div>"""]

    parts.append('<div class="card"><h2>Dodane tematy</h2>')
    if all_added:
        parts.append('<p class="mut">Status pokazany według aktualnego stanu.</p>')
        for w, t in sorted(all_added, key=lambda x: x[0], reverse=True):
            now_t = cur.get(t["key"], t)
            parts.append(f'<div class="when">dodany {E(w.strftime("%d.%m.%Y %H:%M"))}</div>{topic_line(now_t)}')
    else:
        parts.append('<p class="mut">Brak dodanych tematów.</p>')
    parts.append("</div>")

    parts.append('<div class="card"><h2>Wszystkie zmiany, od najnowszych</h2>')
    for w, cs in reversed(steps):
        parts.append(f'<h3>{E(w.strftime("%A %d.%m.%Y, %H:%M"))} <span class="mut">({len(cs)})</span></h3>')
        for c in sorted(cs, key=lambda c: ORDER.index(c["type"])):
            lab = LABEL[c["type"]] + (f": {E(c['field'])}" if c["type"] == "field" else "")
            extra = ""
            if c["type"] in ("field", "status"):
                extra = f'<div class="d"><del>{E(str(c["old"] or "—"))}</del> → <ins>{E(str(c["new"] or "—"))}</ins></div>'
            parts.append(f'<div class="ch"><div class="when">{lab}</div>{topic_line(c["t"])}{extra}</div>')
    if not steps:
        parts.append('<p class="mut">Brak zmian.</p>')
    parts.append("</div></div></body></html>")
    return "".join(parts), [(w, t) for w, t in all_added]


DAYS = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    vs = versions()
    doc, added = render(vs)
    for i, d in enumerate(DAYS):  # polskie nazwy dni niezależnie od locale
        doc = doc.replace(dt.date(2024, 1, 1 + i).strftime("%A"), d)
    OUT.write_text(doc, encoding="utf-8")
    print(f"Zapisano {OUT}")
    print(f"Dodane tematy ({len(added)}):")
    for w, t in added:
        print(f"  {w:%d.%m %H:%M}  {t['number']}. {t['title']} — {t['supervisor']} ({t['department']})")
    if not a.no_open and os.name == "nt":
        os.startfile(OUT)  # noqa: S606


if __name__ == "__main__":
    main()
