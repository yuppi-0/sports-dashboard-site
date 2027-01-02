"use strict";
try { if (window.top !== window) document.documentElement.classList.add("emb"); } catch (e) { document.documentElement.classList.add("emb"); }
const $ = (s) => document.querySelector(s);
const VID = /^[A-Za-z0-9_-]{11}$/;
const fmtDur = (x) => x ? `${Math.floor(x / 60)}:${String(x % 60).padStart(2, "0")}` : "";
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
// 列: [キー, 見出し, 小数桁, 合計できるか(sum)]
const COLS = {
  pitcher: [["g", "登板", 0, 1], ["w", "勝", 0, 1], ["l", "敗", 0, 1], ["s", "S", 0, 1], ["hld", "H", 0, 1], ["ip", "投球回", 1, 1], ["era", "防御率", 2], ["kbb", "K-BB%", 1], ["k", "K%", 1], ["bb", "BB%", 1], ["so", "奪三振", 0, 1], ["bbn", "与四球", 0, 1], ["cg", "完投", 0, 1], ["sho", "完封", 0, 1], ["war", "WAR", 1, 1]],
  batter: [["g", "試合", 0, 1], ["pa", "打席", 0, 1], ["h", "安打", 0, 1], ["d2", "二塁打", 0, 1], ["d3", "三塁打", 0, 1], ["avg", "打率", 3], ["obp", "出塁率", 3], ["slg", "長打率", 3], ["ops", "OPS", 3], ["hr", "本塁打", 0, 1], ["rbi", "打点", 0, 1], ["sb", "盗塁", 0, 1], ["so", "三振", 0, 1], ["bbn", "四球", 0, 1], ["k", "K%", 1], ["bb", "BB%", 1], ["war", "WAR", 1, 1]],
};
let have = new Set();     // 読み込んだデータに、1件でも値がある項目
const colsNow = () => COLS[st.kind].filter(c => have.has(c[0]) && !(c[0] === "war" && st.lg === "npb"));
const ACT = { pitcher: 30, batter: 100 };    // 「活躍した年」の目安: 投球回30以上 / 100打席以上
const WEIGHT = { pitcher: "ip", batter: "pa" };
const LOW_BETTER = { pitcher: new Set(["era", "bb", "bbn"]), batter: new Set(["k", "so"]) };     // 小さいほど良い項目（投手と野手で別）
const lowBetter = (k) => LOW_BETTER[st.kind].has(k);
const SUMMARY = { pitcher: ["ip", "era", "k", "bb", "kbb"], batter: ["avg", "hr", "rbi", "ops", "sb"] };
const MINI = { pitcher: ["g", "w", "l", "ip", "era", "kbb", "k", "bb"], batter: ["g", "pa", "avg", "hr", "rbi", "ops"] };
const SHORT = { pitcher: ["ip", "era"], batter: ["avg", "hr"] };
const SUMX = { pitcher: ["ip", "era", "w", "l", "s", "kbb"], batter: ["pa", "avg", "hr", "rbi", "ops"] };     // 小さいほど良い項目は、最初のタップで昇順
const st = { lg: "npb", kind: "pitcher", year: "all", team: "", fa: "", ch: "", minw: 10, q: "", key: "ip", dir: -1, show: 50, vs: "new" };
const cache = {};
const VERQ = ((document.currentScript || {}).src || "").split("v=")[1] || "";
let players = [];

