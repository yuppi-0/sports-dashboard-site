// 「機内用に保存」ボタン。選手まとめに必要なファイルを、この端末に保存する(NPBが先、MLBが後)。
(function () {
  if (!("serviceWorker" in navigator) || !window.caches) return;
  const row = document.querySelector("#bar .row.main"); if (!row) return;
  const b = document.createElement("button"); b.type = "button"; b.className = "dirb"; b.id = "offsave"; b.textContent = "機内用に保存";
  row.appendChild(b);
  navigator.serviceWorker.register("sw.js").catch(() => {});
  b.addEventListener("click", async () => {
    b.disabled = true;
    try {
      await navigator.serviceWorker.ready;
      const list = await (await fetch("offline.json", { cache: "no-store" })).json(), c = await caches.open("hub-offline-v1");
      let done = 0, ng = 0; const all = list.core.length + list.npb.length + list.mlb.length;
      for (const [label, files] of [["基本", list.core], ["NPB", list.npb], ["MLB", list.mlb]]) {
        for (let i = 0; i < files.length; i += 8) {
          await Promise.all(files.slice(i, i + 8).map(async (f) => {
            const url = encodeURI(f);
            try { const r = await fetch(url, { cache: "no-cache" }); if (r.ok) await c.put(url, r); else ng++; } catch (e) { ng++; }
            done++;
          }));
          b.textContent = `保存中 ${label} ${Math.round(done / all * 100)}%`;
        }
      }
      b.textContent = ng ? `保存(${ng}件失敗・もう一度)` : "保存できました ✓";
    } catch (e) { b.textContent = "保存に失敗・もう一度"; }
    b.disabled = false;
  });
})();
