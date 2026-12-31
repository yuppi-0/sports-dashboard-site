"""選手紹介の自動分を docs/baseball/data/hub/story_{npb,mlb}.json に足す。
手で書いた紹介(auto の印がないもの)は変えない。材料は、サイトの成績・受賞歴と、
tools/wiki/basic.json(Wikipedia日本語版の基本情報欄)。
使い方: python baseball/scripts/build_stories.py"""
import json, re, unicodedata

R = "docs/baseball/data/hub/"
load = lambda f: json.load(open(f, encoding="utf-8"))
WIKI = load("tools/wiki/basic.json")
POS = {"捕": "捕手", "一": "一塁手", "二": "二塁手", "三": "三塁手", "遊": "遊撃手", "左": "外野手", "中": "外野手", "右": "外野手", "指": "指名打者", "打": "代打の切り札候補", "走": "走塁の名手候補"}
MLB_TEAM = dict(x.split(":") for x in "ATH:アスレチックス ATL:ブレーブス AZ:Dバックス BAL:オリオールズ BOS:レッドソックス CHC:カブス CIN:レッズ CLE:ガーディアンズ COL:ロッキーズ CWS:ホワイトソックス DET:タイガース HOU:アストロズ KC:ロイヤルズ LAA:エンゼルス LAD:ドジャース MIA:マーリンズ MIL:ブルワーズ MIN:ツインズ NYM:メッツ NYY:ヤンキース PHI:フィリーズ PIT:パイレーツ SD:パドレス SEA:マリナーズ SF:ジャイアンツ STL:カージナルス TB:レイズ TEX:レンジャーズ TOR:ブルージェイズ WSH:ナショナルズ".split())
BIG = re.compile("MVP|沢村賞|サイ・ヤング|新人王|首位打者|本塁打王")
norm = lambda s: re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").lower())
team_name = lambda s: re.sub(r"\s*[(（].*", "", s).strip()

def career(box):
    """経歴の行を (学校・社会人, 球団[(名前, 開始年)]) に分ける"""
    before, pro = [], []
    for line in (box.get("経歴") or "").split("\n"):
        t = line.lstrip("*・ ").strip()
        if not t: continue
        m = re.search(r"[(（]\s*((?:19|20)\d\d)", t)
        if m: pro.append((team_name(t), int(m[1])))
        elif not pro: before.append(team_name(t))
    return before, pro

def wiki_ok(lg, p, w):
    if not w or not (w.get("kind") or "").startswith("Infobox baseball"): return False
    box = w["box"]
    if lg == "npb":
        m = re.search(r"(\d{4})年(\d+)月(\d+)日", box.get("生年月日", ""))
        if p.get("bd") and m: return [int(x) for x in p["bd"].split("-")] == [int(x) for x in m.groups()]
        return bool(m) or not p.get("bd")
    return norm(box.get("英語表記")) == norm(p["name"])

