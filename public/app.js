"use strict";

const TZ = "Europe/Warsaw";
const $ = (s) => document.querySelector(s);
const depName = (s) => String(s ?? "").replace(/^Katerda\b/, "Katedra"); // literówka na stronie wydziału
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (opts) => new Intl.DateTimeFormat("pl-PL", { timeZone: TZ, ...opts });
const fDay = fmt({ weekday: "long", day: "numeric", month: "long" });
const fDate = fmt({ day: "numeric", month: "long", year: "numeric" });
const fTime = fmt({ hour: "2-digit", minute: "2-digit" });
const fShort = fmt({ day: "numeric", month: "short" });
const fFull = fmt({ day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
const dayKey = (d) => fmt({ year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
const plural = (n, one, few, many) => {
  const n10 = n % 10, n100 = n % 100;
  if (n === 1) return one;
  if (n10 >= 2 && n10 <= 4 && (n100 < 12 || n100 > 14)) return few;
  return many;
};

const QUIPS = [
  "Ktoś był szybszy.",
  "Temat znalazł swojego inżyniera.",
  "Zaklepane.",
  "Jeden mniej do wyboru.",
  "Ten pociąg już odjechał.",
  "I po temacie.",
  "Na liście zrobiło się odrobinę luźniej.",
  "Przynajmniej nie trzeba już się nad nim zastanawiać.",
  "Ktoś tu dziś podjął decyzję.",
  "Odhaczone. Nie przez Ciebie.",
];
const NEW_QUIPS = [
  "Świeża dostawa z wydziału.",
  "Pula na chwilę urosła.",
  "Jeszcze ciepły.",
  "Nowa nadzieja dla niezdecydowanych.",
  "Wydział dorzucił do puli.",
  "Kto pierwszy, ten lepszy.",
];
const pick = (list, key) => {
  let h = 0;
  for (const c of key) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return list[h % list.length];
};
const quipFor = (key) => pick(QUIPS, key);

function heroQuip(free, total) {
  const share = total ? free / total : 0;
  if (free === 0) return "Koniec. Nie każdy musi być inżynierem.";
  if (share > 0.6) return "Spokojnie, jeszcze jest z czego wybierać.";
  if (share > 0.35) return "Jeszcze jest w czym wybierać, ale nie ma co zwlekać.";
  if (share > 0.15) return "Robi się ciasno. Wybrzydzanie przestaje być opcją.";
  return "Zostały resztki. Może jednak rozważyć ścieżkę humanistyczną?";
}

async function getJSON(name) {
  const r = await fetch(`data/${name}?v=${Date.now()}`, { cache: "no-store" });
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  return r.json();
}

(async function main() {
  let state, events, series;
  try {
    [state, events, series] = await Promise.all([getJSON("topics.json"), getJSON("events.json"), getJSON("series.json")]);
  } catch (e) {
    $("#quip").textContent = "Nie udało się wczytać danych. Spróbuj odświeżyć stronę.";
    console.error(e);
    return;
  }
  const topics = state.topics;
  const byKey = Object.fromEntries(topics.map((t) => [t.key, t]));
  const free = topics.filter((t) => !t.taken).length;
  const total = topics.length;
  const now = new Date();
  const since = new Date(state.tracking_since);
  // type: "taken" (wolny → zajęty) albo "added" (nowy temat); starsze wpisy nie miały pola type
  events = events.map((e) => ({ ...e, type: e.type || "taken", d: new Date(e.ts) })).sort((a, b) => b.d - a.d);
  const takenEv = events.filter((e) => e.type === "taken");
  const addedEv = events.filter((e) => e.type === "added");

  // ---------- hero ----------
  $("#free").textContent = free;
  $("#total").textContent = total;
  $("#quip").textContent = heroQuip(free, total);
  $("#src").href = state.source;
  $("#updated").textContent = fFull.format(new Date(state.updated_at || state.tracking_since));

  // ---------- kafelki ----------
  const H = 36e5, D = 24 * H;
  const last24 = takenEv.filter((e) => now - e.d < D).length;
  const last7 = takenEv.filter((e) => now - e.d < 7 * D).length;
  const added7 = addedEv.filter((e) => now - e.d < 7 * D).length;
  const spanDays = Math.min(7, (now - since) / D);
  const rateWindow = takenEv.filter((e) => now - e.d < 7 * D);
  let forecast, forecastLbl;
  if (free === 0) {
    forecast = "—"; forecastLbl = "wolnych tematów już nie ma";
  } else if (rateWindow.length >= 3 && spanDays >= 1) {
    const perDay = rateWindow.length / spanDays;
    const end = new Date(now.getTime() + (free / perDay) * D);
    forecast = fShort.format(end);
    forecastLbl = `ostatni wolny temat zniknie mniej więcej wtedy, jeśli tempo się utrzyma (${perDay.toFixed(1).replace(".", ",")} dziennie)`;
  } else {
    forecast = "?";
    forecastLbl = "kiedy skończą się wolne tematy. Za mało danych, żeby wróżyć.";
  }
  const tiles = [
    [last24, `${plural(last24, "temat zajęty", "tematy zajęte", "tematów zajętych")} w ciągu ostatniej doby`],
    [last7, `${plural(last7, "temat zajęty", "tematy zajęte", "tematów zajętych")} w ciągu ostatnich 7 dni`],
    [added7, `${plural(added7, "nowy temat", "nowe tematy", "nowych tematów")} w ciągu ostatnich 7 dni`],
    [takenEv.length, `${plural(takenEv.length, "temat zajęty", "tematy zajęte", "tematów zajętych")} od ${fDate.format(since)}, kiedy zaczęliśmy liczyć`],
    [forecast, forecastLbl],
  ];
  $("#tiles").innerHTML = tiles.map(([v, l]) => `<div class="tile"><b>${esc(v)}</b><span>${esc(l)}</span></div>`).join("");

  // ---------- wykres ----------
  drawChart(series, since, now);
  let rt;
  window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => drawChart(series, since, now), 150); });

  // ---------- kronika ----------
  const kierOf = (t) => (t.kierunek || "").split(",").map((s) => s.trim()).filter(Boolean);
  const allKier = [...new Set(topics.flatMap(kierOf))].sort((a, b) => a.localeCompare(b, "pl"));
  const allDep = [...new Set(topics.map((t) => t.department))];
  $("#f-kier").insertAdjacentHTML("beforeend", allKier.map((k) => `<option>${esc(k)}</option>`).join(""));
  $("#f-dep").insertAdjacentHTML("beforeend", allDep.map((k) => `<option value="${esc(k)}">${esc(depName(k))}</option>`).join(""));
  let limit = 40;
  function renderFeed() {
    const k = $("#f-kier").value, dep = $("#f-dep").value, typ = $("#f-type").value;
    const rows = events.filter((e) => (!typ || e.type === typ) && (!k || kierOf(e).includes(k)) && (!dep || e.department === dep));
    if (!rows.length) {
      const msg = typ === "added"
        ? `<div class="big">Nic nowego.</div>Przy tych filtrach wydział nie dorzucił jeszcze żadnego tematu.`
        : events.length
          ? `<div class="big">Tu na razie spokój.</div>Przy tych filtrach nikt jeszcze niczego nie zajął.`
          : `<div class="big">Cisza przed burzą.</div>Od ${esc(fDate.format(since))} żaden wolny temat nie zmienił statusu. Jeszcze.`;
      $("#feed").innerHTML = `<div class="empty">${msg}</div>`;
      return;
    }
    let html = "", last = null;
    const counts = {};
    for (const e of rows) {
      const c = (counts[dayKey(e.d)] ||= { taken: 0, added: 0 });
      c[e.type]++;
    }
    for (const e of rows.slice(0, limit)) {
      const dk = dayKey(e.d);
      if (dk !== last) {
        const c = counts[dk], parts = [];
        if (c.taken) parts.push(`${c.taken} ${plural(c.taken, "zajęty", "zajęte", "zajętych")}`);
        if (c.added) parts.push(`${c.added} ${plural(c.added, "nowy", "nowe", "nowych")}`);
        html += `<div class="day">${esc(fDay.format(e.d))}<small>${parts.join(" · ")}</small></div>`;
        last = dk;
      }
      const meta = [e.supervisor, depName(e.department), e.kierunek || null, e.rodzaj || null].filter(Boolean).map(esc).join(" · ");
      const cur = byKey[e.key];                       // aktualny stan tematu (numer mógł się przesunąć)
      const num = (cur ? cur.number : e.number);
      const numTxt = num != null ? esc(num) + ". " : "";
      if (e.type === "added") {
        const nowTaken = cur ? cur.taken : e.status !== "wolny";
        const pill = nowTaken ? `<span class="pill gone">nowy, już zajęty</span>` : `<span class="pill new">nowy</span>`;
        const quip = nowTaken ? "Długo nie poleżał." : pick(NEW_QUIPS, e.key);
        html += `<div class="ev added"><time datetime="${esc(e.ts)}" title="moment pojawienia się na liście (z dokładnością do sprawdzenia)">${esc(fTime.format(e.d))}</time>
          <div><div class="t">${numTxt}${nowTaken ? `<s>${esc(e.title)}</s>` : esc(e.title)} ${pill}</div>
          <div class="m">${meta}</div><div class="q">${esc(quip)}</div></div></div>`;
      } else {
        html += `<div class="ev"><time datetime="${esc(e.ts)}" title="wykryto przy sprawdzeniu o tej godzinie">${esc(fTime.format(e.d))}</time>
          <div><div class="t">${numTxt}<s>${esc(e.title)}</s></div>
          <div class="m">${meta}</div><div class="q">${esc(quipFor(e.key))}</div></div></div>`;
      }
    }
    if (rows.length > limit) html += `<button class="more" id="more">Pokaż starsze (${rows.length - limit})</button>`;
    $("#feed").innerHTML = html;
    const more = $("#more");
    if (more) more.onclick = () => { limit += 60; renderFeed(); };
  }
  $("#f-kier").onchange = $("#f-dep").onchange = $("#f-type").onchange = () => { limit = 40; renderFeed(); };
  renderFeed();

  // ---------- kierunki ----------
  const stats = {};
  for (const t of topics) {
    const ks = kierOf(t);
    for (const k of ks.length ? ks : ["(kierunek nie podany)"]) {
      const s = (stats[k] ||= { free: 0, total: 0 });
      s.total++; if (!t.taken) s.free++;
    }
  }
  const kRows = Object.entries(stats).sort((a, b) => b[1].free - a[1].free || a[0].localeCompare(b[0], "pl"));
  $("#kier").innerHTML = `<thead><tr><th>Kierunek</th><th></th><th style="text-align:right">Wolne</th></tr></thead><tbody>` +
    kRows.map(([k, s]) => `<tr><td>${esc(k)}</td><td><div class="bar" title="${s.free} z ${s.total} wolnych"><i style="width:${(s.total ? (100 * s.free) / s.total : 0).toFixed(1)}%"></i></div></td>
      <td class="n ${s.free === 0 ? "zero" : ""}">${s.free} / ${s.total}</td></tr>`).join("") + `</tbody>`;

  // ---------- zajęte przed obserwacją ----------
  const before = (state.taken_before_tracking || []).map((k) => byKey[k]).filter(Boolean).sort((a, b) => (a.number ?? 0) - (b.number ?? 0));
  $("#before-count").textContent = `(${before.length})`;
  $("#before").innerHTML = before.map((t) => `<li>${t.number != null ? esc(t.number) + ". " : ""}<s>${esc(t.title)}</s><br><small>${esc(t.supervisor)}</small></li>`).join("");
})();

// ---------- wykres schodkowy: wolne tematy w czasie ----------
function drawChart(series, since, now) {
  const el = $("#chart");
  const pts = series.map((p) => ({ d: new Date(p.ts), v: p.free, total: p.total })).sort((a, b) => a.d - b.d);
  if (!pts.length) { el.innerHTML = ""; return; }
  const W = Math.max(300, el.clientWidth), Hh = W < 560 ? 200 : 240;
  const m = { t: 14, r: 46, b: 26, l: 36 };
  const x0 = Math.min(since.getTime(), pts[0].d.getTime());
  const x1 = Math.max(now.getTime(), pts[pts.length - 1].d.getTime() + 1);
  const yMax = Math.max(...pts.map((p) => p.total));
  const sx = (d) => m.l + ((d - x0) / (x1 - x0 || 1)) * (W - m.l - m.r);
  const sy = (v) => m.t + (1 - v / yMax) * (Hh - m.t - m.b);

  // ścieżka schodkowa
  let path = `M${sx(pts[0].d)},${sy(pts[0].v)}`;
  for (let i = 1; i < pts.length; i++) path += `H${sx(pts[i].d)}V${sy(pts[i].v)}`;
  path += `H${sx(x1)}`;
  const area = `${path}V${sy(0)}H${sx(pts[0].d)}Z`;

  // osie
  const yTicks = niceTicks(0, yMax, 4);
  const xTicks = dateTicks(x0, x1, W < 560 ? 3 : 6);
  const tickFmt = new Intl.DateTimeFormat("pl-PL", x1 - x0 < 2 * 864e5
    ? { timeZone: TZ, day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }
    : { timeZone: TZ, day: "numeric", month: "short" });
  const last = pts[pts.length - 1];
  el.innerHTML = `<svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Liczba wolnych tematów w czasie: obecnie ${last.v} z ${last.total}">
    <g class="grid">${yTicks.map((v) => `<line x1="${m.l}" x2="${W - m.r}" y1="${sy(v)}" y2="${sy(v)}"/>`).join("")}</g>
    <g class="axis">${yTicks.map((v) => `<text x="${m.l - 8}" y="${sy(v) + 4}" text-anchor="end">${v}</text>`).join("")}
      ${xTicks.map((d, i) => `<text x="${sx(d)}" y="${Hh - 6}" text-anchor="${xTicks.length === 2 ? (i ? "end" : "start") : "middle"}">${esc(tickFmt.format(d))}</text>`).join("")}</g>
    <path class="area" d="${area}"/>
    <path class="line" d="${path}"/>
    <text class="end-label" x="${W - m.r + 6}" y="${sy(last.v) + 4}">${last.v}</text>
    <line class="cross" y1="${m.t}" y2="${Hh - m.b}" visibility="hidden"/>
    <circle class="dot" r="5" visibility="hidden"/>
    <rect x="${m.l}" y="0" width="${W - m.l - m.r}" height="${Hh}" fill="transparent" class="hit"/>
  </svg>`;

  const svg = el.querySelector("svg"), cross = svg.querySelector(".cross"), dot = svg.querySelector(".dot"), tip = $("#tip");
  const hide = () => { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); tip.hidden = true; };
  svg.querySelector(".hit").addEventListener("pointermove", (ev) => {
    const r = svg.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    const t = new Date(x0 + ((px - m.l) / (W - m.l - m.r)) * (x1 - x0));
    let p = pts[0];
    for (const q of pts) if (q.d <= t) p = q;
    if (t < pts[0].d) { hide(); return; }
    const cx = sx(t), cy = sy(p.v);
    cross.setAttribute("x1", cx); cross.setAttribute("x2", cx); cross.setAttribute("visibility", "visible");
    dot.setAttribute("cx", cx); dot.setAttribute("cy", cy); dot.setAttribute("visibility", "visible");
    tip.innerHTML = `${esc(new Intl.DateTimeFormat("pl-PL", { timeZone: TZ, day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }).format(t))}<br>Wolnych: <b>${p.v}</b> z ${p.total}`;
    tip.hidden = false;
    const tx = Math.min(ev.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
    tip.style.left = `${tx}px`;
    tip.style.top = `${ev.clientY - tip.offsetHeight - 12}px`;
  });
  svg.querySelector(".hit").addEventListener("pointerleave", hide);
}

function niceTicks(lo, hi, n) {
  const step0 = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(step0 || 1));
  const step = [1, 2, 5, 10].map((k) => k * mag).find((s) => s >= step0) || mag * 10;
  const out = [];
  for (let v = 0; v <= hi + 1e-9; v += step) out.push(v);
  return out;
}

function dateTicks(x0, x1, n) {
  const D = 864e5, span = x1 - x0;
  if (span < 2 * D) return [new Date(x0), new Date(x1)];
  const step = Math.max(1, Math.round(span / D / n)) * D;
  const out = [];
  const start = new Date(x0); start.setHours(12, 0, 0, 0);
  for (let t = start.getTime(); t <= x1; t += step) if (t >= x0) out.push(new Date(t));
  return out;
}
