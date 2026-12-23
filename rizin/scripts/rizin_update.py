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
    lk = re.search(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]", txt)
    mk = None
    if txt and txt[0] in MARK:
        mk, txt = MARK[txt[0]], txt[1:]
    elif txt and txt[-1] in MARK:
        mk, txt = MARK[txt[-1]], txt[:-1]
    fl = re.search(r"\{\{Flagicon\|([^}|]*)", txt)
    txt = re.sub(r"\{\{仮リンク\|([^|}]*)[^}]*\}\}", r"\1", txt)
    txt = re.sub(r"\{\{[^}]*\}\}", "", txt)
    name = re.sub(r"\s+", " ", clean(txt)).strip()
    multi = bool(re.search(r"[＆&]|\s&\s|、|/|／", name))      # タッグ戦などの複数人の名前は、1人のページに結びつけない
    return mk, (fl.group(1) if fl else ""), name, ("" if multi or not lk else lk.group(1).strip())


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
        if L.startswith(";") and re.match(r";\s*(第\s*\d+\s*試合|メインイベント|セミファイナル|セミ|オープニング|特別|スペシャル|[^\s]*試合\s)", L) and ("ルール" in L or "契約" in L or re.match(r";\s*第", L)):
            if hdr and not used:
                SKIPPED.append("見出しのみ: %s || %s" % (hdr[:40], " // ".join(x.strip()[:90] for x in lines[hi + 1:hi + 4])))
            hdr = clean(L.lstrip("; ")); hi = i; used = False; i += 1; continue
        if L.startswith(":") and "vs" in L:
            body = re.sub(r"<ref[^>]*?/>|<ref[^>]*>.*?(?:</ref>|$)|<nowiki\s*/>", "", L[1:], flags=re.S).strip()
            inline = None
            bm = re.split(r"<br\s*/?>", body, maxsplit=1, flags=re.I)
            if len(bm) == 2 and bm[1].strip():
                body, inline = bm[0].strip(), bm[1].strip()
            parts = re.split(r"\s*\bvs\b\.?\s*|(?<=[^\x00-\x7f\]}])vs\.?\s*", body, maxsplit=1)
            res = (":" + inline) if inline else (lines[i + 1].strip() if i + 1 < len(lines) else "")
            if len(parts) == 2 and res.startswith(":"):
                ma, fa, na, wa = side(parts[0]); mb, fb, nb, wb = side(parts[1])
                r = clean(res[1:])
                rm = re.match(r"(\d+)R(?:終了)?\s*(\d+:\d+)?\s*(.*)", r)
                if ma and mb and na and nb:
                    hm = re.match(r"(第\d+試合|[^\s]*試合)\s*(.*)", hdr or "")
                    rest = hm.group(2) if hm else (hdr or "")
                    wm = re.search(r"([\d.]+)\s*[kK㎏]g?", rest)
                    f = {"no": hm.group(1) if hm else "", "card": card, "rule": rest, "kg": float(wm.group(1)) if wm else None,
                         "mma": not NON_MMA.search(rest),
                         "a": {"n": na, "f": fa, "r": ma, "w": wa}, "b": {"n": nb, "f": fb, "r": mb, "w": wb},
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


# ---------------- 選手ページ(通算戦績) ----------------
def split_top(t):
    out, cur, d1, d2 = [], "", 0, 0
    i = 0
    while i < len(t):
        two = t[i:i + 2]
        if two == "[[": d1 += 1; cur += two; i += 2; continue
        if two == "]]": d1 -= 1; cur += two; i += 2; continue
        if two == "{{": d2 += 1; cur += two; i += 2; continue
        if two == "}}": d2 -= 1; cur += two; i += 2; continue
        if t[i] == "|" and d1 <= 0 and d2 <= 0:
            out.append(cur); cur = ""
        else:
            cur += t[i]
        i += 1
    out.append(cur)
    return out


def parse_career(w):
    rec = None
    m = re.search(r"\{\{MMA recordbox(.*?)\n?\|?\}\}", w, re.S | re.I)
    if m:
        kv = {k.strip().lower(): v.strip() for k, v in re.findall(r"\|\s*([A-Za-z ]+?)\s*=\s*([^\n|]*)", m.group(1))}
        g = lambda k: int(re.match(r"\d+", kv.get(k, "") or "x").group(0)) if re.match(r"\d+", kv.get(k, "") or "x") else 0
        rec = {"W": g("wins"), "L": g("losses"), "D": g("draws"), "N": g("no contests"),
               "w": [g("kowins"), g("subwins"), g("decwins"), g("otherwins") + g("dqwins")],
               "l": [g("koloss"), g("subloss"), g("decloss"), g("otherloss") + g("dqloss")]}
    rows = []
    for line in w.split("\n"):
        line = line.strip()
        if not line.startswith("{{Fight-cont|") or not line.endswith("}}"):
            continue
        f = split_top(line[len("{{Fight-cont|"):-2])
        if len(f) < 5:
            continue
        mk = MARK.get(f[0].strip()[:1])
        dm = re.search(r"(\d{4})年\D*?(\d{1,2})月(\d{1,2})日", f[4])
        if not mk or not dm:
            continue          # 試合前（予定）などは入れない
        ev = clean(f[3]); note = ""
        if "【" in ev:
            ev, note = ev.split("【", 1); note = note.rstrip("】 ")
        lk = re.search(r"\[\[([^\]|#]+)", f[1])
        rows.append({"r": mk, "o": re.sub(r"\s+", " ", clean(f[1])), "ow": lk.group(1).strip() if lk else "", "m": clean(f[2]), "e": ev.strip(), "n": note,
                     "d": "%s-%02d-%02d" % (dm.group(1), int(dm.group(2)), int(dm.group(3)))})
    if not rec and rows:
        rec = {"W": sum(r["r"] == "W" for r in rows), "L": sum(r["r"] == "L" for r in rows), "D": sum(r["r"] == "D" for r in rows), "N": sum(r["r"] == "N" for r in rows), "w": [0, 0, 0, 0], "l": [0, 0, 0, 0]}
    return rec, rows


REDIR = {}


def fetch_pages(titles):
    """titles → {title: wikitext}。50件ずつまとめて取得。失敗した分は間をあけて取り直す。リダイレクト先は REDIR に記録"""
    out = {}

    def chunk_fetch(chunk):
        for k in range(4):
            try:
                r = requests.post(API, data={"action": "query", "titles": "|".join(chunk), "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                             "redirects": 1, "format": "json", "formatversion": 2, "maxlag": 5}, headers=WH, timeout=60)
                j = r.json()
                if "query" not in j:
                    raise RuntimeError(str(j)[:100])
                break
            except Exception as ex:
                print("  ページ取得の再試行", str(ex)[:60]); time.sleep(3 + 4 * k); j = None
        if not j:
            return False
        q = j["query"]
        back = {}
        for lst in (q.get("normalized", []), q.get("redirects", [])):
            for x in lst:
                back[x["to"]] = x["from"]
        for x in q.get("redirects", []):
            REDIR[x["from"]] = x["to"]
        for pg in q.get("pages", []):
            if pg.get("missing") or not pg.get("revisions"):
                continue
            c = pg["revisions"][0]["slots"]["main"]["content"]
            t = pg["title"]; out[t] = c
            o = back.get(t)
            while o:
                out[o] = c; o = back.get(o)
        return True

    chunks = [titles[i:i + 50] for i in range(0, len(titles), 50)]
    for rnd in range(4):
        failed = []
        for ch in chunks:
            if not chunk_fetch(ch):
                failed.append(ch)
            time.sleep(1.5)
        if not failed:
            break
        print("取得に失敗した塊:", len(failed), "→ 取り直し")
        chunks = failed; time.sleep(30)
    return out


def canon_title_name(t):
    return re.sub(r"\s*[（(][^）)]*[）)]\s*$", "", t).strip()


def build_careers(evs):
    from collections import Counter
    wt_of = {}
    for e in evs:
        for f in e["fights"]:
            for s in "ab":
                if f[s].get("w"):
                    wt_of.setdefault(f[s]["n"], Counter())[f[s]["w"]] += 1
    names = {n: c.most_common(1)[0][0] for n, c in wt_of.items()}
    titles = sorted(set(names.values()))
    print("選手ページを取得:", len(titles), "件")
    pages = fetch_pages(titles)
    # 同じページ(リダイレクト先を含む)を指す名前は1つの名前に統一する
    ctitle = lambda t: REDIR.get(t, t)
    canon_by_title = {}
    for n, t in names.items():
        canon_by_title.setdefault(ctitle(t), set()).add(n)
    alias, cname = {}, {}
    for ct, ns in canon_by_title.items():
        c = canon_title_name(ct)
        cname[ct] = c
        for n in ns:
            if n != c:
                alias[n] = c
    print("名前の統一:", len(alias), "件", list(alias.items())[:12])
    for e in evs:
        for f in e["fights"]:
            for s in "ab":
                f[s]["n"] = alias.get(f[s]["n"], f[s]["n"])
    car, nopage, norec = {}, 0, 0
    for n, t in names.items():
        c = alias.get(n, n)
        if c in car:
            continue
        w = pages.get(t)
        if not w:
            nopage += 1; continue
        rec, rows = parse_career(w)
        if not rec:
            norec += 1; continue
        for r in rows:
            r["o"] = cname.get(ctitle(r.pop("ow", "")), alias.get(r["o"], r["o"]))
        car[c] = {"w": ctitle(t), "rec": rec, "fights": rows}
    print("通算戦績あり", len(car), "/ ページなし", nopage, "/ 戦績表なし", norec)
    return car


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
    car = build_careers(evs)
    ep = os.path.join(a.out, "events.json")
    if os.path.exists(ep):            # 今回取れなかった大会は、前回のデータを引き継ぐ（取得の一時的な失敗で消さない）
        have = {e["title"] for e in evs}
        for e in json.load(open(ep, encoding="utf-8")).get("events", []):
            if e["title"] not in have:
                print("前回のデータを引き継ぎ:", e["title"]); evs.append(e)
        evs.sort(key=lambda e: e["date"], reverse=True)
    json.dump({"events": evs}, open(os.path.join(a.out, "events.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    fp = os.path.join(a.out, "fighters.json")
    if os.path.exists(fp):            # 今回取れなかった選手は、前回の通算戦績を引き継ぐ
        old = json.load(open(fp, encoding="utf-8")).get("fighters", {})
        kept = 0
        for n, v in old.items():
            if n not in car:
                car[n] = v; kept += 1
        print("前回の通算戦績を引き継ぎ:", kept, "人")
    if len(car) > 50:
        json.dump({"fighters": car}, open(os.path.join(a.out, "fighters.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    nf = sum(len(e["fights"]) for e in evs)
    print("大会", len(evs), "試合", nf)
    if not a.no_videos:
        vp = os.path.join(a.out, "videos.json")
        v = find_videos(evs, vp, a.max_search)
        json.dump(v, open(vp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print("動画 見つかった", sum(1 for x in v.values() if x), "/ 調べた", len(v))
