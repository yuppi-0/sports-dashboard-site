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
  "前線の守備": ["追い回す", "よく守る", "守備は控えめ", "攻撃に専念"], "ゴール前の動き": ["常に危険な位置", "よく顔を出す", "顔を出すのは少なめ", "ゴール前には少ない"],
  "こぼれ球": ["拾いまくる", "よく拾う", "回収は少なめ", "拾う役ではない"], "崩し": ["守備を切り裂く", "よく通す", "ときどき通す", "崩し役ではない"],
  "ハイボール処理": ["空を制する", "よく出て取る", "出るのは少なめ", "ゴールライン重視"],
  "決定力": ["高確率で決める", "決められる", "やや外しがち", "決定率は低い"], "空中戦": ["空の支配者", "競り勝てる", "やや苦手", "地上で勝負"],
  "パス配球": ["試合を操る", "前へ配れる", "手堅くつなぐ", "配球役ではない"], "ボール奪取": ["刈り取る", "よく奪う", "奪うのは控えめ", "奪う役ではない"],
  "守備": ["固い守り", "守れる", "守備はやや弱め", "守備が課題"], "クロス": ["精度も量も", "よく上げる", "ときどき上げる", "クロスは少ない"],
  "対人守備": ["抜けない壁", "1対1に強い", "抜かれる場面も", "1対1が課題"], "読み": ["先を読んで奪う", "よく拾う", "パスカット少なめ", "競って守る"],
  "跳ね返し": ["何でも跳ね返す", "よく跳ね返す", "回数は少なめ", "跳ね返し役ではない"], "組み立て": ["攻撃の起点", "つなげる", "簡単につなぐ", "配球は控えめ"],
  "セーブ": ["止めまくる", "よく止める", "平均より下", "セーブ率が課題"], 
  "足元": ["足元が正確", "つなげる", "大きく蹴る", "大きく蹴る"], "ロングキック": ["正確に届ける", "届けられる", "精度はいまひとつ", "精度が課題"], "飛び出し": ["広く守る", "よく出る", "ゴール前重視", "出ていかない"],
};
const say = (name, g) => g === "—" ? "回数が少ない" : (SAY[name] || [])["SABCDEFG".indexOf(g) < 2 ? 0 : "BC".includes(g) ? 1 : "DE".includes(g) ? 2 : 3] || "";
const WIDE = matchMedia("(min-width:900px)");
let DATA, cur = null, who = "", curList = [], show = 100;
const shards = {};
const yearData = {};      // シーズンを選んだときの一覧 {id: [クラブ, リーグ, ポジション, 評価点, 得点, アシスト]}
const SEASONS = [2026, 2025, 2024, 2023, 2022, 2021];
const seasonName = (y) => `${y}-${String(y + 1).slice(2)}`;
const SHARDS = 64;
const POSITIONS = ["GK", "CB", "SB", "WB", "DMF", "CMF", "SH", "OMF", "WG", "CF", "ST"];
const posKind = (name) => name.replace(/^[RL](?=SB|WB|SH|WG)/, "");      // 絞り込みでは左右をまとめる
const POSJA = { FW: "CF", WG: "WG", MF: "MF", SB: "SB・WB", CB: "CB", GK: "GK" };
const LGJA = { Premier: "プレミアリーグ", LaLiga: "ラ・リーガ", Bundesliga: "ブンデスリーガ", SerieA: "セリエA", Ligue1: "リーグ・アン", J1: "J1リーグ" };
const SORTS = [
  ["rating", "昨季の評価点", p => p.rating, v => v.toFixed(2), "昨季の評価点"],
  ["goals", "今季の得点", p => p.goals, v => v, "今季の得点"],
  ["assists", "今季のアシスト", p => p.assists, v => v, "今季のアシスト"],
  ["age", "若い順", p => p.born, v => v, "生まれ年"],
];
function age(p) {
  const m = /(\d+)年(\d+)月(\d+)日/.exec(p.birth || ""); if (!m) return null;
  const [y, mo, d] = DATA.asof.split("-").map(Number);
  return y - m[1] - (mo < +m[2] || (mo === +m[2] && d < +m[3]) ? 1 : 0);
}
const color = (name) => COLOR[name] || `hsl(${[...name].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 360, 0)} 55% 55%)`;
const team = (name) => { const s = el("span", "tm", name); s.style.setProperty("--tc", color(name)); return s; };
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
    s.slice(0, 6).forEach((c, i) => { const td = el("td", i === 1 ? "tmc" : "", c == null ? "—" : c); if (i === 1) td.style.setProperty("--tc", color(c)); tr.appendChild(td); });
    [2, 3, 4].forEach((k, j) => sum[j] += +s[k] || 0); tb.appendChild(tr);
  });
  if (p.seasons.length > 1) { const tr = el("tr", "tot"); ["計", "", ...sum, ""].forEach(c => tr.appendChild(el("td", "", c))); tb.appendChild(tr); }
  t.append(th, tb); w.appendChild(t);
  const o = el("div"); o.append(w, el("p", "note", "リーグ戦の成績。評価点は5大リーグだけで、詳しい記録がない年はWikipediaの成績表によります。"));
  return o;
}
function titleList(p) {      // 個人タイトルは表に入れず、年ごとの箇条書きにする
  const ul = el("ul", "line tl");
  p.seasons.filter(s => s[6]).forEach(s => { const li = el("li"), c = el("div"); String(s[6]).split("、").forEach(t => c.appendChild(el("p", "", t))); li.append(el("b", "", s[0]), c); ul.appendChild(li); });
  return ul.childNodes.length ? ul : null;
}
function gradeTable(abil) {      // 能力ランクを、シーズンを横に並べて比べる(左が古い)
  const years = Object.keys(abil).sort(), w = el("div", "scroll"), t = el("table", "ct"), hr = el("tr"), th = el("thead"), tb = el("tbody");
  hr.appendChild(el("th", "", "能力"));
  years.forEach(y => { const c = el("th", "", y.slice(2)); c.append(el("small", "", abil[y].pos)); hr.appendChild(c); });
  th.appendChild(hr);
  const names = [...new Set(years.slice().reverse().flatMap(y => abil[y].a.map(a => a[0])))];
  names.forEach(name => {
    const tr = el("tr"); tr.appendChild(el("td", "", name));
    years.forEach(y => { const a = abil[y].a.find(x => x[0] === name), td = el("td"); td.appendChild(el("b", a ? "g" + a[1] : "", a ? a[1] : "－")); tr.appendChild(td); });
    tb.appendChild(tr);
  });
  t.append(th, tb); w.appendChild(t); return w;
}
function metricTable(x) {      // 選んだシーズンの数字。指標・値・順位の3列(横に動かさずに読める)
  const t = el("table", "mt1"), tb = el("tbody");
  x.a.forEach(([name, g, ms]) => {
    const h = el("tr", "ab-row"), c = el("td"); c.colSpan = 3; c.append(el("span", "", name), el("b", "g" + g, g)); h.appendChild(c); tb.appendChild(h);
    ms.forEach(([label, v, rank]) => { const tr = el("tr"); tr.append(el("td", "lb", label), el("td", "v", v), el("td", "r", rank + "位")); tb.appendChild(tr); });
  });
  t.appendChild(tb); return t;
}
function metricCompare(abil) {      // 数字をシーズンで比べる。指標の名前は1行使い、下に年ごとの値を並べる
  const years = Object.keys(abil).sort(), t = el("table", "mtc"), th = el("thead"), hr = el("tr"), tb = el("tbody");
  years.forEach(y => hr.appendChild(el("th", "", y.slice(2)))); th.appendChild(hr);
  const order = [];
  years.slice().reverse().forEach(y => abil[y].a.forEach(([name, , ms]) => {
    let o = order.find(v => v.name === name); if (!o) order.push(o = { name, labels: [] });
    ms.forEach(m => { if (!o.labels.includes(m[0])) o.labels.push(m[0]); });
  }));
  const full = (cls, text) => { const tr = el("tr", cls), td = el("td", "", text); td.colSpan = years.length; tr.appendChild(td); tb.appendChild(tr); };
  order.forEach(o => {
    full("ab-row", o.name);
    o.labels.forEach(label => {
      full("lb", label);
      const tr = el("tr", "vals"); years.forEach(y => { const a = abil[y].a.find(v => v[0] === o.name), m = a && a[2].find(v => v[0] === label); tr.appendChild(el("td", "", m ? m[1] : "－")); }); tb.appendChild(tr);
    });
  });
  t.append(th, tb); return t;
}
function render(p) {
  const d = $("#detail"); d.textContent = "";
  if (!p) { d.appendChild(el("div", "empty", "当てはまる選手がいません。")); return; }
  const head = el("div", "head"), back = el("button", "btn", "‹ 一覧"); back.id = "back"; back.type = "button";
  back.onclick = () => { history.replaceState(null, "", location.pathname + location.search); document.body.classList.remove("open"); };
  const sub = el("div", "sub"); const a = age(p); sub.append(team(p.team), document.createTextNode(` ・ ${p.pos}${a ? ` ・ ${a}歳` : ""}`));
  head.append(back, el("h2", "", p.ja), sub); d.appendChild(head);
  const w = el("div", "wrapw"); d.appendChild(w);

  w.append(el("h3", "", "選手紹介"), el("p", "one", p.catch));
  if (!p.hand) w.appendChild(el("p", "note", "この選手の紹介は、数字から自動で作っています。"));
  const cols = el("div", "cols");
  const dl = el("dl", "basic");
  [["愛称", p.nick], ["生年月日", p.birth && (a && p.birth.includes("月") ? `${p.birth}(${a}歳)` : p.birth)], ["国籍", p.nat], ["出身", p.from], ["ポジション(先発)", p.positions.length ? p.positions.map(([n]) => n).join("、") : p.pos], ["身長", p.height], ["体重", p.weight], ["利き足", p.foot], [p.old ? "最後の所属" : "所属", `${p.team}(${p.lgJa || LGJA[p.league] || ""})`], ["背番号", p.number], ["育成", (p.youth || []).join(" → ")], ["英語表記", p.en === p.ja ? "" : p.en]].forEach(([k, v]) => { if (v) dl.append(el("dt", "", k), el("dd", "", v)); });
  cols.appendChild(box("basicbox" + (p.person.length ? "" : " wide"), "プロフィール", dl));
  const ulist = (items) => { const ul = el("ul"); items.forEach(x => ul.appendChild(el("li", "", x))); return ul; };
  if (p.person.length) cols.appendChild(box("", "人物", ulist(p.person)));
  const line = el("ul", "line"), years = [];
  p.history.forEach(([y, t]) => { const z = years.find(x => x[0] === y); z ? z[1].push(t) : years.push([y, [t]]); });
  years.forEach(([y, ts]) => { const li = el("li"), c = el("div"); ts.forEach(t => c.appendChild(rich(t))); li.append(el("b", "", y), c); line.appendChild(li); });
  if (p.history.length) { const hist = box("wide", "経歴", line, true); if (!WIDE.matches) cols.prepend(hist); else cols.appendChild(hist); }      // スマホは経歴を先に
  if (p.style && p.style.length) cols.appendChild(box("wide", "プレースタイル・評価", ulist(p.style)));
  cols.appendChild(box("wide", "年度別成績", seasonTable(p), !p.history.length));
  const titles = titleList(p); if (titles) cols.appendChild(box("wide", "個人タイトル", titles));
  w.appendChild(cols);
  if (p.wiki) {      // 抜き出した文章の出典
    const n = el("p", "note"), a = el("a", "", `Wikipedia「${p.wiki}」`);
    a.href = "https://ja.wikipedia.org/wiki/" + encodeURIComponent(p.wiki.replace(/ /g, "_")); a.target = "_blank"; a.rel = "noopener noreferrer";
    n.append("経歴・人物などの出典: ", a, "(CC BY-SA 4.0)をもとに抜粋"); w.appendChild(n);
  }

  w.append(el("h3", "", "選手特徴"));
  const keys = Object.keys(p.abil).sort().reverse(), area = el("div"), tx = el("ul", "tx");
  const vids = el("div"); if (p.videos && p.videos.length) { vids.append(el("h3", "", "関連動画"), videosBox(p)); }
  queueMicrotask(() => w.appendChild(vids));      // 能力の欄のあとに置く
  const picked = $("#year").value && seasonName(+$("#year").value);
  if (!keys.length) { w.appendChild(el("p", "tx", p.intro)); if (p.hand) w.appendChild(el("p", "note", "5大リーグでの出場時間がまだ少なく、能力ランクはありません。")); return; }
  const chips = el("div", "chips");
  keys.forEach(k => { const b = el("button", "", k); b.type = "button"; b.dataset.k = k; b.onclick = () => abilities(p, k, area, tx, chips); chips.appendChild(b); });
  if (keys.length > 1) { const b = el("button", "", "比較"); b.type = "button"; b.dataset.k = "cmp"; b.onclick = () => compare(p, area, tx, chips); chips.appendChild(b); }
  w.append(chips, tx, area);
  abilities(p, keys.includes(picked) ? picked : p.first, area, tx, chips);
}
function compare(p, area, tx, chips) {
  chips.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.k === "cmp"));
  const where = tx.previousElementSibling; if (where && where.className === "where") where.textContent = "";
  tx.textContent = ""; area.textContent = "";
  area.append(gradeTable(p.abil), el("p", "note", "ランクはそのシーズンの中で、年の下に書いたポジションの選手と比べた順位(S=上位5%、C=上位半分)。「－」はその年に判定していない能力。2026-27は序盤のため参考程度です。"));
  const d = box("wide", "数字の比較", metricCompare(p.abil)); d.style.cssText = "margin-top:10px;max-width:780px";
  d.appendChild(el("p", "note", "/90は90分あたりの回数。順位は各シーズンのボタンから見られます。")); area.appendChild(d);
}
function abilities(p, key, area, tx, chips) {      // 選んだシーズンの能力
  const x = p.abil[key];
  chips.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.k === key));
  tx.textContent = ""; x.intro.split("。").filter(Boolean).forEach(t => tx.appendChild(el("li", "", t.replace(/^一方、/, ""))));      // 紹介は1文ずつの箇条書き
  const where = chips.nextElementSibling === tx ? chips.parentNode.insertBefore(el("p", "where"), tx) : tx.previousElementSibling;
  where.textContent = "";
  where.append(team(x.club), el("span", "", x.lg), el("span", "vs", `${x.main}／${x.pos}${x.n}人と比較`));
  area.textContent = "";
  const ab = el("div", "abil");
  x.a.forEach(([name, g]) => { const c = el("div", "ab"); c.append(el("span", "an", name), el("span", "g g" + g, g), el("span", "am", say(name, g))); ab.appendChild(c); });
  area.append(ab, el("p", "note", `S=上位5%、C=上位半分${key === "2026-27" ? "。今季は序盤のため参考値" : ""}`));
  const dt = box("wide", `ランクのもとになった数字(${key})`, metricTable(x)); dt.style.cssText = "margin-top:10px;max-width:780px";
  dt.appendChild(el("p", "note", `順位は、${key}の5大リーグで${key === "2026-27" ? 270 : 900}分以上出た${x.pos}${x.n}人の中のもの。/90は90分あたりの回数。成功率は、挑戦回数が少ないと計算に入れません。`)); area.appendChild(dt);
}
function videosBox(p) {      // 公式チャンネルの動画。クリックで別タブのYouTubeを開く(ページ内には埋め込まない)
  const row = el("div", "vids");
  p.videos.forEach(([id, title, ch, date, note]) => {
    if (!/^[A-Za-z0-9_-]{11}$/.test(id)) return;
    const a = el("a", "vid"); a.href = `https://www.youtube.com/watch?v=${id}`; a.target = "_blank"; a.rel = "noopener noreferrer";
    const img = el("img"); img.src = `https://i.ytimg.com/vi/${id}/mqdefault.jpg`; img.alt = ""; img.loading = "lazy"; img.referrerPolicy = "no-referrer";
    a.append(img); if (note) a.appendChild(el("span", "nt", note));
    a.append(el("span", "tt", title), el("span", "ch", `${ch} ・ ${date}`)); row.appendChild(a);
  });
  return row;
}
async function detail(p) {
  const d = $("#detail");
  if (!p) { d.textContent = ""; d.appendChild(el("div", "empty", "当てはまる選手がいません。")); return; }
  const n = crc32(p.id) % SHARDS;
  try {
    shards[n] = shards[n] || fetch(`data/hub/d/${n}.json`, { cache: "no-cache" }).then(r => { if (!r.ok) throw 0; return r.json(); });
    const x = (await shards[n])[p.id];
    if (cur === p) render({ ...p, ...x, posJa: (x.abil[x.first] || {}).pos || POSJA[p.group] });
  } catch (e) { delete shards[n]; d.textContent = ""; d.appendChild(el("div", "empty", "読み込めませんでした。もう一度選んでください。")); }
}
function filtered() {
  const q = $("#q").value.trim().toLowerCase(), pos = $("#pos").value, lg = $("#lg").value, tm = $("#team").value, yr = $("#year").value;
  const get = SORTS.find(s => s[0] === $("#sort").value)[2], m = yr && yearData[yr];
  const rows = !yr ? DATA.players : !m ? [] : DATA.players.filter(p => m[p.id]).map(p => {
    const [tm_, league, group, rating, goals, assists, pos_] = m[p.id];      // そのシーズンのクラブと数字に差し替える
    return { ...p, team: tm_, league, group, rating, goals, assists, pos: pos_, old: false };
  });
  return rows.filter(p => (!q || `${p.ja} ${p.en} ${p.team}`.toLowerCase().includes(q)) && (!who || p.jp) && (!pos || posKind(p.pos) === pos) && (!lg || p.league === lg) && (!tm || p.team === tm))
    .map(p => [p, get(p)]).sort((a, b) => a[1] == null ? (b[1] == null ? 0 : 1) : b[1] == null ? -1 : b[1] - a[1]);
}
function list(keep) {
  if (keep !== true) { show = 100; $("#list").scrollTop = 0; }
  let [sortKey, , , fmt, label] = SORTS.find(s => s[0] === $("#sort").value);
  if ($("#year").value && sortKey !== "age") label = { rating: "評価点", goals: "得点", assists: "アシスト" }[sortKey];
  curList = filtered();
  const L = $("#list"), top = L.scrollTop; L.textContent = "";
  curList.slice(0, show).forEach(([p, v], i) => {
    const b = el("button", "item" + (cur && cur.id === p.id ? " on" : "")); b.type = "button"; b.dataset.id = p.id; b.style.setProperty("--tc", color(p.team));
    const who_ = el("span", "iwho"), im = el("span", "im"), ik = el("span", "ik");
    im.append(team(p.team), document.createTextNode(" ・ " + p.pos + (p.old ? ` ・ ${p.last}-${(p.last + 1) % 100}まで` : ""))); who_.append(el("span", "in", p.ja), im);
    ik.append(el("b", "", v == null ? "—" : fmt(v)), el("span", "", label));
    b.append(el("span", "ino", i + 1), who_, ik);
    b.onclick = () => { location.hash === "#" + p.id ? route() : location.replace("#" + p.id); };      // 戻るボタンの履歴を増やさない
    L.appendChild(b);
  });
  if (curList.length > show) { const m = el("button", "btn more", "もっと見る"); m.type = "button"; m.onclick = () => { show += 200; list(true); }; L.appendChild(m); }
  if (!curList.length) L.appendChild(el("div", "empty", "当てはまる選手がいません。"));
  if (keep === true) L.scrollTop = top;
  $("#count").textContent = `${curList.length}人`;
}
function route() {
  const p = DATA.players.find(x => x.id === decodeURIComponent(location.hash.slice(1)));
  document.body.classList.toggle("open", !!p);
  cur = p || DATA.players.find(x => x.id === ((curList[0] || [])[0] || {}).id) || DATA.players[0];
  detail(cur); $("#pane").scrollTop = 0;
  document.querySelectorAll(".item").forEach(b => b.classList.toggle("on", b.dataset.id === cur.id));
}
const CRC = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
const crc32 = (s) => { let c = 0xffffffff; for (let i = 0; i < s.length; i++) c = CRC[(c ^ s.charCodeAt(i)) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };      // idはASCIIだけ
fetch("data/hub/players.json", { cache: "no-cache" }).then(r => { if (!r.ok) throw 0; return r.json(); }).then(d => {
  const Y = +d.asof.slice(0, 4) - (+d.asof.slice(5, 7) < 7 ? 1 : 0);
  DATA = { asof: d.asof, players: d.players.map(([id, ja, en, tm, league, group, jp, rating, goals, assists, born, lastY, hand, pos]) =>
    ({ id, ja, en, team: tm, league, group, pos, jp, rating, goals, assists, born, last: lastY, hand, old: lastY < Y })) };
  const opt = (sel, prefix, pairs) => pairs.forEach(([v, t]) => { const o = el("option", "", prefix + t); o.value = v; $(sel).appendChild(o); });
  opt("#pos", "", POSITIONS.map(x => [x, x]));
  opt("#lg", "", [["Premier", "プレミア"], ["LaLiga", "ラ・リーガ"], ["Bundesliga", "ブンデス"], ["SerieA", "セリエA"], ["Ligue1", "リーグ・アン"], ["J1", "J1"], ["other", "そのほか"]]);
  opt("#team", "", [...new Set(DATA.players.filter(p => !p.old).map(p => p.team))].sort((a, b) => a.localeCompare(b, "ja")).map(t => [t, t]));
  opt("#sort", "並び: ", SORTS.map(s => [s[0], s[1]]));
  // J1は評価点がないので、選んだら並びを今季の得点にする(戻したら元に戻す)
  $("#lg").addEventListener("input", () => { const j = $("#lg").value === "J1", o = $("#sort"); if (j && o.value === "rating") o.value = "goals"; else if (!j && o.value === "goals" && o.dataset.auto) o.value = "rating"; o.dataset.auto = j ? "1" : ""; });
  ["#q", "#pos", "#lg", "#team", "#sort"].forEach(s => $(s).addEventListener("input", list));
  opt("#year", "シーズン: ", SEASONS.map(y => [y, seasonName(y)]));
  $("#year").addEventListener("change", async () => {
    const y = $("#year").value, names = { rating: "評価点", goals: "得点", assists: "アシスト" };
    [...$("#sort").options].forEach(o => { const s = SORTS.find(x => x[0] === o.value); o.textContent = "並び: " + (y && names[o.value] || s[1]); });
    if (y && !yearData[y]) {
      try { const r = await fetch(`data/hub/y/${y}.json`, { cache: "no-cache" }); if (!r.ok) throw 0; yearData[y] = await r.json(); }
      catch (e) { $("#count").textContent = "読み込めませんでした。もう一度選んでください。"; $("#year").value = ""; return; }
    }
    // クラブの候補を、そのシーズンのものに入れ替える
    const keep = $("#team").value, teams = [...new Set(y ? Object.values(yearData[y]).map(v => v[0]) : DATA.players.filter(p => !p.old).map(p => p.team))].sort((a, b) => a.localeCompare(b, "ja"));
    $("#team").length = 1; opt("#team", "", teams.map(t => [t, t])); $("#team").value = teams.includes(keep) ? keep : "";
    list(); detail(cur);
  });
  $("#who").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; who = b.dataset.v;
    $("#who").querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); list(); });
  $("#ftog").onclick = () => $("#ftog").setAttribute("aria-expanded", document.body.classList.toggle("fopen"));
  WIDE.addEventListener("change", () => detail(cur));
  addEventListener("hashchange", route);
  list(); route();
}).catch(() => { $("#list").textContent = "読み込めませんでした。ページを再読み込みしてください。"; });
