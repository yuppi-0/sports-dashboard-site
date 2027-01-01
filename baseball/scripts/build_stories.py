"""選手紹介の自動分を docs/baseball/data/hub/story_{npb,mlb}.json に足す。
手で書いた紹介(auto の印がないもの)は変えない。材料は、サイトの成績・受賞歴と、
tools/wiki/basic.json(Wikipedia日本語版の基本情報欄)と tools/wiki/awards.json(同じく受賞歴と通算の節目)。
受賞と節目は、手で書いた紹介にも more として足す(本文に同じ話がある年は足さない)。
使い方: python baseball/scripts/build_stories.py"""
import json, re, unicodedata

R = "docs/baseball/data/hub/"
load = lambda f: json.load(open(f, encoding="utf-8"))
WIKI = load("tools/wiki/basic.json")
AWARDS = load("tools/wiki/awards.json")
WY = {f"{lg}_{k}": load(R + f"wy_{lg}_{k}.json") for lg in ("npb", "mlb") for k in ("pitcher", "batter")}      # 年度別成績(Wikipedia)
POS = {"捕": "捕手", "一": "一塁手", "二": "二塁手", "三": "三塁手", "遊": "遊撃手", "左": "外野手", "中": "外野手", "右": "外野手", "指": "指名打者", "打": "野手", "走": "野手"}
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

TITLES = ("最高勝率", "最多安打", "最高出塁率", "最優秀中継ぎ", "最多勝", "最多セーブ", "最多奪三振", "最優秀防御率", "首位打者", "本塁打王", "打点王", "盗塁王")

def could_have_won(s, name):
    """受賞歴のない2020年以前の年に、その賞を取れた可能性がある成績か(Wikipediaのページがない選手向け。多めに見積もる)"""
    v = lambda k: s.get(k) or 0
    rule = {"最多勝": v("w") >= 11, "最多セーブ": v("s") >= 20, "最多奪三振": v("so") >= 130, "最優秀防御率": v("ip") >= 120,
            "首位打者": v("pa") >= 370, "本塁打王": v("hr") >= 30, "打点王": v("rbi") >= 85, "盗塁王": v("sb") >= 24}
    if name in rule: return rule[name]
    return v("w") >= 10 or v("s") >= 20 or v("hld") >= 30 or v("hr") >= 20 or v("h") >= 130      # MVP・沢村賞など

def streak(won, y):
    n = 1
    while y - n in won: n += 1
    return n

def all_awards(lg, i, p):
    """受賞の一覧 [(年, NPB/MLB, 賞)] と、全部そろっているか(Wikipediaの受賞欄がある選手)"""
    home = lg.upper()
    got = {(y, home, n) for y, n in p.get("aw") or []}
    w = AWARDS.get(lg, {}).get(i)
    if w: got |= {tuple(x) for x in w["aw"]}
    return sorted(got), bool(w and w["aw"])

# 手で書いた経歴の中で、同じ話とみなす言葉
SAME = {"最多勝": r"最多勝|[三四]冠", "最優秀防御率": r"最優秀防御率|投手[二三四]冠", "最多奪三振": r"最多奪三振|投手[二三四]冠", "最高勝率": r"最高勝率|投手[三四]冠", "首位打者": r"首位打者|三冠王",
        "本塁打王": r"本塁打王|最多本塁打|三冠王", "打点王": r"打点王|最多打点|三冠王", "MVP": r"(?<!月間)(?<!大会)(?<!シリーズ)(?<!ゲームの)MVP|(?<!シリーズ)最優秀選手(?!賞)", "新人王": r"新人王|最優秀新人", "沢村賞": r"沢村", "サイ・ヤング賞": r"サイ・ヤング賞を?(?!投票)",
        "ゴールデングラブ賞": r"ゴールデン・?グラブ", "ゴールドグラブ賞": r"ゴールドグラブ|ゴールド・グラブ", "最優秀中継ぎ": r"最優秀中継ぎ"}

def told(history, y, pattern):
    return any(int(h[0]) == y and re.search(pattern, h[1].replace("*", "")) for h in history)