const fmt = (v, d) => v == null ? "—" : (d === 0 ? String(Math.round(v)) : (d === 3 && Math.abs(v) < 1 ? Number(v).toFixed(3).replace(/^(-?)0\./, "$1.") : Number(v).toFixed(d)));     // 打率などは「.280」の書き方
const niceName = (n) => /^[\x00-\x7F\u00C0-\u024F\s.'-]+$/.test(n) && n === n.toLowerCase() ? n.replace(/(^|[\s-])(mc|mac(?=[a-z]{4}))?([a-z\u00E0-\u00FF])/g, (m, a, mc, c) => a + (mc ? mc[0].toUpperCase() + mc.slice(1) + c.toUpperCase() : c.toUpperCase())) : n;     // MLBの英字名が小文字だけのときに、頭文字を大文字にして表示
const yearsText = (p) => { const y = p.seasons.map(s => s.y); return y[0] === y[y.length - 1] ? `${y[0]}` : `${y[0]}–${y[y.length - 1]}(${y.length}年)`; };

function summarize(p, kind) {        // 全期間の通算（合計 or 加重平均）
  const w = WEIGHT[kind], out = {};
  COLS[kind].forEach(([k, , , sum]) => {
    const rows = p.seasons.filter(s => s[k] != null);
    if (!rows.length) return;
    if (sum) { if (rows.length === p.seasons.length) out[k] = rows.reduce((a, s) => a + s[k], 0); return; }
    const ws = rows.reduce((a, s) => a + (s[w] || 0), 0);
    out[k] = ws > 0 ? rows.reduce((a, s) => a + s[k] * (s[w] || 0), 0) / ws : null;
  });
  return out;
}
function view(p) {                   // いまの在籍年フィルタでの、一覧に出す数字
  if (st.year === "all") return summarize(p, st.kind);
  return p.seasons.find(s => String(s.y) === st.year) || null;
}
const W = () => WEIGHT[st.kind];
const qualifies = (s) => (s[W()] || 0) >= ACT[st.kind];
const firstActive = (p) => p.seasons.find(qualifies) || null;
function careerHigh(p) {          // 並べ替え中の項目が最も良かった年（活躍年の条件を満たす年のみ）
  const k = st.key, c = p.seasons.filter(s => qualifies(s) && s[k] != null);
  if (!c.length) return null;
  return c.reduce((b, s) => (lowBetter(k) ? s[k] < b[k] : s[k] > b[k]) ? s : b);
}
function labelsOf(p) {      // 年ごとの特記: 初活躍 / キャリアハイ / ブレイク / プチブレイク
  const out = {}, add = (y, t) => (out[y] = out[y] || []).push(t), fa = firstActive(p), ch = careerHigh(p), ss = p.seasons, pit = st.kind === "pitcher";
  if (fa) add(fa.y, "初活躍"); if (ch) add(ch.y, "キャリアハイ");
  ss.forEach((s, i) => {
    const pv = ss[i - 1]; if (!pv || s.y - pv.y > 2 || !qualifies(pv)) return;
    let big = false, small = false;
    if (pit) { if ((s.ip || 0) < 50 || s.era == null || pv.era == null) return; const de = pv.era - s.era, dk = (s.kbb != null && pv.kbb != null) ? s.kbb - pv.kbb : 0; big = de >= 1 || dk >= 5; small = de >= 0.5 || dk >= 3; }
    else { if ((s.pa || 0) < 200 || s.ops == null || pv.ops == null) return; const d = s.ops - pv.ops; big = d >= 0.1; small = d >= 0.05; }
    if (big) add(s.y, "ブレイク"); if (small) add(s.y, "プチブレイク");
  });
  return out;
}
// ---- 概要文: 同じ年の選手と比べて、強み・課題を自動で言葉にする（数値は出さない） ----
// [キー, 小さいほど良いか, 強みの言い方, 課題の言い方, タイプ名]
const TRAITS = {
  pitcher: [["kbb", 0, "奪三振と制球のバランスが良い", "", "奪三振型"], ["k", 0, "三振を奪う力が高い", "奪三振は控えめ", "奪三振型"], ["bb", 1, "四球が少なく、制球が安定している", "四球が多く、制球が課題", "制球型"], ["era", 1, "失点をよく抑えている", "失点の多さが課題", "安定型"], ["gb", 0, "ゴロが多く、長打を浴びにくい", "ゴロが少なく、フライ方向の長打に注意が必要", "ゴロ型"], ["sw", 0, "空振りを取れる球を持つ", "", "空振り型"], ["ip", 0, "多くのイニングを投げ切る", "", "イニングイーター"]],
  batter: [["ops", 0, "出塁と長打の両面で貢献している", "出塁・長打とも控えめ", "好打者"], ["hr", 0, "長打力があり、本塁打が多い", "", "長距離砲"], ["avg", 0, "ヒットをよく打つ", "打率は控えめ", "巧打者"], ["bb", 0, "四球を選べる選球眼がある", "", "出塁型"], ["k", 1, "三振が少なく、粘り強い", "三振が多めで課題", "巧打者"], ["sb", 0, "足でも稼げる", "", "俊足"]],
};
const roleOf = (s) => s.r || (s.g ? (s.ip / s.g >= 3 ? "先発" : "中継ぎ") : "");     // 役割が空のときは、1登板あたりの投球回で判定
function mergeTwins(list) {      // 元データで同じ選手が2件に分かれている場合（片方だけ登板数なし）を、読み込み時に1件にまとめる
  const maxY = Math.max(...list.map(p => latest(p).y)), W0 = WEIGHT[st.kind], V = st.kind === "pitcher" ? "era" : "avg", groups = {};
  list.forEach(p => { const s = latest(p); if (s.y === maxY && s[W0] != null && s[V] != null) (groups[`${s.t}|${s[W0]}|${s[V]}`] = groups[`${s.t}|${s[W0]}|${s[V]}`] || []).push(p); });
  const drop = new Set();
  Object.values(groups).forEach(g => {
    if (g.length !== 2) return;
    let src = g.find(p => latest(p).g == null), dst = g.find(p => latest(p).g != null);
    if ((!src || !dst) && (latest(g[0])[W0] || 0) >= 30) { dst = g[0].seasons.length >= g[1].seasons.length ? g[0] : g[1]; src = dst === g[0] ? g[1] : g[0]; }      // 30回/30打席以上で成績が完全に同じなら、表記ゆれの同一選手
    if (!src || !dst) return;
    const a = latest(src), b = latest(dst);
    Object.keys(a).forEach(k => { if (b[k] == null) b[k] = a[k]; });
    ["ai", "bd", "tg", "vm", "wp"].forEach(k => { if (src[k] && !dst[k]) dst[k] = src[k]; });
    if (/^[A-Za-z]/.test(dst.name) && !/^[A-Za-z]/.test(src.name)) dst.name = src.name;
    dst.alt = src.id; drop.add(src);
  });
  return drop.size ? list.filter(p => !drop.has(p)) : list;
}
const peerCache = {};
function peerSet(sea) {      // 同じ年・同じ役割で、一定以上出場した選手の値の一覧
  const role = st.kind === "pitcher" ? roleOf(sea) : "", key = `${st.lg}_${st.kind}_${sea.y}_${role}`;
  if (peerCache[key]) return peerCache[key];
  const out = {};
  players.forEach(p => { const s = p.seasons.find(x => x.y === sea.y); if (!s || !qualifies(s) || (st.kind === "pitcher" && roleOf(s) !== role)) return;
    if (st.kind === "pitcher" ? (s.ip || 0) < (role === "先発" ? 60 : 20) : (s.pa || 0) < 200) return; TRAITS[st.kind].forEach(([k]) => { if (s[k] != null) (out[k] = out[k] || []).push(s[k]); }); });
  return (peerCache[key] = out);
}
const pit0 = () => st.kind === "pitcher";
const LBL = { kbb: "K-BB%", k: "K%", bb: "BB%", era: "防御率", gb: "ゴロ率", sw: "空振り率", ip: "投球回", ops: "OPS", hr: "本塁打", avg: "打率", sb: "盗塁" };
const NM = { kbb: "奪三振と制球のバランス", k: st => st.kind === "pitcher" ? "奪三振力" : "三振の少なさ", bb: st => st.kind === "pitcher" ? "制球" : "選球眼", era: "失点の少なさ", gb: "ゴロの多さ", sw: "空振りを取る力", ip: "投球回の多さ", ops: "打撃の総合力", hr: "長打力", avg: "打率", sb: "走力" };
const DIG = { kbb: 1, k: 1, bb: 1, era: 2, gb: 1, sw: 1, ip: 1, ops: 3, hr: 0, avg: 3, sb: 0 };
const enough = (s) => !!s && (s[W()] || 0) >= (st.kind === "pitcher" ? 10 : 30);      // 文章を作る最低ライン(一覧の下限と同じ)
function analysis(sea) {      // 同じ年・同じ役割で一定以上出場した選手と比べて、強み(上位2割)と課題(下位2割)を出す
  const out = { strong: [], weak: [], mid: [] }; if (!enough(sea)) return out;
  const peers = peerSet(sea);
  TRAITS[st.kind].forEach(([k, low, hi, lo, ty]) => {
    const arr = peers[k], v = sea[k]; if (!arr || arr.length < 30 || v == null) return;
    if (k === "ip" && roleOf(sea) !== "先発") return;
    const better = arr.filter(x => low ? x > v : x < v).length / arr.length;
    if (better >= 0.8) out.strong.push({ k, hi, ty, r: better, v }); else if (lo && better <= 0.2) out.weak.push({ k, lo, r: better, v }); else if (better >= 0.6) out.mid.push({ k, r: better, v });
  });
  out.strong.sort((x, y) => y.r - x.r); out.weak.sort((x, y) => x.r - y.r); out.mid.sort((x, y) => y.r - x.r);
  out.strong = out.strong.filter(x => !(x.k === "k" && out.strong.some(y => y.k === "kbb")));
  return out;
}
const leaderCache = {};
function leaders(sea) {       // 同じ年・同じチームの中で、先発の投球回・セーブ・本塁打・OPS・盗塁が最も多い選手
  const key = `${st.lg}_${st.kind}_${sea.y}_${sea.t}`; if (leaderCache[key]) return leaderCache[key];
  const L = {}, pit = st.kind === "pitcher", npb = st.lg === "npb";
  const best = (k, f) => { let b = null; players.forEach(p => { const s = p.seasons.find(x => x.y === sea.y && x.t === sea.t); if (!s || s[k] == null || (f && !f(s))) return; if (!b || s[k] > b.v) b = { id: p.id, v: s[k] }; }); return b; };
  if (pit) { L.ace = best("ip", s => roleOf(s) === "先発" && s.ip >= (npb ? 100 : 120)); L.closer = best("s", s => s.s >= (npb ? 10 : 15)); }
  else { L.slug = best("hr", s => (s.pa || 0) >= 300 && s.hr >= (npb ? 20 : 25)); L.core = best("ops", s => (s.pa || 0) >= 350); L.speed = best("sb", s => s.sb >= (npb ? 20 : 25)); }
  return (leaderCache[key] = L);
}
const POS2 = { "捕": "捕手", "一": "一塁手", "二": "二塁手", "三": "三塁手", "遊": "遊撃手", "左": "左翼手", "中": "中堅手", "右": "右翼手", "指": "指名打者", "打": "代打要員", "走": "代走要員" };
const posRole = (s) => String(s || "").replace(/[捕一二三遊左中右指打走]/g, c => POS2[c] + "・").replace(/・$/, "");
const FLBL = { pitcher: { kbb: "投球パターン", k: "投球パターン", bb: "投球パターン", era: "結果", gb: "打たせ方", sw: "決め球", ip: "スタミナ" }, batter: { ops: "打撃", hr: "打撃", avg: "打撃", bb: "選球眼", k: "選球眼", sb: "走塁" } };
const roleWord = (p, sea) => roleOf(sea) === "先発" ? "先発" : ((sea.s || 0) >= 10 ? "抑え" : "中継ぎ");
function usableWeak(p, A) {       // AIの特徴名と食い違う課題は出さない。OPSと打率の課題は、OPSだけにする
  const t = (p.ai && p.ai.tag) || "";
  return A.weak.filter(x => !(x.k === "bb" && /制球|四球|コントロール/.test(t)) && !(x.k === "k" && /三振|空振/.test(t)) && !(x.k === "era" && /安定|堅実|抑え/.test(t)) && !(x.k === "avg" && A.weak.some(y => y.k === "ops")));
}
function headline(p, sea) {      // 閉じた状態の見出し: 「チームのエース・最速158kmの速球派」など。AIの特徴名は、概要文の側に出す
  const pit = st.kind === "pitcher";
  const base = !sea ? "" : (pit ? roleWord(p, sea) : (st.lg === "npb" && sea.pos ? posName(sea.pos) : "野手"));
  const A = analysis(sea), L = enough(sea) ? leaders(sea) : {}, parts = [], ty = A.strong.length ? A.strong[0].ty : "", tg = (p.tg || []).filter(x => x !== "オーバースロー"), has = (s) => parts.some(x => x.includes(s));
  if (pit) {
    parts.push(L.ace && L.ace.id === p.id ? "チームのエース" : L.closer && L.closer.id === p.id ? "チームの守護神" : base);
    if (p.vm && p.vm >= 155) parts.push(`最速${p.vm}kmの速球派`);
    tg.slice(0, 2).forEach(x => { if (!has(x)) parts.push(x); });
    if (tg.length < 2 && ty && !has(ty) && !(p.ai && p.ai.tag)) parts.push(ty);
  } else {
    const role = L.slug && L.slug.id === p.id ? "チームの主砲" : L.core && L.core.id === p.id ? "打線の中心" : L.speed && L.speed.id === p.id ? "チーム随一の俊足" : "";
    if (role) parts.push(role); if (base && base !== "野手") parts.push(base);
    const ds = tg.filter(x => !has(x)); ds.slice(0, 2).forEach(x => parts.push(x));
    if (!ds.length && ty && !has(ty) && !(role === "チームの主砲" && ty === "長距離砲")) parts.push(ty);
    if (!parts.length) parts.push("野手");
  }
  return { text: parts.join("・"), dim: !enough(sea) };
}
function autoOv(p, sea) {      // 成績から自動で作る概要文(数値は出さない)
  const pit = st.kind === "pitcher", tag = p.ai && p.ai.tag ? p.ai.tag + "。" : "", tg = (p.tg || []).filter(x => x !== "オーバースロー"), out = [];
  const A = analysis(sea), W = usableWeak(p, A), small = !!sea && !qualifies(sea);
  if (tag) out.push(tag);
  else if (pit) { const f = tg.find(x => /スロー|クォーター/.test(x)), s = tg.find(x => /派|型/.test(x)), R = sea ? roleWord(p, sea) : "投手"; if (f || s) out.push(`${f ? f + "から投げる" : ""}${s ? s + "の" : (f ? "" : "")}${R}。`); }
  else { const role = st.lg === "npb" && sea && sea.pos ? posRole(sea.pos) : "野手", d = tg.slice(0, 2).join("・"); if (d) out.push(`${d}の${role}。`); }
  if (!enough(sea)) { out.push(out.length ? "出場が少なく、成績面の傾向はまだ判断できません。" : "出場が少なく、傾向はまだ判断できません。"); return out.join(""); }
  const S = A.strong.slice(0, 2).map(x => x.hi);
  if (S.length) { out.push(S.join("。") + "。"); if (W.length && !tag) out.push(`ただし、${W[0].lo}。`); }
  else if (W.length && !tag) out.push(`目立った強みは少なく、${W[0].lo}。`);
  else if (A.mid.length) out.push(pit ? "大きな弱点がなく、バランスの取れた投球。" : "大きな弱点がなく、バランスの取れた打撃。");
  else out.push("目立った強みも弱点も少なく、平均的な内容。");
  if (small) out.push("出場が少なく、参考程度の傾向。");
  return out.join("");
}
function featList(p, sea) {      // カードを開いたときの特徴: [[ラベル, 文, 出典]]。数値・順位は出さない
  const out = [], pit = st.kind === "pitcher";
  if (!pit && st.lg === "npb" && sea && sea.pos) out.push(["守備位置", /^[打走]+$/.test(sea.pos) ? "代打・代走での出場が中心" : posName(sea.pos), ""]);
  if (p.vm) out.push(["球速", `最速${p.vm}km/h`, "Wikipedia"]);
  const tw = (p.tg || []).filter(x => x !== "オーバースロー"); if (tw.length) out.push([pit ? "投球の特徴" : "プレーの特徴", tw.join("、"), "Wikipedia"]);
  if (p.ai && p.ai.f && p.ai.f.length && sea && sea.y === 2026) { p.ai.f.forEach(([l, t, src]) => out.push([l, t, src || "AI"])); return out; }
  if (enough(sea)) {
    const A = analysis(sea), W = usableWeak(p, A), by = {};
    A.strong.slice(0, 3).forEach(x => { const l = FLBL[st.kind][x.k] || "特徴"; (by[l] = by[l] || []).push(x.hi); });
    Object.entries(by).forEach(([l, ts]) => out.push([l, ts.join("。") + "。", "成績から"]));
    if (!A.strong.length) A.mid.slice(0, 2).forEach(x => { const n = typeof NM[x.k] === "function" ? NM[x.k](st) : NM[x.k]; out.push([FLBL[st.kind][x.k] || "特徴", `${n}は平均より上。`, "成績から"]); });
    if (W.length) out.push(["課題", W[0].lo + "。", "成績から"]);
    if (!qualifies(sea)) out.push(["補足", "出場が少なく、参考程度の傾向です。", ""]);
  } else out.push(["補足", "出場が少なく、傾向はまだ判断できません。", ""]);
  return out;
}
// ---- 詳細データ(投手のシーズン成績・球種別成績)。URLに ?data=0 を付けて開くと、この端末では隠れる。?data=1 で戻る ----
const DATA_ON = (() => { try { const q = new URLSearchParams(location.search).get("data"); if (q === "0") localStorage.setItem("hubData", "0"); if (q === "1") localStorage.removeItem("hubData"); return localStorage.getItem("hubData") !== "0"; } catch (e) { return !/[?&]data=0/.test(location.search); } })();
const numCache = {};
async function loadNumeric(year, ids) {      // 投手カードと同じ、球種別のデータ(選手ごと)
  const dir = st.lg === "npb" ? `data/プロ野球/${year}年/1軍/レギュラーシーズン` : `data/MLB/${year}年/公式戦`;
  for (const id of ids) {
    const url = encodeURI(`${dir}/pitcher_cards_numeric/${id}.json.gz`);
    if (!(url in numCache)) numCache[url] = fetch(url + "?v=" + VERQ).then(async r => { if (!r.ok) return null; return JSON.parse(await new Response(r.body.pipeThrough(new DecompressionStream("gzip"))).text()); }).catch(() => null);
    const d = await numCache[url]; if (d) return d;
  }
  return null;
}
const tierOf = (rk) => { if (!rk || rk.rank == null || !rk.total) return ""; const q = rk.rank / rk.total; return q <= .15 ? "top15" : q <= .3 ? "top30" : q <= .4 ? "top40" : q <= .6 ? "" : q <= .7 ? "bot60" : q <= .85 ? "bot70" : "bot85"; };
function fitPitch(host) {      // 欄に収まらない幅のときだけ、表全体を少し縮める
  const sc = host.querySelector(".pmix-scroll"), t = sc && sc.querySelector("table"); if (!t || !WIDE) return;
  t.style.zoom = ""; if (sc.scrollWidth > sc.clientWidth + 1) t.style.zoom = Math.max(.75, sc.clientWidth / sc.scrollWidth * .995);
}
function dataArea(p) {
  const area = el("div", "ndata"); area.appendChild(el("div", "none", "詳細データを読み込み中…"));
  const ids = [...new Set([p.id, p.alt, p.name.trim().replace(/[\s\u3000]+/g, "_")].filter(Boolean))];
  const years = p.seasons.map(s => s.y).sort((a, b) => b - a).slice(0, 2);
  (async () => {
    let y, d; for (y of years) { d = await loadNumeric(y, ids); if (d) break; }
    area.textContent = ""; if (!d) { area.className = ""; return; }
    const host = el("div", "pcs"); area.appendChild(host);
    window.PitchSection.render(host, d, st.lg, undefined);
    fitPitch(host); host.addEventListener("click", () => setTimeout(() => fitPitch(host), 0));
  })();
  return area;
}
const featData = {};
async function loadFeat() {      // 球種別・打席の記録から作った「選手特徴」。カードを開いた時に読み込む
  const f = `feat_${st.lg}_${st.kind}`;
  if (!featData[f]) { try { const r = await fetch(`data/hub/${f}.json?v=` + VERQ); featData[f] = r.ok ? await r.json() : {}; } catch (e) { featData[f] = {}; } }
  return featData[f];
}
function featSections(secs) {      // [[見出し, [文, ...] または [[球種, [文, ...]], ...]]]
  const box = el("div", "feat");
  box.appendChild(el("h3", "b", "選手特徴"));
  const grid = el("div", "fgrid");
  secs.forEach(([name, items]) => {
    const s = el("section", "fsec" + (Array.isArray(items[0]) ? " wide" : "")), u = el("ul");
    s.appendChild(el("h4", null, name));
    items.forEach(it => {
      const li = el("li");
      if (Array.isArray(it)) { li.appendChild(el("b", "fl", it[0])); const sub = el("ul"); it[1].forEach(t => sub.appendChild(el("li", null, t))); li.appendChild(sub); }
      else li.textContent = it;
      u.appendChild(li);
    });
    s.appendChild(u); grid.appendChild(s);
  });
  box.appendChild(grid);
  box.appendChild(el("div", "note", "※ 2026年の記録から自動で作成"));
  return box;
}
const profiles = {};
async function loadProfiles(year = 2026) {      // MLBは年ごとのファイル(2026年だけ名前に年が付かない)      // ひと目でわかる紹介(投手)。カードを開いた時に読み込む
  const f = `profile_${st.lg}_${st.kind}` + (year === 2026 ? "" : `_${year}`);
  if (!profiles[f]) { try { const r = await fetch(`data/hub/${f}.json?v=` + VERQ); profiles[f] = r.ok ? await r.json() : {}; } catch (e) { profiles[f] = {}; } }
  return profiles[f];
}
const GRADE_COLS = ["空振り", "カウント", "ゴロ"];
function pitchNote(gs) {      // 球種の3つのランクを一言で
  const up = gs.map(v => "SAB".includes(v)), low = gs.map(v => "EFG".includes(v)), n = up.filter(Boolean).length;
  if (n === 3) return "空振りもカウントもゴロも取れる";
  if (n === 2) return !up[2] ? "空振りもカウントも取れる" : !up[1] ? "空振りもゴロも取れる" : "カウントが取れて、ゴロも打たせる";
  const bad = ["空振りは少ない", "ボールになりやすい", "打球は上がりやすい"].filter((t, i) => low[i]);
  if (n === 1) { const i = up.indexOf(true); return ["空振りを取る球", "カウントを取る球", "ゴロを打たせる球"][i] + (bad.length ? `。${bad[0]}` : ""); }
  return bad.length ? bad.slice(0, 2).join("。") : "どれも平均的";
}
function gradeGrid(list) {      // 球種ごとのランク(G〜S)の表。投球割合の多い順
  const g = el("div", "grades"), t = el("table", "gt"), hr = el("tr");
  [["球種", ""], ["投球割合", ""], [GRADE_COLS[0], "gv"], [GRADE_COLS[1], "gv"], [GRADE_COLS[2], "gv"], ["ひとこと", "gsay"]].forEach(([h, c]) => hr.appendChild(el("th", c, h)));
  const th = el("thead"); th.appendChild(hr); t.appendChild(th);
  list.slice().sort((a, b) => b[1] - a[1]).forEach(([name, pct, gs]) => {
    const tb = el("tbody"), r = el("tr"), say = pitchNote(gs); r.appendChild(el("td", "gn1", name));
    const pc = el("td", "gp"), bar = el("span", "gbar"), fill = el("i"); fill.style.width = `${Math.min(pct * 2, 100)}%`; bar.appendChild(fill); pc.appendChild(bar); pc.appendChild(document.createTextNode(`${pct}%`)); r.appendChild(pc);
    gs.forEach(v => { const td = el("td", "gv"); td.appendChild(el("b", "g g" + (v === "-" ? "n" : v), v)); r.appendChild(td); });
    r.appendChild(el("td", "gsay", say)); tb.appendChild(r);
    const r2 = el("tr", "gsub"), td = el("td", null, say); td.colSpan = 5; r2.appendChild(td); tb.appendChild(r2);      // スマホは、ひとことを下の段に出す
    t.appendChild(tb);
  });
  g.appendChild(t);
  return g;
}
// 能力の組み合わせごとのタイプ(上から順に、当てはまる最初のものを使う)
const PIT_TYPE = [
  [["球の速さ", "奪三振"], "剛速球で三振の山を築く本格派"], [["球の速さ", "制球"], "速いうえに四球も出さない、完成度の高い本格派"], [["球の速さ", "ゴロ"], "力のある球でゴロの山を作る剛腕"],
  [["制球", "奪三振"], "四球を出さずに三振を奪う、打者泣かせ"], [["奪三振", "ゴロ"], "三振もゴロも自在に取れる、打者泣かせ"], [["制球", "ゴロ"], "ストライク先行でゴロを打たせる、テンポのいい投球"],
  [["制球", "安定感"], "四球で崩れない、計算の立つ実力派"], [["奪三振", "安定感"], "ピンチは三振で切り抜ける安定株"], [["ゴロ", "安定感"], "打たせて取って、きっちり試合を作る"],
  [["球の速さ"], "力で押し込む速球派"], [["奪三振"], "三振で流れを変えるドクターK"], [["制球"], "四球で自滅しない、テンポのいい投手"], [["ゴロ"], "打たせて取るゴロの職人"], [["安定感"], "大崩れしない、頼れる投手"],
];
const BAT_TYPE = [
  [["長打力", "ミート"], "当てるのもうまい、穴の少ないスラッガー"], [["長打力", "選球眼"], "一発があって四球も選べる、相手が嫌がる強打者"], [["長打力", "走塁"], "飛ばせて走れる、スケールの大きい打者"],
  [["長打力", "盗塁"], "飛ばせて走れる、スケールの大きい打者"], [["ミート", "選球眼"], "粘って出塁する、しぶとい打者"], [["ミート", "走塁"], "バットに当てて足でかき回すタイプ"], [["ミート", "盗塁"], "バットに当てて足でかき回すタイプ"],
  [["走塁", "守備力"], "足と守りで勝負するスペシャリスト"], [["長打力"], "当たれば飛ぶ、一発が魅力の打者"], [["ミート"], "バットに当てる技術が光る巧打者"], [["選球眼"], "ボール球を振らない、目のいい打者"],
  [["守備力"], "守りで魅せる名手"], [["走塁"], "次の塁を狙う走塁巧者"], [["盗塁"], "足で相手を揺さぶる走り屋"],
];
// 弱いところの言い方: [つなぐ形, 言い切る形]
const WEAK_SAY = {
  "球の速さ": ["球速が出ず", "球速が出ない"], "制球": ["四球が多く", "四球が多い"], "奪三振": ["三振が少なく", "三振が少ない"], "ゴロ": ["打球が上がりやすく", "打球が上がりやすい"],
  "安定感": ["登板ごとに波があり", "登板ごとに波がある"], "ミート": ["空振りが多く", "空振りが多い"], "長打力": ["長打が少なく", "長打が少ない"], "選球眼": ["ボール球に手が出やすく", "ボール球に手が出やすい"],
  "走塁": ["走塁が苦手で", "走塁が苦手な"], "守備力": ["守備に不安があり", "守備に不安がある"], "盗塁": ["盗塁が少なく", "盗塁が少ない"],
};
const PITCH_GOOD = ["空振りを取る", "カウントを取る", "ゴロを打たせる"], PITCH_ALL = ["空振りを取れる", "カウントを取れる", "ゴロを打たせられる"];
const GRADE_PT = { S: 6, A: 5, B: 4, C: 3, D: 2, E: 1, F: 0.5, G: 0 };
function typeLine(x, pit, stats) {      // 1行目: どんなタイプか
  const has = (set) => stats.filter(v => set.includes(v[1])).map(v => v[0]);
  const top = has("SA"), good = top.length ? top : has("B"), grade = (n) => (stats.find(v => v[0] === n) || [])[1];
  if (pit && ["E", "F", "G"].includes(grade("球の速さ"))) {      // 速くないのに抑える投手
    if (top.includes("制球")) return "球速に頼らず、制球の良さで抑える技巧派";
    if (top.includes("ゴロ")) return "球速に頼らず、ゴロで仕留める技巧派";
  }
  if (pit && top.length >= 3) return "欠点の少ない、完成度の高い投手";
  if (!pit && top.length >= 3) return top.some(n => n === "走塁" || n === "守備力" || n === "盗塁") ? "打って走って守れる万能型" : "打者としての力がそろった強打者";
  const rank = (n) => "SAB".indexOf(grade(n)), best = good.slice().sort((a, b) => rank(a) - rank(b)).slice(0, 2);
  const hit = (pit ? PIT_TYPE : BAT_TYPE).find(([need]) => need.every(n => best.includes(n)));
  if (hit) return hit[1];
  const gs = x.grades || [];
  if (!pit || !gs.length) return "";
  if (gs.length >= 5) return "多彩な球種を投げ分ける技巧派";
  const main = gs.slice().sort((a, b) => b[1] - a[1])[0];
  return main[1] >= 45 ? `${main[0]}を軸に押していくタイプ` : "球種を組み合わせて打ち取るタイプ";
}
function weaponLine(gs) {      // 2行目: 球種ランクから見た武器
  if (!gs.length) return "";
  const list = gs.map(([n, pct, g]) => ({ n, pct, g, avg: g.reduce((t, v) => t + (GRADE_PT[v] || 0), 0) / (g.filter(v => v !== "-").length || 1) })).sort((a, b) => b.avg - a.avg || b.pct - a.pct);
  const join = (a) => a.map(v => v.n).join("と");
  if (list.length >= 3 && list.every(v => v.avg >= 3) && list.filter(v => v.avg >= 4).length >= 2) {
    const ace = list.filter(v => v.avg >= 5).slice(0, 2);
    return ace.length ? `どの球種もいい。特に${join(ace)}は抜群にいい` : `どの球種も水準以上。中でも${join(list.slice(0, 2))}がいい`;
  }
  const out = [];
  const every = [1, 0, 2].find(i => list.length >= 3 && list.every(v => "SABC".includes(v.g[i])) && list.filter(v => "SAB".includes(v.g[i])).length >= 3);
  const arms = every === undefined ? list.filter(v => v.avg >= 3.5).slice(0, 2) : [];
  if (every !== undefined) out.push(`どの球種でも${PITCH_ALL[every]}`); else if (arms.length) out.push(`武器は${join(arms)}`);
  let special = null;      // 1つの項目が飛び抜けている球
  ["S", "A"].some(t => list.slice().sort((a, b) => b.pct - a.pct).some(v => !arms.includes(v) && v.g.some((g, i) => g === t && i !== every && (special = [v.n, i]))));
  if (special) out.push(`${special[0]}は${PITCH_GOOD[special[1]]}球として優秀`);
  if (!out.length) { const v = list.find(v => v.g.includes("B")); if (v) out.push(`${v.n}は${PITCH_GOOD[v.g.indexOf("B")]}球として使える`); }
  return out.join("。");
}
function weakLine(x, stats) {      // 3行目: 課題
  const bad = stats.filter(v => "GFE".includes(v[1]) && WEAK_SAY[v[0]]).sort((a, b) => "GFE".indexOf(a[1]) - "GFE".indexOf(b[1])).slice(0, 2).map(v => WEAK_SAY[v[0]]);
  if (!bad.length) {      // 能力に弱いところがなければ、よく投げる球を見る
    (x.grades || []).filter(g => g[1] >= 25).sort((a, b) => b[1] - a[1]).some(([n, , g]) => {
      if ("FG".includes(g[0])) bad.push([`${n}で空振りが取れず`, `${n}で空振りが取れない`]); else if ("FG".includes(g[1])) bad.push([`${n}でカウントが取りにくく`, `${n}でカウントが取りにくい`]);
      return bad.length > 0;
    });
  }
  return bad.length ? bad.map((v, i) => v[i === bad.length - 1 ? 1 : 0]).join("、") + "のが課題" : "特に課題なし";
}
function featLines(x) {      // 1: どんなタイプか / 2: 武器になる球種(投手) / 3: 課題
  const pit = st.kind === "pitcher", stats = x.stats.filter(v => v[1] !== "-");
  return [typeLine(x, pit, stats), pit ? weaponLine(x.grades || []) : "", weakLine(x, stats)].filter(Boolean);
}
function profileBox(x) {
  const box = el("div", "prof"); box.appendChild(el("h3", "b", "選手特徴"));
  const lines = el("ul", "flines"); featLines(x).forEach(t => lines.appendChild(el("li", null, t))); box.appendChild(lines);
    const g = el("div", "abil");
  x.stats.forEach(([name, v, note]) => {
    const c = el("div", "ab1"); c.appendChild(el("span", "an", name));
    c.appendChild(el("b", "g g" + (v === "-" ? "n" : v), v === "-" ? "－" : String(v)));
    c.appendChild(el("span", "am", note || "")); g.appendChild(c);
  });
  box.appendChild(el("h4", "ph", "能力")); box.appendChild(g);
  const part = (title, node) => { box.appendChild(el("h4", "ph", title)); box.appendChild(node); };
  if (x.grades && x.grades.length) part("球種ランク", gradeGrid(x.grades));
  if (x.trivia.length && !x.story) {
    const t = el("div", "trivia"); t.appendChild(el("h4", null, "エピソード")); const u = el("ul"); x.trivia.forEach(s => u.appendChild(el("li", null, s))); t.appendChild(u);
    if (x.src) { const n = el("div", "note", "出典: "); const a = el("a", null, "日本語版Wikipedia"); a.href = encodeURI(x.src); a.target = "_blank"; a.rel = "noopener noreferrer"; n.appendChild(a); n.appendChild(document.createTextNode("(CC BY-SA 4.0)をもとに要約")); t.appendChild(n); }
    box.appendChild(t);
  }
  return box;
}
function withStyle(secs, p, sea) {
  const out = secs.filter(s => s[0] !== "球種構成").map(s => [s[0], s[1].slice()]), d = out.find(s => s[0] === "選手詳細");
  if (d) d[1] = [...new Set([...styleLines(p, sea), ...d[1].filter(t => t !== "目立った偏りがなく、平均的な内容" || !styleLines(p, sea).length)])];
  return out;
}
function rankNote(p) {      // NPBの注記は、選手特徴のいちばん下にまとめる(MLBは年ごとなので mlbFeat の中で出す)
  const box = el("div");
  if (st.lg === "mlb") return box;
  loadProfiles().then(pr => { const x = pr[p.id]; if (x) rankNotes(x, 2026).forEach(t => box.appendChild(el("div", "note", t))); });
  return box;
}
let featYear = null;      // MLBの能力で選んでいる年。選手を替えても、その年の成績があれば保つ
function mlbFeat(p, sea) {      // MLBは、選手特徴を年ごとに切り替えて見る(2021年以降)
  const years = p.seasons.map(s => s.y).filter(y => y >= 2021), area = el("div");
  if (!years.length) return featBox(p, sea);
  const first = featYear === "cmp" && years.length > 1 ? "cmp" : years.includes(featYear) ? featYear : (sea && years.includes(sea.y) ? sea.y : years[years.length - 1]);
  const yearBar = (cur) => {      // 年の切り替え。2年以上あれば「年度比較」も出す
    const bar = el("div", "yrs"); bar.setAttribute("role", "group"); bar.setAttribute("aria-label", "能力を見る年");
    [...years, ...(years.length > 1 ? ["cmp"] : [])].forEach(y => { const b = el("button", null, y === "cmp" ? "比較" : y); b.type = "button"; b.setAttribute("aria-pressed", String(y === cur)); b.addEventListener("click", () => { featYear = y; draw(y); }); bar.appendChild(b); });
    return bar;
  };
  const draw = (year) => {
    if (year === "cmp") {
      Promise.all(years.map(y => loadProfiles(y))).then(list => {
        const got = years.map((y, i) => [y, list[i][p.id]]).filter(v => v[1]); area.textContent = "";
        const box = compareBox(got); box.querySelector("h3").after(yearBar("cmp")); area.appendChild(box);
      });
      return;
    }
    Promise.all([loadProfiles(year), year === 2026 ? loadFeat() : Promise.resolve({})]).then(([pr, d]) => {
      const x = pr[p.id], s = d[p.id] || d[p.alt]; area.textContent = "";
      const box = x ? profileBox(storyOf(p) ? { ...x, story: 1 } : x) : el("div", "prof");
      if (!x) box.appendChild(el("h3", "b", "選手特徴"));
      box.querySelector("h3").after(yearBar(year)); area.appendChild(box);
      if (!x) box.appendChild(el("div", "none", "この年は出場が少ないため、能力は判定していません。"));
      if (st.kind === "batter" && s) { const rest = withStyle(s, p, sea).filter(v => v[0] !== "選手詳細"); if (rest.length) { const more = featSections(rest); more.querySelector("h3").remove(); area.appendChild(more); } }
      if (x) rankNotes(x, year).forEach(t => area.appendChild(el("div", "note", t)));
    });
  };
  area.appendChild(el("div", "none", "読み込み中…")); draw(first);
  return area;
}
const gradeMark = (v) => el("b", "g g" + (v === "-" ? "n" : v), v === "-" ? "－" : String(v));
function compareBox(got) {      // 能力と球種ランクを、年を横に並べて比べる。got は [年, その年の紹介] の一覧
  const box = el("div", "prof cmp"); box.appendChild(el("h3", "b", "選手特徴"));
  if (!got.length) { box.appendChild(el("div", "none", "比べられる年がありません。")); return box; }
  const table = (first, rows) => {      // rows は [行の名前, 年ごとのセルを作る関数]
    const w = el("div", "cmpw"), t = el("table", "gt ct"), hr = el("tr"); hr.appendChild(el("th", null, first));
    got.forEach(([y, x]) => hr.appendChild(el("th", "gv", `${y}${x.small ? "＊" : ""}`)));
    const th = el("thead"); th.appendChild(hr); t.appendChild(th); const tb = el("tbody");
    rows.forEach(([name, cell]) => { const r = el("tr"); r.appendChild(el("td", "gn1", name)); got.forEach(([, x]) => { const td = el("td", "gv"); cell(td, x); r.appendChild(td); }); tb.appendChild(r); });
    t.appendChild(tb); w.appendChild(t); return w;
  };
  const names = [...new Set(got.flatMap(([, x]) => x.stats.map(v => v[0])))];
  box.appendChild(el("h4", "ph", "能力の推移"));
  box.appendChild(table("能力", names.map(n => [n, (td, x) => {
    const v = x.stats.find(s => s[0] === n); if (!v) { td.textContent = "－"; return; }
    td.appendChild(gradeMark(v[1])); const km = String(v[2] || "").match(/平均(\d+)km/); if (km) td.appendChild(el("span", "km", `平均${km[1]}`));
  }])));
  const pitches = [...new Set(got.slice().reverse().flatMap(([, x]) => (x.grades || []).slice().sort((a, b) => b[1] - a[1]).map(g => g[0])))];
  if (pitches.length) {
    box.appendChild(el("h4", "ph", "球種の推移"));
    const w = el("div", "cmpw"), t = el("table", "gt ct pt");      // 球種ごとに、投球割合と3つのランクをまとめて見る(切り替えない)
    pitches.forEach(n => {
      const tb = el("tbody"), hr = el("tr", "pn"); hr.appendChild(el("th", null, n)); got.forEach(([y, x]) => hr.appendChild(el("th", "gv", `${y}${x.small ? "＊" : ""}`))); tb.appendChild(hr);
      ["投球割合", ...GRADE_COLS].forEach((k, i) => {
        const r = el("tr"); r.appendChild(el("td", "gk", k));
        got.forEach(([, x]) => { const td = el("td", "gv"), g = (x.grades || []).find(v => v[0] === n); if (!g) td.textContent = "－"; else if (i === 0) td.textContent = `${g[1]}%`; else td.appendChild(gradeMark(g[2][i - 1])); r.appendChild(td); });
        tb.appendChild(r);
      });
      t.appendChild(tb);
    });
    w.appendChild(t); box.appendChild(w);
  }
  box.appendChild(el("div", "note", "※ ランクはその年の中での順位（S＝上位5%〜G）" + (st.kind === "pitcher" ? "。球種は同じ球種の中の順位" : "")));
  if (got.some(([, x]) => x.small)) box.appendChild(el("div", "note", st.kind === "pitcher" ? "※ ＊は投球回が20未満の年（参考値）" : "※ ＊は打席が100未満の年（参考値）"));
  return box;
}
function rankNotes(x, year) {      // 能力・球種ランクの見方
  const pit = st.kind === "pitcher";
  const notes = pit ? ["※ 球種ランクは同じ球種の中の順位（S＝上位5%〜G）", "※ 安定感：先発はQS率、救援は無失点率"] : [`※ 能力は${year}年に打席100以上の打者の中の順位（S＝上位5%〜G）`, ...(st.lg === "mlb" ? ["※ 走塁は走塁で稼いだ点、守備力は守備で防いだ点（捕手は捕球の指標）"] : [])];
  if (x.small) notes.unshift(pit ? "※ 投球回が20未満のため、能力は参考値" : "※ 打席が100未満のため、能力は参考値");
  return notes;
}
function featArea(p, sea) {
  if (st.lg === "mlb") return mlbFeat(p, sea);
  if (!sea || sea.y !== 2026) return featBox(p, sea);
  const area = el("div");
  area.appendChild(el("div", "none", "読み込み中…"));
  Promise.all([loadFeat(), loadProfiles()]).then(([d, pr]) => {
    const s = d[p.id] || d[p.alt], x = pr[p.id]; area.textContent = "";
    if (!x) { const f = s ? featSections(withStyle(s, p, sea)) : featBox(p, sea); area.appendChild(f);
      if (!f.childNodes.length) { f.appendChild(el("h3", "b", "選手特徴")); f.appendChild(el("div", "none", "出場が少ないため、能力は判定していません。")); } return; }
    area.appendChild(profileBox(storyOf(p) ? { ...x, story: 1 } : x));
    if (st.kind === "batter" && s) {      // 野手は能力の下に、球種への対応などの文も出す(「選手詳細」は能力と重なるので出さない)
      const rest = withStyle(s, p, sea).filter(v => v[0] !== "選手詳細");
      if (rest.length) { const more = featSections(rest); more.querySelector("h3").remove(); area.appendChild(more); }
    }
  });
  return area;
}
function featBox(p, sea) {
  const L = featList(p, sea); if (!L.length) return el("div");
  const box = el("div", "feat"), u = el("ul");
  L.forEach(([l, t, src]) => { const li = el("li"); li.appendChild(el("b", "fl", l + "　")); li.appendChild(document.createTextNode(t)); if (src === "Wikipedia") li.appendChild(el("span", "fsrc", src)); u.appendChild(li); });
  box.appendChild(el("h3", "b", "選手特徴"));
  box.appendChild(u);
  box.appendChild(el("div", "note", "※ 特徴を文章でまとめています"));
  return box;
}
function ageOf(p, y) { if (!p.bd) return null; const [by, bm, bd] = p.bd.split("-").map(Number); return y - by - ((bm > 4 || (bm === 4 && bd > 1)) ? 1 : 0); }
const POS = { "捕": "捕手", "一": "一塁", "二": "二塁", "三": "三塁", "遊": "遊撃", "左": "左翼", "中": "中堅", "右": "右翼", "指": "DH", "打": "代打中心", "走": "代走中心" };
const posName = (s) => String(s || "").replace(/[捕一二三遊左中右指打走]/g, (c) => POS[c] + "・").replace(/・$/, "");     // 守備位置の略字を、分かる言い方にする
const latest = (p) => p.seasons[p.seasons.length - 1];

function filtered() {
  const q = st.q.replace(/[\s　]/g, "").toLowerCase();
  const out = [];
  players.forEach(p => {
    if (q && !`${p.name} ${p.en || ""}`.replace(/[\s　・]/g, "").toLowerCase().includes(q.replace(/・/g, ""))) return;
    const ys = st.year === "all" ? p.seasons : p.seasons.filter(s => String(s.y) === st.year);
    if (!ys.length) return;
    if (st.minw) { const w = WEIGHT[st.kind], v = st.year === "all" ? summarize(p, st.kind) : ys[0]; if (!v || (v[w] || 0) < st.minw) return; }
    if (st.team && !ys.some(s => s.t === st.team)) return;
    if (st.fa) { const f = firstActive(p); if (!f || String(f.y) !== st.fa) return; }
    if (st.ch) { const f = careerHigh(p); if (!f || String(f.y) !== st.ch) return; }
    out.push({ p, v: view(p) });
  });
  const k = st.key;
  out.sort((a, b) => { const x = a.v && a.v[k], y = b.v && b.v[k]; if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return st.dir * (x - y); });
  return out;
}

function videoBox(v) {
  const box = el("div", "vid");
  if (!VID.test(v.v)) return box;
  const url = `https://www.youtube.com/watch?v=${v.v}`;     // クリックで別タブのYouTubeを開く（ページ内には埋め込まない）
  const th = el("a", "th"); th.href = url; th.target = "_blank"; th.rel = "noopener noreferrer"; th.setAttribute("aria-label", "YouTubeで開く: " + v.t);
  const img = el("img"); img.src = `https://i.ytimg.com/vi/${v.v}/mqdefault.jpg`; img.alt = ""; img.loading = "lazy"; img.referrerPolicy = "no-referrer";
  th.appendChild(img); th.appendChild(el("i"));
  box.appendChild(th);
  const t = el("a", "tt", v.t); t.href = url; t.target = "_blank"; t.rel = "noopener noreferrer"; box.appendChild(t);
  const dt = v.p ? v.p.split("-").map(Number).join("/") : "", nv = v.n != null ? (v.n >= 10000 ? (v.n / 10000).toFixed(1) + "万回" : v.n + "回") : "";
  box.appendChild(el("div", "ch", [v.c, v.d ? fmtDur(v.d) : "", dt, nv].filter(Boolean).join(" ・ ")));
  return box;
}
function ul(items) { const u = el("ul"); items.forEach(t => u.appendChild(el("li", null, t))); return u; }

const vidData = {};      // 動画一覧は、リーグ・投手/野手ごとの別ファイルを、カードを開いたとき1回だけ読み込む
async function loadVideos() {
  const f = `videos_${st.lg}_${st.kind}`;
  if (!vidData[f]) { try { const r = await fetch(`data/hub/${f}.json?v=` + VERQ); vidData[f] = r.ok ? await r.json() : {}; } catch (e) { vidData[f] = {}; } }
  return vidData[f];
}
function videosBox(p) {
  const box = el("div", "vbox"), h = el("h3", "v", "関連動画"), wait = el("div", "none", "読み込み中…");
  box.appendChild(h); box.appendChild(wait);
  loadVideos().then(d => {
    const vs = d[p.id] || d[p.alt] || []; wait.remove(); h.textContent = `関連動画 (${vs.length})`;
    if (!vs.length) { box.appendChild(el("div", "none", "公式チャンネルの動画は、見つかっていません。")); return; }
    const bar = el("div", "vbar"), sel = el("select"); sel.setAttribute("aria-label", "動画の並び順");
    [["old", "公開日が古い順"], ["new", "公開日が新しい順"], ["views", "再生数が多い順"]].forEach(([v, l]) => { const o = el("option", null, l); o.value = v; sel.appendChild(o); }); sel.value = st.vs;
    bar.appendChild(sel); box.appendChild(bar);
    const g = el("div", "vids"); box.appendChild(g);
    const draw = () => { g.textContent = ""; const c = vs.slice(), dd = (x) => x.p || "9999", nn = (x) => x.n || 0;
      c.sort(st.vs === "views" ? (a, b) => nn(b) - nn(a) : st.vs === "new" ? (a, b) => dd(b).localeCompare(dd(a)) : (a, b) => dd(a).localeCompare(dd(b)));
      c.forEach(v => g.appendChild(videoBox(v))); g.scrollLeft = 0; };
    sel.addEventListener("change", () => { st.vs = sel.value; draw(); }); draw();
    box.appendChild(el("div", "note", "※ 公式チャンネルのプレー動画です"));
  });
  return box;
}

// 年度別成績の色分け。比率(打率や防御率など)は上位・下位の両方、数(勝利や本塁打など)は上位だけ
const HEAT = { pitcher: { rate: ["era", "k", "bb", "kbb"], count: ["w", "s", "hld", "cg", "sho", "ip", "so"] }, batter: { rate: ["avg", "obp", "slg", "ops", "k", "bb"], count: ["h", "d2", "d3", "hr", "rbi", "sb"] } };
const heatCache = {};
function heat(s, key) {
  const pit = st.kind === "pitcher", rate = HEAT[st.kind].rate.includes(key), v = s[key];
  if (v == null || (!rate && (!HEAT[st.kind].count.includes(key) || !v))) return null;
  if (rate && (pit ? (s.ip || 0) < 20 : (s.pa || 0) < 100)) return null;      // 出場が少ない年の比率は、色を付けない
  const id = `${st.lg}_${st.kind}_${s.y}_${key}`;
  if (!heatCache[id] || !heatCache[id].length) heatCache[id] = players.map(p => wikiRows(p).find(x => x.y === s.y)).filter(x => x && x[key] != null && (pit ? (x.ip || 0) >= 30 : (x.pa || 0) >= 200)).map(x => x[key]).sort((a, b) => a - b);
  const a = heatCache[id]; if (a.length < 30) return null;
  let lo = 0, hi = 0; a.forEach(x => { if (x < v) lo++; if (x <= v) hi++; });
  let r = (lo + hi) / 2 / a.length; if (LOW_BETTER[st.kind].has(key)) r = 1 - r;
  const t = r >= .85 ? "top15" : r >= .7 ? "top30" : r >= .6 ? "top40" : r > .4 ? null : r > .3 ? "bot60" : r > .15 ? "bot70" : "bot85";
  return t && (rate || t.startsWith("top")) ? "h " + t : null;
}
function detail(p, sea) {
  const d = el("div", "det"), cols = wikiCols(), lab = {}, rows = wikiRows(p);
  (p.aw || []).forEach(([y, t]) => (lab[y] = lab[y] || []).push(t));
  const stats = el("div");      // 経歴や人物と同じ開閉できる枠(スマホは閉じた状態、PCは開いたまま)
  const ybox = el("div", "story ystats"), ysec = el("section", "s-stats"), yd = el("details"), ysum = el("summary"); yd.open = WIDE; ysum.appendChild(el("h4", null, "年度別成績")); yd.appendChild(ysum); ysec.appendChild(yd); ybox.appendChild(ysec);
  const sc = el("div", "scroll"), t = el("table", "st"), hr = el("tr");
  const aged = !!p.bd, lead = aged ? 3 : 2;      // 生年月日がある選手は、チームの隣に年齢
  ["年", "チーム", ...(aged ? ["年齢"] : []), ...cols.map(c => c[1]), "タイトル"].forEach(h => hr.appendChild(el("th", null, h)));
  const th = el("thead"); th.appendChild(hr); t.appendChild(th);
  const tb = el("tbody");
  rows.forEach(s => { const L = [...new Set([...(lab[s.y] || []), ...(s.aw || [])])], r = el("tr"); [s.y, s.t, ...(aged ? [ageOf(p, s.y)] : []), ...cols.map(c => fmt(s[c[0]], c[2])), ""].forEach((x, i, ar) => { const td = el("td", i === ar.length - 1 ? "lbl" : (i >= lead ? heat(s, cols[i - lead][0]) : (i === 1 ? "tmc" : null)), x); if (i === 1 && TEAM_COLOR[x]) td.style.setProperty("--tc", TEAM_COLOR[x]); r.appendChild(td); }); const cell = r.lastChild; L.forEach((name, i) => { cell.appendChild(el("span", "ttl" + (BIG_TITLE.test(name) ? " big" : ""), name)); }); tb.appendChild(r); });      // タイトルは大きな賞の色を変え、賞の途中で改行しない
  if (rows.length > 1) { const sm = wikiTotal(rows), r = el("tr", "tot"); ["通算", ...(aged ? [""] : []), ...cols.map(c => fmt(sm[c[0]], c[2])), ""].forEach(x => r.appendChild(el("td", null, x))); r.firstChild.colSpan = 2; tb.appendChild(r); }      // 「通算」は年とチームの2列分の中央
  t.appendChild(tb); sc.appendChild(t); stats.appendChild(sc);
  if (!rows.length) { sc.remove(); stats.appendChild(el("div", "note", "Wikipediaに年度別成績の表がありません。")); }
  else if (rows.some(r => r.own)) stats.appendChild(el("div", "note", "※ 2026年は独自集計（Wikipediaに未掲載のため）"));
  const legend = el("div", "note legend");      // 表の見方は1行に並べる
  if (st.kind === "pitcher") legend.appendChild(el("span", null, "※ S＝セーブ、H＝ホールド"));
  legend.appendChild(el("span", null, "※ 文字の色：青緑は上位、赤は下位")); stats.appendChild(legend);
  while (stats.firstChild) yd.appendChild(stats.firstChild);
  stats.appendChild(ybox);
  // 並び: 選手紹介(年度別成績まで。card で先頭にまとめる) → 選手特徴(球種別成績まで) → 関連動画
  d.stats = stats; d.appendChild(stats); d.appendChild(featArea(p, sea));
  if (DATA_ON && st.kind === "pitcher") d.appendChild(dataArea(p));
  if (sea && sea.y === 2026) d.appendChild(rankNote(p));
  d.appendChild(videosBox(p));
  return d;
}

// チームカラー(暗い背景でも見分けられるように、公式の色より明るめにしたものがある)
const TEAM_COLOR = {
  "巨人": "#f97709", "阪神": "#ffe201", "DeNA": "#0a8fd6", "広島": "#e60012", "ヤクルト": "#00a95f", "中日": "#3c66d6",
  "ソフトバンク": "#f9c700", "日本ハム": "#4c9fd0", "楽天": "#b3173f", "西武": "#2756a8", "ロッテ": "#c9ced6", "オリックス": "#b99b45",
  ATH: "#0e8a5b", ATL: "#ce1141", AZ: "#a71930", BAL: "#df4601", BOS: "#bd3039", CHC: "#1f62c9", CIN: "#c6011f", CLE: "#e31937", COL: "#6b4fb5", CWS: "#c4c9d1",
  DET: "#35629b", HOU: "#eb6e1f", KC: "#2a6fc9", LAA: "#ba0021", LAD: "#1478cc", MIA: "#00a3e0", MIL: "#ffc52f", MIN: "#d31145", NYM: "#ff5910", NYY: "#5b7bbd",
  PHI: "#e81828", PIT: "#fdb827", SD: "#b8893f", SEA: "#14918a", SF: "#fd5a1e", STL: "#c41e3a", TB: "#6cb4ee", TEX: "#2f5fb3", TOR: "#3b82d6", WSH: "#ab0003" };
const inkOn = (hex) => { const n = parseInt(hex.slice(1), 16); return (0.299 * (n >> 16) + 0.587 * (n >> 8 & 255) + 0.114 * (n & 255)) > 150 ? "#0b1220" : "#fff"; };
function teamTag(t) {      // チーム名を、チームカラーの小さな札にする
  const e = el("span", "tm", t), c = TEAM_COLOR[t]; if (c) { e.style.background = c; e.style.color = inkOn(c); } return e;
}

function bullets(text) {      // 概要は、1文ずつの箇条書き。大半の投手に当てはまる「オーバースロー」は出さない
  const u = el("ul", "ovs");
  (Array.isArray(text) ? text : String(text).replace(/オーバースロー(から(投げる)?|の)?/g, "").split("。").map(s => s.trim()).filter(Boolean)).forEach(s => u.appendChild(el("li", null, s)));
  return u;
}

// 受賞・タイトル(2021年以降)は p.aw = [[年, 賞の名前], ...]。年度別成績の「タイトル」に出す
// ---- 閉じたカードの紹介(最大3行): 今季の受賞 → 過去の主な受賞 → 通算の節目 → 今の立ち位置 ----
const MAJOR = ["MVP", "沢村賞", "サイ・ヤング賞", "新人王"];
function firsts(p, sea) {      // 2026年の節目: 「自身初の2桁勝利」「3年連続の2桁勝利」など。手元の記録で確かめられるものだけ
  if (!sea || sea.y !== 2026) return [];
  const pit = st.kind === "pitcher", npb = st.lg === "npb", before = p.seasons.filter(s => s.y < 2026), out = [];
  const full = Math.min(...p.seasons.map(s => s.y)) > (npb ? 2005 : 2021);      // 手元の記録の始まりより後に出た選手だけ「自身初」と言える
  const list = pit ? [["w", [10], () => "2桁勝利"], ["s", [30, 20, 10], (n) => `${n}セーブ`], ["hld", [30, 20], (n) => `${n}ホールド`], ["g", [50], () => "50試合登板"]]
    : [["hr", [30, 20, 10], (n) => `${n}本塁打`], ["h", [150, 100], (n) => `${n}安打`], ["sb", [30, 20], (n) => `${n}盗塁`]];
  list.forEach(([k, steps, label]) => {
    const step = steps.find(n => (sea[k] || 0) >= n); if (!step) return;
    let run = 1; for (let y = 2025; before.some(s => s.y === y && (s[k] || 0) >= step); y--) run++;
    const minor = step <= (k === "hr" || k === "sb" ? 10 : k === "g" || k === "s" || k === "hld" ? 20 : 0);      // 小さな区切りは、初めての年だけ書く
    if (minor && before.some(s => (s[k] || 0) >= step)) return;
    if (run >= 2) out.push([2, `${run}年${!full && run === p.seasons.length ? "以上" : ""}連続の${label(step)}`]);
    else if (full && before.some(s => (s[k] || 0) >= step)) out.push([3, `${before.filter(s => (s[k] || 0) >= step).length + 1}度目の${label(step)}`]);
    else if (full && before.length && before.every(s => s[k] != null)) out.push([1, `2026年に自身初の${label(step)}`]);
  });
  const sum = (k) => before.reduce((a, s) => a + (s[k] || 0), 0);
  if (full && before.length) {
    if (pit && sea.w > 0 && !sum("w") && before.every(s => s.w != null)) out.push([1, "2026年にプロ初勝利"]);
    if (!pit && sea.hr > 0 && !sum("hr") && before.every(s => s.hr != null)) out.push([1, "2026年にプロ初本塁打"]);
  }
  const reg = (s) => pit ? (s.ip || 0) >= 50 : (s.pa || 0) >= 200, k = pit ? "era" : "ops", past = before.filter(reg);
  if (reg(sea) && past.length >= 2 && past.every(s => s[k] != null) && past.every(s => pit ? sea[k] < s[k] : sea[k] > s[k])) out.push([2, full ? `自己最高の${pit ? "防御率" : "OPS"}を記録` : ""]);
  return out.filter(x => x[1]).sort((a, b) => a[0] - b[0]).slice(0, 2).map(x => x[1]);
}
const ACE = /エース|主砲|打線の中心|大黒柱|守護神|先発の柱|中心打者|軸格/;
const POSJ = (s) => st.lg === "npb" && s.pos ? posRole(s.pos).split("・")[0] : "打者";
function catchLine(p, sea) {      // 選手を一言で表す。投手は紹介データの一言、野手は成績の強みから
  if (st.kind === "pitcher") { const x = (profiles[`profile_${st.lg}_pitcher`] || {})[p.id]; return x ? x.catch : ""; }
  if (!enough(sea)) return "";
  const S = analysis(sea).strong.map(a => a.k), has = (k) => S.includes(k), pos = POSJ(sea);
  if (has("hr") && has("bb")) return `長打と選球眼を兼ね備えた${pos}`;
  if (has("hr")) return `一発で試合を動かす長打型の${pos}`;
  if (has("avg") && has("k")) return `三振が少なく、安打を重ねる${pos}`;
  if (has("avg")) return `安打を積み重ねる巧打の${pos}`;
  if (has("sb")) return `足でかき回す俊足の${pos}`;
  if (has("bb")) return `球を見極めて出塁する${pos}`;
  if (has("ops")) return `出塁と長打の両方で貢献する${pos}`;
  if (has("k")) return `バットに当てる力のある${pos}`;
  return "";
}
function seasonStory(p, sea) {      // 今季がどんな年だったか(前の年との比較・起用の変化)
  const pit = st.kind === "pitcher", prev = p.seasons.find(s => s.y === 2025), W0 = WEIGHT[st.kind], ch = careerHigh(p), out = [];
  const main = (sea[W0] || 0) >= (pit ? (roleOf(sea) === "先発" ? 80 : 30) : 250);
  if (prev && prev.t !== sea.t) out.push(`今季から${sea.t}でプレー`);
  if (pit && prev && roleOf(prev) !== roleOf(sea) && roleOf(sea) === "先発" && main) out.push("今季は先発に回り、長い回を投げた");
  else if (ch && ch.y === 2026 && p.seasons.length > 1 && main) out.push(`今季は自己最多の${pit ? "投球回" : "打席"}を記録`);
  else if (prev && main && (sea[W0] || 0) >= 2 * (prev[W0] || 0)) out.push("今季は前の年から出番を大きく増やした");
  if (prev && main && (prev[W0] || 0) >= (pit ? 30 : 100)) {
    if (pit) { if (prev.era - sea.era >= 0.75) out.push("前の年から防御率を大きく良くした"); else if (sea.era - prev.era >= 1) out.push("防御率は前の年より落ち、巻き返しを期す");
      else if ((sea.w || 0) - (prev.w || 0) >= 4) out.push("前の年より勝ち星を伸ばした"); }
    else { if (sea.ops - prev.ops >= 0.08) out.push("前の年から打撃の成績を大きく伸ばした"); else if (prev.ops - sea.ops >= 0.1) out.push("打撃の成績は前の年より落ち、巻き返しを期す");
      else if ((sea.hr || 0) - (prev.hr || 0) >= 8) out.push("前の年より本塁打を増やした"); }
  }
  return out.slice(0, 2);
}
function usageLine(p, sea) {      // 今季の起用(役割と出場)
  if (st.kind === "pitcher") return sea.g ? `2026年は${roleWord(p, sea)}で${sea.g}試合に登板` : "";
  const pos = st.lg === "npb" && sea.pos && !/^[打走]+$/.test(sea.pos) ? posRole(sea.pos).split("・")[0] + "を中心に" : "";
  return sea.g ? `2026年は${pos}${sea.g}試合に出場` : "";
}
function intro(p, sea) {      // 最大5行: 一言 → 今季の受賞 → 節目 → 今季の内容 → 過去の受賞 → 立ち位置
  const npb = st.lg === "npb", aw = p.aw || [], out = [];
  const c = catchLine(p, sea); if (c) out.push(c);
  const now = aw.filter(a => a[0] === 2026).map(a => a[1]).sort((a, b) => (MAJOR.indexOf(a) + 1 || 9) - (MAJOR.indexOf(b) + 1 || 9));
  if (now.length) out.push(`2026年は${now.slice(0, 3).join("・")}${now.length > 3 ? "など" : ""}を獲得`);
  out.push(...firsts(p, sea), ...seasonStory(p, sea));
  const use = usageLine(p, sea); if (use) out.push(use);
  const past = aw.filter(a => a[0] < 2026), big = MAJOR.map(t => [t, past.filter(a => a[1] === t).map(a => a[0]).sort()]).filter(x => x[1].length);
  if (big.length === 1 && big[0][1].length === 1) out.push(`${big[0][1][0]}年に${big[0][0]}を受賞`);
  else if (big.length) out.push(big.slice(0, 2).map(([t, ys]) => `${t}（${ys.length > 3 ? ys.length + "回" : ys.join("・") + "年"}）`).join("・") + "の受賞経験");
  else if (past.length) { const last = past.slice().sort((a, b) => b[0] - a[0])[0]; out.push(`${last[0]}年に${last[1]}を獲得`); }
  // 通算の成績は、大きな節目(100勝・100セーブ・100ホールド・1000安打・100本塁打)に届いた選手だけ
  const sum = (k) => p.seasons.reduce((a, s) => a + (s[k] || 0), 0), head = npb ? "通算" : "2021年以降で";
  (st.kind === "pitcher" ? [["w", [200, 150, 100], "勝"], ["s", [300, 200, 100], "セーブ"], ["hld", [200, 150, 100], "ホールド"]] : [["h", [2000, 1500, 1000], "安打"], ["hr", [400, 300, 200, 100], "本塁打"]])
    .forEach(([k, steps, unit]) => { const n = sum(k), m = steps.find(x => n >= x); if (m) out.push(`${head}${m}${unit}以上`); });
  const age = npb ? ageOf(p, 2026) : null, first = Math.min(...p.seasons.map(s => s.y)), full = first > (npb ? 2005 : 2021), n = p.seasons.length;
  let who;
  if (n === 1) who = `${age != null && age <= 25 ? age + "歳、" : ""}今季が1軍1年目`;
  else if (age != null && age >= 33) who = `${age}歳のベテラン。1軍で${n}年${full ? "" : "以上"}プレーしている`;
  else if (age != null && age <= 24) who = `${age}歳の若手。今季が1軍${n}年目`;
  else who = `${age != null ? age + "歳、" : ""}今季が1軍${n}年目${full ? "" : "以上"}`;
  out.push(who);
  return out.length > 5 ? [...out.slice(0, 4), out[out.length - 1]] : out;
}
const styleLines = (p, sea) => p.ai && p.ai.ov && sea && sea.y === 2026 ? String(p.ai.ov).replace(/オーバースロー(から(投げる)?|の)?/g, "").split("。").map(s => s.trim()).filter(s => s && !ACE.test(s)) : [];

// ---- 読み物の形の紹介(data/hub/story_npb.json にある選手だけ): ひとこと → すごいところ → 人となり → 歩み ----
const STORY = {};
// 年度別成績は、日本語版Wikipediaの年度別成績の表の値だけを出す(data/hub/wy_{リーグ}_{投手|野手}.json。tools/wiki/parse_years.py で作る)
const WY = {};
async function loadWiki() {
  const key = `${st.lg}_${st.kind}`; if (WY[key]) return; try { const r = await fetch(`data/hub/wy_${key}.json?v=20270103j`); WY[key] = r.ok ? await r.json() : {}; } catch (e) { WY[key] = {}; }
}
const wikiRows = (p) => ((WY[`${st.lg}_${st.kind}`] || {})[p.id] || {}).rows || [];
const wikiCols = () => COLS[st.kind].filter(c => c[0] !== "war");      // WARはWikipediaの表にないので出さない
function wikiTotal(rows) {      // 通算は、表の各年の数字から計算し直す
  const out = {}, sum = (k) => rows.every(r => r[k] != null) ? rows.reduce((a, r) => a + r[k], 0) : null;
  const pct = (a, b) => a != null && b ? Math.round(a / b * 1000) / 10 : null;
  (st.kind === "pitcher" ? ["g", "w", "l", "s", "hld", "so", "bbn", "cg", "sho"] : ["g", "pa", "h", "d2", "d3", "hr", "rbi", "sb", "so", "bbn"]).forEach(k => { out[k] = sum(k); });
  if (st.kind === "pitcher") {
    const ip = rows.reduce((a, r) => a + Math.round((r.ip || 0) * 3), 0) / 3, er = sum("er"), bf = sum("bf");
    out.ip = ip; out.era = er != null && ip ? er * 9 / ip : null; out.k = pct(out.so, bf); out.bb = pct(out.bbn, bf); out.kbb = out.k != null && out.bb != null ? out.k - out.bb : null;
  } else {
    const ab = sum("ab"), tb = sum("tb"), hbp = sum("hbp") || 0, sf = sum("sf") || 0, ob = (ab || 0) + (out.bbn || 0) + hbp + sf;
    out.avg = ab ? out.h / ab : null; out.obp = ob ? (out.h + (out.bbn || 0) + hbp) / ob : null; out.slg = ab && tb != null ? tb / ab : null;
    out.ops = out.obp != null && out.slg != null ? out.obp + out.slg : null; out.k = pct(out.so, out.pa); out.bb = pct(out.bbn, out.pa);
  }
  return out;
}
async function loadStories() {      // リーグごと。投手・野手の両方で使う
  const lg = st.lg; if (STORY[lg]) return; try { const r = await fetch(`data/hub/story_${lg}.json?v=20270103j`); STORY[lg] = r.ok ? await r.json() : {}; } catch (e) { STORY[lg] = {}; }
}
const storyOf = (p) => STORY[st.lg] ? STORY[st.lg][p.id] : null;
const BIG_TITLE = /MVP|沢村賞|サイ・ヤング|新人王/;
// 経歴の節目は、年度別成績の表(Wikipedia。2026年の未掲載分は手元の値)から作る
const hasTable = (p) => wikiRows(p).some(r => !r.own);
const careerRows = (p) => wikiRows(p).length ? wikiRows(p) : p.seasons.filter(s => s.y === 2026);
const complete = (p) => hasTable(p) || p.seasons[0].y === 2026;      // デビューからの成績がそろっている(「自身初」「自身最多」と言える)
function seasonMarks(p, x) {      // 経歴に足す、成績の節目(1年目・自身初・自身最多)。手元の記録で確かめられるものだけ
  const npb = st.lg === "npb", pit = st.kind === "pitcher", ss = careerRows(p);
  if (!complete(p) || !ss.length) return [];
  const draft = ((x.basic || []).map(b => b[1]).join(" ").match(/(\d{4})年[^→]*ドラフト/) || [])[1];
  const rookie = npb && draft ? ss.find(s => s.y === Number(draft) + 1) : null, head = !npb ? "メジャーで" : (/[぀-ゟ一-鿿々]/.test(p.name) ? "" : "NPBで"), out = [];      // 外国人選手の記録は、日本でのもの
  const has = (y, re) => [...x.history, ...(x.more || [])].some(h => Number(h[0]) === y && re.test(h[1]) && /\d/.test(h[1].replace(/\d+(度目|年連続)|通算[\d,]+/g, "")));      // 同じ年に同じ話があれば足さない
  const add = (y, re, text) => { if (!has(y, re) && !out.some(o => o[0] === String(y) && re.test(o[1]))) out.push([String(y), text]); };
  //          項目, 単位, 1年目の下限, 初の節目, 節目の呼び方, 自身最多の下限, 重なりを見る語
  const list = pit ? [["w", "勝", 5, 10, "2桁勝利", 10, /\d+勝|2桁勝|最多勝/], ["s", "セーブ", 10, 20, "20セーブ", 20, /セーブ/], ["hld", "ホールド", 20, 20, "20ホールド", 25, /ホールド|中継ぎ/]]
    : [["hr", "本塁打", 10, 10, "2桁本塁打", 15, /本塁打|三冠/], ["h", "安打", 100, 150, "150安打", 170, /安打/], ["sb", "盗塁", 20, 20, "20盗塁", 25, /盗塁/]];
  list.forEach(([k, unit, min1, mark, name, minBest, re]) => {
    const v = (s) => s[k] || 0;
    if (rookie && v(rookie) >= min1) add(rookie.y, re, `プロ1年目から*${v(rookie)}${unit}*をマークした。`);
    const f = ss.find(s => v(s) >= mark);
    if (f && f !== rookie && ss.some(s => s.y < f.y)) add(f.y, re, /^2桁/.test(name) ? `${head}自身初の${name}となる*${v(f)}${unit}*をマークした。` : `${head}自身初となる*${v(f)}${unit}*をマークした。`);
    const best = ss.reduce((a, s) => v(s) > v(a) ? s : a, ss[0]);
    if (ss.length > 1 && v(best) >= minBest && best !== f && best !== rookie) add(best.y, re, `${head}自身最多の*${v(best)}${unit}*をマークした。`);
  });
  // 初めて規定投球回・規定打席に届いた年(記録がその前の年からある場合だけ「自身初」と言える)
  const games = (y) => !npb ? 162 : y === 2020 ? 120 : y <= 2006 ? 146 : y <= 2014 ? 144 : 143;
  const reached = (s) => pit ? (s.ip || 0) >= games(s.y) : (s.pa || 0) >= Math.floor(games(s.y) * 3.1), what = pit ? "規定投球回" : "規定打席";
  const q = ss.find(reached), qual = q && !x.history.some(h => h[1].includes(what)) ? q : null, qhead = qual && qual === rookie ? "プロ1年目で" : `${head}自身初となる`;
  let joined = false;      // 初の規定到達とキャリアハイが同じ年なら、1文にまとめる
  // キャリアハイのシーズン: 救援は登板数、先発は投球回、野手は出場数が自身最多の年
  if (ss.length > 1) {
    const top = (k) => ss.reduce((a, s) => (s[k] || 0) > (a[k] || 0) ? s : a, ss[0]), seen = (y) => x.history.some(h => Number(h[0]) === y && /試合に登板|試合に出場|回を投げ|防御率\d/.test(h[1]));
    let y = null, text = "";
    if (pit) {
      const g = top("g"), ip = top("ip"), last = ss.filter(s => roleOf(s) === "先発").length * 2 > ss.length;      // 先発の年が多ければ投球回で見る
      if (last && (ip.ip || 0) >= 50 && ip.era != null) { const w = Math.floor(ip.ip), f = Math.round((ip.ip - w) * 10); y = ip.y; text = `${head}自身最多となる*${w}回${f ? (f < 5 ? "1/3" : "2/3") : ""}*を投げ、防御率${fmt(ip.era, 2)}をマークした。`; }
      else if (!last && (g.g || 0) >= 20 && g.era != null) { y = g.y; text = `${head}自身最多となる*${g.g}試合*に登板し、防御率${fmt(g.era, 2)}をマークした。`; }
    } else {
      const g = top("g");
      if ((g.g || 0) >= 50 && g.avg != null) { y = g.y; text = `${head}自身最多となる*${g.g}試合*に出場し、打率${fmt(g.avg, 3)}、${g.hr || 0}本塁打をマークした。`; }
    }
    if (y && !seen(y)) {
      const s = ss.find(t => t.y === y);
      if (qual && qual.y === y) { joined = true; out.push([String(y), `${qhead}*${what}*に到達し、${pit ? `防御率${fmt(s.era, 2)}` : `打率${fmt(s.avg, 3)}、${s.hr || 0}本塁打`}をマークした。`]); }
      else out.push([String(y), text]);
    }
  }
  if (qual && !joined) out.push([String(qual.y), `${qhead}*${what}*に到達した。`]);
  return out;
}
function rareMarks(p, x, told) {      // めったに出ないシーズン記録(自身初かどうかに関係なく、どの年でも載せる)
  const npb = st.lg === "npb", pit = st.kind === "pitcher", out = [], lines = [...x.history, ...(x.more || []), ...told];
  const said = (y, re) => lines.some(h => Number(h[0] ?? h.y) === y && re.test(String(h[1]).replace(/\*/g, "")));
  careerRows(p).forEach(s => {
    const v = (k) => s[k] || 0, add = (re, text) => { if (!said(s.y, re)) out.push([String(s.y), text]); };
    if (pit) {
      const relief = v("g") > 0 && v("ip") / v("g") < 2 && s.r !== "先発";      // 1試合平均2回未満を救援とみなす
      if (relief && v("w") >= 8) add(/救援で\d+勝/, `救援で*${v("w")}勝*をマークした。`);
      if (!relief && v("w") >= 15) add(/\d+勝/, `シーズン*${v("w")}勝*をマークした。`);
      if (v("hld") >= 40) add(/\d+ホールド/, `シーズン*${v("hld")}ホールド*を挙げた。`);
      if (v("s") >= 40) add(/\d+セーブ/, `シーズン*${v("s")}セーブ*を挙げた。`);
      if (v("g") >= 70) add(/\d+試合に登板/, `*${v("g")}試合*に登板した。`);
      if (v("g") >= 30 && s.era != null && s.era < 1) add(/防御率0\.\d/, `${v("g")}試合に登板し、*防御率${fmt(s.era, 2)}*を記録した。`);
      if (v("ip") >= (npb ? 143 : 162) && s.era != null && s.era < 2) add(/防御率1\.\d/, `規定投球回に到達し、*防御率${fmt(s.era, 2)}*を記録した。`);
      if (v("so") >= 200) add(/\d{3}奪三振(?!に到達)/, `シーズン*${v("so")}奪三振*を記録した。`);
    } else {
      const avg = s.avg || 0;
      if (avg >= .3 && v("hr") >= 30 && v("sb") >= 30) add(/トリプルスリー/, `打率${fmt(avg, 3)}、${v("hr")}本塁打、${v("sb")}盗塁で*トリプルスリー*を達成した。`);
      else if (v("hr") >= 30 && v("sb") >= 30) add(/30-30|30盗塁|本塁打.{0,6}盗塁/, `*${v("hr")}本塁打・${v("sb")}盗塁*を記録した。`);
      else if (v("hr") >= 40) add(/\d+本塁打/, `シーズン*${v("hr")}本塁打*を放った。`);
      if (v("pa") >= 440 && avg >= .35) add(/打率\.3[5-9]/, `*打率${fmt(avg, 3)}*を記録した。`);
      if (v("h") >= (npb ? 190 : 200)) add(/\d{3}安打(?!に到達)/, `シーズン*${v("h")}安打*を放った。`);
      if (v("rbi") >= 120) add(/\d{3}打点/, `*${v("rbi")}打点*を挙げた。`);
      if (v("sb") >= 50) add(/\d+盗塁/, `シーズン*${v("sb")}盗塁*を記録した。`);
    }
  });
  return out;
}
function tidy(list) {      // 同じ年に同じ数字を2回書かないように、経歴の文をまとめる
  const years = new Map(); list.forEach(([y, t]) => { const k = String(y); (years.get(k) || years.set(k, []).get(k)).push(t); });
  const out = [];
  years.forEach((ts, y) => {
    const find = (re, not) => ts.findIndex((t, i) => i !== not && re.test(t));
    // 本塁打数がほかの文にあれば、自身最多・規定到達の文からは省く
    ts.forEach((t, i) => { const m = t.match(/打率([.\d]+)、(\d+)本塁打をマークした。$/); if (m && find(new RegExp(`(^|[^\\d])${m[2]}本塁打`), i) >= 0) ts[i] = t.replace(m[0], `打率${m[1]}をマークした。`); });
    // 自身最多の勝・セーブと、投球回・登板数の文は1つに
    const a = find(/自身最多の\*\d+(勝|セーブ|ホールド)\*をマークした/), b = find(/自身最多となる\*[^*]+(回|試合)[^*]*\*(を投げ|に登板し)/);
    if (a >= 0 && b >= 0) { const head = ts[a].match(/^(.*?)自身最多の(\*\d+(?:勝|セーブ|ホールド)\*)/); ts[b] = `${head[1]}自身最多となる${head[2]}を挙げ、` + ts[b].replace(/^.*?自身最多となる/, "").replace("を投げ、", "を投げて").replace("に登板し、", "に登板して"); ts[a] = null; }
    // 野手の自身最多(本塁打・安打・盗塁)と、出場数の文も1つに
    const g = find(/自身最多となる\*\d+試合\*に出場し、打率/), best = ts.map((t, i) => [t && t.match(/^(.*?)自身最多の(\*\d+(?:本塁打|安打|盗塁)\*)をマークした。$/), i]).filter(v => v[0]);
    if (g >= 0 && best.length) { ts[g] = `${best[0][0][1]}自身最多の${best.map(v => v[0][2]).join("、")}をマークし、打率${ts[g].match(/打率(\.\d+|\d\.\d+)/)[1]}を残した。`; best.forEach(v => { ts[v[1]] = null; }); }
    // 野手の「自身最多」が2つ以上あるときは1文に
    const bests = ts.map((t, i) => [t && t.match(/^(.*?)自身最多の(\*\d+(?:本塁打|安打|盗塁)\*)をマークした。$/), i]).filter(v => v[0]);
    if (bests.length > 1) { ts[bests[0][1]] = `${bests[0][0][1]}自身最多の${bests.map(v => v[0][2]).join("、")}をマークした。`; bests.slice(1).forEach(v => { ts[v[1]] = null; }); }
    // タイトルを取った年の同じ数字は、タイトルの文に入れる
    [[/本塁打王/, /^(?:シーズン|.*?自身最多の)\*(\d+本塁打)\*(?:を放った|をマークした)。$/], [/打点王/, /^\*(\d+打点)\*を挙げた。$/], [/最多勝/, /^(?:シーズン|.*?自身最多の)\*(\d+勝)\*をマークした。$/],
     [/最多安打/, /^(?:シーズン|.*?自身(?:最多の|初となる))\*(\d+安打)\*(?:を放った|をマークした)。$/], [/盗塁王/, /^(?:シーズン|.*?自身(?:最多の|初となる))\*(\d+盗塁)\*(?:を記録した|をマークした)。$/],
     [/最多奪三振/, /^シーズン\*(\d+奪三振)\*を記録した。$/], [/最多セーブ/, /^(?:シーズン|.*?自身最多の)\*(\d+セーブ)\*(?:を挙げた|をマークした)。$/]].forEach(([title, num]) => {
      const i = ts.findIndex(t => t && title.test(t) && /(獲得した|選ばれた)。$/.test(t)); if (i < 0 || /\d+(本塁打|打点|勝|奪三振|セーブ|安打|盗塁)\*?[でを、]/.test(ts[i].replace(/\d+(度目|年連続)/g, "")) && num.test(ts[i])) return;
      const j = ts.findIndex((t, k) => t && k !== i && num.test(t)); if (j < 0) return;
      const m = ts[j].match(num), pre = ts[i].match(/^\*(\d+[^*]*)\*で、/);
      ts[i] = pre ? ts[i].replace(/^\*(\d+[^*]*)\*で、/, `*${pre[1]}、${m[1]}*で、`) : `*${m[1]}*で、` + ts[i]; ts[j] = null; });
    // 最優秀防御率の年の「規定投球回に到達し、防御率」は、タイトルの文に入れる
    { const i = ts.findIndex(t => t && /最優秀防御率/.test(t) && /獲得した。$/.test(t) && !/防御率\d/.test(t)), j = ts.findIndex(t => t && /^規定投球回に到達し、\*?防御率[\d.]+/.test(t));
      if (i >= 0 && j >= 0) { ts[i] = `*防御率${ts[j].match(/防御率([\d.]+\d)/)[1]}*で、` + ts[i]; ts[j] = null; } }
    // 規定投球回の文が2つあれば1つに
    const q = ts.findIndex(t => t && /自身初となる\*規定投球回\*に到達した。$/.test(t)), r = ts.findIndex(t => t && /^規定投球回に到達し、/.test(t));
    if (q >= 0 && r >= 0) { ts[q] = ts[q].replace("に到達した。", "に到達し、") + ts[r].replace(/^規定投球回に到達し、/, ""); ts[r] = null; }
    else if (r >= 0 && ts.some(t => t && /\*規定投球回\*に到達し、防御率/.test(t))) ts[r] = null;
    // 救援での勝ち星は、2桁勝利などの文と合わせる
    const w = ts.findIndex(t => t && /^救援で\*\d+勝\*をマークした/.test(t));
    if (w >= 0) { const n = ts[w].match(/\d+勝/)[0], j = ts.findIndex((t, i) => t && i !== w && t.includes(`*${n}*をマーク`)); if (j >= 0) { ts[j] = ts[j].replace(`*${n}*をマーク`, `*${n}*を救援でマーク`); ts[w] = null; } }
    // トリプルスリー・30-30に含まれる盗塁数は繰り返さない
    ts.forEach((t, i) => { const m = t && t.match(/(\d+)盗塁(で\*トリプルスリー|\*を記録した)/); if (m && /本塁打/.test(t)) ts.forEach((u, j) => { if (u && j !== i && new RegExp(`(自身最多の|自身初となる|シーズン)\\*${m[1]}盗塁\\*`).test(u)) ts[j] = null; }); });
    ts.forEach((t, i) => { const m = t && t.match(/(\d+)本塁打(?:、\d+盗塁で\*トリプルスリー|・\d+盗塁\*を記録した)/); if (m) ts.forEach((u, j) => { if (u && j !== i && new RegExp(`(自身最多の|自身初の2桁本塁打となる|シーズン)\\*${m[1]}本塁打\\*をマークした`).test(u)) ts[j] = null; }); });
    // リーグ最多の投球回と、自身最多の投球回の文は1つに
    { const i = ts.findIndex(t => t && /^リーグ最多の\*?\d+(\.\d)?イニング\*?を投げた。$/.test(t)); if (i >= 0) { const n = ts[i].match(/\d+/)[0], j = ts.findIndex(t => t && new RegExp(`自身最多となる\\*${n}回`).test(t)); if (j >= 0) { ts[j] = ts[j].replace("自身最多となる", "自身最多で、リーグでも最多となる"); ts[i] = null; } } }
    ts.forEach(t => { if (t) out.push([y, t]); });
  });
  return out;
}
function firstGame(p) {      // 経歴に書けることがない選手は、初めて出場した年を出す
  const npb = st.lg === "npb", rows = careerRows(p), y = rows.length ? rows[0].y : 0;
  return complete(p) && y ? [[String(y), `${npb ? "一軍" : "メジャー"}の公式戦に初めて${st.kind === "pitcher" ? "登板" : "出場"}した。`]] : [];
}
function ageNow(y, m, d) {      // 開いた日の満年齢
  const t = new Date(); return t.getFullYear() - y - ((t.getMonth() + 1 < m || (t.getMonth() + 1 === m && t.getDate() < d)) ? 1 : 0);
}
const withAge = (text) => { const m = String(text).match(/^(\d{4})年(\d+)月(\d+)日$/); return m ? `${text}（${ageNow(+m[1], +m[2], +m[3])}歳）` : text; };
function sourceNote(x, p) {      // 出典は短く。ライセンス(CC BY-SA)は、ページ下の説明に書く
  const page = (x && x.page) || (p.wp && p.wp.t), n = el("div", "note src", "出典：");
  if (!page) { n.appendChild(document.createTextNode("成績データ")); return n; }
  const a = el("a", null, "Wikipedia"); a.href = "https://ja.wikipedia.org/wiki/" + encodeURIComponent(page.replace(/ /g, "_")); a.target = "_blank"; a.rel = "noopener noreferrer"; n.appendChild(a); n.appendChild(document.createTextNode("を参照"));
  return n;
}
const zen = (t) => String(t).replace(/[ 　]?\(/g, "（").replace(/\)/g, "）");      // 選手紹介のカッコは全角にそろえる
function storyBox(x, p) {
  const box = el("div", "story"); box.appendChild(el("p", "one", zen(x.one)));
  const cols = el("div", "cols"), left = el("div"), right = el("div"); cols.appendChild(left); cols.appendChild(right); box.appendChild(cols);      // PCは左にプロフィール・人物、右に経歴。スマホは経歴 → プロフィール → 人物(CSSの order)
  const part = (col, key, title, node) => {      // スマホは経歴だけ開き、ほかは押して開く
    const s = el("section", "s-" + key), d = el("details"), h = el("summary"); d.open = WIDE || key === "hist"; h.appendChild(el("h4", null, title)); d.appendChild(h); d.appendChild(node); s.appendChild(d); col.appendChild(s); };
  let basic = x.basic;
  if (st.lg === "mlb") {      // MLBは英語表記も出す(Wikipediaの欄がない選手は、成績データの英字名)
    const raw = p.en || (/^[\x00-\x7F\u00C0-\u024F\s.'()-]+$/.test(p.name) ? p.name : ""), en = x.en || niceName(raw.replace(/\s*\(.*?\)/g, "")).replace(/^(Cj|Aj|Jj|Tj|Jp|Dj|Jt|Jd)\b/, m => m.toUpperCase());
    if (en) { basic = (basic || []).filter(b => b[0] !== "英語表記"); const at = basic.length && basic[0][0] === "名前" ? 1 : 0; basic.splice(at, 0, ["英語表記", en]); }
  }
  if (basic && basic.length) { const d = el("dl", "basic"); basic.forEach(([k, v]) => { if (k === "体格") { k = "身長・体重"; v = v.replace(/身長約?\s*([\d.]+)\s*cm[、,]\s*体重約?\s*([\d.]+)\s*kg/, "$1cm・$2kg"); } d.appendChild(el("dt", null, k)); d.appendChild(el("dd", null, zen(k === "生年月日" ? withAge(v) : v))); }); part(left, "basic", "プロフィール", d); }
  const hl = (node, text) => { zen(text).split("*").forEach((s, i) => { if (s) node.appendChild(i % 2 ? el("em", "hl", s) : document.createTextNode(s)); }); return node; };      // *で囲んだ所は色を変える
  const u = el("ul"); x.person.forEach(v => u.appendChild(el("li", null, zen(v)))); if (x.person.length) part(left, "person", "人物", u);
  const t = el("ol", "line"); let prev = null, box2 = null; (list => list.length ? list : firstGame(p))(tidy([...x.history, ...(x.more || []), ...(marks => [...marks, ...rareMarks(p, x, marks)])(seasonMarks(p, x))])).sort((a, b) => Number(a[0]) - Number(b[0])).forEach(([y, text]) => {      // 同じ年は、年を1つにまとめる
    if (y !== prev) { const li = el("li"); li.appendChild(el("b", null, y)); box2 = el("div"); li.appendChild(box2); t.appendChild(li); prev = y; }
    box2.appendChild(hl(el("p"), text)); }); if (t.childNodes.length) part(right, "hist", "経歴", t); if (!left.childNodes.length) left.remove(); if (!right.childNodes.length) right.remove(); if (!cols.childNodes.length) cols.remove();
  return box;
}

function card(p, v, ls, rank, pinned) {      // pinned: PCの右側に出す、常に開いたカード
  const c = el("article", "card");
  const top = el("div", "top"); top.setAttribute("role", "button"); top.tabIndex = 0; top.setAttribute("aria-expanded", "false");
  const l = el("div", "who"), nmEl = el("div", "nm");
  nmEl.appendChild(el("span", "rk", rank)); nmEl.appendChild(document.createTextNode(niceName(p.name))); l.appendChild(nmEl);
  const y = st.year === "all" ? latest(p).y : Number(st.year), age = st.lg === "npb" && p.bd ? ageNow(...p.bd.split("-").map(Number)) : null;
  const sub = el("div", "sub"); if (ls.t) { sub.appendChild(teamTag(ls.t)); if (TEAM_COLOR[ls.t]) c.style.setProperty("--tc", TEAM_COLOR[ls.t]); }
  sub.appendChild(document.createTextNode([age != null ? age + "歳" : null, (st.kind === "batter" && st.lg === "npb" && ls.pos) ? posName(ls.pos) : null].filter(Boolean).join(" ・ ") + (st.year === "all" && y < 2026 ? `（${y}年）` : "")));
  if (sub.lastChild.textContent === "" && sub.firstElementChild) sub.firstElementChild.classList.add("solo");      // 後ろに何もないときは「・」を出さない
  l.appendChild(sub);
  top.appendChild(l); c.appendChild(top); c.appendChild(el("span", "arrow", "▾")); { const hl = headline(p, ls), useAi = p.ai && p.ai.ov && ls && ls.y === 2026, ovt = useAi ? p.ai.ov : autoOv(p, ls);
    if ((ls && ls.y === 2026) || ovt) { const o = el("div", "ov" + (hl.dim ? " dim" : "")); if (ls && ls.y === 2026) o.appendChild(bullets(intro(p, ls))); else if (ovt) o.appendChild(bullets(ovt)); c.appendChild(o); } }
  // 3行の小さな表: 表示中の年(または通算) / 初活躍年 / キャリアハイ  — 同じ項目で並べる
  const all = colsNow(), keys = MINI[st.kind].slice(); if (st.key && !keys.includes(st.key)) keys.push(st.key);
  const cols = keys.map(k => all.find(x => x[0] === k)).filter(Boolean);
  const blks = el("div", "blks");
  [[st.year === "all" ? "通算" : `${st.year}年`, v, null], ["初活躍年", firstActive(p), 1], ["キャリアハイ", careerHigh(p), 1]].forEach(([lab, sea, withY]) => {
    const blk = el("div", "blk"), bt = el("div", "bt"); bt.appendChild(document.createTextNode(lab + " ")); if (withY && sea) bt.appendChild(el("b", null, sea.y + "年")); blk.appendChild(bt);
    const g = el("div", "bg");
    cols.forEach(([k, labl, d]) => { const cell = el("div", "bc" + (k === st.key ? " on" : "")); cell.appendChild(el("span", null, labl)); cell.appendChild(el("b", null, sea ? fmt(sea[k], d) : "—")); g.appendChild(cell); });
    blk.appendChild(g); blks.appendChild(blk);
  });
  c.appendChild(blks);
  // スマホ用: 同じ内容を、3行の小さな表にして高さを詰める（PCではCSSで非表示）
  const mt = el("table", "mt"), mh = el("tr"); mh.appendChild(el("th")); cols.forEach(([k, labl]) => mh.appendChild(el("th", (["g", "w", "l"].includes(k) ? "nw " : "") + (k === st.key ? "on" : ""), labl)));
  const mth = el("thead"); mth.appendChild(mh); mt.appendChild(mth); const mb = el("tbody");
  const chs = careerHigh(p);     // キャリアハイが表示中の年と同じでも、必ず2行にして、選手ごとの高さと列の位置を揃える
  [[st.year === "all" ? "通算" : `${st.year}年`, "", v], ["キャリアハイ", chs ? `（${chs.y}年）` : "", chs]].forEach(([name, yr, sea], i) => {
    const r = el("tr"), lc = el("td", "lb" + (i ? " g" : ""));
    lc.appendChild(el("span", "ln", name));
    if (yr) lc.appendChild(el("span", "ly", yr));
    r.appendChild(lc);
    cols.forEach(([k, , d]) => r.appendChild(el("td", k === st.key ? "on" : "", sea ? fmt(sea[k], d) : "—"))); mb.appendChild(r);
  });
  mt.appendChild(mb); c.appendChild(mt);
  const toggle = () => {
    const d = c.querySelector(".det");
    if (d) { d.remove(); c.classList.remove("open"); top.setAttribute("aria-expanded", "false"); return; }
    c.appendChild(detail(p, ls)); c.classList.add("open"); top.setAttribute("aria-expanded", "true");
  };
  if (pinned) { c.classList.add("open"); const d = detail(p, ls), ov = c.querySelector(".ov");
    c.querySelectorAll(".mt, .blks").forEach(x => x.remove());
    const story = storyOf(p);
    if (story || ov) { const sec = el("div", "introsec"); sec.appendChild(el("h3", "b", "選手紹介")); if (story && ov) ov.remove(); sec.appendChild(story ? storyBox(story, p) : ov); sec.appendChild(d.stats); sec.appendChild(sourceNote(story, p)); d.prepend(sec); }
    c.appendChild(d); top.removeAttribute("role"); top.removeAttribute("tabindex"); top.removeAttribute("aria-expanded"); return c; }
  c.addEventListener("click", (e) => { if (e.target.closest(".det,a,button,iframe")) return; toggle(); });
  top.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
  return c;
}

// ---- 条件をURLの # に保存・復元（リロードや共有でも同じ表示になる） ----
const DEFAULT = { lg: "npb", kind: "pitcher", year: "2026", team: "", fa: "", ch: "", q: "" };
const defMin = () => st.kind === "pitcher" ? 10 : 30;
function saveHash() {
  const u = new URLSearchParams();
  Object.keys(DEFAULT).forEach(k => { if (String(st[k]) !== DEFAULT[k]) u.set(k, st[k]); });
  if (st.minw !== defMin()) u.set("minw", st.minw);
  if (st.key !== WEIGHT[st.kind]) u.set("key", st.key);
  if (st.dir !== (lowBetter(st.key) ? 1 : -1)) u.set("dir", st.dir);
  const s = u.toString();
  try { history.replaceState(null, "", location.pathname + location.search + (s ? "#" + s : "")); } catch (e) {}
}
const hashInit = (() => {
  const u = new URLSearchParams(location.hash.slice(1)), o = {};
  if (["npb", "mlb"].includes(u.get("lg"))) st.lg = u.get("lg");
  if (["pitcher", "batter"].includes(u.get("kind"))) st.kind = u.get("kind");
  st.year = u.has("year") ? u.get("year").slice(0, 8) : "2026";
  ["team", "fa", "ch"].forEach(k => { if (u.get(k) != null && u.get(k).length < 20) st[k] = u.get(k); });
  if (u.get("q") != null) { st.q = u.get("q").slice(0, 40); $("#q").value = st.q; }
  if (/^[a-z]{1,6}$/.test(u.get("key") || "")) st.key = u.get("key");
  if (["1", "-1"].includes(u.get("dir"))) st.dir = Number(u.get("dir"));
  if (/^\d{1,4}$/.test(u.get("minw") || "")) o.minw = Number(u.get("minw"));
  if (u.get("id") && u.get("id").length < 60) o.id = u.get("id");
  return o;
})();
function resetFilters() {
  st.q = ""; $("#q").value = ""; st.year = "2026"; st.team = st.fa = st.ch = ""; st.minw = defMin(); st.show = 50;
  fillMin(); fillSelects(); render();
}

// ---- PC: 左に選手の一覧(固定)、右に選んだ選手の詳細。画面の高さいっぱいを使い、左右を別々にスクロールする ----
const APP = true, WIDE = window.matchMedia("(min-width:900px)").matches;      // スマホは、一覧 → 選んだ選手を全画面で表示
const closeDetail = () => document.documentElement.classList.remove("dopen");
addEventListener("popstate", closeDetail);
window.matchMedia("(min-width:900px)").addEventListener("change", () => location.reload());
if (APP) {
  document.documentElement.classList.add("app");
  const app = el("div"), left = el("aside"), main = el("main"), host = el("div"); app.id = "app"; left.id = "left"; main.id = "pane"; host.id = "detail"; left.setAttribute("aria-label", "選手の一覧");
  const bar = $("#bar"); bar.querySelector(".row.main").prepend(el("b", "brand", "選手まとめ"));
  left.appendChild($("#q")); left.appendChild($("#filters")); left.appendChild($(".tools")); left.appendChild($("#wrap"));
  main.appendChild(host); main.appendChild($("footer")); app.appendChild(left); app.appendChild(main); bar.after(app);
}
const seaOf = (p) => st.year === "all" ? latest(p) : p.seasons.find(s => String(s.y) === st.year);
function sideList(list) {
  const side = el("div", "side"), pane = $("#detail");
  const col = colsNow().find(c => c[0] === st.key);
  const show = (i) => {
    const { p, v } = list[i]; st.sel = p.id;
    [...side.children].forEach((b, k) => { b.classList.toggle("on", k === i); if (k === i) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current"); });
    pane.textContent = ""; const c = card(p, v, seaOf(p), i + 1, true); pane.appendChild(c);
    if (!WIDE) { const back = el("button", "back", "‹ 一覧"); back.type = "button"; back.addEventListener("click", closeDetail); c.querySelector(".top").prepend(back); }
    $("#pane").scrollTop = 0;
  };
  list.forEach(({ p, v }, i) => {
    const s = seaOf(p), b = el("button", "item"); b.type = "button"; b.dataset.id = p.id;
    b.appendChild(el("span", "ino", i + 1));
    const who = el("span", "iwho"); who.appendChild(el("span", "in", niceName(p.name)));
    const m = el("span", "im"); if (s.t) m.appendChild(teamTag(s.t)); if (TEAM_COLOR[s.t]) b.style.setProperty("--tc", TEAM_COLOR[s.t]);
    m.appendChild(document.createTextNode(st.kind === "pitcher" ? roleWord(p, s) : (st.lg === "npb" && s.pos ? posName(s.pos) : "野手"))); who.appendChild(m); b.appendChild(who);
    if (col) { const k = el("span", "ik"); k.appendChild(el("b", null, fmt(v[col[0]], col[2]))); k.appendChild(el("span", null, col[1])); b.appendChild(k); }
    b.addEventListener("click", () => { show(i); if (!WIDE) { document.documentElement.classList.add("dopen"); } $("#pane").scrollTop = 0; });
    side.appendChild(b);
  });
  closeDetail();
  const at = list.findIndex(x => x.p.id === st.sel);      // PCは、選ぶまで案内を出す(選んだ後は、絞り込みを変えてもその選手を残す)
  if (WIDE) { if (at >= 0) show(at); else pane.appendChild(el("div", "pick", "左の一覧から選手を選んでください")); }
  return side;
}

function render() {
  updFtog();
  const list = filtered();
  $("#count").textContent = `${list.length}人`;
  const wrap = $("#wrap"); wrap.textContent = "";
  if (APP) $("#detail").textContent = "";
  saveHash();
  if (!list.length) { const e = el("div", "empty", "該当する選手がいません。"); const b = el("button", "more", "条件をリセット"); b.type = "button"; b.addEventListener("click", resetFilters); e.appendChild(el("br")); e.appendChild(b); wrap.appendChild(e); return; }
  if (APP) { wrap.appendChild(sideList(list)); return; }
  const box = el("div", "list");
  list.slice(0, st.show).forEach(({ p, v }, i) => box.appendChild(card(p, v, st.year === "all" ? latest(p) : p.seasons.find(s => String(s.y) === st.year), i + 1)));
  wrap.appendChild(box);
  if (list.length > st.show) { const m = el("button", "more", `もっと見る（残り${list.length - st.show}人）`); m.type = "button"; m.addEventListener("click", () => { st.show += 50; render(); }); wrap.appendChild(m); }
}

function updFtog() {
  const n = (st.year !== "2026" ? 1 : 0) + (st.team ? 1 : 0) + (st.fa ? 1 : 0) + (st.ch ? 1 : 0);
  $("#ftog").textContent = n ? `絞り込み(${n})` : "絞り込み";
}
$("#ftog").addEventListener("click", () => { const o = $("#bar").classList.toggle("fopen"); $("#ftog").setAttribute("aria-expanded", String(o)); });
function fillSort() {
  const sel = $("#sort"); sel.textContent = "";
  colsNow().filter(c => c[0] === st.key || players.filter(p => { const v = view(p); return v && v[c[0]] != null; }).length >= 10).forEach(([k, l]) => { const o = el("option", null, "並べ替え: " + l);     // 表示中の年に、10人以上に値がある項目だけ選べる
    o.value = k; sel.appendChild(o); });
  sel.value = st.key; $("#dir").textContent = st.dir < 0 ? "高い順" : "低い順";
}

function fillSelects() {
  const ys = [...new Set(players.flatMap(p => p.seasons.map(s => s.y)))].sort((a, b) => b - a);
  const y = $("#year"); y.textContent = "";
  [["all", "在籍年: 全期間"], ...ys.map(v => [String(v), `${v}年に在籍`])].forEach(([v, l]) => { const o = el("option", null, l); o.value = v; y.appendChild(o); });
  if (!["all", ...ys.map(String)].includes(st.year)) st.year = "all";
  y.value = st.year; fillTeamRole();
}
function opts(sel, list, cur) { sel.textContent = ""; list.forEach(([v, l]) => { const o = el("option", null, l); o.value = v; sel.appendChild(o); }); sel.value = list.some(x => x[0] === cur) ? cur : list[0][0]; return sel.value; }
function fillTeamRole() {
  const ss = players.flatMap(p => p.seasons.filter(s => st.year === "all" || String(s.y) === st.year));
  st.team = opts($("#team"), [["", "チーム: 全チーム"], ...[...new Set(ss.map(s => s.t).filter(Boolean))].sort().map(t => [t, t])], st.team);
  const ys = [...new Set(players.flatMap(p => p.seasons.map(s => s.y)))].sort((a, b) => b - a);
  st.fa = opts($("#fa"), [["", "初活躍年: 指定なし"], ...ys.map(y => [String(y), `${y}年に初活躍`])], st.fa);
  st.ch = opts($("#ch"), [["", "キャリアハイ: 指定なし"], ...ys.map(y => [String(y), `${y}年がキャリアハイ`])], st.ch);
}
function fillMin() {
  const m = $("#minw"), pit = st.kind === "pitcher"; m.textContent = "";
  [[0, pit ? "投球回: 指定なし" : "打席: 指定なし"], ...(pit ? [10, 30, 50, 100] : [30, 100, 200, 400]).map(v => [v, (pit ? "投球回 " : "打席 ") + v + " 以上"])].forEach(([v, l]) => { const o = el("option", null, l); o.value = v; m.appendChild(o); });
  m.value = String(st.minw); if (m.value !== String(st.minw)) { st.minw = defMin(); m.value = String(st.minw); }
}
function pressed() { document.querySelectorAll("#lg button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === st.lg)); document.querySelectorAll("#kind button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === st.kind)); }

// 一覧の数字・並び替え・絞り込みも、年度別成績の表(Wikipedia。2026年の未掲載分は手元の値)にそろえる。生年月日もWikipediaの値を使う
let JA_NAMES = null;      // MLBの選手名の日本語表記(data/hub/names_mlb.json)。表記が確認できない選手は英字のまま
async function loadNames() {
  if (JA_NAMES) return; try { const r = await fetch("data/hub/names_mlb.json?v=20270103j"); JA_NAMES = r.ok ? await r.json() : {}; } catch (e) { JA_NAMES = {}; }
}
function unifyWiki(list) {
  const wy = WY[`${st.lg}_${st.kind}`] || {}, story = STORY[st.lg] || {};
  list.forEach(p => {
    if (st.lg === "mlb" && (JA_NAMES || {})[p.id]) { p.en = p.name; p.name = JA_NAMES[p.id]; }      // 検索は英字でもできる
    const w = wy[p.id], b = (((story[p.id] || {}).basic || []).find(x => x[0] === "生年月日") || [])[1], m = String(b || "").match(/^(\d{4})年(\d+)月(\d+)日/);
    const born = (w && w.born) || (m && `${m[1]}-${m[2].padStart(2, "0")}-${m[3].padStart(2, "0")}`);
    if (born) p.bd = born;
    const rows = w ? w.rows : [], table = rows.filter(r => !r.own);
    if (!table.length) return;      // 表がない選手は、手元の値のまま
    const last = table[table.length - 1].y, own = new Map(p.seasons.map(s => [s.y, s]));
    const merged = rows.map(r => { const o = own.get(r.y), x = { ...(o || {}), ...r }; x.t = o && o.t ? o.t : String(r.t || "").split("・")[0]; return x; });
    p.seasons.forEach(s => { if (s.y > last && !merged.some(x => x.y === s.y)) merged.push(s); });
    p.seasons = merged.sort((a, b2) => a.y - b2.y);
  });
  return list;
}
async function load() {
  pressed(); const key = `${st.lg}_${st.kind}`;
  $("#wrap").textContent = ""; $("#wrap").appendChild(el("div", "empty", "読み込み中…"));
  try {
    if (!cache[key]) { const r = await fetch(`data/hub/${key}.json?v=20270103j`); if (!r.ok) throw new Error(r.status); const raw = (await r.json()).players; await Promise.all([loadStories(), loadWiki(), loadNames()]); cache[key] = unifyWiki(raw); }
  } catch (e) { $("#wrap").textContent = ""; $("#wrap").appendChild(el("div", "empty", "データを読み込めませんでした")); return; }
  Object.keys(peerCache).forEach(k => delete peerCache[k]); players = cache[key] = mergeTwins(cache[key]); have = new Set(players.flatMap(p => p.seasons.flatMap(x => Object.keys(x))));
  if (!colsNow().some(c => c[0] === st.key)) { st.key = WEIGHT[st.kind]; st.dir = -1; }
  st.minw = hashInit.minw != null ? hashInit.minw : defMin(); hashInit.minw = null; fillSort(); fillMin(); fillSelects(); st.show = 50; await Promise.all([loadProfiles(), loadStories(), loadWiki()]); render();
  if (hashInit.id) {      // カレンダーなどから、選手を指定して開いた
    const id = hashInit.id; hashInit.id = null; st.minw = 0; fillMin(); render();
    const b = [...document.querySelectorAll(".item")].find(x => x.dataset.id === id); if (b) { b.click(); b.scrollIntoView({ block: "center" }); }
  }
  (window.requestIdleCallback || ((f) => setTimeout(f, 800)))(() => { loadFeat(); loadVideos(); });
}
$("#lg").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { st.lg = b.dataset.v; st.team = ""; st.fa = ""; st.ch = ""; load(); } });
$("#kind").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { st.kind = b.dataset.v; st.team = ""; st.fa = ""; st.ch = ""; load(); } });
$("#year").addEventListener("change", (e) => { st.year = e.target.value; fillTeamRole(); fillSort(); st.show = 50; render(); });
$("#team").addEventListener("change", (e) => { st.team = e.target.value; st.show = 50; render(); });
$("#fa").addEventListener("change", (e) => { st.fa = e.target.value; st.show = 50; render(); });
$("#ch").addEventListener("change", (e) => { st.ch = e.target.value; st.show = 50; render(); });
$("#minw").addEventListener("change", (e) => { st.minw = Number(e.target.value); st.show = 50; render(); });
$("#q").addEventListener("input", (e) => { st.q = e.target.value.trim(); st.show = 50; render(); });
function resort() {      // 並びを変えたら、一覧の一番上から(PCは1人目を表示)
  fillSort(); st.show = 50; st.sel = null; render(); $("#wrap").scrollTop = 0; scrollTo(0, 0);
}
$("#sort").addEventListener("change", (e) => { st.key = e.target.value; st.dir = lowBetter(st.key) ? 1 : -1; resort(); });
$("#dir").addEventListener("click", () => { st.dir = -st.dir; resort(); });
load();
{ // スマホ: 下へスクロールで上部バーを隠し、上へ戻すと出す。一定以上進んだら「先頭へ」ボタンを出す
  const bar = $("#bar"), top = $("#top"), mq = window.matchMedia("(max-width:899px)"); let last = 0;
  addEventListener("scroll", () => {
    const y = Math.max(0, scrollY), dy = y - last; last = y;
    top.classList.toggle("on", y > 900);
    if (!mq.matches || bar.classList.contains("fopen") || document.activeElement === $("#q")) { bar.classList.remove("hide"); return; }
    if (y < 120 || dy < -6) bar.classList.remove("hide"); else if (dy > 6) bar.classList.add("hide");
  }, { passive: true });
  top.addEventListener("click", () => scrollTo({ top: 0, behavior: "smooth" }));
  // 開いたカードの選手名を固定する位置(上部バーの高さ。バーが隠れている間は0)
  const stick = () => document.documentElement.style.setProperty("--barh", (bar.classList.contains("hide") ? 0 : bar.offsetHeight) + "px");
  new MutationObserver(stick).observe(bar, { attributes: true, attributeFilter: ["class"] });
  new ResizeObserver(stick).observe(bar); stick();
}

