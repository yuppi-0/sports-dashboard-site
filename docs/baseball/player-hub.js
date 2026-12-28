"use strict";
try { if (window.top !== window) document.documentElement.classList.add("emb"); } catch (e) { document.documentElement.classList.add("emb"); }
const $ = (s) => document.querySelector(s);
const VID = /^[A-Za-z0-9_-]{11}$/;
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
// 列: [キー, 見出し, 小数桁, 合計できるか(sum)]
const COLS = {
  pitcher: [["ip", "投球回", 1, 1], ["era", "防御率", 2], ["k", "K%", 1], ["bb", "BB%", 1], ["kbb", "K-BB%", 1], ["war", "WAR", 1, 1]],
  batter: [["g", "試合", 0, 1], ["pa", "打席", 0, 1], ["avg", "打率", 3], ["obp", "出塁率", 3], ["slg", "長打率", 3], ["ops", "OPS", 3], ["hr", "本塁打", 0, 1], ["rbi", "打点", 0, 1], ["sb", "盗塁", 0, 1], ["k", "K%", 1], ["bb", "BB%", 1], ["war", "WAR", 1, 1]],
};
const WEIGHT = { pitcher: "ip", batter: "pa" };
const ASC_FIRST = new Set(["era", "bb"]);     // 小さいほど良い項目は、最初のタップで昇順
const st = { lg: "npb", kind: "pitcher", year: "all", team: "", role: "", minw: 0, q: "", key: "ip", dir: -1, show: 50 };
const cache = {};
let players = [];

const fmt = (v, d) => v == null ? "—" : (d === 0 ? String(Math.round(v)) : Number(v).toFixed(d));
const yearsText = (p) => { const y = p.seasons.map(s => s.y); return y[0] === y[y.length - 1] ? `${y[0]}` : `${y[0]}–${y[y.length - 1]}(${y.length}年)`; };

function summarize(p, kind) {        // 全期間の通算（合計 or 加重平均）
  const w = WEIGHT[kind], out = {};
  COLS[kind].forEach(([k, , , sum]) => {
    const rows = p.seasons.filter(s => s[k] != null);
    if (!rows.length) return;
    if (sum) { out[k] = rows.reduce((a, s) => a + s[k], 0); return; }
    const ws = rows.reduce((a, s) => a + (s[w] || 0), 0);
    out[k] = ws > 0 ? rows.reduce((a, s) => a + s[k] * (s[w] || 0), 0) / ws : null;
  });
  return out;
}
function view(p) {                   // いまの在籍年フィルタでの、一覧に出す数字
  if (st.year === "all") return summarize(p, st.kind);
  return p.seasons.find(s => String(s.y) === st.year) || null;
}
const latest = (p) => p.seasons[p.seasons.length - 1];

function filtered() {
  const q = st.q.replace(/[\s　]/g, "").toLowerCase();
  const out = [];
  players.forEach(p => {
    if (q && !p.name.replace(/[\s　]/g, "").toLowerCase().includes(q)) return;
    const ys = st.year === "all" ? p.seasons : p.seasons.filter(s => String(s.y) === st.year);
    if (!ys.length) return;
    if (st.minw) { const w = WEIGHT[st.kind], v = st.year === "all" ? summarize(p, st.kind) : ys[0]; if (!v || (v[w] || 0) < st.minw) return; }
    if (st.team && !ys.some(s => s.t === st.team)) return;
    if (st.role) { const f = st.kind === "pitcher" ? "r" : "pos"; if (!ys.some(s => s[f] === st.role)) return; }
    out.push({ p, v: view(p) });
  });
  const k = st.key;
  out.sort((a, b) => { const x = a.v && a.v[k], y = b.v && b.v[k]; if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return st.dir * (x - y); });
  return out;
}

function videoBox(v) {
  const box = el("div", "vid");
  if (!VID.test(v.v)) return box;
  const th = el("button", "th"); th.type = "button"; th.setAttribute("aria-label", "再生: " + v.t);
  const img = el("img"); img.src = `https://i.ytimg.com/vi/${v.v}/mqdefault.jpg`; img.alt = ""; img.loading = "lazy"; img.referrerPolicy = "no-referrer";
  th.appendChild(img); th.appendChild(el("i"));
  th.addEventListener("click", () => {          // クリックして初めてYouTubeに接続する
    const f = el("iframe"); f.src = `https://www.youtube-nocookie.com/embed/${v.v}?autoplay=1&rel=0&playsinline=1`;
    f.title = v.t; f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true;
    f.referrerPolicy = "strict-origin-when-cross-origin"; th.replaceWith(f);
  });
  box.appendChild(th); box.appendChild(el("div", "tt", v.t));
  const ch = el("div", "ch", v.c + " ・ ");
  const a = el("a", null, "YouTubeで開く"); a.href = `https://www.youtube.com/watch?v=${v.v}`; a.target = "_blank"; a.rel = "noopener noreferrer";
  ch.appendChild(a); box.appendChild(ch); return box;
}
function ul(items) { const u = el("ul"); items.forEach(t => u.appendChild(el("li", null, t))); return u; }