def award_lines(lg, p, aw, full, history):
    home = lg.upper(); years = {}
    for y, league, name in aw: years.setdefault((league, name), set()).add(y)
    first = min(s["y"] for s in p["seasons"])
    out, groups = [], {}
    for y, league, name in aw:
        won = years[(league, name)]; nth, run = sorted(won).index(y) + 1, streak(won, y)
        if told(history, y, SAME.get(name, re.escape(name))): continue
        pre = "" if league == home else f"{league}で"
        if name == "新人王": out.append([str(y), f"{pre}*新人王*に選ばれた。"]); continue
        # ベストナインとグラブの賞は、毎年並べると長くなるので、初回と最新(3回以上のとき)だけ
        if name in ("ベストナイン", "ゴールデングラブ賞", "ゴールドグラブ賞", "シルバースラッガー賞") and not (nth == 1 or (nth == len(won) and nth >= 3)): continue
        sure = full or (first > 2005 if lg == "npb" else first >= 2022) and not any(could_have_won(s, name) for s in p["seasons"] if s["y"] <= 2020)
        if sure: head = "自身初となる" if nth == 1 else (f"{run}年連続{nth}度目となる" if run >= 2 else f"{nth}度目となる")
        else: head = f"{run}年連続となる" if run >= 2 else ""
        kind = "タイトル" if name in TITLES else ("MVP" if name == "MVP" else "賞")
        groups.setdefault((y, pre, head, kind), []).append(f"*{name}*" if BIG.search(name) else name)
    for (y, pre, head, kind), names in groups.items():
        x = "と".join(names)
        if kind == "タイトル": text = f"{pre}{head}{x}のタイトルを獲得した。"
        elif kind == "MVP": text = f"{pre}{head}*MVP*に選ばれた。"
        else: text = f"{pre}{head}{x}を受賞した。"
        out.append([str(y), text])
    marks = sorted({tuple(m) for m in (AWARDS.get(lg, {}).get(p["id"]) or {}).get("marks", [])})
    both = lg == "mlb" and any(a[1] == "NPB" for a in aw + [list(m) for m in marks])      # 日本でも記録がある選手は、どちらの通算かを書く
    for y, league, what in marks:
        if told(history, y, re.escape(what.replace("通算", ""))): continue
        pre = ("メジャー" if both and what.startswith("通算") else "") if league == home else f"{league}で"
        out.append([str(y), f"{pre}*{what}*に到達した。" if what.startswith("通算") else f"{pre}*{what}*を達成した。"])
    return sorted(out, key=lambda h: h[0])

MD = r"\d{1,2}月\d{1,2}日"
def no_dates(t):      # 「9月24日」のような細かい日付は書かない
    t = re.sub(rf"{MD}から((\d{{1,2}}月)?\d{{1,2}}日)(にかけて|まで)の?", "", t)
    t = re.sub(rf"(\d{{4}}年){MD}から(?=\d+週)", r"\1に", t)
    t = re.sub(rf"(\d{{4}}年){MD}", r"\1", t)      # 年があるときは、年と続きの言葉を残す
    return re.sub(rf"{MD}(には|に|の|から)?、?", "", t)

def season_line(pit, rows):
    """画面の年度別成績の表(Wikipedia。2026年の未掲載分は手元の値)の2026年の行から、ひとことの成績の部分を作る"""
    x = next((r for r in rows if r["y"] == 2026), None)
    if not x: return ""
    v = lambda x, k: x.get(k) or 0
    y = 2026
    g = v(x, "g")
    if not g: return ""
    if pit:
        era = f"{x['era']:.2f}" if x.get("era") is not None and v(x, "ip") >= 10 else None      # 投球回が少ない年の防御率は書かない
        if v(x, "w") and v(x, "ip") / g >= 3.5 and era: return f"{y}年は{v(x, 'w')}勝、防御率{era}"
        return f"{y}年は{g}試合に登板" + (f"し、防御率{era}" if era else "")
    if v(x, "pa") >= 100 and x.get("avg") is not None:
        return f"{y}年は打率{('%.3f' % x['avg']).lstrip('0')}" + (f"、{v(x, 'hr')}本塁打" if v(x, "hr") else "")
    return f"{y}年は{g}試合に出場"

NPB_PREF = ("読売", "阪神", "中日", "横浜", "広島", "東京ヤクルト", "福岡", "北海道", "千葉ロッテ", "東北楽天", "オリックス", "埼玉西武")
NPB_NAMES = ("ジャイアンツ", "タイガース", "ドラゴンズ", "ベイスターズ", "カープ", "スワローズ", "ホークス", "ファイターズ", "マリーンズ", "イーグルス", "バファローズ", "ライオンズ")

