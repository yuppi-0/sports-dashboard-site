"""UFCの全大会・全選手の戦績を Wikipedia(英語版)から取り込み、docs/rizin/data/ufc.json に保存する。GitHub Actions 上で実行する。
- 大会一覧: 英語版「List of UFC events」の Past events の表
- 試合結果: 各大会ページの {{MMAevent bout}}（階級・選手・勝敗・決着・ラウンド・時間・備考）
- 選手名: 日本語版に記事があれば日本語名（言語間リンク）、なければ英語名
- すでに fighters.json(日本語の戦績表)にいる選手は、そちらにUFCの試合が入っているので ufc.json には入れない
テキストの出典: Wikipedia (CC BY-SA 4.0)。"""
import json, re, sys, time, datetime
import requests

EN = "https://en.wikipedia.org/w/api.php"
JA = "https://ja.wikipedia.org/w/api.php"
WH = {"User-Agent": "sports-dashboard-research/1.0 (batch, low rate)"}
D = "docs/rizin/data/"
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def call(api, params):
    for k in range(5):
        try:
            j = requests.post(api, data=dict(params, format="json", formatversion=2, maxlag=5), headers=WH, timeout=90).json()
            if "query" in j:
                return j
        except Exception as ex:
            print("  再試行", str(ex)[:60])
        time.sleep(4 + 5 * k)
    return {}


def fetch_pages(api, titles, size):
    out = {}
    for i in range(0, len(titles), size):
        ch = titles[i:i + size]
        j = call(api, {"action": "query", "titles": "|".join(ch), "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": 1})
        q = j.get("query", {}); alias = {}
        for key in ("normalized", "redirects"):
            for x in q.get(key, []): alias[x["from"]] = x["to"]
        pg = {p["title"]: p for p in q.get("pages", []) if p.get("revisions")}
        for t in ch:
            u = t
            for _ in range(3): u = alias.get(u, u)
            if u in pg: out[t] = pg[u]["revisions"][0]["slots"]["main"]["content"]
        print("  取得", min(i + size, len(titles)), "/", len(titles), "見つかった", len(out)); time.sleep(1.2)
    return out


def split_top(s):
    parts, cur, d = [], "", 0; i = 0
    while i < len(s):
        two = s[i:i + 2]
        if two in ("{{", "[["): d += 1; cur += two; i += 2
        elif two in ("}}", "]]"): d -= 1; cur += two; i += 2
        elif s[i] == "|" and d == 0: parts.append(cur); cur = ""; i += 1
        else: cur += s[i]; i += 1
    parts.append(cur)
    return parts


def events_from_list(w):
    i = w.find('id="Past events"')
    j = w.find("\n|}", i)
    tbl = w[i:j]
    evs = []
    for row in tbl.split("\n|-"):
        m = re.search(r"\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]", row)
        d = re.search(r"\{\{dts\|(\d{4})\|(\w{3})\w*\|(\d{1,2})", row)
        if not m or not d or d.group(2)[:3] not in MON: continue
        date = "%s-%02d-%02d" % (d.group(1), MON[d.group(2)[:3]], int(d.group(3)))
        cells = [c.strip() for c in row.split("\n|")]
        venue = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", cells[3]) if len(cells) > 4 else ""
        evs.append({"link": m.group(1).strip(), "t": (m.group(2) or m.group(1)).strip(), "d": date, "v": venue.strip()})
    return evs


def cl(s):
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"\{\{(?:nowrap|small)\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"'{2,}|<[^>]+>", "", s)
    return re.sub(r"\s+", " ", s).strip()


def link_of(s):
    m = re.search(r"\[\[([^\]|#]+)", s)
    return m.group(1).strip() if m else ""


def bouts(w):
    out = []
    for m in re.finditer(r"\{\{\s*MMAevent bout", w):
        i, depth, j = m.start(), 0, m.start()
        while j < len(w):
            if w.startswith("{{", j): depth += 1; j += 2
            elif w.startswith("}}", j):
                depth -= 1; j += 2
                if depth == 0: break
            else: j += 1
        body = w[i + 2:j - 2]
        f = [x.strip() for x in split_top(body)[1:]]
        while len(f) < 8: f.append("")
        out.append(f)
    return out


CLASS = {"Strawweight": "ストロー級", "Flyweight": "フライ級", "Bantamweight": "バンタム級", "Featherweight": "フェザー級", "Lightweight": "ライト級", "Welterweight": "ウェルター級",
         "Middleweight": "ミドル級", "Light Heavyweight": "ライトヘビー級", "Heavyweight": "ヘビー級", "Super Heavyweight": "スーパーヘビー級", "Catchweight": "キャッチウェイト", "Open Weight": "無差別級"}


