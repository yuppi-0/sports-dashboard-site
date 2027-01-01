"use strict";
const $ = (s) => document.querySelector(s);
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
const COLOR = Object.fromEntries(("アーセナル:#ef0107 アトレティコ・マドリード:#cb3524 バルセロナ:#a50044 バイエルン:#dc052d ドルトムント:#fde100 ボルシアMG:#00a650 ブライトン:#0057b8 チェルシー:#1c5cd6 " +
  "コモ:#2a6fd6 クリスタル・パレス:#3b6fd4 フランクフルト:#e1000f フライブルク:#d6303b インテル:#1e6fd9 ユヴェントス:#c9c9c9 ル・アーヴル:#6cace4 リーズ:#ffcd00 リヴァプール:#c8102e リール:#e01e3c " +
  "リヨン:#da2a3a マインツ:#c3141e マンチェスター・C:#6cabdd マンチェスター・U:#da291c モナコ:#e30613 ナポリ:#12a0d7 パリ・サンジェルマン:#2a5ca8 レアル・マドリード:#febe10 レアル・ソシエダ:#2f6fc4 ザンクトパウリ:#8a5a44 " +
  "アストン・ヴィラ:#95bfe5 カリアリ:#b0203a イプスウィッチ:#3a64a3 シカゴ・ファイアー:#e6414a トラブゾンスポル:#8b2040").split(" ").map(x => x.split(":")));
