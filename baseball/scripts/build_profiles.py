"""選手まとめの「ひと目でわかる紹介」を docs/baseball/data/hub/profile_{npb,mlb}_pitcher.json に作る。
10人は手で書いた文章(P, WW)。ほかの投手(2026年に投球回20以上)は、同じ形の文章を成績の順位から自動で組み立てる。
能力のランク(G〜S)は、成績の順位から(区切りは球種ランクと同じ)。文章は順位の5段階に合わせて選ぶ。文章はAIが成績をもとに書いたもの。
小話は日本語版Wikipediaの本文にある事実を短くまとめたもの(2026-12確認)。
使い方: python baseball/scripts/build_profiles.py"""
import glob, gzip, json, os, re, unicodedata
R = "docs/baseball/data/"
BASE = R + "プロ野球/2026年/1軍/レギュラーシーズン/pitcher_cards_numeric/"
hub = json.load(open(R + "hub/npb_pitcher.json", encoding="utf-8"))["players"]
files = {re.sub(r"^h_|[\s_.．]", "", unicodedata.normalize("NFKC", f[:-8])): f for f in os.listdir(BASE) if f.endswith(".gz")}
def role(s): return "先発" if s.get("r") == "先発" else "救援"
W = "https://ja.wikipedia.org/wiki/"
P = {  # 名前: (ひとこと, 武器, 弱点, 見どころ, 小話[], Wikipediaのページ名)
 "村上 頌樹": ("四球を出さずに、長い回を投げる", "チェンジアップで空振りを取る", "打球が上がりやすい方", "速さで押すタイプではないが、四球を出さずに長い回を投げ切る",
   ["高3春のセンバツで全5試合を1人で投げ抜き、決勝ではサヨナラ打も放って同校初の甲子園優勝。", "2023年に新人王とMVPを同時に受賞した。"], "村上頌樹"),
 "伊藤 大海": ("長い回を任される、日本ハムの沢村賞投手", "ストレートとスライダーで空振りを取る", "ヒットは打たれる方", "打たれても四球を出さず、長いイニングを投げる",
   ["駒澤大学を1年で中退し、翌春に苫小牧駒澤大学へ入り直した。", "北海道出身の選手として、球団の北海道移転後初のドラフト1位になった。"], "伊藤大海_(野球)"),
 "才木 浩人": ("三振の山を築く、フォークの本格派", "落差のあるフォークと速いストレート", "フライを打たれることが多い", "追い込んでからのフォーク",
   ["野球を始めた時は捕手で、中学2年の秋に投手へ転向した。"], "才木浩人"),
 "髙橋 遥人": ("振らせても打たせても強い左腕", "空振りもゴロも取れるツーシーム", "2024・2025年は投げた回が少なかった", "ツーシームで内野ゴロを打たせる場面",
   ["高3でプロ志望届を出したが指名されず、亜細亜大学へ進んだ。", "2026年の沢村賞は、阪神の投手では2003年の井川慶以来23年ぶり。"], "髙橋遥人"),
 "東 克樹": ("速さより制球。ゴロで打ち取る左腕", "四球を出さず、ゴロを打たせる", "三振は多く取らない", "内野ゴロを重ねて淡々とアウトを取る",
   ["大学時代、関西学生野球でノーヒットノーランを2度達成。1人で2度は同リーグ史上初。", "2017年のドラフトで、ただ1人の単独1位指名だった。"], "東克樹"),
 "平良 海馬": ("抑えから先発へ。速球で押す右腕", "先発の中でも際立つ速いストレート", "四球は少し多め", "先発で長く投げても速球で空振りを取れる",
   ["高校入学直後の最速は126km/h。在学中に154km/hまで伸びた。", "中継ぎ・セーブ・防御率の3タイトル獲得は、NPB史上初。"], "平良海馬"),
 "荘司 康誠": ("空振りを取る力は先発トップ", "空振りを奪えるカットボールとスプリット", "三振が多いわりに失点はやや多い", "1試合で三振をいくつ取るか",
   ["高校で本格的に投手へ転向した。", "2022年のドラフトは楽天とロッテが1位指名し、抽選で楽天に決まった。"], "荘司康誠"),
 "金丸 夢斗": ("勝ち星以上に内容がいい若い左腕", "四球が少なく、ゴロを打たせる", "勝ち星が伸びていない", "ゴロを打たせて長い回を投げる",
   ["関西大学で、リーグの防御率1位に3度輝いた。", "2024年のドラフトでは4球団が1位指名し、抽選で中日に決まった。"], "金丸夢斗"),
 "Ｒ．マルティネス": ("セーブ王を何度も取った抑え投手", "速いストレートとスプリット", "目立つ弱点は少ない", "リードして迎えた9回の登板",
   ["育成選手として中日と契約し、支配下登録をつかんだ。", "2026年に通算250セーブ。育成出身と外国人投手では史上初。"], "ライデル・マルティネス"),
 "大勢": ("試合終盤を任される、速球とフォークの右腕", "空振りを奪うフォーク", "打たれた時は長打になりやすい", "追い込んでからのフォーク", [], None),
}
NOTE = {
 "制球": ["四球がかなり多い", "四球はやや多い", "四球の数は平均的", "四球が少ない", "四球はほぼ出さない"],
 "奪三振": ["打たせて取る", "三振は少なめ", "三振の数は平均的", "三振を多く取れる", "三振の山を築く"],
 "空振り": ["空振りは取りにくい", "空振りはやや少ない", "空振りの数は平均的", "空振りを取れる", "バットに当てさせない"],
 "ゴロ": ["打球がよく上がる", "打球は上がりやすい", "ゴロとフライは平均的", "ゴロを打たせる", "ゴロを打たせる名手"],
 "球の速さ": ["速さでは勝負しない", "速球は遅め", "速球は平均的", "速球が速い", "球界屈指の速球"],
 "安定感": ["波が大きい", "やや波がある", "出来は平均的", "試合を作れる", "毎回安定している"],
}
WW = {'村上 頌樹': (['四球を出さない制球', '空振りを取れるチェンジアップ', 'ヒットも長打も許しにくい'], ['打球が上がりやすい方', '球の速さで押すタイプではない']), '伊藤 大海': (['四球を出さない制球', 'ストレートとスライダーで空振りを取る', '長いイニングを任せられる'], ['ヒットは打たれる方', '長打も浴びやすい']), '才木 浩人': (['リーグ屈指の三振を奪う力', '空振りを取れるフォーク', '速いストレート'], ['フライを打たれることが多い', 'スライダーは打たれやすい']), '髙橋 遥人': (['空振りもゴロも取れるツーシーム', '四球をほとんど出さない', '長打を許さない'], ['2024・2025年は投げた回が少なかった']), '東 克樹': (['四球を出さない制球', 'ゴロを打たせる', '長打を許しにくい'], ['三振は多く取らない', 'ストレートの球速は速くない']), '平良 海馬': (['球界屈指の速球', '空振りを取る力', 'ヒットも長打も許しにくい'], ['四球は少し多め']), '荘司 康誠': (['空振りを取る力は先発トップ', '速いストレート', 'スプリットとカットボール'], ['三振の多さのわりに失点がある']), '金丸 夢斗': (['ゴロを打たせる', '速いストレート', '四球が少ない'], ['勝ち星が伸びていない', 'ヒットは打たれる方']), 'Ｒ．マルティネス': (['速いストレートとスプリット', '何年も抑えを任されてきた実績', 'ヒットを許しにくい'], ['目立つ弱点は少ない']), '大勢': (['空振りを奪うフォーク', '速いストレート', '四球を出さない'], ['打たれた時は長打になりやすい', '2026年は登板が少なめ'])}
# 球種ごとのランク(G〜S)。同じ球種を投げる投手の中の順位から: S=上位5% A=15% B=30% C=50% D=65% E=80% F=90% G=それ以下
def grade(q):      # q: 0(一番上)〜1(一番下)
    return next((g for lim, g in ((.05, "S"), (.15, "A"), (.30, "B"), (.50, "C"), (.65, "D"), (.80, "E"), (.90, "F")) if q <= lim), "G")

