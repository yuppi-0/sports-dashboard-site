"""RIZINの試合結果（Wikipedia日本語の大会ページ）と、公式YouTubeの試合動画を取り込む。
出力: docs/rizin/data/events.json（大会→試合）、docs/rizin/data/videos.json（試合→動画。見つからなかった試合も記録）
使い方: python rizin_update.py [--out DIR] [--no-videos] [--max-search N]
"""
import argparse, json, os, re, sys, time, unicodedata
import requests

API = "https://ja.wikipedia.org/w/api.php"
WH = {"User-Agent": "dashboard-probe/1.0"}
NON_MMA = re.compile(r"キック|ボクシング|ムエタイ|空手|プロレス|エキシビション|組み技|グラップリング|柔術|レスリング|ブレイキング|ベア.?ナックル|BKFC")
MARK = {"○": "W", "◯": "W", "〇": "W", "×": "L", "✕": "L", "△": "D", "ー": "N", "－": "N", "-": "N", "―": "N"}


def wt(title):
    for k in range(6):
        try:
            r = requests.get(API, params={"action": "parse", "page": title, "prop": "wikitext", "format": "json", "redirects": 1, "maxlag": 5}, headers=WH, timeout=30)
            j = r.json()
            w = j.get("parse", {}).get("wikitext", {}).get("*", "")
            if w:
                return w
            if "error" in j and j["error"].get("code") == "missingtitle":
                return ""
        except Exception:
            pass
        time.sleep(2 + 3 * k)
    return ""


