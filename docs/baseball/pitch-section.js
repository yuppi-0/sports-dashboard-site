// 自動生成(baseball/scripts/build_pitch_section.js)。直接編集しない。元は pitcher-cards.html。
window.PitchSection = (function () {
let currentLeague = "npb";
function escapeHtml(s){
  return String(s ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  }[c]));
}
const MOBILE_LAYOUT_MQ = window.matchMedia("(max-width:720px), (orientation: landscape) and (max-height: 500px)");
const isMobileLayout = () => MOBILE_LAYOUT_MQ.matches;
const LANDSCAPE_NARROW_MQ = window.matchMedia("(orientation: landscape) and (max-height: 500px)");
const isLandscapeNarrow = () => LANDSCAPE_NARROW_MQ.matches;
function sectionHeader({bar, label, labelColor, sub}){
  return `
    <div class="section-title" data-toggle="1">
      <span class="sbar" style="background:${bar}"></span>
      <span class="label" style="color:${labelColor}">${label}</span>
      ${sub ? `<span class="sub">${sub}</span>` : ""}
      <span class="chev">︾</span>
    </div>
  `;
}
const PMIX_METRICS_BASE = [
  { key:"swstr_pct",  tierKey:"空振り率_ランク",         label:"空振り率",      unit:"%",   decimals:1, width:104 },
  { key:"chase_pct",  tierKey:"ゾーン外スイング率_ランク", label:"ボール球SW%",   unit:"%",   decimals:1, width:104 },
  { key:"strike_pct", tierKey:"ストライク率_ランク",       label:"ストライク率",  unit:"%",   decimals:1, width:104 },
  { key:"zone_pct",   tierKey:"ゾーン率_ランク",          label:"ゾーン率",      unit:"%",   decimals:1, width:104 },
  { key:"gb_pct",     tierKey:"GB%_ランク",              label:"ゴロ率",        unit:"%",   decimals:1, width:104 },
];
const PMIX_METRICS_VEL = [
  { key:"avg_vel", tierKey:"平均球速_ランク", label:"平均球速", unit:"km/h", decimals:1, width:108 },
  { key:"max_vel", tierKey:"最高球速_ランク", label:"最高球速", unit:"km/h", decimals:1, width:108 },
];
const PMIX_METRICS_HIT = [
  { key:"hit_pct", label:"被打率", unit:"%", decimals:1, width:90, format:"avg", useRankTier:true },
  // 被長打割合＝長打（2塁打以上）÷打数。被打率と同じ分母なので並べて読める
  { key:"xbh_pct", label:"被長打割合", unit:"%", decimals:1, width:100, format:"avg", useRankTier:true },
];
const PMIX_METRICS_MLB_EXTRA = [
  { key:"xwoba",    tierKey:"xwOBA_ランク",      label:"xwOBA",    unit:"",    decimals:3, width:78,
    hint:"打球の速度・角度から見た被打撃の質。低いほど良い" },
  { key:"avg_spin", label:"回転数",   unit:"rpm", decimals:0, width:86, noTotal:true, useRankTier:true,
    hint:"スプリット・フォーク・チェンジアップ等は低いほど、それ以外は高いほど上位" },
  { key:"vaa",      label:"VAA",      unit:"°",   decimals:1, width:66, noTotal:true, useRankTier:true,
    hint:"ホーム到達時の縦の入射角。フォーシームは浅い（0に近い）ほど、それ以外は急なほど上位" },
  { key:"ivb",      label:"縦変化量", unit:"cm",  decimals:1, width:84, noTotal:true, useRankTier:true,
    hint:"重力を除いた縦の変化量（＋はホップ方向）。フォーシーム・カットは大きいほど、それ以外は小さい（落ちる）ほど上位" },
  { key:"hb",       label:"横変化量", unit:"cm",  decimals:1, width:84, noTotal:true, useRankTier:true,
    hint:"横の変化量（＋は投手の腕側、−はグラブ側）。向きを問わず大きく動くほど上位" },
  { key:"ext",      tierKey:"Extension_ランク",  label:"Extension", unit:"m",  decimals:2, width:84,
    hint:"リリースの打者寄りの位置。長いほど体感速度が上がるため上位" },
];
function currentPmixMetrics(){
  return currentLeague === "mlb"
    ? [...PMIX_METRICS_BASE, ...PMIX_METRICS_VEL, ...PMIX_METRICS_HIT, ...PMIX_METRICS_MLB_EXTRA]
    : [...PMIX_METRICS_BASE, ...PMIX_METRICS_VEL, ...PMIX_METRICS_HIT];
}
function fmtMetricVal(m, v){
  if(v == null || Number.isNaN(v)) return "—";
  if(m.format === "avg"){
    // 打率のような「.038」表記（先頭の"0"を落とす）。値は%表記（例:3.8）で来るので100で割る
    const s = (+v / 100).toFixed(3);
    return s.startsWith("0.") ? s.slice(1) : s;
  }
  return (+v).toFixed(m.decimals) + (m.unit || "");
}
const TIER_COLOR = {
  top15: "rgba(18,165,178,0.40)", top30: "rgba(18,165,178,0.25)", top40: "rgba(18,165,178,0.12)",
  mid: "", bot60: "rgba(238,122,151,0.10)", bot70: "rgba(238,122,151,0.18)", bot85: "rgba(238,122,151,0.38)"
};
const TIER_TEXT_COLOR = {
  top15: "#5EEAD4", top30: "#7FD8CD", top40: "#A9DAD5",
  mid: "", bot60: "#E9B8C4", bot70: "#F59AB1", bot85: "#FFA6BD"
};
function rankBadgeHtml(rk){
  if(!rk) return "";
  if(rk.rank == null) return `<div class="prk none">-</div>`;
  const tier = tierFromRank(rk) || "mid";
  return `<div class="prk t-${tier}">${rk.rank}位/${rk.total}人中</div>`;
}
function tierFromRank(rk){
  if(!rk || rk.rank == null || !rk.total) return null;
  const pos = rk.rank / rk.total; // 上位から何%の位置か（1位/100人中=1%）
  if(pos <= 0.15) return "top15";
  if(pos <= 0.30) return "top30";
  if(pos <= 0.40) return "top40";
  if(pos <= 0.60) return "mid";
  if(pos <= 0.70) return "bot60";
  if(pos <= 0.85) return "bot70";
  return "bot85";
}
function cellTier(p, m){
  const rk = p.ranks && p.ranks[m.key];
  if(rk) return tierFromRank(rk);
  if(m.useRankTier) return null;
  return m.tierKey ? p[m.tierKey] : null;
}
const PITCH_COLORS = ["#34D399","#FB923C","#F87171","#EC4899","#A78BFA","#60A5FA","#FBBF24","#22D3EE"];
function pitchColor(i){ return PITCH_COLORS[i % PITCH_COLORS.length]; }