LEVEL = {"S": 5, "A": 5, "B": 4, "C": 3, "D": 3, "E": 2, "F": 2, "G": 1}      # 文章の強さはランクに合わせる
def level(rank, total): return LEVEL[grade((rank - 1) / max(total - 1, 1))]

def pitch_grades(d):      # [球種, 投球割合, [空振り, カウント, ゴロ]]。強い順
    out = []
    for r in d["season_pitch_detail"]["all"]:
        if r["pct"] < 5 or r["count"] < 50: continue
        def q(k):
            x = r.get("ranks", {}).get(k)
            return (x["rank"] - 1) / max(x["total"] - 1, 1) if x and x.get("rank") else None
        vals = [q("swstr_pct"), q("strike_pct"), q("gb_pct")]      # 空振りは空振り率だけ(ボール球SW%は四球の少なさに近い指標)
        have = [v for v in vals if v is not None]
        g = lambda v: grade(v) if v is not None else "-"
        if have: out.append((sum(have) / len(have), -r["count"], [r["name"], round(r["pct"]), [g(v) for v in vals]]))
    return [x for _, _, x in sorted(out)]

# ---- 自動で組み立てる文章 ----
WEAPON = {"制球": ("四球をほとんど出さない", "四球が少ない"), "奪三振": ("三振を奪う力が際立つ", "三振を多く取れる"), "空振り": ("空振りを量産できる", "空振りを取れる"),
          "ゴロ": ("ゴロを量産できる", "ゴロを打たせられる"), "球の速さ": ("球界でも指折りの速球", "速球が速い"), "打たれにくさ": ("ヒットをほとんど許さない", "ヒットを打たれにくい"), "長打": ("長打をほとんど許さない", "長打を許しにくい")}
