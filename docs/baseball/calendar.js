"use strict";
const VER = "20270102k", $ = (s) => document.querySelector(s);
const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
const WD = "日月火水木金土", cache = {};
const st = { lg: "npb", mode: "day", day: "", month: "" };
try { Object.assign(st, JSON.parse(sessionStorage.getItem("calState") || "{}")); } catch (e) {}
const save = () => { try { sessionStorage.setItem("calState", JSON.stringify(st)); } catch (e) {} };
const date = (s) => new Date(s + "T00:00:00Z");
const iso = (d) => d.toISOString().slice(0, 10);
const addDays = (s, n) => iso(new Date(date(s).getTime() + n * 864e5));
const monday = (s) => addDays(s, -((date(s).getUTCDay() + 6) % 7));
const label = (s) => { const d = date(s); return `${d.getUTCMonth() + 1}月${d.getUTCDate()}日（${WD[d.getUTCDay()]}）`; };
let data;

function openPlayer(p) {      // 選手まとめの、その選手を開く
  const hash = new URLSearchParams({ lg: st.lg, kind: p.k, year: "2026", id: p.id }).toString();
  if (window.parent !== window) window.parent.postMessage({ type: "goto", tab: "hub", hash }, location.origin);
  else location.replace("player-hub.html#" + hash);
}
const TEAM = { "阪神": "#ffe100", "巨人": "#f97709", "DeNA": "#0a8fd6", "広島": "#e5002d", "ヤクルト": "#00b463", "中日": "#2f6fd0", "ソフトバンク": "#f9c800", "日本ハム": "#4f9fe0", "オリックス": "#c4a24a", "楽天": "#b0253d", "西武": "#3a6fb8", "ロッテ": "#9aa4b2" };
function dot(t) { const d = el("i", "tc"); if (TEAM[t]) d.style.background = TEAM[t]; return d; }
function who(p, rank) {      // 名前・チーム・成績。選手ページがあれば押せる
  const b = el(p.id ? "button" : "div", "who"); if (p.id) { b.type = "button"; b.addEventListener("click", () => openPlayer(p)); }
  if (rank) b.appendChild(el("em", "rank", rank));
  const box = el("span"), top = el("span", "nm"); top.appendChild(dot(p.t)); top.appendChild(el("b", null, p.n)); top.appendChild(el("small", null, p.t)); box.appendChild(top);
  box.appendChild(el("span", "ln", p.line)); b.appendChild(box);
  return b;
}
function thumb(v) {
  if (!v || !/^[\w-]{11}$/.test(v.v)) return null;
  const a = el("a", "th"); a.href = `https://www.youtube.com/watch?v=${v.v}`; a.target = "_blank"; a.rel = "noopener noreferrer"; a.title = v.t; a.setAttribute("aria-label", "動画: " + v.t);
  const img = el("img"); img.src = `https://i.ytimg.com/vi/${v.v}/mqdefault.jpg`; img.alt = ""; img.loading = "lazy"; img.referrerPolicy = "no-referrer"; a.appendChild(img);
  return a;
}
function person(p, rank) {      // 1人1行: 名前と成績 | 説明 | 動画
  const li = el("li", "pr"); li.appendChild(who(p, rank)); li.appendChild(el("p", null, p.txt || ""));
  const t = thumb(p.video); if (t) { if (p.video.g) { t.classList.add("game"); t.setAttribute("aria-label", "試合ハイライト: " + p.video.t); } li.appendChild(t); }      // 本人の動画がない日は、その試合のハイライト
  return li;
}
function game(g) {      // 1試合1枚: 対戦とスコア → 内容 → 活躍選手
  const li = el("li", "gr"), hw = g.hs > g.as, aw = g.as > g.hs;
  if (g.d) li.appendChild(el("div", "date", label(g.d)));
  const board = el("div", "score"), pts = el("div", "pts");
  const side = (name, win) => { const x = el("div", "tm" + (win ? " win" : "")); x.appendChild(dot(name)); x.appendChild(el("span", null, name)); return x; };
  pts.appendChild(el("b", hw ? "win" : null, g.hs)); pts.appendChild(el("i", null, "-")); pts.appendChild(el("b", aw ? "win" : null, g.as));
  board.appendChild(side(g.h, hw)); board.appendChild(pts); board.appendChild(side(g.a, aw)); li.appendChild(board);
  if (g.tags.length) { const tags = el("div", "tags"); g.tags.forEach(t => tags.appendChild(el("span", null, t))); li.appendChild(tags); }
  const u = el("ul", "sm"); g.sum.forEach(t => u.appendChild(el("li", null, t)));
  const body = el("div", "gbody"), gv = thumb(g.video); body.appendChild(u); if (gv) { gv.classList.add("game"); body.appendChild(gv); } li.appendChild(body);
  const ps = el("div", "ps"); g.p.forEach(p => ps.appendChild(who(p))); li.appendChild(ps);
  return li;
}
function section(out, title, items, make) {
  if (!items.length) return;
  out.appendChild(el("h3", null, title)); const l = el("ul", "list"); items.forEach((x, i) => l.appendChild(make(x, i))); l.classList.add("cards"); out.appendChild(l);      // 選手も試合も、カードを並べる
}
function videos(out, list) {
  if (!list.length) return;
  out.appendChild(el("h3", null, "名シーン（公式動画）")); const row = el("div", "vids");
  list.forEach(v => {
    if (!/^[\w-]{11}$/.test(v.v)) return;
    const a = el("a"); a.href = `https://www.youtube.com/watch?v=${v.v}`; a.target = "_blank"; a.rel = "noopener noreferrer";
    const img = el("img"); img.src = `https://i.ytimg.com/vi/${v.v}/mqdefault.jpg`; img.alt = ""; img.loading = "lazy"; img.referrerPolicy = "no-referrer";
    a.appendChild(img); a.appendChild(el("span", null, v.t)); row.appendChild(a);
  });
  out.appendChild(row);
}
const BEST = (g) => g.tags.length >= 2 || g.tags.some(t => /サヨナラ|無安打/.test(t));
function renderDay(out) {
  const d = data.days[st.day];
  out.appendChild(el("h2", null, label(st.day) + (d.post ? "　ポストシーズン" : "")));
  section(out, "この日の活躍選手", d.stars, p => person(p));
  const best = d.games.slice(0, 3).filter(BEST);
  section(out, "この日の名試合", best, g => game(g));
  section(out, best.length ? "そのほかの試合" : "試合結果", d.games.filter(g => !best.includes(g)), g => game(g));
}
function renderWeek(out) {
  const m = monday(st.day), w = data.weeks[m];
  out.appendChild(el("h2", null, `${label(m)}〜${label(addDays(m, 6))}の週`));
  section(out, "週の活躍打者", w.batter, (p, i) => person(p, i + 1));
  section(out, "週の活躍投手", w.pitcher, (p, i) => person(p, i + 1));
  section(out, "週の名試合", w.games, g => game(g));
  const seen = new Set(), v = [];
  for (let i = 0; i < 7; i++) (data.days[addDays(m, i)]?.stars || []).forEach(p => { const x = p.video; if (x && !seen.has(x.v)) { seen.add(x.v); v.push(x); } });
  videos(out, v);
}
function render() {
  document.querySelectorAll("#lg button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === st.lg));
  document.querySelectorAll("#mode button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === st.mode));
  const [y, mo] = st.month.split("-").map(Number), first = `${st.month}-01`, len = new Date(Date.UTC(y, mo, 0)).getUTCDate();
  const months = [...new Set(Object.keys(data.days).map(d => d.slice(0, 7)))].sort(), at = months.indexOf(st.month);
  $("#month").textContent = `${y}年${mo}月`; $("#prev").disabled = at <= 0; $("#next").disabled = at >= months.length - 1;
  const g = $("#grid"); g.textContent = "";
  [..."月火水木金土日"].forEach(x => g.appendChild(el("span", null, x)));
  for (let i = 0; i < (date(first).getUTCDay() + 6) % 7; i++) g.appendChild(el("span"));
  for (let n = 1; n <= len; n++) {
    const k = `${st.month}-${String(n).padStart(2, "0")}`, d = data.days[k], b = el("button", "day"); b.type = "button"; b.appendChild(el("i", null, n));
    if (!d) b.disabled = true;
    else {
      if (d.games.slice(0, 3).some(x => x.tags.some(t => /サヨナラ|無安打/.test(t)))) b.appendChild(el("em", null, "★"));
      if (st.mode === "day" && k === st.day) b.classList.add("sel");
      if (st.mode === "week" && monday(k) === monday(st.day)) b.classList.add("inweek", ...(k === st.day ? ["sel"] : []));
      b.addEventListener("click", () => { st.day = k; save(); render(); if (innerWidth < 900) $("#mode").scrollIntoView({ behavior: "smooth" }); });
    }
    g.appendChild(b);
  }
  const out = $("#out"); out.textContent = "";
  (st.mode === "day" ? renderDay : renderWeek)(out);
  out.appendChild(el("div", "note", "※ 選手と試合は記録から自動で選んでいます"));
}
async function load() {
  try {
    if (!cache[st.lg]) { const r = await fetch(`data/hub/cal_${st.lg}.json?v=${VER}`); if (!r.ok) throw new Error(r.status); cache[st.lg] = await r.json(); }
  } catch (e) { $("#out").textContent = "データを読み込めませんでした"; return; }
  data = cache[st.lg];
  const days = Object.keys(data.days).sort();
  if (!data.days[st.day]) st.day = days[days.length - 1];
  st.month = st.day.slice(0, 7); save(); render();
}
$("#lg").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b && b.dataset.v !== st.lg) { st.lg = b.dataset.v; st.day = ""; load(); } });
$("#mode").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { st.mode = b.dataset.v; save(); render(); } });
for (const [id, n] of [["#prev", -1], ["#next", 1]]) $(id).addEventListener("click", () => {
  const months = [...new Set(Object.keys(data.days).map(d => d.slice(0, 7)))].sort(), m = months[months.indexOf(st.month) + n]; if (!m) return;
  st.month = m; st.day = Object.keys(data.days).filter(d => d.startsWith(m)).sort().pop(); save(); render();
});
load();