function detail(p) {
  const d = el("div", "det"), cols = COLS[st.kind], rf = st.kind === "pitcher" ? "r" : "pos";
  d.appendChild(el("h3", "b", "年度別成績"));
  const sc = el("div", "scroll"), t = el("table", "st"), hr = el("tr");
  ["年", "チーム", st.kind === "pitcher" ? "役割" : "守備", ...cols.map(c => c[1])].forEach(h => hr.appendChild(el("th", null, h)));
  const th = el("thead"); th.appendChild(hr); t.appendChild(th);
  const tb = el("tbody");
  p.seasons.forEach(s => { const r = el("tr"); [s.y, s.t, s[rf] || "", ...cols.map(c => fmt(s[c[0]], c[2]))].forEach(x => r.appendChild(el("td", null, x))); tb.appendChild(r); });
  if (p.seasons.length > 1) { const sm = summarize(p, st.kind), r = el("tr", "tot"); ["通算", "", "", ...cols.map(c => fmt(sm[c[0]], c[2]))].forEach(x => r.appendChild(el("td", null, x))); tb.appendChild(r); }
  t.appendChild(tb); sc.appendChild(t); d.appendChild(sc);
  if (p.ai) {
    d.appendChild(el("h3", "b", "特徴（AI解説・2026年）"));
    if (p.ai.tag) d.appendChild(el("span", "tag", p.ai.tag));
    if (p.ai.strengths.length) { d.appendChild(el("h3", "g", "強み")); d.appendChild(ul(p.ai.strengths)); }
    if (p.ai.weaknesses.length) { d.appendChild(el("h3", "r", "課題")); d.appendChild(ul(p.ai.weaknesses)); }
    if (p.ai.pitches.length) { d.appendChild(el("h3", "b", "球種の評価")); const u = el("ul"); p.ai.pitches.forEach(e => { const li = el("li"); li.appendChild(el("b", null, e.n + (e.g ? `（${e.g}）` : "") + " ")); li.appendChild(document.createTextNode(e.b)); u.appendChild(li); }); d.appendChild(u); }
  }
  d.appendChild(el("h3", "v", `公式動画${p.videos ? ` (${p.videos.length})` : ""}`));
  if (p.videos && p.videos.length) { const g = el("div", "vids"); p.videos.forEach(v => g.appendChild(videoBox(v))); d.appendChild(g); }
  else d.appendChild(el("div", "none", "公式チャンネルの動画は、見つかっていません。"));
  return d;
}

function render() {
  const list = filtered(), cols = COLS[st.kind];
  $("#count").textContent = `${list.length}人` + (st.year === "all" ? "（通算は参考値）" : "");
  const wrap = $("#wrap"); wrap.textContent = "";
  if (!list.length) { wrap.appendChild(el("div", "empty", "該当する選手がいません")); return; }
  const t = el("table"), hr = el("tr"); hr.appendChild(el("th", null, "選手"));
  cols.forEach(([k, l]) => { const h = el("th", k === st.key ? "on" : "", l + (k === st.key ? (st.dir < 0 ? " ↓" : " ↑") : "")); h.dataset.k = k; hr.appendChild(h); });
  const th = el("thead"); th.appendChild(hr); t.appendChild(th);
  const tb = el("tbody"), rf = st.kind === "pitcher" ? "r" : "pos";
  list.slice(0, st.show).forEach(({ p, v }) => {
    const ls = st.year === "all" ? latest(p) : p.seasons.find(s => String(s.y) === st.year);
    const r = el("tr", "row"); r.tabIndex = 0;
    const c0 = el("td"), nm = el("div", "nm");
    nm.appendChild(el("b", null, p.name)); nm.appendChild(el("span", null, [ls.t, ls[rf], st.year === "all" ? yearsText(p) : ""].filter(Boolean).join(" ・ ")));
    c0.appendChild(nm); r.appendChild(c0);
    cols.forEach(([k, , d]) => r.appendChild(el("td", "n" + (k === st.key ? " on" : ""), fmt(v && v[k], d))));
    const open = () => {
      const nx = r.nextSibling;
      if (nx && nx.classList.contains("dt")) { nx.remove(); return; }
      const dr = el("tr", "dt"), dc = el("td"); dc.colSpan = cols.length + 1; dc.appendChild(detail(p)); dr.appendChild(dc); r.after(dr);
    };
    r.addEventListener("click", open); r.addEventListener("keydown", (e) => { if (e.key === "Enter") open(); });
    tb.appendChild(r);
  });
  t.appendChild(tb); wrap.appendChild(t);
  if (list.length > st.show) { const m = el("button", "more", `もっと見る（残り${list.length - st.show}人）`); m.type = "button"; m.addEventListener("click", () => { st.show += 50; render(); }); wrap.appendChild(m); }
}