WEAK = {"制球": ("四球の多さが課題", "四球はやや多め"), "奪三振": ("三振は多く取らない", "三振はやや少なめ"), "空振り": ("空振りは取りにくい", "空振りはやや少なめ"),
        "ゴロ": ("フライを打たれることが多い", "打球はやや上がりやすい"), "球の速さ": ("球の速さで押すタイプではない", "速球はやや遅め"), "打たれにくさ": ("ヒットを打たれやすい", "ヒットはやや打たれやすい"), "長打": ("長打を浴びやすい", "長打はやや浴びやすい")}
CATCH = {"制球": "四球を出さない", "奪三振": "三振を奪える", "空振り": "空振りが取れる", "ゴロ": "ゴロを打たせる", "球の速さ": "速球で押す", "打たれにくさ": "打たれにくい", "長打": "長打を許さない"}

def auto_text(levels, d, rl, s):
    good = [k for lv in (5, 4) for k, v in levels.items() if v == lv]
    bad = [k for lv in (1, 2) for k, v in levels.items() if v == lv]
    weapon = [WEAPON[k][0 if levels[k] == 5 else 1] for k in good][:4] or ["大きく抜けた項目はなく、まとまりで勝負する"]
    weak = [WEAK[k][0 if levels[k] == 1 else 1] for k in bad][:3] or ["目立つ弱点は少ない"]
    who = "先発" if rl == "先発" else ("抑え" if (s.get("s") or 0) >= 15 else "救援")
    if len(good) >= 2: catch = f"{CATCH[good[0]]}うえに、{CATCH[good[1]]}{who}" if good[0] != "球の速さ" else f"速球で押し、{CATCH[good[1]]}{who}"
    elif good: catch = f"{CATCH[good[0]]}{who}"
    else: catch = f"まとまりで勝負する{who}" if len(bad) < 3 else f"これから武器を磨く{who}"
    rows = [r for r in d["season_pitch_detail"]["all"] if r["pct"] >= 12]
    def best(k):
        c = [(r["ranks"][k]["rank"] / r["ranks"][k]["total"], r["name"]) for r in rows if r.get("ranks", {}).get(k, {}).get("rank")]
        return min(c) if c else (1, None)
    sw, gb = best("swstr_pct"), best("gb_pct")
    main = max(d["season_pitch_detail"]["all"], key=lambda r: r["count"])["name"]
    if sw[0] <= .3: watch = f"{sw[1]}で空振りを奪う場面"
    elif gb[0] <= .3: watch = f"{gb[1]}でゴロを打たせる場面"
    else: watch = f"軸の{main}をどう使って打ち取るか"
    return catch, weapon, weak, watch

