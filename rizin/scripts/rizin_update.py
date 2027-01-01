"""RIZINの試合結果（Wikipedia日本語の大会ページ）を取り込む。
出力: docs/rizin/data/events.json（大会→試合）、docs/rizin/data/videos.json（試合→動画。見つからなかった試合も記録）
使い方: python rizin_update.py [--out DIR] [--no-videos] [--max-search N]
"""
import argparse, json, os, re, sys, time, unicodedata, unicodedata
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
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"\{\{仮リンク\|([^|}]*)[^}]*\}\}", r"\1", s)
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
    return dedupe_events(evs)


def dedupe_events(evs):
    """同じ日・ほぼ同じ対戦カードの大会が別名で重複して載っている場合（例: RIZIN.49 と RIZIN DECADE）は1つにする"""
    pair = lambda e: {frozenset((f["a"]["n"], f["b"]["n"])) for f in e["fights"]}
    pref = lambda e: (0 if re.match(r"(超)?RIZIN\.\d+", e["title"]) else 1, -len(e["fights"]), len(e["title"]))
    keep = []
    for e in sorted(evs, key=pref):
        pe = pair(e)
        dup = next((k for k in keep if k["date"] == e["date"] and len(pe & pair(k)) >= 0.6 * min(len(pe), len(pair(k)))), None)
        if dup:
            print("重複する大会を除外: %s（%s と同じ内容）" % (e["title"], dup["title"]))
        else:
            keep.append(e)
    keep.sort(key=lambda e: e["date"], reverse=True)
    return keep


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


def fight_lines(w):
    """wikitextから、見出しの行と {{Fight-cont|…}} を出てくる順に取り出す。
    1つのテンプレートが複数行にまたがる場合や、1行に複数並ぶ場合も1件ずつ正しく取る（以前は行単位で読んでいて取りこぼしがあった）"""
    out = []
    pat = re.compile(r"^=+[^=\n][^\n]*?=+[ \t]*$|\{\{Fight-cont\||\{\{(?:MMA|Kickboxing|Boxing|Muay Thai) ?recordbox", re.M | re.I)
    pos = 0
    while True:
        m = pat.search(w, pos)
        if not m:
            break
        if m.group(0).lower().endswith("recordbox"):
            out.append("@" + m.group(0)[2:].split()[0].lower()); pos = m.end()       # 戦績表の種類の目印（キック・ボクシング・MMA）
        elif m.group(0).startswith("{{"):
            i, depth = m.start(), 0
            j = i
            while j < len(w):
                if w.startswith("{{", j): depth += 1; j += 2
                elif w.startswith("}}", j):
                    depth -= 1; j += 2
                    if depth == 0: break
                else: j += 1
            out.append(re.sub(r"\s*\n\s*", " ", w[i:j]).strip()); pos = max(j, m.end())
        else:
            out.append(m.group(0).strip()); pos = m.end()
    return out


def parse_career(w):
    rec = None
    m = re.search(r"\{\{MMA recordbox(.*?)\n?\|?\}\}", w, re.S | re.I)
    if m:
        kv = {k.strip().lower(): v.strip() for k, v in re.findall(r"\|\s*([A-Za-z ]+?)\s*=\s*([^\n|]*)", m.group(1))}
        g = lambda k: int(re.match(r"\d+", kv.get(k, "") or "x").group(0)) if re.match(r"\d+", kv.get(k, "") or "x") else 0
        rec = {"rb": 1, "W": g("wins"), "L": g("losses"), "D": g("draws"), "N": g("no contests"),
               "w": [g("kowins"), g("subwins"), g("decwins"), g("otherwins") + g("dqwins")],
               "l": [g("koloss"), g("subloss"), g("decloss"), g("otherloss") + g("dqloss")]}
    rows = []
    kind = "mma"        # 戦績表のどの見出しの下にある試合か（mma / kick / box / ex / amateur）
    for line in fight_lines(w):
        if line.startswith("@"):      # 戦績表の種類から、その下の試合の種類を決める（来歴の見出しで決まった種類を引きずらない）
            kind = {"@mma": "mma", "@kickboxing": "kick", "@muay": "kick", "@boxing": "box"}.get(line, kind); continue
        hm = re.match(r"^=+\s*(.+?)\s*=+$", line)
        if hm:
            h = hm.group(1)
            if line.startswith("==") and not line.startswith("===") and re.search("戦績", h): kind = "mma"     # 「戦績」の章に入ったら一度リセット
            if re.search("アマ", h): kind = "amateur"
            elif re.search("キックボクシング|ムエタイ|K-?1|空手", h): kind = "kick"
            elif re.search("ボクシング", h): kind = "box"
            elif re.search("グラップリング|柔術|組み技|サブミッション|ADCC", h): kind = "grap"
            elif re.search("プロレス|エキシビ|ミックスマッチ", h): kind = "ex"
            elif re.search("総合|MMA", h): kind = "mma"
            continue
        if kind == "amateur":
            continue                      # アマチュアの試合はプロの戦績に含めない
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
        rows.append({"k": kind, "r": mk, "o": re.sub(r"^:?[a-z]{2,3}:", "", re.sub(r"\s+", " ", clean(f[1]))), "ow": lk.group(1).strip() if lk else "", "m": clean(f[2]), "e": ev.strip(), "n": note,
                     "d": "%s-%02d-%02d" % (dm.group(1), int(dm.group(2)), int(dm.group(3)))})
    if not rec and rows:
        km = re.search(r"\{\{(?:Kickboxing|Muay Thai|Boxing) ?record ?box(.*?)\n\|?\}\}", w, re.S | re.I)
        if km and all(r["k"] in ("kick", "ex", "grap", "amateur") for r in rows):     # キックだけの選手は、キックの戦績表の合計を使う（エキシビションは含まれない）
            kv = {k.strip().lower(): v.strip() for k, v in re.findall(r"\|\s*([A-Za-z ]+?)\s*=\s*([^\n|]*)", km.group(1))}
            g = lambda k: int(re.match(r"\d+", kv.get(k, "") or "x").group(0)) if re.match(r"\d+", kv.get(k, "") or "x") else 0
            if g("wins") + g("losses") + g("draws") > 0:
                rec = {"W": g("wins"), "L": g("losses"), "D": g("draws"), "N": g("no contests"), "w": [0, 0, 0, 0], "l": [0, 0, 0, 0]}
    if not rec and rows:
        rows_p = [r for r in rows if r["k"] not in ("ex", "grap")]      # エキシビション・グラップリングは勝敗に入れない
        rec = {"W": sum(r["r"] == "W" for r in rows_p), "L": sum(r["r"] == "L" for r in rows_p), "D": sum(r["r"] == "D" for r in rows_p), "N": sum(r["r"] == "N" for r in rows_p), "w": [0, 0, 0, 0], "l": [0, 0, 0, 0]}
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


