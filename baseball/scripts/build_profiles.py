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
 "制球": ["四球がかなり多い", "四球はやや多い", "四球の数は平均的", "四球が少ない", "四球をほとんど出さない"],
 "奪三振": ["打たせて取る", "三振は少なめ", "三振の数は平均的", "三振を多く取れる", "三振の山を築く"],
 "空振り": ["空振りは取りにくい", "空振りはやや少ない", "空振りの数は平均的", "空振りを取れる", "バットに当てさせない"],
 "ゴロ": ["打球がよく上がる", "打球は上がりやすい", "ゴロとフライは平均的", "ゴロを打たせる", "ゴロを打たせる名手"],
 "球の速さ": ["速さでは勝負しない", "速球は遅め", "速球は平均的", "速球が速い", "球界屈指の速球"],
 "登板の多さ": ["登板は少なかった", "登板はやや少ない", "登板数は平均的", "登板が多い", "ほぼ毎試合に備える働き"],
 "スタミナ": ["短い回で交代しがち", "投げる回はやや短め", "投げる回は平均的", "長い回を投げられる", "終盤まで投げ切る"],
 "安定感": ["出来の波が大きい", "やや波がある", "出来は平均的", "試合を作ることが多い", "いつも安定して試合を作る"],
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
        sw = [v for v in (q("swstr_pct"), q("chase_pct")) if v is not None]
        vals = [sum(sw) / len(sw) if sw else None, q("strike_pct"), q("gb_pct")]
        have = [v for v in vals if v is not None]
        if have: out.append((sum(have) / len(have), -r["count"], [r["name"], round(r["pct"]), [grade(v) if v is not None else "-" for v in vals]]))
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

def steadiness(lg):
    d = R + ("プロ野球/2026年/1軍/レギュラーシーズン" if lg == "npb" else "MLB/2026年/公式戦") + "/games/json/"
    log = {}
    for f in sorted(glob.glob(d + "2026-*.json*")):
        with (gzip.open if f.endswith(".gz") else open)(f, "rt", encoding="utf-8") as fh: j = json.load(fh)
        for day, games in j.items():
            if not day.startswith("2026"): continue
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

for lg, base in (("npb", BASE), ("mlb", R + "MLB/2026年/公式戦/pitcher_cards_numeric/")):
    hub = json.load(open(R + f"hub/{lg}_pitcher.json", encoding="utf-8"))["players"]
    norm = lambda n: re.sub(r"^h_|[\s_.．]", "", unicodedata.normalize("NFKC", n))
    files = {norm(f[:-8]): f for f in os.listdir(base) if f.endswith(".gz")}
    seas = [(p, p["seasons"][-1]) for p in hub if p["seasons"][-1]["y"] == 2026]
    out = {}
    log = steadiness(lg)
    def games_of(p, rl):
        k = name_key(p["name"] if lg == "npb" else p["id"])
        x = (log.get(k) or (log.get(re.sub(r"^[a-z]", "", k)) if lg == "npb" else None) or {}).get(rl)      # 外国人は記録側に頭文字がないことがある
        return x if x and x[0] >= MIN_GAMES[rl] else None
    def rate(p, rl):
        x = games_of(p, rl)
        return x[1] / x[0] if x else None
    lengths = [x[2] / x[0] for x in (games_of(q, "先発") for q, t in seas if role(t) == "先発") if x]
    apps = [t.get("g") or 0 for q, t in seas if role(t) == "救援" and (t.get("ip") or 0) >= 20]
    def rank_in(v, all_): return grade(min(sum(y > v for y in all_) / max(len(all_) - 1, 1), 1))
    rates = {rl: [r for r in (rate(q, rl) for q, t in seas if role(t) == rl) if r is not None] for rl in MIN_GAMES}
    for p, s in seas:
        hand = lg == "npb" and p["name"] in P
        if not hand and (s.get("ip") or 0) < 20: continue
        k = norm(p["name"]) if lg == "npb" else norm(p["id"])
        f = files.get(k) or files.get(norm(p["id"]))
        if not f and lg == "npb":
            short = re.sub(r"^[A-Za-z]", "", k)
            c = [v for kk, v in files.items() if len(short) >= 3 and (kk == short or re.sub(r"^[A-Za-z]", "", kk) == short)]
            f = c[0] if len(c) == 1 else None
        if not f: continue
        d = json.load(gzip.open(base + f, "rt", encoding="utf-8"))
        rk = d["rankings"]
        stats = [[lab, level(rk[key]["rank"], rk[key]["total"])] for lab, key in NOTE_KEYS if rk.get(key, {}).get("rank")]
        fb = next((r for r in d["season_pitch_detail"]["all"] if r["name"] in ("ストレート", "フォーシーム")), None)
        v = (fb or {}).get("ranks", {}).get("avg_vel")
        if v and v.get("rank"): stats.append(["球の速さ", level(v["rank"], v["total"])])
        levels = dict(stats)
        marks = {lab: grade((rk[key]["rank"] - 1) / max(rk[key]["total"] - 1, 1)) for lab, key in NOTE_KEYS if rk.get(key, {}).get("rank")}
        if v and v.get("rank"): marks["球の速さ"] = grade((v["rank"] - 1) / max(v["total"] - 1, 1))
        for lab, key in (("打たれにくさ", "hit_pct"), ("長打", "xbh_pct")):
            if rk.get(key, {}).get("rank"): levels[lab] = level(rk[key]["rank"], rk[key]["total"])
        rl = role(s)
        stats = [[n, marks[n], NOTE[n][lv - 1]] for n, lv in stats]
        x = games_of(p, rl)
        if rl == "先発" and x:
            g = rank_in(x[2] / x[0], lengths)
            stats.append(["スタミナ", g, NOTE["スタミナ"][LEVEL[g] - 1] + f'（平均{x[2] / x[0] / 3:.1f}回）'])
        elif rl == "救援":
            g = rank_in(s.get("g") or 0, apps)
            stats.append(["登板の多さ", g, NOTE["登板の多さ"][LEVEL[g] - 1] + f'（{s.get("g") or 0}試合）'])
        r = rate(p, rl)
        if r is not None:
            g = grade(sum(x > r for x in rates[rl]) / max(len(rates[rl]) - 1, 1))
            stats.append(["安定感", g, NOTE["安定感"][LEVEL[g] - 1] + f'（{"QS率" if rl == "先発" else "無失点登板"}{round(r * 100)}%）'])
        if hand:
            catch, _, _, watch, trivia, page = P[p["name"]]; weapon, weak = WW[p["name"]]
        else:
            catch, weapon, weak, watch = auto_text(levels, d, rl, s); trivia, page = [], None
        ORDER = ["球の速さ", "制球", "奪三振", "ゴロ", "スタミナ", "登板の多さ", "安定感"]      # 球の力 → 試合の力。空振りは球種の表で見せる
        stats = sorted((z for z in stats if z[0] in ORDER), key=lambda z: ORDER.index(z[0]))
        x = {"catch": catch, "stats": stats, "grades": pitch_grades(d), "weapon": weapon, "weak": weak, "watch": watch, "trivia": trivia, "src": (W + page) if page and trivia else None}
        if not hand: x["auto"] = 1
        out[p["id"]] = x
    json.dump(out, open(R + f"hub/profile_{lg}_pitcher.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(lg, "紹介", len(out), "手書き", sum("auto" not in x for x in out.values()), "対象(投球回20以上)", sum((s.get("ip") or 0) >= 20 for _, s in seas))