NOTE_KEYS = (("制球", "bb_pct"), ("奪三振", "k_pct"), ("空振り", "swstr_pct"), ("ゴロ", "gb_pct"))
# ---- 安定感: 先発はQS率(6回以上・自責3以内)、救援は無失点で終えた登板の割合。公式戦の登板記録から ----
def name_key(n):
    n = unicodedata.normalize("NFKC", n)
    if "," in n: n = " ".join(x.strip() for x in reversed(n.split(",", 1)))
    return re.sub(r"[\s_.\-'’]", "", n).lower()

def steadiness(lg, year=2026):
    d = R + ("プロ野球/2026年/1軍/レギュラーシーズン" if lg == "npb" else f"MLB/{year}年/公式戦") + "/games/json/"
    log = {}
    for f in sorted(glob.glob(d + f"{year}-*.json*")):
        with (gzip.open if f.endswith(".gz") else open)(f, "rt", encoding="utf-8") as fh: j = json.load(fh)
        for day, games in j.items():
            if not day.startswith(str(year)): continue
            for g in games:
                if not isinstance(g, dict): continue
                for side in ("home", "away"):
                    for p in g.get("pitchers", {}).get(side, []):
                        a, _, c = str(p.get("ip") or "0").partition(".")
                        outs, start = int(a or 0) * 3 + int(c or 0), p.get("role") == "先発"
                        x = log.setdefault(name_key(p["name"]), {"先発": [0, 0, 0], "救援": [0, 0, 0]})["先発" if start else "救援"]
                        x[0] += 1; x[2] += outs; x[1] += (outs >= 18 and p.get("er", 0) <= 3) if start else (p.get("r", 0) == 0)
    return log
MIN_GAMES = {"先発": 8, "救援": 15}
MIN_IP, BASE_IP = 3, 20      # 能力を出す下限と、順位の母集団にする下限。その間の投手は「参考値」(small)
TOP_KEY = {"bb_pct": "bb_pct_season", "k_pct": "k_pct_season", "swstr_pct": "swstr_pct_season", "gb_pct": "gb_pct"}
def position(value, pop, low_good=False):      # 母集団の中の位置 0(一番上)〜1(一番下)
    better = sum((x < value) if low_good else (x > value) for x in pop)
    return min(better / max(len(pop) - 1, 1), 1)

# ---- 野手の能力: 打席100以上の打者の中の順位から ----
# 注意: カードの contact_pct_season はゾーン内スイング率なので使わない。ミートは、スイングのうち空振りした割合(whiff)の少なさ
BAT_ABILITY = (("ミート", lambda d: d.get("whiff_pct_season"), True, ["空振りが多い", "空振りはやや多い", "当てる力は平均的", "バットに当てる", "めったに空振りしない"]),
               ("長打力", lambda d: None if d.get("slg") is None or d.get("avg") is None else d["slg"] - d["avg"], False, ["長打は少ない", "長打はやや少ない", "長打は平均的", "長打が出る", "球界屈指の長打力"]),
               ("選球眼", lambda d: d.get("chase_pct_season"), True, ["ボール球をよく振る", "ボール球をやや振る", "選び方は平均的", "ボール球を見極める", "ボール球に手を出さない"]),
               ("盗塁", lambda d: None if not d.get("pa") else (d.get("sb") or 0) / d["pa"], False, ["盗塁はほぼしない", "盗塁は少ない", "盗塁は時々", "盗塁ができる", "盗塁で勝負できる"]))
