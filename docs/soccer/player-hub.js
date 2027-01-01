"use strict";
const $ = (s) => document.querySelector(s);
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
let DATA, cur = null;
const sub = (p) => `${p.team}・${p.posJa}`;

function table(head, rows) {
  const w = el("div", "scroll"), t = el("table"), tr = el("tr");
  head.forEach(h => tr.appendChild(el("th", "", h))); t.appendChild(tr);
  rows.forEach(r => { const x = el("tr"); r.forEach(c => x.appendChild(el("td", "", c == null ? "—" : c))); t.appendChild(x); });
  w.appendChild(t); return w;
}
function detail(p) {
  const d = $("#detail"); d.textContent = "";
  const back = el("button", "", "← 一覧へ"); back.id = "back"; back.type = "button";
  back.onclick = () => { history.replaceState(null, "", location.pathname + location.search); route(); };
  d.append(back, el("h2", "", p.ja), el("div", "en", `${p.en} / ${sub(p)}`), el("p", "catch", p.catch));
  d.appendChild(el("p", "tx", p.intro));

  d.appendChild(el("h3", "", "プロフィール"));
  const pr = el("div", "prof");
  [["生年月日", p.birth], ["身長", p.height], ["利き足", p.foot], ["国", p.nat], ["所属", `${p.team}(${p.lgJa})`]].forEach(([k, v]) => {
    if (!v) return; const s = el("span"); s.append(el("em", "", k), document.createTextNode(v)); pr.appendChild(s); });
  d.appendChild(pr);
  d.appendChild(el("h4", "", "経歴"));
  const ul = el("ul"); p.career.forEach(t => ul.appendChild(el("li", "", t))); d.appendChild(ul);
  d.appendChild(el("h4", "", "年度別成績"));
  const gk = p.group === "GK";
  d.appendChild(table(["シーズン", "クラブ", "試合", gk ? "セーブ" : "得点", gk ? "失点" : "アシスト", "評価点"], p.seasons));
  d.appendChild(el("p", "note", `5大リーグのみ。2025-26以前は900分以上出たシーズン、2026-27は${DATA.asof}時点。`));

  d.appendChild(el("h3", "", "選手特徴"));
  if (!p.ability) { d.appendChild(el("p", "tx", "2025-26の5大リーグの出場が900分未満のため、能力ランクはまだ出していません。")); return; }
  const a = el("div", "abs");
  p.ability.forEach(([name, g]) => { const c = el("div", "ab"); c.append(el("span", "", name), el("b", "g" + g, g)); a.appendChild(c); });
  d.appendChild(a);
  d.appendChild(el("p", "note", `S〜G。2025-26の5大リーグで900分以上出た${p.posJa}${p.pool}人の中での順位です(Sは上位5%、Cは上位半分)。`));
  const dt = el("details"); dt.appendChild(el("summary", "", "ランクのもとになった数字"));
  const rows = [];
  p.ability.forEach(([name, , ms]) => ms.forEach(([l, v, r, n], i) => rows.push([i ? "" : name, l, v, `${r}位 / ${n}人`])));
  dt.appendChild(table(["能力", "項目", "数字", "順位"], rows));
  dt.appendChild(el("p", "note", "「/90」は90分あたりの回数です。"));
  d.appendChild(dt);
}
function shown() {
  const q = $("#q").value.trim().toLowerCase(), who = $("#who").value, pos = $("#pos").value, lg = $("#lg").value;
  return DATA.players.filter(p => (!q || `${p.ja} ${p.en} ${p.team}`.toLowerCase().includes(q)) && (!who || p.jp) && (!pos || p.group === pos) && (!lg || p.league === lg));
}
function list() {
  const L = $("#list"), ps = shown(); L.textContent = "";
  ps.forEach(p => {
    const b = el("button", "it"); b.type = "button"; b.setAttribute("aria-current", cur === p);
    b.append(el("b", "", p.ja), el("span", "", sub(p)), el("span", "", p.catch));
    b.onclick = () => { location.hash = p.id; };
    L.appendChild(b);
  });
  $("#count").textContent = `${ps.length}人`;
}
function route() {
  const p = DATA.players.find(x => x.id === decodeURIComponent(location.hash.slice(1)));
  document.body.classList.toggle("open", !!p);
  cur = p || shown()[0] || DATA.players[0];
  list(); detail(cur); if (p) window.scrollTo(0, 0);
}
fetch("data/hub/players.json", { cache: "no-cache" }).then(r => { if (!r.ok) throw 0; return r.json(); }).then(d => {
  DATA = d;
  const opt = (sel, pairs) => pairs.forEach(([v, t]) => { const o = el("option", "", t); o.value = v; $(sel).appendChild(o); });
  opt("#pos", [["FW", "センターFW"], ["WG", "ウイング"], ["MF", "中盤"], ["SB", "サイドバック"], ["CB", "センターバック"], ["GK", "GK"]]);
  opt("#lg", [["Premier", "プレミア"], ["LaLiga", "ラ・リーガ"], ["Bundesliga", "ブンデス"], ["SerieA", "セリエA"], ["Ligue1", "リーグ・アン"]]);
  ["#q", "#who", "#pos", "#lg"].forEach(s => $(s).addEventListener("input", list));
  addEventListener("hashchange", route);
  route();
}).catch(() => { $("#list").textContent = "読み込めませんでした。ページを再読み込みしてください。"; });