// ── カウント別配球（球種選択割合＋クリックで切り替えるストライク率/空振り率/見逃し率）──
// export_llm_input.py 側でseason_pitch_detailの各球種行に "cbs"（カウント別集計。
// {count: {c,sw,fo,lo,ba,ou,hi}}）が入っている前提。まだ無い（run.py未再実行の）
// 古いJSONの場合は、その旨を表示するだけにして他の表示は壊さない。
// 列の並びはストライク数ごとにまとめる（0ストライク → 1ストライク → 2ストライク、各グループ内はボール数順）。
// 4列ずつのグループ見出し・区切り線（countTheadHtml / CSSの .count-grp-*）はこの並びが前提。
const COUNT_KEYS = ["0-0","1-0","2-0","3-0","0-1","1-1","2-1","3-1","0-2","1-2","2-2","3-2"];
const COUNT_STRIKE_GROUPS = [
  { label: "0ストライク", cls: "count-grp-0" },
  { label: "1ストライク", cls: "count-grp-1" },
  { label: "2ストライク", cls: "count-grp-2" },
];
// 2つの表（球種別カウント割合／球種別ストライク・空振り・見逃し率）で列幅を完全に揃えるための共通定数
// ラベル列の幅はシーズン球種別成績の表（pitchDetailTableHtml）の1列目と揃え（104px）、
// 横スクロール開始位置の見た目・固定表示の挙動を統一する。
// ラベル列の幅：以前はシーズン球種別成績の表の1列目（104px）に揃えていたが、
// 「ゾーン内スイング率」「ボール球空振り率」のような長い指標名が見切れてしまうため、
// この2つの表専用にもう少し広げた（球種別カウント割合の「球種」列もこれで同じ幅になる）。
const COUNT_TABLE_LABEL_W = 148, COUNT_TABLE_COL_W = 52;
function countTableColgroupHtml(){
  return `<colgroup><col style="width:${COUNT_TABLE_LABEL_W}px">${COUNT_KEYS.map(() => `<col style="width:${COUNT_TABLE_COL_W}px">`).join("")}</colgroup>`;
}
function pitchDetailTableHtml(pitches, trueTotal, metricsOverride, tagsByName, totalsRanks){
  if(!pitches || !pitches.length){
    return `<div style="padding:16px;text-align:center;color:var(--text-dim);font-size:12px">データなし</div>`;
  }
  const metrics = metricsOverride || currentPmixMetrics();
  const showTagCol = !!tagsByName;
  const tc = pitches.reduce((s,m)=>s+(m.count||0), 0);
  // ゴロ率(gb_pct)の本来の分母は「打球数」、ボール球SW%(chase_pct)の本来の分母は
  // 「ゾーン外投球数」で、どちらも投球数(count)そのものではない。それぞれ専用の
  // 実数フィールド（gb_n/oz_n）があればそちらで加重し、無い（古い形式の）データの
  // 場合のみ投球数で代用する。
  // ただし本来は、球種別内訳から再度加重平均するより、シーズン全体を直接集計した
  // 実数（trueTotal。season_totalsから渡される）をそのまま使う方が正確
  // （一部の打席で球種が特定できず球種別内訳から漏れるケースがあっても影響を受けない）。
  // trueTotalが無い場合（試合単位のログ表示など）のみ、フォールバックとして
  // 球種別内訳からの加重平均を使う。
  const TRUE_TOTAL_KEY = { swstr_pct: "空振り率", chase_pct: "ゾーン外スイング率", strike_pct: "ストライク率", zone_pct: "ゾーン率", gb_pct: "ゴロ率", hit_pct: "被打率", xbh_pct: "被長打割合" };
  const WEIGHT_FIELD = { gb_pct: "gb_n", chase_pct: "oz_n", hit_pct: "ab_n", xbh_pct: "ab_n" };
  // 被打率は打数(ab_n)で加重しないと意味が変わってしまう（＝合計被安打÷合計打数にならない）ので、
  // ab_nが無い古いデータの場合は投球数で代用せず「—」にする。
  const STRICT_WEIGHT = new Set(["hit_pct", "xbh_pct"]);
  const wavg = (key) => {
    if(trueTotal){
      const tKey = TRUE_TOTAL_KEY[key];
      if(tKey && trueTotal[tKey] != null) return trueTotal[tKey];
    }
    const wField = WEIGHT_FIELD[key];
    const withVal = pitches.filter(m => m[key] != null);
    const weightOf = (m) => {
      if(wField && m[wField] != null) return m[wField];
      if(STRICT_WEIGHT.has(key)) return 0;
      return m.count || 0;
    };
    const wsum = withVal.reduce((s,m)=>s+weightOf(m), 0);
    return wsum > 0 ? withVal.reduce((s,m)=>s+(m[key]*weightOf(m)), 0) / wsum : null;
  };
  const maxVel = pitches.reduce((mx,m) => (m.max_vel != null && m.max_vel > mx) ? m.max_vel : mx, 0);
  // スマホ（縦・横どちらも）は画面が限られるので、この表の列幅・行間・文字を一回り詰め、
  // さらに「投球割合」列を独立させず「投球数」列の下にカッコ書きで統合して列数自体を減らす
  // （横スクロール量そのものを減らす）。PC表示は従来通り2列に分けたまま。
  // 球種名・投球数の2列は、縮小率(WSCALE)の対象にせず縦向きスマホの実測サイズに合わせて
  // 直接小さめの固定値にする。ただし球種名は「ストレート」「スライダー」「ツーシーム」など
  // 5文字までの代表的な球種名は絶対に見切れないよう、5文字＋色丸アイコンが収まる幅を確保する
  // （6文字以上の長い球種名は見切れても許容する）。
  const compact = isMobileLayout();
  const WSCALE = compact ? 0.7 : 1;
  const sw = (px) => Math.round(px * WSCALE);
  const C1 = compact ? 82 : 104;
  const C2 = compact ? 54 : 52; // compact時は投球数セルに割合も同居させるので若干広げる
  const C3 = sw(80); // 「投球割合」列は「空振り率」列と同じ幅に揃える（PMIX_METRICS_BASEのswstr_pct.width=80と一致させる）
  // 「特徴」タグ列は、折り返しも省略もせず1行のまま全文を見せたいので、固定幅にせず、
  // 実際にこの表に出てくるタグ文字列のうち最長のものが1行に収まる幅を都度計算する
  // （タグは選手・球種によって長さがまちまちなので、決め打ちの固定幅だと長いタグで
  // 見切れたり、逆に短いタグしか無いのに無駄に広くなったりする）。収まりきらない分は
  // 表全体の横スクロールで見られればよく、この列自体では折り返し・省略はしない。
  // 文字幅の見積もりは安全側に少し余裕を持たせ（実測より広めに）、それでも万一ズレて
  // 幅が足りなかった場合に備えてCSS側でもoverflow:hidden/text-overflow:ellipsisを使わず
  // overflow:visibleにしているため、"…"のような省略記号が出ることはない。
  const TAG_FONT_PX = compact ? ((typeof isLandscapeNarrow === "function" && isLandscapeNarrow()) ? 8.5 : 9) : 10;
  const TAG_CHAR_PX = TAG_FONT_PX * 1.15; // 和文フォントは字体により全角1em強のことがあるため、少し余裕を持たせる
  const TAG_PAD_PX = (compact ? 22 : 26) + 10; // タグ（バッジ）自体の左右padding＋セルpadding＋安全マージン
  const maxTagLen = showTagCol
    ? Math.max(0, ...pitches.map(p => (tagsByName[p.name] || "").length))
    : 0;
  const TAG_COL_WIDTH = showTagCol ? Math.max(compact ? 74 : 90, Math.ceil(maxTagLen * TAG_CHAR_PX) + TAG_PAD_PX) : 0;
  const countCellHtml = (count, pct) => compact
    ? `<span class="pmix-count-main">${count ?? "—"}</span>${pct != null ? `<span class="pmix-count-sub">(${pct}%)</span>` : ""}`
    : `${count ?? "—"}`;
  // table-layout:fixedは、テーブル自身の幅がautoのままだと内容の長さに引っ張られて列幅がズレてしまう
  // （固定列の位置計算の前提が崩れ、スクロール時に他の値が透けて見える原因になる）ため、
  // 列幅の合計と完全に一致する幅をここで計算してテーブルに明示的に指定する。
  const totalWidth = C1 + C2 + (compact ? 0 : C3) + metrics.reduce((s,m) => s + sw(m.width), 0) + (showTagCol ? TAG_COL_WIDTH : 0);
  const rows = pitches.map((p,i) => `
    <tr>
      <td style="width:${C1}px"><span class="pmix-pname"><span class="pmix-dot" style="background:${pitchColor(i)}"></span>${escapeHtml(p.name)}</span></td>
      <td style="width:${C2}px;left:${C1}px">${countCellHtml(p.count, p.pct)}</td>
      ${compact ? "" : `<td style="width:${C3}px"><span class="pmix-val">${p.pct != null ? p.pct + "%" : "—"}</span></td>`}
      ${metrics.map(m => {
        const v = p[m.key];
        const tier = cellTier(p, m);
        const bg = tier ? (TIER_COLOR[tier] || "") : "";
        return `<td style="width:${sw(m.width)}px;background:${bg}"><span class="pmix-val">${fmtMetricVal(m, v)}</span>${rankBadgeHtml(p.ranks && p.ranks[m.key])}</td>`;
      }).join("")}
      ${showTagCol ? `<td class="pmix-tag-cell" style="width:${TAG_COL_WIDTH}px">${tagsByName[p.name] ? `<span class="pmix-tag">${escapeHtml(tagsByName[p.name])}</span>` : "—"}</td>` : ""}
    </tr>
  `).join("");
  return `
    <div class="pmix-scroll${compact ? ' pmix-scroll-compact' : ''}">
      <table class="pmix-table" style="width:${totalWidth}px">
        <thead><tr><th style="width:${C1}px">球種</th><th style="width:${C2}px;left:${C1}px">投球数</th>${compact ? "" : `<th style="width:${C3}px">投球割合</th>`}${metrics.map(m => `<th style="width:${sw(m.width)}px"${m.hint ? ` title="${escapeHtml(m.hint)}"` : ""}>${m.label}</th>`).join("")}${showTagCol ? `<th style="width:${TAG_COL_WIDTH}px">特徴</th>` : ""}</tr></thead>
        <tbody>${rows}</tbody>
        <tfoot><tr><td style="width:${C1}px">合計</td><td style="width:${C2}px;left:${C1}px">${countCellHtml(tc, compact ? 100 : null)}</td>${compact ? "" : `<td style="width:${C3}px"><span class="pmix-val">100%</span></td>`}${metrics.map(m => {
          const rk = totalsRanks && totalsRanks[m.key];
          if(m.key === "max_vel") return `<td style="width:${sw(m.width)}px"><span class="pmix-val">${maxVel > 0 ? maxVel + "km/h" : "—"}</span></td>`;
          if(m.noTotal) return `<td style="width:${sw(m.width)}px"><span class="pmix-val">—</span></td>`;
          const tier = tierFromRank(rk);
          const bg = tier ? (TIER_COLOR[tier] || "") : "";
          return `<td style="width:${sw(m.width)}px;background:${bg}"><span class="pmix-val">${fmtMetricVal(m, wavg(m.key))}</span>${rankBadgeHtml(rk)}</td>`;
        }).join("")}${showTagCol ? `<td style="width:${TAG_COL_WIDTH}px"></td>` : ""}</tr></tfoot>
      </table>
    </div>
  `;
}
const CSS = ".pcs{ --bg: #05080F; --panel: #0F1B2E; --panel-alt: #111F33; --border: rgba(59,130,246,0.16); --text: #E2E8F0; --text-dim: #94A3B8; --text-bright: #F1F5F9; --green: #10B981; --green-text: #6EE7B7; --red: #F87171; --red-text: #FCA5A5; --blue: #3B82F6; --blue-text: #93C5FD; --amber: #F59E0B; --amber-text: #FCD34D; }\n.pcs *{ box-sizing:border-box; }\n.pcs .section{ border-radius: 10px; padding: 12px 14px; margin-bottom: 10px; text-align: left; }\n.pcs .section-type{ background: var(--panel); }\n.pcs .section-strength{ background: var(--panel-alt); border: 1px solid rgba(16, 185, 129, 0.25); }\n.pcs .section-weakness{ background: rgb(34, 20, 23); border: 1px solid rgba(248, 113, 113, 0.25); }\n.pcs .section-pitchdetail{ background: var(--panel); }\n.pcs .section-coursedist{ background: var(--panel); }\n.pcs .section-countpattern{ background: var(--panel); }\n.pcs .section-gamelog{ background: var(--panel); border: 1px solid rgba(148, 163, 184, 0.15); }\n.pcs .section-profile{ background: var(--panel); border: 1px solid rgba(148, 163, 184, 0.15); }\n.pcs .section-title{ display: flex; align-items: center; gap: 6px; margin-bottom: 9px; cursor: pointer; user-select: none; }\n.pcs .section-title .sbar{ width: 3px; height: 13px; border-radius: 2px; flex-shrink: 0; }\n.pcs .section-title .label{ font-size: 11px; font-weight: 700; letter-spacing: 0.05em; }\n.pcs .section-title .sub{ font-size: 10px; color: var(--text-dim); margin-left: 2px; }\n.pcs .section-title .toggle-hint{ margin-left: auto; font-size: 10px; color: rgb(100, 116, 139); }\n.pcs .section-title .chev{ margin-left: auto; color: rgb(100, 116, 139); font-size: 11px; transition: transform 0.15s; }\n.pcs .section-body{ overflow: hidden; }\n.pcs .section-body.collapsed{ display: none; }\n.pcs .hand-toggle{ display: flex; gap: 4px; margin-bottom: 10px; }\n.pcs .hand-toggle button{ border-width: medium; border-style: none; border-color: currentcolor; border-image: none; background: var(--panel-alt); color: var(--text-dim); font-size: 10.5px; font-weight: 700; padding: 5px 12px; border-radius: 6px; cursor: pointer; }\n.pcs .hand-toggle button.active{ background: rgb(255, 255, 255); color: rgb(0, 0, 0); }\n.pcs .chand-toggle .hand-btn{ border-width: medium; border-style: none; border-color: currentcolor; border-image: none; background: var(--panel-alt); color: var(--text-dim); font-size: 10.5px; font-weight: 700; padding: 5px 12px; border-radius: 6px; cursor: pointer; }\n.pcs .chand-toggle .hand-btn.active{ background: rgb(255, 255, 255); color: rgb(0, 0, 0); }\n.pcs .pmix-scroll{ overflow-x: auto; margin-bottom: 14px; }\n.pcs .pmix-table{ border-collapse: collapse; table-layout: fixed; font-family: \"DM Mono\", monospace; }\n.pcs .pmix-table th{ padding: 6px 8px; font-size: 9px; font-weight: 600; color: var(--text-dim); white-space: nowrap; text-align: left; background: var(--panel-alt); border-bottom: 1px solid rgba(148, 163, 184, 0.15); box-sizing: border-box; overflow: hidden; text-overflow: ellipsis; }\n.pcs .pmix-table td{ padding: 7px 8px; font-size: 12px; text-align: left; white-space: nowrap; border-bottom: 1px solid rgba(255, 255, 255, 0.04); box-sizing: border-box; overflow: hidden; text-overflow: ellipsis; }\n.pcs .pmix-table tfoot td{ padding: 6px 8px; font-size: 11px; font-weight: 700; border-top: 2px solid rgba(59, 130, 246, 0.3); background: var(--panel-alt); }\n.pcs .pmix-pname{ display: inline-flex; align-items: center; gap: 6px; }\n.pcs .pmix-dot{ width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; display: inline-block; }\n.pcs .pmix-count-main{ display: block; font-weight: 700; }\n.pcs .pmix-count-sub{ display: block; font-size: 0.78em; color: var(--text-dim); margin-top: 1px; }\n.pcs .pmix-tag{ display: inline-block; font-size: 10px; font-weight: 700; border-radius: 5px; padding: 2px 7px; background: rgba(59, 130, 246, 0.18); color: var(--blue-text); white-space: nowrap; }\n.pcs .pmix-val{ display: block; font-size: 12px; color: var(--text-bright); line-height: 1.25; }\n.pcs .prk{ display: block; font-size: 9px; color: var(--text-dim); margin-top: 1px; line-height: 1.2; white-space: nowrap; letter-spacing: 0.01em; }\n.pcs .prk.t-top15{ color: rgb(94, 234, 212); }\n.pcs .prk.t-top30{ color: rgb(127, 216, 205); }\n.pcs .prk.t-top40{ color: rgb(169, 218, 213); }\n.pcs .prk.t-mid{ color: var(--text-dim); }\n.pcs .prk.t-bot60{ color: rgb(233, 184, 196); }\n.pcs .prk.t-bot70{ color: rgb(245, 154, 177); }\n.pcs .prk.t-bot85{ color: rgb(255, 166, 189); }\n.pcs .prk.t-top15, .pcs .prk.t-bot85{ font-weight: 700; }\n.pcs .prk.none{ opacity: 0.55; }\n.pcs .pmix-scroll-compact .prk{ font-size: 8px; }\n.pcs .pmix-table .count-grp-row th{ font-size: 10px; font-weight: 700; letter-spacing: 0.02em; padding: 5px 6px 4px; text-align: center; }\n.pcs .pmix-table .count-grp-row th:first-child{ border-bottom-width: medium; border-bottom-style: none; border-bottom-color: currentcolor; }\n.pcs .pmix-table .count-grp-row th.count-grp-0{ color: var(--text); background: rgba(148, 163, 184, 0.12); box-shadow: rgba(148, 163, 184, 0.55) 0px -2px 0px inset; }\n.pcs .pmix-table .count-grp-row th.count-grp-1{ color: var(--blue-text); background: rgba(59, 130, 246, 0.14); box-shadow: rgba(96, 165, 250, 0.7) 0px -2px 0px inset; }\n.pcs .pmix-table .count-grp-row th.count-grp-2{ color: var(--amber-text); background: rgba(245, 158, 11, 0.13); box-shadow: rgba(251, 191, 36, 0.7) 0px -2px 0px inset; }\n.pcs .pmix-table .count-key-row th.count-grp-1{ color: var(--blue-text); }\n.pcs .pmix-table .count-key-row th.count-grp-2{ color: var(--amber-text); }\n.pcs .pmix-table .count-grp-row th:nth-child(3), .pcs .pmix-table .count-grp-row th:nth-child(4){ border-left: 2px solid rgba(148, 163, 184, 0.35); }\n.pcs .pmix-table th:nth-child(1), .pcs .pmix-table td:nth-child(1){ position: sticky; left: 0px; width: 104px; z-index: 2; overflow: hidden; text-overflow: ellipsis; }\n.pcs .pmix-table th:nth-child(2), .pcs .pmix-table td:nth-child(2){ position: sticky; left: 104px; width: 52px; z-index: 2; }\n.pcs .pmix-table th:nth-child(2){ box-shadow: 2px 0 4px rgba(0,0,0,0.25), 8px 0 0 0 var(--panel-alt); }\n.pcs .pmix-table td:nth-child(2){ box-shadow: 2px 0 4px rgba(0,0,0,0.25), 8px 0 0 0 var(--panel); }\n.pcs .pmix-table th:nth-child(1), .pcs .pmix-table th:nth-child(2){ background: var(--panel-alt); z-index: 3; }\n.pcs .pmix-table td:nth-child(1), .pcs .pmix-table td:nth-child(2){ background: var(--panel); }\n.pcs .pmix-table tfoot td:nth-child(1), .pcs .pmix-table tfoot td:nth-child(2){ background: var(--panel-alt); }\n.pcs .pmix-scroll-compact .pmix-table th:nth-child(2), .pcs .pmix-scroll-compact .pmix-table td:nth-child(2){ position: static; left: auto; box-shadow: none; white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.3; }\n.pcs .pmix-table td.pmix-tag-cell, .pcs .pmix-table th.pmix-tag-cell{ overflow: visible; text-overflow: clip; }\n@media (max-width: 720px), (orientation: landscape) and (max-height: 500px){\n.pcs .section{ padding: 10px 12px; margin-bottom: 7px; }\n.pcs .section-title{ margin-bottom: 8px; }\n.pcs .section-title .label{ font-size: 10.5px; }\n.pcs .hand-toggle{ margin-bottom: 8px; gap: 4px; }\n.pcs .hand-toggle button{ padding: 5px 10px; font-size: 10px; }\n.pcs .pmix-scroll{ margin-bottom: 8px; }\n.pcs .pmix-scroll-compact .pmix-table th{ padding: 5px 6px; font-size: 10px; }\n.pcs .pmix-scroll-compact .pmix-table td{ padding: 5px 6px; font-size: 10.5px; }\n.pcs .pmix-scroll-compact .pmix-table tfoot td{ padding: 4px 6px; font-size: 10px; }\n.pcs .pmix-scroll-compact .pmix-tag{ font-size: 9px; padding: 1.5px 6px; }\n}\n@media (orientation: landscape) and (max-height: 500px){\n.pcs .section{ padding: 8px 10px; margin-bottom: 6px; }\n.pcs .section-title{ margin-bottom: 6px; }\n.pcs .section-title .label{ font-size: 10px; }\n.pcs .hand-toggle{ margin-bottom: 6px; gap: 3px; }\n.pcs .hand-toggle .hand-btn{ padding: 4px 9px; font-size: 10px; }\n.pcs .pmix-scroll{ margin-bottom: 6px; }\n.pcs .pmix-scroll-compact .pmix-table th{ padding: 4px 5px; font-size: 9.5px; }\n.pcs .pmix-scroll-compact .pmix-table td{ padding: 4px 5px; font-size: 10px; }\n.pcs .pmix-scroll-compact .pmix-table tfoot td{ padding: 3px 5px; font-size: 9.5px; }\n.pcs .pmix-scroll-compact .pmix-tag{ font-size: 8.5px; padding: 1px 5px; }\n}";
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