MIN_PA, BASE_PA = 10, 100

# MLBは、出塁力と盗塁の代わりに走塁と守備力(カードの seasons に入っている指標)
def run_value(d, year): return ((((d.get("seasons") or {}).get(str(year)) or {}).get("defense") or {}).get("baserunning") or {}).get("rbaser")
def def_key(n):      # 名前の照合用: 「Last, First」を直し、Jr.・II などの世代の表記、アクセント記号、点を除く
    n = re.sub(r"\s*\([^)]*\)", "", n)
    if "," in n: n = " ".join(x.strip() for x in reversed(n.split(",", 1)))
    n = "".join(c for c in unicodedata.normalize("NFKD", n) if not "\u0300" <= c <= "\u036f").lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", n)
    return re.sub(r"[^a-z]", "", n)

def load_defense(year):
    """tools/mlb_def/def_{年}.json(Baseball Savant。規定に届かない選手も含む) → {名前: {"野": 防いだ点, "捕": 捕球+後逸防止の点}}。同じ名前で別人がいるときは使わない"""
    path = f"tools/mlb_def/def_{year}.json"
    if not os.path.exists(path): return {}
    raw = json.load(open(path, encoding="utf-8"))
    out = {}
    for kind, keys in (("野", ("oaa",)), ("捕", ("framing", "blocking"))):
        ids, total = {}, {}
        for k in keys:
            for pid, name, v in raw.get(k, []):
                ids.setdefault(def_key(name), set()).add(pid); total[def_key(name)] = total.get(def_key(name), 0) + v
        for n, v in total.items():
            if len(ids[n]) == 1: out.setdefault(n, {})[kind] = v
    return out
DEFENSE = {y: load_defense(y) for y in range(2021, 2027)}

def field_value(d, year):      # (種類, 値)。捕手は捕球の指標、ほかは守備で防いだ点
    s = (d.get("seasons") or {}).get(str(year)) or {}; x = DEFENSE[year].get(def_key(d.get("name") or ""), {})
    kind = "捕" if s.get("pos") == "捕" else "野"
    return (kind, x[kind]) if kind in x else None
RUN_NOTES = ["走塁で損をしがち", "走塁はやや苦手", "走塁は平均的", "走塁がうまい", "走塁で点を稼ぐ"]
FIELD_NOTES = ["守備は苦手", "守備はやや苦手", "守備は平均的", "守備がうまい", "球界屈指の守備"]