def clean(s):
    s = re.sub(r"<ref[^>]*?/>|<ref.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\{\{Efn2?\|.*?\}\}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"'''?", "", s)
    return s.strip()


def parse_date(w):
    m = re.search(r"開催年月日\s*=\s*(.*)", w)
    if not m:
        return None
    m = re.search(r"(\d{4})年\D*?(\d{1,2})月(\d{1,2})日", m.group(1))
    return "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3))) if m else None


def infobox(w, key):
    m = re.search(r"\|\s*" + key + r"\s*=\s*(.*)", w)
    return clean(m.group(1)) if m else ""


def side(txt):
    """'× {{Flagicon|JPN}} [[名前]]' など片側。→ (mark, flag, name)"""
    txt = txt.strip()
    mk = None
    if txt and txt[0] in MARK:
        mk, txt = MARK[txt[0]], txt[1:]
    elif txt and txt[-1] in MARK:
        mk, txt = MARK[txt[-1]], txt[:-1]
    fl = re.search(r"\{\{Flagicon\|([^}|]*)", txt)
    txt = re.sub(r"\{\{仮リンク\|([^|}]*)[^}]*\}\}", r"\1", txt)
    txt = re.sub(r"\{\{[^}]*\}\}", "", txt)
    name = re.sub(r"\s+", " ", clean(txt)).strip()
    return mk, (fl.group(1) if fl else ""), name


def method_class(m):
    if "ノーコンテスト" in m or "NC" in m: return "NC"
    if "ドロー" in m or "引き分け" in m: return "引分"
    if "判定" in m: return "判定"
    if "反則" in m or "失格" in m: return "反則"
    if re.search(r"KO", m): return "KO"
    if "TKO" in m or "ドクター" in m or "棄権" in m or "レフェリー" in m: return "KO"
    return "一本"


SKIPPED = []


def parse_fights(w):
    fights, card, hdr = [], "", None
    hi, used = 0, True
    del SKIPPED[:]
    lines = w.split("\n")
    i = 0
    while i < len(lines):
        L = lines[i].strip()
        m = re.match(r"=+\s*(.*?)\s*=+$", L)
        if m:
            card = clean(m.group(1)); i += 1; continue
        if L.startswith(";") and "試合" in L:
            if hdr and not used:
                SKIPPED.append("見出しのみ: %s || %s" % (hdr[:40], " // ".join(x.strip()[:90] for x in lines[hi + 1:hi + 4])))
            hdr = clean(L.lstrip("; ")); hi = i; used = False; i += 1; continue
        if L.startswith(":") and " vs" in L and hdr:
            body = re.sub(r"<ref[^>]*?/>|<ref[^>]*>.*?(?:</ref>|$)", "", L[1:], flags=re.S).strip()
            inline = None
            bm = re.split(r"<br\s*/?>", body, maxsplit=1, flags=re.I)
            if len(bm) == 2 and bm[1].strip():
                body, inline = bm[0].strip(), bm[1].strip()
            parts = re.split(r"\s+vs\.?\s*", body, maxsplit=1)
            res = (":" + inline) if inline else (lines[i + 1].strip() if i + 1 < len(lines) else "")
            if len(parts) == 2 and res.startswith(":"):
                ma, fa, na = side(parts[0]); mb, fb, nb = side(parts[1])
                r = clean(res[1:])
                rm = re.match(r"(\d+)R(?:終了)?\s*(\d+:\d+)?\s*(.*)", r)
                if ma and mb and na and nb:
                    hm = re.match(r"(第\d+試合|[^\s]*試合)\s*(.*)", hdr)
                    rest = hm.group(2) if hm else hdr
                    wm = re.search(r"([\d.]+)\s*[kK㎏]g?", rest)
                    f = {"no": hm.group(1) if hm else "", "card": card, "rule": rest, "kg": float(wm.group(1)) if wm else None,
                         "mma": not NON_MMA.search(rest),
                         "a": {"n": na, "f": fa, "r": ma}, "b": {"n": nb, "f": fb, "r": mb},
                         "rd": int(rm.group(1)) if rm else None, "tm": (rm.group(2) if rm else None) or "",
                         "m": (rm.group(3) if rm else r).strip(), }
                    f["mc"] = method_class(f["m"])
                    fights.append(f)
                    used = True
                else:
                    SKIPPED.append(L[:110])
            elif " vs" in L:
                SKIPPED.append(L[:110])
            i += 1 if inline else 2; continue
        i += 1
    return fights


def event_titles():
    main = wt("RIZIN_FIGHTING_FEDERATION")
    sec = main[main.find("大会一覧"):][:40000]
    out = []
    for l in re.findall(r"\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]", sec):
        if re.match(r"(RIZIN|超RIZIN|THE MATCH)", l) and l not in out and l != "RIZIN FIGHTING FEDERATION":
            out.append(l)
    return out


def build_events():
    evs, failed = [], []
    extra = []

    def one(t):
        w = wt(t)
        if not w:
            if t not in extra:
                failed.append(t)
            return
        if "Infobox MMA event" not in w:
            print("SKIP(no infobox) %s head=%r" % (t, w[:60])); return
        if any(e["title"] == t for e in evs):
            return
        d = parse_date(w)
        fs = parse_fights(w)
        print("EVENT %-40s %s fights=%d" % (t, d, len(fs)))
        em = re.search(r"試合数\s*=\s*全(\d+)試合", w)
        exp = int(em.group(1)) if em else None
        if exp and exp != len(fs):
            print("MISMATCH %s parsed=%d expected=%d" % (t, len(fs), exp))
        for sk in SKIPPED[:8]:
            print("  読み飛ばし %s: %s" % (t, sk))
        if not fs:
            i = max(w.find("対戦カード"), 0)
            print("ZERO %s sample=%r" % (t, w[i:i + 500]))
        if d and fs:
            evs.append({"title": t, "date": d, "venue": infobox(w, "会場"), "exp": exp, "fights": fs})

    titles = event_titles()
    extra[:] = ["RIZIN.%d" % n for n in range(1, 70)] + ["RIZIN LANDMARK %d" % n for n in range(1, 30)]
    for t in extra:
        if t not in titles:
            titles.append(t)
    for t in titles:
        one(t); time.sleep(0.6 if t in extra else 1.0)
    for rnd in range(2):          # 取れなかったページを、間をあけて取り直す
        if not failed: break
        time.sleep(30)
        todo = failed[:]; failed.clear()
        for t in todo:
            one(t); time.sleep(2.0)
    for t in failed:
        print("FAILED(取得できず) %s" % t)
    evs.sort(key=lambda e: e["date"], reverse=True)
    return evs


# ---------------- YouTube ----------------
def norm(s):
    return re.sub(r"[\s・･.\-'’“”\"]", "", unicodedata.normalize("NFKC", s)).lower()


def title_hit(title, name):
    t, n = norm(title), norm(name)
    if n and n in t:
        return True
    parts = [norm(p) for p in re.split(r"[・\s]", name) if len(norm(p)) >= 2]
    return bool(parts) and parts[-1] in t and len(parts[-1]) >= 3


def yt_search(sess, q):
    r = sess.get("https://www.youtube.com/results", params={"search_query": q}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError("status %s" % r.status_code)
    h = r.text
    k = h.find("ytInitialData")
    if k < 0:
        return []
    d, _ = json.JSONDecoder().raw_decode(h[h.find("{", k):])
    out = []
    def walk(o):
        if isinstance(o, dict):
            if "videoRenderer" in o:
                v = o["videoRenderer"]
                out.append({"id": v["videoId"], "t": "".join(x.get("text", "") for x in v.get("title", {}).get("runs", [])),
                            "len": v.get("lengthText", {}).get("simpleText", ""),
                            "ch": (v.get("ownerText", {}).get("runs") or [{}])[0].get("text", "")})
            for x in o.values(): walk(x)
        elif isinstance(o, list):
            for x in o: walk(x)
    walk(d)
    return out


def fkey(e, f):
    return "%s|%s|%s" % (e["date"], f["a"]["n"], f["b"]["n"])


def find_videos(evs, path, max_search):
    vids = {}
    if os.path.exists(path):
        vids = json.load(open(path, encoding="utf-8"))
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36", "Accept-Language": "ja,en;q=0.8"})
    s.cookies.set("CONSENT", "YES+1", domain=".youtube.com"); s.cookies.set("SOCS", "CAI", domain=".youtube.com")
    n = 0
    for e in evs:
        for f in e["fights"]:
            k = fkey(e, f)
            if k in vids:
                continue
            if n >= max_search:
                return vids
            n += 1
            try:
                res = yt_search(s, "%s %s RIZIN Full Fight" % (f["a"]["n"], f["b"]["n"]))
            except Exception as ex:
                print("YT失敗 stop:", ex); return vids
            hit = next((v for v in res if "RIZIN" in v["ch"].upper() and title_hit(v["t"], f["a"]["n"]) and title_hit(v["t"], f["b"]["n"])), None)
            vids[k] = {"id": hit["id"], "t": hit["t"], "len": hit["len"]} if hit else None
            time.sleep(1.0)
    return vids


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/rizin/data")
    ap.add_argument("--no-videos", action="store_true")
    ap.add_argument("--max-search", type=int, default=700)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    evs = build_events()
    if not evs:
        sys.exit("大会が0件。Wikipediaの取得に失敗した可能性があるので、更新しません")
    json.dump({"events": evs}, open(os.path.join(a.out, "events.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    nf = sum(len(e["fights"]) for e in evs)
    print("大会", len(evs), "試合", nf)
    if not a.no_videos:
        vp = os.path.join(a.out, "videos.json")
        v = find_videos(evs, vp, a.max_search)
        json.dump(v, open(vp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print("動画 見つかった", sum(1 for x in v.values() if x), "/ 調べた", len(v))