def nk(s):
    return re.sub(r"[\s・･.\-'’“”\"＂]", "", unicodedata.normalize("NFKC", s or "")).lower()


def supplement_events(evs, car):
    """大会ページに載っていない試合を、選手ページの戦績表から補う（MMAと思われる試合のみ）"""
    ev_by_date = {}
    for e in evs:
        ev_by_date.setdefault(e["date"], []).append(e)
    have = set()
    for e in evs:
        for f in e["fights"]:
            have.add((e["date"], nk(f["a"]["n"]), nk(f["b"]["n"]))); have.add((e["date"], nk(f["b"]["n"]), nk(f["a"]["n"])))
    inv = {"W": "L", "L": "W", "D": "D", "N": "N"}
    added = []
    for n, c in car.items():
        rc = c["rec"]
        if not rc.get("rb") or len([r for r in c["fights"] if r.get("k", "mma") == "mma"]) > rc["W"] + rc["L"] + rc["D"] + rc["N"] + 1:
            continue                          # 戦績表がMMA以外の試合も含んでいる選手は、MMAかどうか判別できないので補わない
        for r in c["fights"]:
            if r.get("k") != "mma":
                continue                  # 戦績表のMMAの見出しの試合だけを補う（キック・ボクシング等は補わない）
            es = ev_by_date.get(r["d"])
            if not es or not re.match(r"(超)?RIZIN|THE MATCH", r["e"]):
                continue
            o = r["o"]
            if (r["d"], nk(n), nk(o)) in have or re.search(r"[&＆{}（(]|^\s*$", o):
                continue
            if re.match(r"[123]分\d+R", r["m"]) or "判定なし" in r["m"] or r["m"] in ("勝利", ""):
                continue                      # キックボクシング等・アマチュアと思われる試合は補わない
            m = re.match(r"(?:(\d+)分)?(\d+)R(?:終了)?\s*(\d+:\d+)?\s*(.*)", r["m"])
            f = {"no": "", "card": "補完した試合", "rule": "", "kg": None, "mma": True,
                 "a": {"n": n, "f": "", "r": r["r"], "w": ""}, "b": {"n": o, "f": "", "r": inv[r["r"]], "w": ""},
                 "rd": int(m.group(2)) if m else None, "tm": (m.group(3) if m else "") or "", "m": (m.group(4) if m else r["m"]).strip(), "sup": 1}
            f["mc"] = method_class(f["m"])
            es[0]["fights"].append(f)
            have.add((r["d"], nk(n), nk(o))); have.add((r["d"], nk(o), nk(n)))
            added.append((r["d"], es[0]["title"], n, o))
    print("選手ページから補った試合:", len(added))
    for x in added[:60]:
        print("  補完", x)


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
                if f[s]["n"] in alias:
                    f[s]["o"] = f[s]["n"]          # 元の表記（動画のタイトル照合に使う）
                    f[s]["n"] = alias[f[s]["n"]]
    nkmap = {}
    for e in evs:
        for f in e["fights"]:
            for sd in "ab":
                nkmap.setdefault(nk(f[sd]["n"]), f[sd]["n"])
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
            o2 = cname.get(ctitle(r.pop("ow", "")), alias.get(r["o"], r["o"]))
            r["o"] = nkmap.get(nk(o2), o2)
        car[c] = {"w": ctitle(t), "rec": rec, "fights": rows}
    print("通算戦績あり", len(car), "/ ページなし", nopage, "/ 戦績表なし", norec)
    return car


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/rizin/data")
    ap.add_argument("--no-videos", action="store_true")   # 互換用（動画はここでは扱わない）
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    evs = build_events()
    if not evs:
        sys.exit("大会が0件。Wikipediaの取得に失敗した可能性があるので、更新しません")
    car = build_careers(evs)
    supplement_events(evs, car)
    ep = os.path.join(a.out, "events.json")
    if os.path.exists(ep):            # 今回取れなかった大会は、前回のデータを引き継ぐ（取得の一時的な失敗で消さない）
        have = {e["title"] for e in evs}
        for e in json.load(open(ep, encoding="utf-8")).get("events", []):
            if e["title"] not in have:
                print("前回のデータを引き継ぎ:", e["title"]); evs.append(e)
        evs = dedupe_events(evs)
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