def cls_ja(c):
    c = cl(c)
    w = c.startswith("Women")
    base = re.sub(r"^Women'?s\s+", "", c).strip()
    ja = CLASS.get(base, base)
    return ("女子" if w else "") + ja


TECH = [("rear-naked choke", "リアネイキッドチョーク"), ("rear naked choke", "リアネイキッドチョーク"), ("guillotine choke", "ギロチンチョーク"), ("triangle choke", "三角絞め"), ("armbar", "腕ひしぎ十字固め"),
        ("kimura", "キムラロック"), ("d'arce choke", "ダースチョーク"), ("anaconda choke", "アナコンダチョーク"), ("heel hook", "ヒールフック"), ("north-south choke", "ノースサウスチョーク"),
        ("arm-triangle choke", "アームトライアングルチョーク"), ("kneebar", "ヒザ十字固め"), ("ankle lock", "アンクルロック"), ("neck crank", "ネッククランク"), ("bulldog choke", "ブルドッグチョーク"),
        ("ezekiel choke", "エゼキエルチョーク"), ("von flue choke", "フォンフルーチョーク"), ("peruvian necktie", "ペルビアンネクタイ"), ("omoplata", "オモプラッタ"), ("gogoplata", "ゴゴプラータ"), ("brabo choke", "ブラボーチョーク"),
        ("punches", "パンチ"), ("punch", "パンチ"), ("elbows", "エルボー"), ("elbow", "エルボー"), ("head kick", "ヘッドキック"), ("body kick", "ボディキック"), ("leg kicks", "ローキック"), ("leg kick", "ローキック"),
        ("knees", "ヒザ"), ("knee", "ヒザ"), ("kicks", "キック"), ("kick", "キック"), ("slam", "スラム"), ("hammerfists", "ハンマーフィスト"), ("strikes", "打撃"), ("ground and pound", "グラウンドパンチ"),
        ("flying", "フライング"), ("spinning", "スピニング"), ("back", "バック"), ("and", "＋"), ("to", "から")]


def tech_ja(t):
    s = t.lower()
    for en, ja in TECH:
        s = s.replace(en, ja)
    return s


def method_ja(me, rd, tm):
    me = cl(me)
    low = me.lower()
    mm = re.search(r"\((.*)\)", me)
    inner = mm.group(1) if mm else ""
    inner_ja = tech_ja(inner) if inner else ""
    rt = f"{rd}R {tm} " if rd and tm else ""
    if low.startswith("decision") or low.startswith("technical decision"):
        kind = re.search(r"unanimous|split|majority", low)
        sc = {"unanimous": "3-0", "split": "2-1", "majority": "2-0"}.get(kind.group(0) if kind else "", "")
        mins = tm.split(":")[0] if tm else "5"
        return (f"{mins}分{rd}R終了 " if rd else "") + ("テクニカル判定" if low.startswith("technical") else "判定") + sc
    if low.startswith("technical submission") or low.startswith("submission"):
        return rt + "一本（" + inner_ja + "）" if inner_ja else rt + "一本"
    if low.startswith("tko") or low.startswith("technical knockout") or low.startswith("doctor stoppage") or low.startswith("retirement") or low.startswith("corner stoppage"):
        lab = {"doctor stoppage": "ドクターストップ", "retirement": "棄権", "corner stoppage": "コーナーストップ"}
        base = next((v for k, v in lab.items() if low.startswith(k)), "")
        return rt + "TKO（" + (base or inner_ja) + "）" if (base or inner_ja) else rt + "TKO"
    if low.startswith("ko"):
        return rt + "KO（" + inner_ja + "）" if inner_ja else rt + "KO"
    if low.startswith("dq"):
        return rt + "反則" + ("（" + inner_ja + "）" if inner_ja else "")
    if low.startswith("draw"):
        return (f"{tm.split(':')[0] if tm else 5}分{rd}R終了 " if rd else "") + "ドロー"
    if low.startswith("no contest"):
        return rt + "ノーコンテスト" + ("（" + inner_ja + "）" if inner_ja else "")
    return rt + me


def note_ja(cls, note):
    n = cl(note)
    title = re.search(r"(?i)championship|title", n) and not re.search(r"(?i)eliminator|contender|tournament|to determine|for the vacant interim", n)
    inter = re.search(r"(?i)interim", n)
    t = cls
    if re.search(r"(?i)championship|title", n) and not re.search(r"(?i)eliminator|contender", n):
        t = ("暫定" if inter else "") + cls + "王座戦"
    return t