function fillSelects() {
  const ys = [...new Set(players.flatMap(p => p.seasons.map(s => s.y)))].sort((a, b) => b - a);
  const y = $("#year"); y.textContent = "";
  [["all", "全期間（在籍した全選手）"], ...ys.map(v => [String(v), `${v}年に在籍`])].forEach(([v, l]) => { const o = el("option", null, l); o.value = v; y.appendChild(o); });
  if (!["all", ...ys.map(String)].includes(st.year)) st.year = "all";
  y.value = st.year; fillTeamRole();
}
function fillTeamRole() {
  const ss = players.flatMap(p => p.seasons.filter(s => st.year === "all" || String(s.y) === st.year));
  const team = $("#team"); team.textContent = "";
  [["", "全チーム"], ...[...new Set(ss.map(s => s.t).filter(Boolean))].sort().map(t => [t, t])].forEach(([v, l]) => { const o = el("option", null, l); o.value = v; team.appendChild(o); });
  if (![...team.options].some(o => o.value === st.team)) st.team = ""; team.value = st.team;
  const rf = st.kind === "pitcher" ? "r" : "pos", role = $("#role"); role.textContent = "";
  [["", st.kind === "pitcher" ? "先発・中継ぎ" : "全ポジション"], ...[...new Set(ss.map(s => s[rf]).filter(Boolean))].sort().map(t => [t, t])].forEach(([v, l]) => { const o = el("option", null, l); o.value = v; role.appendChild(o); });
  if (![...role.options].some(o => o.value === st.role)) st.role = ""; role.value = st.role;
  role.hidden = role.options.length < 3;
}
function fillMin() {
  const m = $("#minw"), pit = st.kind === "pitcher"; m.textContent = "";
  [[0, pit ? "投球回:指定なし" : "打席:指定なし"], ...(pit ? [10, 30, 50, 100] : [30, 100, 200, 400]).map(v => [v, (pit ? "投球回 " : "打席 ") + v + " 以上"])].forEach(([v, l]) => { const o = el("option", null, l); o.value = v; m.appendChild(o); });
  m.value = String(st.minw);
}
function pressed() { document.querySelectorAll("#lg button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === st.lg)); document.querySelectorAll("#kind button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === st.kind)); }

async function load() {
  pressed(); const key = `${st.lg}_${st.kind}`;
  $("#wrap").textContent = ""; $("#wrap").appendChild(el("div", "empty", "読み込み中…"));
  try {
    if (!cache[key]) { const r = await fetch(`data/hub/${key}.json`, { cache: "no-store" }); if (!r.ok) throw new Error(r.status); cache[key] = (await r.json()).players; }
  } catch (e) { $("#wrap").textContent = ""; $("#wrap").appendChild(el("div", "empty", "データを読み込めませんでした")); return; }
  players = cache[key];
  if (!COLS[st.kind].some(c => c[0] === st.key)) { st.key = WEIGHT[st.kind]; st.dir = -1; }
  st.minw = 0; fillMin(); fillSelects(); st.show = 50; render();
}
$("#lg").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { st.lg = b.dataset.v; st.team = ""; st.role = ""; load(); } });
$("#kind").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { st.kind = b.dataset.v; st.team = ""; st.role = ""; load(); } });
$("#year").addEventListener("change", (e) => { st.year = e.target.value; fillTeamRole(); st.show = 50; render(); });
$("#team").addEventListener("change", (e) => { st.team = e.target.value; st.show = 50; render(); });
$("#role").addEventListener("change", (e) => { st.role = e.target.value; st.show = 50; render(); });
$("#minw").addEventListener("change", (e) => { st.minw = Number(e.target.value); st.show = 50; render(); });
$("#q").addEventListener("input", (e) => { st.q = e.target.value.trim(); st.show = 50; render(); });
$("#wrap").addEventListener("click", (e) => {
  const h = e.target.closest("thead th[data-k]"); if (!h) return;
  const k = h.dataset.k; if (st.key === k) st.dir = -st.dir; else { st.key = k; st.dir = ASC_FIRST.has(k) ? 1 : -1; }
  render();
});
st.year = "2026"; load();
