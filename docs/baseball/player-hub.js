"use strict";
try { if (window.top !== window) document.documentElement.classList.add("emb"); } catch (e) { document.documentElement.classList.add("emb"); }
const $ = (s) => document.querySelector(s);
const VID = /^[A-Za-z0-9_-]{11}$/;
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
function ul(items) { const u = el("ul"); items.forEach(t => u.appendChild(el("li", null, t))); return u; }
const fmtDur = (s) => s ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}` : "";
let players = [];

function videoBox(v) {
  const box = el("div", "vid");
  if (!VID.test(v.v)) return box;
  const th = el("button", "th"); th.type = "button"; th.setAttribute("aria-label", "再生: " + v.t);
  const img = el("img"); img.src = `https://i.ytimg.com/vi/${v.v}/mqdefault.jpg`; img.alt = ""; img.loading = "lazy"; img.referrerPolicy = "no-referrer";
  th.appendChild(img); th.appendChild(el("i"));
  th.addEventListener("click", () => {          // クリックして初めてYouTubeに接続する
    const f = el("iframe"); f.src = `https://www.youtube-nocookie.com/embed/${v.v}?autoplay=1&rel=0&playsinline=1`;
    f.title = v.t; f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true;
    f.referrerPolicy = "strict-origin-when-cross-origin"; f.setAttribute("loading", "lazy");
    th.replaceWith(f);
  });
  box.appendChild(th);
  box.appendChild(el("div", "tt", v.t));
  const ch = el("div", "ch", v.c + (v.d ? " ・ " + fmtDur(v.d) : "") + " ・ "); 
  const a = el("a", null, "YouTubeで開く"); a.href = `https://www.youtube.com/watch?v=${v.v}`; a.target = "_blank"; a.rel = "noopener noreferrer";
  ch.appendChild(a); box.appendChild(ch);
  return box;
}

function card(p) {
  const c = el("div", "card");
  const top = el("div", "top"); top.setAttribute("role", "button"); top.tabIndex = 0;
  const l = el("div");
  l.appendChild(el("div", "nm", p.name));
  l.appendChild(el("div", "sub", [p.team, p.role, p.ip ? p.ip + "回" : ""].filter(Boolean).join(" ・ ")));
  if (p.tag) l.appendChild(el("span", "chip", p.tag));
  top.appendChild(l);
  const kp = el("div", "kp"); kp.appendChild(el("b", null, p.era != null ? Number(p.era).toFixed(2) : "—")); kp.appendChild(document.createTextNode("防御率"));
  top.appendChild(kp); c.appendChild(top);
  const sm = p.bullets.length ? p.bullets : p.strengths.slice(0, 1);
  if (sm.length) c.appendChild(ul(sm));
  const det = el("div", "det");
  if (p.strengths.length) { det.appendChild(el("h3", "g", "強み")); det.appendChild(ul(p.strengths)); }
  if (p.weaknesses.length) { det.appendChild(el("h3", "r", "課題")); det.appendChild(ul(p.weaknesses)); }
  const pit = p.pitches.filter(e => e.b);
  if (pit.length) {
    det.appendChild(el("h3", "b", "球種の評価"));
    const u = el("ul"); pit.forEach(e => { const li = el("li"); li.appendChild(el("b", null, e.n + (e.g ? `（${e.g}）` : "") + " ")); li.appendChild(document.createTextNode(e.b)); u.appendChild(li); }); det.appendChild(u);
  }
  det.appendChild(el("h3", "v", `公式動画 (${p.videos.length})`));
  if (p.videos.length) { const g = el("div", "vids"); p.videos.forEach(v => g.appendChild(videoBox(v))); det.appendChild(g); }
  else det.appendChild(el("div", "none", "公式チャンネルの動画は、まだ見つかっていません。"));
  c.appendChild(det);
  const tog = () => c.classList.toggle("open");
  top.addEventListener("click", tog);
  top.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); tog(); } });
  return c;
}

function render() {
  const t = $("#team").value, q = $("#q").value.trim().replace(/\s/g, ""), vo = $("#vonly").checked;
  const list = players.filter(p => (!t || p.team === t) && (!vo || p.videos.length) && (!q || p.name.replace(/\s/g, "").includes(q)));
  const root = $("#list"); root.textContent = "";
  $("#count").textContent = `${list.length}人`;
  if (!list.length) { root.appendChild(el("div", "empty", "該当する選手がいません")); return; }
  const frag = document.createDocumentFragment(); list.forEach(p => frag.appendChild(card(p))); root.appendChild(frag);
}

fetch("data/hub/players.json", { cache: "no-store" }).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(d => {
  players = (d.players || []).map(p => ({ ...p, bullets: p.bullets || [], strengths: p.strengths || [], weaknesses: p.weaknesses || [], pitches: p.pitches || [], videos: p.videos || [] }));
  [...new Set(players.map(p => p.team).filter(Boolean))].forEach(t => { const o = el("option", null, t); o.value = t; $("#team").appendChild(o); });
  render();
}).catch(() => { $("#list").textContent = ""; $("#list").appendChild(el("div", "empty", "データを読み込めませんでした")); });
$("#team").addEventListener("change", render); $("#q").addEventListener("input", render); $("#vonly").addEventListener("change", render);