// 能力の一言: [S・A, B・C, D・E, F・G]
const SAY = {
  "ドリブル": ["抜く名手", "よく抜ける", "ときどき抜く", "仕掛けは少ない"], "チャンス作り": ["決定機を量産", "よく作る", "ときどき作る", "作る役ではない"],
  "得点": ["点を取りまくる", "点が取れる", "得点は控えめ", "得点は少ない"], "ボール運び": ["ぐいぐい運ぶ", "運べる", "たまに運ぶ", "運ぶより預ける"],
  "前線の守備": ["追い回す", "よく守る", "守備は控えめ", "攻撃に専念"], "シュート数": ["打ちまくる", "よく打つ", "打つ数は少なめ", "めったに打たない"],
  "決定力": ["高確率で決める", "決められる", "やや外しがち", "決定率は低い"], "空中戦": ["空の支配者", "競り勝てる", "やや苦手", "地上で勝負"],
  "パス配球": ["試合を操る", "前へ配れる", "手堅くつなぐ", "配球役ではない"], "ボール奪取": ["刈り取る", "よく奪う", "奪うのは控えめ", "奪う役ではない"],
  "守備": ["固い守り", "守れる", "守備はやや弱め", "守備が課題"], "クロス": ["精度も量も", "よく上げる", "ときどき上げる", "クロスは少ない"],
  "対人守備": ["抜けない壁", "1対1に強い", "抜かれる場面も", "1対1が課題"], "読み": ["先を読んで奪う", "よく拾う", "パスカット少なめ", "競って守る"],
  "跳ね返し": ["何でも跳ね返す", "よく跳ね返す", "回数は少なめ", "跳ね返し役ではない"], "組み立て": ["攻撃の起点", "つなげる", "簡単につなぐ", "配球は控えめ"],
  "セーブ": ["止めまくる", "よく止める", "平均より下", "セーブ率が課題"], "失点の少なさ": ["失点が少ない", "堅い", "失点はやや多め", "失点が多い"],
  "足元": ["足元が正確", "つなげる", "大きく蹴る", "大きく蹴る"], "ロングキック": ["正確に届ける", "届けられる", "精度はいまひとつ", "精度が課題"], "飛び出し": ["広く守る", "よく出る", "ゴール前重視", "出ていかない"],
};
const say = (name, g) => (SAY[name] || [])["SABCDEFG".indexOf(g) < 2 ? 0 : "BC".includes(g) ? 1 : "DE".includes(g) ? 2 : 3] || "";
const WIDE = matchMedia("(min-width:900px)");
let DATA, cur = null, who = "", curList = [];
const last = (p, y, i) => { const r = p.seasons.filter(s => s[0] === y); return r.length ? r.reduce((a, s) => a + (+s[i] || 0), 0) : null; };
const SHORT = { FW: "FW", WG: "ウイング", MF: "中盤", SB: "SB", CB: "CB", GK: "GK" };
const SORTS = [
  ["rating", "昨季の評価点", p => { const r = p.seasons.filter(s => s[0] === "2025-26" && s[5]); return r.length ? +r[r.length - 1][5] : null; }, v => v.toFixed(2)],
  ["goals", "今季の得点", p => p.group === "GK" ? null : last(p, "2026-27", 3), v => v],
  ["assists", "今季のアシスト", p => p.group === "GK" ? null : last(p, "2026-27", 4), v => v],
  ["age", "若い順", p => age(p), v => v + "歳"],
];
function age(p) {
  const m = /(\d+)年(\d+)月(\d+)日/.exec(p.birth || ""); if (!m) return null;
  const [y, mo, d] = DATA.asof.split("-").map(Number);
  return y - m[1] - (mo < +m[2] || (mo === +m[2] && d < +m[3]) ? 1 : 0);
}
const team = (name) => { const s = el("span", "tm", name); s.style.setProperty("--tc", COLOR[name] || "var(--dim)"); return s; };
function rich(text) {      // 【】の中を強調する
  const p = el("p"); text.split(/【|】/).forEach((t, i) => { if (t) p.appendChild(i % 2 ? el("em", "", t) : document.createTextNode(t)); }); return p;
}
function box(cls, title, body, open) {
  const d = el("details", "box " + cls); d.open = WIDE.matches || open; d.append(el("summary", "", title), body); return d;
}
function seasonTable(p) {
  const gk = p.group === "GK", w = el("div", "scroll"), t = el("table"), h = el("tr"), tb = el("tbody");
  ["年", "クラブ", "試合", gk ? "セーブ" : "得点", gk ? "失点" : "アシスト", "評価点"].forEach(x => h.appendChild(el("th", "", x)));
  const th = el("thead"); th.appendChild(h);
  const sum = [0, 0, 0];
  p.seasons.forEach(s => {
    const tr = el("tr");
    s.forEach((c, i) => { const td = el("td", i === 1 ? "tmc" : "", c == null ? "—" : c); if (i === 1) td.style.setProperty("--tc", COLOR[c] || "#e2e8f0"); tr.appendChild(td); });
    [2, 3, 4].forEach((k, j) => sum[j] += +s[k] || 0); tb.appendChild(tr);
  });
  if (p.seasons.length > 1) { const tr = el("tr", "tot"); ["計", "", ...sum, ""].forEach(c => tr.appendChild(el("td", "", c))); tb.appendChild(tr); }
  t.append(th, tb); w.appendChild(t);
  const o = el("div"); o.append(w, el("p", "note", "5大リーグのみ。2025-26までは900分以上出たシーズンを掲載。"));
  return o;
}
function metricTable(p) {
  const t = el("table", "gt"), tb = el("tbody");
  p.ability.forEach(([name, , ms]) => ms.forEach(([label, v, r], i) => {
    const tr = el("tr"); tr.append(el("td", "gn1", i ? "" : name), el("td", "", label), el("td", "num", v), el("td", "num rk", r + "位")); tb.appendChild(tr);
  }));
  t.appendChild(tb); return t;
}
function detail(p) {
  const d = $("#detail"); d.textContent = "";
  if (!p) { d.appendChild(el("div", "empty", "当てはまる選手がいません。")); return; }
  const head = el("div", "head"), back = el("button", "btn", "‹ 一覧"); back.id = "back"; back.type = "button";
  back.onclick = () => { history.replaceState(null, "", location.pathname + location.search); document.body.classList.remove("open"); };
  const sub = el("div", "sub"); const a = age(p); sub.append(team(p.team), document.createTextNode(` ・ ${p.posJa}${a ? ` ・ ${a}歳` : ""}`));
  head.append(back, el("h2", "", p.ja), sub); d.appendChild(head);
  const w = el("div", "wrapw"); d.appendChild(w);

  w.append(el("h3", "", "選手紹介"), el("p", "one", p.catch));
  const cols = el("div", "cols");
  const dl = el("dl", "basic");
  [["生年月日", p.birth && `${p.birth}${a ? `(${a}歳)` : ""}`], ["国", p.nat], ["身長", p.height], ["利き足", p.foot], ["所属", `${p.team}(${p.lgJa})`], ["英語表記", p.en]].forEach(([k, v]) => { if (v) dl.append(el("dt", "", k), el("dd", "", v)); });
  cols.appendChild(box("basicbox" + (p.person.length ? "" : " wide"), "プロフィール", dl));
  if (p.person.length) { const ul = el("ul"); p.person.forEach(x => ul.appendChild(el("li", "", x))); cols.appendChild(box("", "人物", ul)); }
  const line = el("ul", "line"), years = [];
  p.history.forEach(([y, t]) => { const z = years.find(x => x[0] === y); z ? z[1].push(t) : years.push([y, [t]]); });
  years.forEach(([y, ts]) => { const li = el("li"), c = el("div"); ts.forEach(t => c.appendChild(rich(t))); li.append(el("b", "", y), c); line.appendChild(li); });
  const hist = box("wide", "経歴", line, true);
  if (!WIDE.matches) cols.prepend(hist); else cols.appendChild(hist);      // スマホは経歴を先に
  cols.appendChild(box("wide", "年度別成績", seasonTable(p)));
  w.appendChild(cols);

  w.append(el("h3", "", "選手特徴"), el("p", "tx", p.intro));
  if (!p.ability) { w.appendChild(el("p", "note", "2025-26の5大リーグの出場が900分未満のため、能力ランクはまだありません。")); return; }
  const ab = el("div", "abil");
  p.ability.forEach(([name, g]) => { const c = el("div", "ab"); c.append(el("span", "an", name), el("span", "g g" + g, g), el("span", "am", say(name, g))); ab.appendChild(c); });
  w.append(ab, el("p", "note", `2025-26の5大リーグで900分以上出た${p.posJa}${p.pool}人の中の順位(S=上位5%、C=上位半分)。`));
  const dt = box("wide", "ランクのもとになった数字", metricTable(p)); dt.style.cssText = "margin-top:10px;max-width:780px";
  dt.appendChild(el("p", "note", "/90は90分あたりの回数。")); w.appendChild(dt);
  if (WIDE.matches) dt.querySelector("summary").textContent = "ランクのもとになった数字";
}
function list() {
  const q = $("#q").value.trim().toLowerCase(), pos = $("#pos").value, lg = $("#lg").value, tm = $("#team").value;
  const [, label, get, fmt] = SORTS.find(s => s[0] === $("#sort").value), young = $("#sort").value === "age";
  curList = DATA.players.filter(p => (!q || `${p.ja} ${p.en} ${p.team}`.toLowerCase().includes(q)) && (!who || p.jp) && (!pos || p.group === pos) && (!lg || p.league === lg) && (!tm || p.team === tm))
    .map(p => [p, get(p)]).sort((a, b) => a[1] == null ? 1 : b[1] == null ? -1 : young ? a[1] - b[1] : b[1] - a[1]);
  const L = $("#list"); L.textContent = "";
  curList.forEach(([p, v], i) => {
    const b = el("button", "item" + (cur === p ? " on" : "")); b.type = "button"; b.dataset.id = p.id; b.style.setProperty("--tc", COLOR[p.team] || "#3B82F6");
    const who_ = el("span", "iwho"), im = el("span", "im"), ik = el("span", "ik");
    im.append(team(p.team), document.createTextNode(" ・ " + SHORT[p.group])); who_.append(el("span", "in", p.ja), im);
    ik.append(el("b", "", v == null ? "—" : fmt(v)), el("span", "", young ? "年齢" : label));
    b.append(el("span", "ino", i + 1), who_, ik);
    b.onclick = () => { location.hash === "#" + p.id ? route() : location.hash = p.id; };
    L.appendChild(b);
  });
  if (!curList.length) L.appendChild(el("div", "empty", "当てはまる選手がいません。"));
  $("#count").textContent = `${curList.length}人`;
}
function route() {
  const p = DATA.players.find(x => x.id === decodeURIComponent(location.hash.slice(1)));
  document.body.classList.toggle("open", !!p);
  cur = p || (curList[0] || [])[0] || DATA.players[0];
  detail(cur); $("#pane").scrollTop = 0;
  document.querySelectorAll(".item").forEach(b => b.classList.toggle("on", b.dataset.id === cur.id));
}
fetch("data/hub/players.json", { cache: "no-cache" }).then(r => { if (!r.ok) throw 0; return r.json(); }).then(d => {
  DATA = d;
  const opt = (sel, prefix, pairs) => pairs.forEach(([v, t]) => { const o = el("option", "", prefix + t); o.value = v; $(sel).appendChild(o); });
  opt("#pos", "", [["FW", "センターFW"], ["WG", "ウイング"], ["MF", "中盤"], ["SB", "サイドバック"], ["CB", "センターバック"], ["GK", "GK"]]);
  opt("#lg", "", [["Premier", "プレミア"], ["LaLiga", "ラ・リーガ"], ["Bundesliga", "ブンデス"], ["SerieA", "セリエA"], ["Ligue1", "リーグ・アン"], ["other", "5大リーグ以外"]]);
  opt("#team", "", [...new Set(d.players.map(p => p.team))].sort((a, b) => a.localeCompare(b, "ja")).map(t => [t, t]));
  opt("#sort", "並び: ", SORTS.map(s => [s[0], s[1]]));
  ["#q", "#pos", "#lg", "#team", "#sort"].forEach(s => $(s).addEventListener("input", list));
  $("#who").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; who = b.dataset.v;
    $("#who").querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); list(); });
  $("#ftog").onclick = () => $("#ftog").setAttribute("aria-expanded", document.body.classList.toggle("fopen"));
  WIDE.addEventListener("change", () => detail(cur));
  addEventListener("hashchange", route);
  list(); route();
}).catch(() => { $("#list").textContent = "読み込めませんでした。ページを再読み込みしてください。"; });