def build(lg):
    npb = lg == "npb"
    out = {k: v for k, v in load(R + f"story_{lg}.json").items() if not v.get("auto")}
    players = {}
    for kind in ("pitcher", "batter"):
        for p in load(R + f"{lg}_{kind}.json")["players"]:
            if p["seasons"][-1]["y"] != 2026: continue
            q = players.setdefault(p["id"], {})
            q[kind] = p
    catch = load(R + f"profile_{lg}_pitcher.json")
    n_wiki = 0
    for i, both in players.items():
        if i in out: continue
        # 投手と野手の両方にいる人は、出番の多い方を主にする
        if len(both) == 2:
            kind = "pitcher" if (both["pitcher"]["seasons"][-1].get("ip") or 0) >= 20 else "batter"
        else: kind = next(iter(both))
        p = both[kind]; pit = kind == "pitcher"; s = p["seasons"][-1]
        w = WIKI.get(lg, {}).get(i); ok = wiki_ok(lg, p, w); box = w["box"] if ok else {}; n_wiki += ok
        before, pro = career(box)
        draft = box.get("ドラフト順位", ""); dy = re.search(r"(19|20)\d\d", draft) or re.search(r"(19|20)\d\d", box.get("プロ入り年度", ""))
        dy = dy[0] if dy else None
        domestic = npb and pro and re.search(r"(育成|高校生|大学生|希望)?.{0,4}ドラフト|自由獲得", draft) and "MLB" not in draft
        if not dy and domestic: dy = str(pro[0][1] - 1)      # NPBは、最初に在籍した年の前の年がドラフトの年
        rank = re.sub(r"^.*?(?=育成|高校生|大学生|希望|ドラフト|MLBドラフト|アマ|国際|自由|\d+位|\d+巡)", "", re.sub(r"(19|20)\d\d年(度)?", "", draft), count=1).strip()
        rank = re.sub(r"[（(].*", "", rank.split("\n")[0]).strip()
        # 一言
        aw = sorted(p.get("aw") or [], key=lambda a: (-a[0], 0 if BIG.search(a[1]) else 1))
        big = next((a for a in aw if BIG.search(a[1])), aw[0] if aw else None)
        t = s.get("t") or ""; t = MLB_TEAM.get(t, t)
        hand = box.get("利き腕", "")[:1]
        role = (f"{hand}腕" if hand in ("左", "右") else "投手") if pit else POS.get((s.get("pos") or "")[:1], "野手")
        if big: one = f"{big[0]}年に{big[1]}を獲得した、{t}の{role}"
        elif pit and i in catch and catch[i].get("catch"): one = f"{t}の{role}。{catch[i]['catch']}"
        else:
            g = s.get("g") or 0
            extra = f"、{s['hr']}本塁打" if not pit and (s.get("hr") or 0) >= 10 else ""
            one = f"{t}の{role}。2026年は{g}試合に{'登板' if pit else '出場'}{extra}" if g else f"{t}の{role}"
        basic = []
        if ok:
            if not npb: basic.append(["名前", w["title"]])
            if box.get("生年月日"):
                m = re.search(r"\d{4}年\d+月\d+日", box["生年月日"])
                if m: basic.append(["生年月日", m[0]])
            if box.get("出身地"): basic.append(["出身", box["出身地"].split("\n")[0][:40]])
            size = "・".join(x for x in (re.match(r"\d{3}", box.get("身長", "")) and box["身長"][:3] + "cm", re.match(r"\d{2,3}", box.get("体重", "")) and re.match(r"\d{2,3}", box["体重"])[0] + "kg") if x)
            if size: basic.append(["体格", size])
            bat = box.get("打席", "")[:1]
            if hand and bat: basic.append(["投打", f"{hand}投{bat}打"])
            first = pro[0][0] if pro else None
            path = before[:]
            if npb and rank and first and dy: path.append(f"{dy}年{rank}で{first}")
            elif not npb and rank: path.append((f"{dy}年" if dy else "") + rank)
            elif first: path.append(first)
            if path: basic.append(["入団まで", " → ".join(path)[:90]])
            if w.get("songs"): basic.append(["登場曲", "、".join(x for x in w["songs"][:2])[:60]])
        # 経歴: 入団 → 移籍 → 受賞(成績の節目は画面側で足す)
        hist = []
        if ok and dy and rank:
            if domestic: hist.append([dy, f"*{rank}*で{pro[0][0]}に入団した。"])
            elif not npb and "ドラフト" in rank: hist.append([dy, f"{rank}で指名され、プロ入りした。"])
        if ok and npb and pro and not hist:
            npb_names = ("ジャイアンツ", "タイガース", "ドラゴンズ", "ベイスターズ", "カープ", "スワローズ", "ホークス", "ファイターズ", "マリーンズ", "イーグルス", "バファローズ", "ライオンズ")
            j = next(((n, y) for n, y in pro if n.startswith(("読売", "阪神", "中日", "横浜", "広島", "東京ヤクルト", "福岡", "北海道", "千葉ロッテ", "東北楽天", "オリックス", "埼玉西武")) and n.endswith(npb_names)), None)
            if j: hist.append([str(j[1]), f"{j[0]}に入団した。"])
        years = [x for x in p["seasons"]]
        for a, b in zip(years, years[1:]):
            if a.get("t") and b.get("t") and a["t"] != b["t"]: hist.append([str(b["y"]), f"{MLB_TEAM.get(b['t'], b['t'])}に移籍した。"])
        byyear = {}
        for y, name in p.get("aw") or []: byyear.setdefault(y, []).append(name)
        for y, names in byyear.items():
            hist.append([str(y), "・".join(f"*{x}*" if BIG.search(x) else x for x in names) + "を獲得した。"])
        hist.sort(key=lambda h: h[0])
        out[i] = {"one": one, "basic": basic, "history": hist, "person": [], "page": w["title"] if ok else None, "auto": 1}
    json.dump(out, open(R + f"story_{lg}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    a = [v for v in out.values() if v.get("auto")]
    print(lg, "合計", len(out), "自動", len(a), "Wikipedia一致", n_wiki, "プロフィールあり", sum(bool(v["basic"]) for v in a), "経歴あり", sum(bool(v["history"]) for v in a))

for lg in ("npb", "mlb"): build(lg)
