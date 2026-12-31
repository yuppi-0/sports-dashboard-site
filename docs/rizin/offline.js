// 「機内用に保存」ボタン。このダッシュボードの画面とデータを、この端末に保存する。
(function () {
  if (!("serviceWorker" in navigator) || !window.caches || window.top !== window) return;
  const b = document.createElement("button"); b.type = "button"; b.textContent = "機内用に保存";
  b.style.cssText = "font:700 12px inherit;padding:6px 10px;border-radius:8px;border:1px solid rgba(148,163,184,.35);background:#0d172b;color:#93c5fd;cursor:pointer;white-space:nowrap";
  const row = document.querySelector("body > .bar .brand");
  if (row) { b.style.marginLeft = "auto"; row.parentElement.appendChild(b); }
  else { b.style.cssText += ";position:fixed;right:10px;bottom:10px;z-index:50"; document.body.appendChild(b); }
  navigator.serviceWorker.register("sw.js").catch(() => {});
  b.addEventListener("click", async () => {
    b.disabled = true;
    try {
      await navigator.serviceWorker.ready;
      const files = await (await fetch("offline.json", { cache: "no-store" })).json(), c = await caches.open("rizin-offline-v1");
      let done = 0, ng = 0;
      for (const f of files) {
        try { const r = await fetch(f, { cache: "no-cache" }); if (r.ok) await c.put(f, r); else ng++; } catch (e) { ng++; }
        b.textContent = `保存中 ${Math.round(++done / files.length * 100)}%`;
      }
      b.textContent = ng ? "一部失敗・もう一度" : "保存できました ✓";
    } catch (e) { b.textContent = "保存に失敗・もう一度"; }
    b.disabled = false;
  });
})();
