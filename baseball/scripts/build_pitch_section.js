// 投手カード(pitcher-cards.html)の「シーズン球種別成績」の表示を、そのまま選手まとめで使えるように書き出す。
// JSは関数・定数を原文のまま抜き出し、CSSは該当する規則だけを .pcs の中に閉じ込める。pitcher-cards.html の表示を変えたら実行し直す。
// 使い方: (docs を http://localhost:8766 で配信した状態で) node baseball/scripts/build_pitch_section.js
const fs = require("fs"); const { chromium } = require("playwright");
const src = fs.readFileSync("docs/baseball/pitcher-cards.html", "utf8").split("\n");
function grab(re, end) {
  const i = src.findIndex(l => re.test(l)); if (i < 0) throw new Error("見つからない " + re);
  if (end === null) return src[i];
  let j = i; while (!end.test(src[j])) j++; return src.slice(i, j + 1).join("\n");
}
const fn = n => grab(new RegExp("^function " + n + "\\("), /^}/);
const arr = n => grab(new RegExp("^const " + n + " = \\["), /^\]/);
const obj = n => grab(new RegExp("^const " + n + " = \\{"), /^\}/);
const one = n => grab(new RegExp("^const " + n + " = "), null);
const js = [fn("escapeHtml"), one("MOBILE_LAYOUT_MQ"), one("isMobileLayout"), one("LANDSCAPE_NARROW_MQ"), one("isLandscapeNarrow"), fn("sectionHeader"),
  arr("PMIX_METRICS_BASE"), arr("PMIX_METRICS_VEL"), arr("PMIX_METRICS_HIT"), arr("PMIX_METRICS_MLB_EXTRA"), fn("currentPmixMetrics"), fn("fmtMetricVal"),
  obj("TIER_COLOR"), obj("TIER_TEXT_COLOR"), fn("rankBadgeHtml"), fn("tierFromRank"), fn("cellTier"), one("PITCH_COLORS"), fn("pitchColor"), fn("pitchDetailTableHtml")].join("\n");
(async () => {
  const b = await chromium.launch(); const p = await b.newPage(); await p.route(/\.gz|\.json/, r => r.abort());
  await p.goto("http://localhost:8766/baseball/pitcher-cards.html"); await p.waitForTimeout(500);
  const css = await p.evaluate(() => {
    const want = /\.(pmix|rk\b|hand-toggle|hand-btn|season-pmix|section-title|section-body|section-pitchdetail|section\b)/;
    const scope = s => s.split(",").map(x => x.trim()).filter(x => want.test(x)).map(x => ".pcs " + x.replace(/^(body|html)[^ ]* /, "")).join(", ");
    const walk = rules => [...rules].map(r => {
      if (r.selectorText) { const s = scope(r.selectorText); return s ? `${s}{ ${r.style.cssText} }` : ""; }
      if (r.media) { const inner = walk(r.cssRules); return inner ? `@media ${r.media.mediaText}{\n${inner}\n}` : ""; }
      return "";
    }).filter(Boolean).join("\n");
    const vars = [...document.styleSheets[0].cssRules].filter(r => r.selectorText === ":root").map(r => r.style.cssText).join(" ");
    return `.pcs{ ${vars} }\n.pcs *{ box-sizing:border-box; }\n` + walk(document.styleSheets[0].cssRules);
  });
  await b.close();
  const out = `// 自動生成(baseball/scripts/build_pitch_section.js)。直接編集しない。元は pitcher-cards.html。
window.PitchSection = (function () {
let currentLeague = "npb";
${js}
const CSS = ${JSON.stringify(css)};
let styled = false;
// d: 投手ごとの数値データ, tags: { all: {球種: 特徴}, vsR: ..., vsL: ... }
function render(host, d, league, tags) {
  if (!styled) { const s = document.createElement("style"); s.textContent = CSS; document.head.appendChild(s); styled = true; }
  currentLeague = league;
  const ranks = hand => hand === "all" ? (d.rankings || {}) : ((d.rankings_by_hand || {})[hand] || {});
  const table = hand => pitchDetailTableHtml((d.season_pitch_detail || {})[hand], d.season_totals && d.season_totals[hand], undefined, (tags && tags[hand]) || undefined, ranks(hand));
  host.innerHTML = '<div class="section section-pitchdetail">' + sectionHeader({ bar: "var(--blue)", label: "シーズン球種別成績", labelColor: "var(--text-bright)" }) +
    '<div class="section-body"><div class="hand-toggle season-pmix-hand-toggle"><button class="hand-btn active" data-hand="all">全体</button><button class="hand-btn" data-hand="vsR">対右</button><button class="hand-btn" data-hand="vsL">対左</button></div><div class="pmix-wrap">' + table("all") + "</div></div></div>";
  const bar = host.querySelector(".hand-toggle"), wrap = host.querySelector(".pmix-wrap"), title = host.querySelector(".section-title");
  bar.addEventListener("click", e => { const btn = e.target.closest(".hand-btn"); if (!btn) return; bar.querySelectorAll(".hand-btn").forEach(b => b.classList.remove("active")); btn.classList.add("active"); wrap.innerHTML = table(btn.dataset.hand); });
  title.addEventListener("click", () => { const body = title.nextElementSibling, c = body.classList.toggle("collapsed"); title.querySelector(".chev").style.transform = c ? "rotate(-90deg)" : "rotate(0deg)"; });
}
return { render };
})();
`;
  // 選手まとめ側の .bar(上部の操作欄)・.rk(順位の番号札)と名前がぶつかるので、こちらを言い換える
  const safe = out.replace(/class="bar"/g, 'class="sbar"').replace(/class="rk/g, 'class="prk').replace(/(\.pcs[^{}]*?)\.bar\b/g, "$1.sbar").replace(/(\.pcs[^{}]*?)\.rk\b/g, "$1.prk").replace(/(\.pcs[^{}]*?)\.rk\b/g, "$1.prk");
  fs.writeFileSync("docs/baseball/pitch-section.js", safe); console.log("JS", out.length, "CSS", css.length);
})();