def build(lg):
    npb = lg == "npb"
    out = {k: v for k, v in load(R + f"story_{lg}.json").items() if not v.get("auto")}
    players = {}
    for kind in ("pitcher", "batter"):
        for p in load(R + f"{lg}_{kind}.json")["players"]:
            if p["seasons"][-1]["y"] != 2026: continue
            q = players.setdefault(p["id"], {})
            q[kind] = p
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
        # 一言: 直近2年のタイトル → 大きな賞 → そのほかの受賞 → 2026年の成績
        aw, _ = all_awards(lg, i, p)
        if npb and dy and domestic: aw = [a for a in aw if a[0] > int(dy)]
        home = [a for a in aw if a[1] == lg.upper()]
        main = [a for a in home if a[2] not in ("ベストナイン", "ゴールデングラブ賞", "ゴールドグラブ賞", "シルバースラッガー賞")]
        order = lambda L: sorted(L, key=lambda a: (-a[0], 0 if BIG.search(a[2]) else 1))
        pick = (order([a for a in main if a[0] >= 2025]) or order([a for a in main if BIG.search(a[2])]) or order(main) or order(home) or [None])[0]
        t = s.get("t") or ""; t = MLB_TEAM.get(t, t)
        hand = box.get("利き腕", "")[:1]
        role = (f"{hand}腕" if hand in ("左", "右") else "投手") if pit else POS.get((s.get("pos") or "")[:1], "野手")
        if pick:
            y, _, name = pick
            run = streak({a[0] for a in home if a[2] == name}, y)
            when = (f"{run}年連続で" if y >= 2025 else f"{y - run + 1}年から{run}年連続で") if run >= 2 else f"{y}年に"
            verb = "に選ばれた" if name in ("MVP", "新人王") else ("を受賞した" if name not in TITLES else "を獲得した")
            one = f"{y}年の新人王、{t}の{role}" if name == "新人王" else f"{when}{name}{verb}、{t}の{role}"
        else:
            line = season_line(pit, WY.get(f"{lg}_{kind}", {}).get(i, {}).get("rows", []))
            one = f"{t}の{role}。{line}" if line else f"{t}の{role}"
        basic = []
        if ok:
            if not npb: basic.append(["名前", re.sub(r"\s*[(（].*?[)）]$", "", w["title"])])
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
            if domestic:      # 独立リーグなどを経た選手は、最初のNPB球団を入団先にする
                club = next((n for n, _ in pro if n.startswith(NPB_PREF) and n.endswith(NPB_NAMES)), None)
                if club: hist.append([dy, f"*{rank}*で{club}に入団した。"])
            elif not npb and "ドラフト" in rank: hist.append([dy, f"{rank}で指名され、プロ入りした。"])
        if ok and npb and pro and not hist:
            j = next(((n, y) for n, y in pro if n.startswith(NPB_PREF) and n.endswith(NPB_NAMES)), None)
            if j: hist.append([str(j[1]), f"{j[0]}に入団した。"])
        # 移籍: Wikipediaの基本情報の経歴欄にある球団と開始年から
        clubs = []
        for n, y in pro:
            club = n.startswith(NPB_PREF) and n.endswith(NPB_NAMES) if npb else any(t in n for t in MLB_TEAM.values())
            if club and (not clubs or clubs[-1][0] != n): clubs.append((n, y))
            elif not club and npb and any(t in n for t in MLB_TEAM.values()) and (not clubs or clubs[-1][0] != n): clubs.append((n, y))
        if ok:
            joined = {re.sub(r".*?で(.+)に入団した。", r"\1", t) for _, t in hist if "入団" in t} | {re.sub(r"に入団した。", "", t) for _, t in hist if "入団" in t}
            moves = {}
            for n, y in clubs[1:]:
                if n not in joined: moves.setdefault(y, []).append(n)
            for y, names in moves.items():
                hist.append([str(y), f"{'、'.join(names[:-1])}を経て、{names[-1]}に移籍した。" if len(names) > 1 else f"{names[0]}に移籍した。"])
        hist.sort(key=lambda h: h[0])
        out[i] = {"one": one, "basic": basic, "history": hist, "person": [], "page": w["title"] if ok else None, "auto": 1}
    # 受賞と通算の節目は、手で書いた分にも足す
    for i, x in out.items():
        both = players.get(i)
        if not both: continue
        kind = next(iter(both))
        seasons = [s for k in both for s in both[k]["seasons"]]
        merged = sorted({tuple(a) for k in both for a in both[k].get("aw") or []})
        p = {"id": i, "seasons": seasons, "aw": merged}
        aw, full = all_awards(lg, i, p)
        dy = next((int(h[0]) for h in x["history"] if "ドラフト" in h[1] and "入団" in h[1]), None)
        if lg == "npb" and dy: aw = [a for a in aw if a[0] > dy]
        x["more"] = award_lines(lg, p, aw, full, x["history"])
    for x in out.values():
        x["history"] = [[h[0], no_dates(h[1])] for h in x["history"]]
        x["person"] = [no_dates(v) for v in x["person"]]
    if lg == "mlb":      # 英語表記は、Wikipediaの基本情報の欄(大文字・Jr.などが正しい)があればそれを使う
        for i, x in out.items():
            en = (WIKI.get(lg, {}).get(i) or {}).get("box", {}).get("英語表記", "").split("\n")[0].strip()
            if re.fullmatch(r"[A-Za-zÀ-ÿ .'\-]+", en): x["en"] = en
    json.dump(out, open(R + f"story_{lg}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    a = [v for v in out.values() if v.get("auto")]
    print(lg, "合計", len(out), "自動", len(a), "Wikipedia一致", n_wiki, "プロフィールあり", sum(bool(v["basic"]) for v in a), "経歴あり", sum(bool(v["history"]) for v in a))

for lg in ("npb", "mlb"): build(lg)