def name_of(cell):
    raw = re.sub(r"\(\s*(?:c|ic|mc|c\s*\)|\w{1,3}\d*)\s*\)\s*$", "", cell.strip())
    raw = re.sub(r"\s*\((?:c|ic|mc)\)\s*", " ", cell)
    lk = link_of(raw)
    disp = cl(raw)
    return lk, disp


def main():
    today = datetime.date.today().isoformat()
    lw = fetch_pages(EN, ["List of UFC events"], 1).get("List of UFC events", "")
    evs = [e for e in events_from_list(lw) if e["d"] <= today]
    print("大会", len(evs))
    pages = fetch_pages(EN, [e["link"] for e in evs], 25)
    rows = []      # (event, fight)
    links = set()
    for e in evs:
        w = pages.get(e["link"], "")
        for f in bouts(w):
            cls, a, res, b, me, rd, tm, note = f[:8]
            la, da = name_of(a); lb, db = name_of(b)
            if not da or not db: continue
            rdn = re.match(r"\d+", rd.strip() or "x")
            rows.append((e, {"c": cls_ja(cls), "a": (la, da), "b": (lb, db), "res": cl(res).lower(), "me": me, "rd": rdn.group(0) if rdn else "", "tm": cl(tm), "note": note}))
            for l in (la, lb):
                if l: links.add(l)
    print("試合", len(rows), "選手リンク", len(links))
    # 日本語版の記事名（言語間リンク）
    ja = {}
    L = sorted(links)
    for i in range(0, len(L), 50):
        ch = L[i:i + 50]; cont = {}
        while True:
            j = call(EN, dict({"action": "query", "titles": "|".join(ch), "prop": "langlinks", "lllang": "ja", "lllimit": 500, "redirects": 1}, **cont))
            q = j.get("query", {}); alias = {}
            for key in ("normalized", "redirects"):
                for x in q.get(key, []): alias[x["from"]] = x["to"]
            for p in q.get("pages", []):
                if p.get("langlinks"): ja[p["title"]] = p["langlinks"][0]["title"]
            for a_, t_ in alias.items():
                if t_ in ja: ja[a_] = ja[t_]
            cont = j.get("continue") or {}
            if not cont: break
        time.sleep(1.0)
        if (i // 50) % 10 == 0: print("  言語間リンク", min(i + 50, len(L)), "/", len(L), "日本語名", len(ja))
    have = set(json.load(open(D + "fighters.json", encoding="utf-8"))["fighters"])
    disamb = lambda t: re.sub(r"\s*[（(](?:格闘家|総合格闘家|キックボクサー|プロレスラー|ボクサー|柔道家|レスラー)[）)]$", "", t)
    nm = lambda lk, disp: disamb(ja[lk]) if lk in ja else re.sub(r"\s*\(.*?\)$", "", disp)
    F = {}
    for e, f in rows:
        na, nb = nm(*f["a"]), nm(*f["b"])
        res = f["res"]
        mt = method_ja(f["me"], f["rd"], f["tm"]).strip()
        if re.match(r"(?i)no contest", cl(f["me"])): ra, rb = "N", "N"
        elif re.match(r"(?i)draw", cl(f["me"])) or res.startswith("draw"): ra, rb = "D", "D"
        elif res.startswith("def") or res == "def.": ra, rb = "W", "L"
        elif res in ("nc", "no contest"): ra, rb = "N", "N"
        else: ra, rb = "D", "D"
        n = note_ja(f["c"], f["note"])
        for me, op, r in ((na, nb, ra), (nb, na, rb)):
            if me in have: continue      # 日本語の戦績表に入っている選手は、そちらにUFCの試合も入っている
            F.setdefault(me, []).append({"k": "mma", "r": r, "o": op, "ow": "", "m": mt, "e": e["t"], "n": n, "d": e["d"]})
    out = {}
    for n, fs in F.items():
        fs.sort(key=lambda x: x["d"], reverse=True)
        rec = {"W": sum(x["r"] == "W" for x in fs), "L": sum(x["r"] == "L" for x in fs), "D": sum(x["r"] == "D" for x in fs), "N": sum(x["r"] == "N" for x in fs), "w": [0, 0, 0, 0], "l": [0, 0, 0, 0]}
        out[n] = {"rec": rec, "fights": fs}
    json.dump({"fighters": out}, open(D + "ufc.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("保存 選手", len(out), "試合行", sum(len(v["fights"]) for v in out.values()), "日本語名の選手", sum(1 for n in out if re.search(r"[ぁ-んァ-ン一-龥]", n)))


if __name__ == "__main__":
    main()