def build_batters(lg, year=2026):
    base = R + ("プロ野球/2026年/1軍/レギュラーシーズン" if lg == "npb" else f"MLB/{year}年/公式戦") + "/batter_cards_numeric/"
    suffix = "" if year == 2026 else f"_{year}"
    norm = lambda n: re.sub(r"^h_|[\s_.．]", "", unicodedata.normalize("NFKC", n))
    files = {norm(f[:-8]): f for f in os.listdir(base) if f.endswith(".gz")}
    players = [p for p in json.load(open(R + f"hub/{lg}_batter.json", encoding="utf-8"))["players"] if any(x["y"] == year for x in p["seasons"])]
    cards = {}
    for p in players:
        f = files.get(norm(p["name"]) if lg == "npb" else norm(p["id"])) or files.get(norm(p["id"]))
        if not f and lg == "npb":
            short = re.sub(r"^[A-Za-z]", "", norm(p["name"]))
            c = [v for kk, v in files.items() if len(short) >= 3 and (kk == short or re.sub(r"^[A-Za-z]", "", kk) == short)]
            f = c[0] if len(c) == 1 else None
        if f: cards[p["id"]] = json.load(gzip.open(base + f, "rt", encoding="utf-8"))
    pop = [d for d in cards.values() if (d.get("pa") or 0) >= BASE_PA]
    out = {}
    for i, d in cards.items():
        if (d.get("pa") or 0) < MIN_PA: continue
        stats = []
        for lab, value, low_good, notes in (BAT_ABILITY if lg == "npb" else BAT_ABILITY[:3]):
            v = value(d)
            if v is None: continue
            g = "G" if lab == "盗塁" and v == 0 else grade(position(v, [value(x) for x in pop if value(x) is not None], low_good))
            stats.append([lab, g, notes[LEVEL[g] - 1]])
        if not stats: continue
        if lg == "mlb":
            v = run_value(d, year)
            if v is None: stats.append(["走塁", "-", "データなし"])
            else:
                g = grade(position(v, [x for x in (run_value(c, year) for c in pop) if x is not None])); stats.append(["走塁", g, RUN_NOTES[LEVEL[g] - 1]])
            f = field_value(d, year)
            if f is None: stats.append(["守備力", "-", "データなし"])
            else:
                g = grade(position(f[1], [y[1] for y in (field_value(c, year) for c in pop) if y and y[0] == f[0]])); stats.append(["守備力", g, FIELD_NOTES[LEVEL[g] - 1]])
        out[i] = {"stats": stats, "grades": [], "trivia": [], "auto": 1}
        if (d.get("pa") or 0) < BASE_PA: out[i]["small"] = 1
    json.dump(out, open(R + f"hub/profile_{lg}_batter{suffix}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(lg, year, "野手の能力", len(out), "/", len(players), "参考値", sum("small" in x for x in out.values()), "母集団", len(pop))

# 投手の能力。MLBは年ごと(2021～2026年)、NPBは球種データのある2026年だけ
for lg, year in [("npb", 2026)] + [("mlb", y) for y in range(2021, 2027)]:
    base = BASE if lg == "npb" else R + f"MLB/{year}年/公式戦/pitcher_cards_numeric/"
    suffix = "" if year == 2026 else f"_{year}"
    hub = json.load(open(R + f"hub/{lg}_pitcher.json", encoding="utf-8"))["players"]
    norm = lambda n: re.sub(r"^h_|[\s_.．]", "", unicodedata.normalize("NFKC", n))
    files = {norm(f[:-8]): f for f in os.listdir(base) if f.endswith(".gz")}
    seas = [(p, x) for p in hub for x in p["seasons"] if x["y"] == year]
    out = {}
    log = steadiness(lg, year)
    def games_of(p, rl):
        k = name_key(p["name"] if lg == "npb" else p["id"])
        x = (log.get(k) or (log.get(re.sub(r"^[a-z]", "", k)) if lg == "npb" else None) or {}).get(rl)      # 外国人は記録側に頭文字がないことがある
        return x if x and x[0] >= MIN_GAMES[rl] else None
    def rate(p, rl):
        x = games_of(p, rl)
        return x[1] / x[0] if x else None
    def card_file(p):
        f = files.get(norm(p["name"]) if lg == "npb" else norm(p["id"])) or files.get(norm(p["id"]))
        if not f and lg == "npb":
            short = re.sub(r"^[A-Za-z]", "", norm(p["name"]))
            c = [v for kk, v in files.items() if len(short) >= 3 and (kk == short or re.sub(r"^[A-Za-z]", "", kk) == short)]
            f = c[0] if len(c) == 1 else None
        return f
    # 球の速さ: ストレートを投げない投手もいるので、一番速い球種の平均球速で順位をつける(5%以上かつ30球以上の球種)。表示は全球種の最速と、その平均
    cards, top, fastest, pops = {}, {}, {}, {k: [] for k in TOP_KEY}
    for p, s in seas:
        if not (lg == "npb" and p["name"] in P) and (s.get("ip") or 0) < MIN_IP: continue
        f = card_file(p)
        if not f: continue
        d = cards[p["id"]] = json.load(gzip.open(base + f, "rt", encoding="utf-8"))
        rows = d["season_pitch_detail"]["all"]
        v = max((r.get("max_vel") or 0 for r in rows), default=0)
        a = max((r.get("avg_vel") or 0 for r in rows if r["pct"] >= 5 and r["count"] >= min(30, max(1, sum(x["count"] for x in rows) // 10))), default=0)
        if v and a: top[p["id"]] = a; fastest[p["id"]] = v
        if (s.get("ip") or 0) >= BASE_IP:
            for k, key in TOP_KEY.items():
                if d.get(key) is not None: pops[k].append(d[key])
    speed_pop = [top[p["id"]] for p, s in seas if p["id"] in top and (s.get("ip") or 0) >= BASE_IP]
    rates = {rl: [r for r in (rate(q, rl) for q, t in seas if role(t) == rl) if r is not None] for rl in MIN_GAMES}
    for p, s in seas:
        hand = lg == "npb" and p["name"] in P
        if not hand and (s.get("ip") or 0) < MIN_IP: continue
        small = not hand and (s.get("ip") or 0) < BASE_IP
        d = cards.get(p["id"])
        if not d: continue
        rk = d["rankings"]
        stats, marks = [], {}
        for lab, key in NOTE_KEYS:
            if not small and rk.get(key, {}).get("rank"): q = (rk[key]["rank"] - 1) / max(rk[key]["total"] - 1, 1)
            elif d.get(TOP_KEY[key]) is not None: q = position(d[TOP_KEY[key]], pops[key], key == "bb_pct")
            else: continue
            marks[lab] = grade(q); stats.append([lab, LEVEL[grade(q)]])
        speed = top.get(p["id"])
        if speed:
            g = grade(position(speed, speed_pop))
            stats.append(["球の速さ", LEVEL[g]]); marks["球の速さ"] = g
        levels = dict(stats)
        for lab, key in (("打たれにくさ", "hit_pct"), ("長打", "xbh_pct")):
            if rk.get(key, {}).get("rank"): levels[lab] = level(rk[key]["rank"], rk[key]["total"])
        rl = role(s)
        stats = [[n, marks[n], f"最速{round(fastest[p['id']])}km/h\n平均{round(speed)}km/h" if n == "球の速さ" else NOTE[n][lv - 1]] for n, lv in stats]
        r = rate(p, rl)
        if r is not None:
            g = grade(sum(x > r for x in rates[rl]) / max(len(rates[rl]) - 1, 1))
            stats.append(["安定感", g, NOTE["安定感"][LEVEL[g] - 1]])
        if hand:
            catch, _, _, watch, trivia, page = P[p["name"]]; weapon, weak = WW[p["name"]]
        else:
            catch, weapon, weak, watch = auto_text(levels, d, rl, s); trivia, page = [], None
        ORDER = ["球の速さ", "制球", "奪三振", "ゴロ", "安定感"]      # 球の力 → 試合の力。空振りは球種の表で見せる
        stats = sorted((z for z in stats if z[0] in ORDER), key=lambda z: ORDER.index(z[0]))
        x = {"catch": catch, "stats": stats, "grades": pitch_grades(d), "weapon": weapon, "weak": weak, "watch": watch, "trivia": trivia, "src": (W + page) if page and trivia else None}
        if not hand: x["auto"] = 1
        if small: x["small"] = 1
        out[p["id"]] = x
    json.dump(out, open(R + f"hub/profile_{lg}_pitcher{suffix}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    build_batters(lg, year)
    print(lg, year, "紹介", len(out), "手書き", sum("auto" not in x for x in out.values()), "対象(投球回20以上)", sum((s.get("ip") or 0) >= 20 for _, s in seas))
