#!/usr/bin/env python3
"""サッカー選手まとめ(docs/soccer/player-hub.html)のデータを作る。対象はダッシュボードの全選手。

出力: docs/soccer/data/hub/players.json(一覧) と hub/d/<0-63>.json(選手ごとの詳細)
材料:
- soccer/hub/texts.json    手で書いた紹介・経歴(ある選手だけ)と、クラブ名の日本語
- soccer/hub/metrics.json  ポジションごとの能力と、そのもとになる指標
- soccer/hub/names_ja.json カタカナ名(英語版Wikipediaの日本語版リンク)
- soccer/hub/birthplace.json 出身と生年月日(日本語版Wikipediaの冒頭文から)
- soccer/hub/videos.json   関連動画(collect_videos.py で作る)
- soccer/hub/jnames.json    J1の選手の記事名(ESPNのローマ字の名前 → 日本語版Wikipediaの記事名)
- soccer/hub/wiki.json     経歴・人物などの選手紹介(parse_articles.py で作る)
- soccer/hub/stats.json    5大リーグ以外も含む年度ごとの成績と、個人タイトル(parse_stats.py で作る)
- 能力ランク: シーズンごとに、5大リーグの同じポジション内の順位(900分以上。進行中の2026-27は270分以上)
- hub/y/<開幕年>.json: シーズンを選んだときの一覧用
- 年度別成績: 2021-22〜2025-26はカードデータ、2026-27はESPNの集計
使い方: python soccer/scripts/build_player_hub.py
"""
import glob, json, re, unicodedata, zlib
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "docs" / "soccer" / "data"
HUB = ROOT / "soccer" / "hub"
load = lambda f: json.load(open(f, encoding="utf-8"))
AX = load(HUB / "metrics.json")["ability"]
LG = {"Premier": "プレミアリーグ", "LaLiga": "ラ・リーガ", "Bundesliga": "ブンデスリーガ", "SerieA": "セリエA", "Ligue1": "リーグ・アン", "J1": "J1リーグ"}
MIN = lambda y: 270 if y == 2026 else 900      # 進行中のシーズンは下限を下げる(ダッシュボードの下限と同じ)
POS = {"FW": "CF", "WG": "WG", "MF": "MF", "DM": "DMF", "CM": "CMF", "AM": "OMF", "SB": "SB・WB", "CB": "CB", "GK": "GK"}
SHARDS = 64
NICK = dict(x.split(":") for x in ("Marquinhos:マルキーニョス Rodri:ロドリ Rodrygo:ロドリゴ Casemiro:カゼミーロ Fabinho:ファビーニョ Jorginho:ジョルジーニョ Richarlison:リシャルリソン "
    "Antony:アントニー Alisson:アリソン Ederson:エデルソン Neymar:ネイマール Gavi:ガビ Isco:イスコ Koke:コケ Joselu:ホセル Savinho:サヴィーニョ Savio:サヴィオ Endrick:エンドリッキ "
    "Bremer:ブレーメル Danilo:ダニーロ Nuno:ヌーノ Vitinha:ヴィチーニャ Chiquinho:シキーニョ Evanilson:エヴァニウソン Murillo:ムリージョ Beraldo:ベラウド Fred:フレッジ Arthur:アルトゥール").split())
season = lambda y: f"{y}-{(y + 1) % 100:02d}"
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
# 自動の紹介で使う、能力ごとの言い方(強みを名詞で)
PRAISE = {"ドリブル": "抜く力", "チャンス作り": "決定機づくり", "得点": "得点力", "ボール運び": "前へ運ぶ力", "前線の守備": "前からの守備",
          "決定力": "決める確かさ", "空中戦": "空中戦の強さ", "パス配球": "配球", "ボール奪取": "奪う力",
          "守備": "守りの堅さ", "クロス": "クロス", "対人守備": "1対1の強さ", "読み": "読みの良さ", "跳ね返し": "跳ね返す力", "組み立て": "組み立て",
          "ゴール前の動き": "ゴール前の動き", "こぼれ球": "こぼれ球を拾う力", "崩し": "崩しのパス", "ハイボール処理": "高い球の処理", "セーブ": "セーブ", "足元": "足元の技術", "ロングキック": "長いキック", "飛び出し": "飛び出し"}


def norm(s):
    return re.sub("[^a-z]", "", unicodedata.normalize("NFKD", s.replace("ø", "o").replace("ı", "i")).lower())


# 成功率の指標に必要な挑戦回数(ダッシュボードの順位と同じ: run.py の RANK_SPECS)。足りない選手は、その指標を使わない
MIN_TRIES = {"take_on_pct": 10, "pass_pct": 100, "tackle_win_pct": 10, "cross_pct": 10, "dribbled_past_pct": 10, "aerial_win_pct": 10,
             "gk_save_pct": 20, "long_ball_pct": 10, "np_goal_conversion_pct": 20, "big_chance_conversion_pct": 3}


def tries(p, key):
    n = lambda k: val(p, k) or 0
    if key == "dribbled_past_pct":
        return n("tackles") + n("dribbled_past")
    if key == "gk_save_pct":      # 枠内シュートを受けた数(セーブ+失点)。カードの試合ごとの記録から
        return sum((g.get("saves") or 0) + (g.get("goals_conceded") or 0) for g in p.get("game_log") or [])
    if key == "np_goal_conversion_pct":
        return n("shots") - n("penalties_taken")
    return n({"take_on_pct": "take_ons", "pass_pct": "passes", "tackle_win_pct": "tackles", "cross_pct": "crosses",
              "aerial_win_pct": "aerials", "long_ball_pct": "long_balls", "big_chance_conversion_pct": "big_chances"}[key])


def val(p, key):
    if key in MIN_TRIES and tries(p, key) < MIN_TRIES[key]:
        return None
    if key in ("claims_p90", "punches_p90"):      # カードに90分あたりがないので作る
        x = val(p, key[:-4])
        return None if x is None or not p.get("minutes") else x * 90 / p["minutes"]
    x = p["stats"].get(key)
    if x and x[0]:
        return x[0][0]
    for m in p.get("core") or []:      # GKの一部の項目は core にだけある
        if m["key"] == key and m.get("all"):
            return m["all"]["v"]
    return None


# 試合記録の位置 → 一般的なポジション名。WhoScored(カード)と ESPN(今季だけの選手)
WS_POS = {"GK": "GK", "DC": "CB", "DL": "LSB", "DR": "RSB", "DML": "LWB", "DMR": "RWB",
          "DMC": "DMF", "MC": "CMF", "ML": "LSH", "MR": "RSH", "AMC": "OMF",
          "AML": "LWG", "AMR": "RWG", "FWL": "LWG", "FWR": "RWG", "FW": "CF"}
ESPN_POS = {"G": "GK", "GK": "GK", "CD": "CB", "CD-L": "CB", "CD-R": "CB", "SW": "CB",
            "LB": "LSB", "RB": "RSB", "LWB": "LWB", "RWB": "RWB", "DM": "DMF",
            "CM": "CMF", "CM-L": "CMF", "CM-R": "CMF", "LM": "LSH", "RM": "RSH", "AM": "OMF",
            "AM-L": "LWG", "AM-R": "RWG", "LW": "LWG", "RW": "RWG", "LF": "LWG", "RF": "RWG",
            "F": "CF", "CF": "CF", "CF-L": "CF", "CF-R": "CF", "RCF": "CF", "SS": "ST"}
GROUP_NAME = {"GK": "GK", "CB": "CB", "SB": "SB", "MF": "CMF", "WG": "WG", "FW": "CF"}


def positions(cards):
    """先発した位置を、出場時間の長い順に [名前, 試合数] で返す(途中出場は位置の記録がない)"""
    mins, games = Counter(), Counter()
    for c in cards:
        for g in c.get("game_log") or []:
            name = WS_POS.get(g.get("pos"))
            if name:
                mins[name] += g.get("minutes") or 0
                games[name] += 1
    return [[n, games[n]] for n, _ in mins.most_common()]


def kind(c):      # 能力の区分。中盤は役割(守備的・中央・攻撃的)で分ける
    pos = positions([c])
    if pos and pos[0][0].endswith("WB"):      # ウイングバックは、サイドバックと比べる
        return "SB"
    return (c.get("role") if c.get("role") in ("DM", "CM", "AM") else "CM") if c["group"] == "MF" else c["group"]


def grade(q):      # q: 0(一番上)〜1。区切りは野球の選手まとめと同じ
    return next((g for lim, g in ((.05, "S"), (.15, "A"), (.30, "B"), (.50, "C"), (.65, "D"), (.80, "E"), (.90, "F")) if q <= lim), "G")


class Pool:
    """同じシーズン・同じポジションで、出場時間の下限を満たす選手"""
    def __init__(self, cards, group):
        self.cards, self.group = cards, group
        self.vals = {k: sorted(v for v in (val(c, k) for c in cards) if v is not None) for _, ms in AX[group] for k, _, _ in ms}
        self.scores = {name: sorted(s for s in (self.score(c, ms) for c in cards) if s is not None) for name, ms in AX[group]}

    def score(self, c, metrics):      # 各項目で「自分より下の選手の割合」の平均
        r = []
        for key, _, low in metrics:
            x, vals = val(c, key), self.vals[key]
            if x is not None and vals:
                r.append((len(vals) - bisect_right(vals, x) if low else bisect_left(vals, x)) / len(vals))
        return sum(r) / len(r) if r else None

    def ability(self, c):
        out = []
        for name, metrics in AX[self.group]:
            me = self.score(c, metrics)
            if me is None:      # 挑戦回数が足りず、どの指標も使えない
                out.append([name, "—", []])
                continue
            rows = []
            for key, label, low in metrics:
                v, vals = val(c, key), self.vals[key]
                if v is not None and vals:
                    better = bisect_left(vals, v) if low else len(vals) - bisect_right(vals, v)
                    rows.append([label, round(v, 2), 1 + better])
            s = self.scores[name]
            out.append([name, grade((len(s) - bisect_right(s, me)) / max(len(s) - 1, 1)), rows])
        return out


def similar(a, b):      # 同じ話かどうか(5文字以上の共通部分がある)
    return any(a[i:i + 5] in b for i in range(max(len(a) - 4, 0)) if not re.search("[、。「」（）\\d]", a[i:i + 5]))


def short_person(items):      # 人物は一目で読める長さに: 最初の1文だけ、70字まで、5件まで
    out = []
    for x in items:
        s = re.sub(r"（[^（）]*）|\([^()]*\)", "", x.split("。")[0]).strip()
        s = re.sub(r"^(?:19|20)\d\d年(?:\d{1,2}月(?:\d{1,2}日)?)?(?:、|には、?|に(?!は))", "", s)
        if 10 <= len(s) <= 69 and not re.search("表記|発音|読み方", s) and s.count("「") == s.count("」") and not re.match("(この|その|これ|それ|また|なお|しかし|だが|同|つまり|そして)", s) and s + "。" not in out:
            out.append(s + "。")
    return out[:5]


def same_club(a, b):
    strip = lambda s: re.sub("FC|CF|レアル|・| ", "", s)
    a, b = strip(a), strip(b)
    return any(a[i:i + 2] in b for i in range(len(a) - 1))


def add_wiki_seasons(seasons, extra, gk):
    """記事の成績表にしかない年(5大リーグ以外・出場の少ない年)を足し、個人タイトルの列を付ける"""
    mine = list(seasons)
    for y, club, apps, goals in extra.get("rows", []):
        if any(s[0] == y and (same_club(s[1], club) or abs(s[2] - apps) <= 2) for s in mine) or not apps:
            continue
        seasons.append([y, club, apps, None if gk else goals, None, None])
    seasons.sort(key=lambda s: s[0])
    got = defaultdict(list)
    for name, whens in extra.get("awards", []):
        for w in whens:
            keys = [w] if "-" in w else [w, f"{int(w) - 1}-{w[2:]}"]      # 年だけの賞は、その年に終わるシーズンに
            i = next((i for k in keys for i, s in enumerate(seasons) if s[0] == k), None)
            if i is not None and name not in got[i]:
                got[i].append(name)
    for i, s in enumerate(seasons):
        s.append("、".join(got.get(i, [])))
    return seasons


def auto_catch(group, ability, key):
    pos = POS[group]
    good = [PRAISE.get(n, n) for n, g, _ in sorted(ability, key=lambda a: "SABCDEFG—".index(a[1])) if g in ("S", "A", "B")][:2]
    i = zlib.crc32(key.encode()) % 3
    if len(good) == 2:
        return [f"{good[0]}と{good[1]}が持ち味の{pos}", f"{good[0]}が光り、{good[1]}もある{pos}", f"{good[0]}・{good[1]}で勝負する{pos}"][i]
    if good:
        return [f"{good[0]}が持ち味の{pos}", f"{good[0]}で違いを出す{pos}", f"{good[0]}が目を引く{pos}"][i]
    return [f"大きなくせのない{pos}", f"まんべんなくこなす{pos}", f"堅実にこなすタイプの{pos}"][i]


# コメント(プレースタイルの要約)の部品。能力: (文の途中の形, 文の終わりの形, 弱いときの言い方)
STYLE = {
    "ドリブル": ("ドリブルで仕掛け", "ドリブルで仕掛ける", "ドリブル突破は少なめ"), "チャンス作り": ("味方の決定機を作り", "味方の決定機を作る", "チャンスを作る役ではない"),
    "得点": ("自分でも点を取り", "自分でも点を取る", "得点は控えめ"), "ボール運び": ("ボールを持って前へ運び", "ボールを持って前へ運ぶ", "自分で運ぶより味方に預ける"),
    "前線の守備": ("前から相手を追い", "前から相手を追う", "前線の守備は控えめ"), "ゴール前の動き": ("ゴール前に何度も顔を出し", "ゴール前に何度も顔を出す", "ゴール前に入る回数は少なめ"),
    "決定力": ("少ない好機も決め", "打てば高い確率で決める", "決定率は低め"), "空中戦": ("高さで競り勝ち", "高さで競り勝つ", "空中戦は苦手"),
    "パス配球": ("パスで攻撃を前へ進め", "パスで攻撃を前へ進める", "配球役ではない"), "ボール奪取": ("相手からボールを奪い", "相手からボールを奪う", "奪う場面は少なめ"),
    "こぼれ球": ("こぼれ球を拾い", "こぼれ球を拾う", "こぼれ球の回収は少なめ"), "崩し": ("裏や中へのパスで崩し", "裏や中へのパスで崩す", "崩しのパスは少なめ"),
    "守備": ("対人で粘り強く守り", "対人で粘り強く守る", "守備はやや弱め"), "クロス": ("クロスで味方に合わせ", "クロスで味方に合わせる", "クロスは少なめ"),
    "対人守備": ("1対1で抜かせず", "1対1で抜かせない", "1対1には不安がある"), "読み": ("先回りしてパスを奪い", "先回りしてパスを奪う", "パスカットは少なめ"),
    "跳ね返し": ("危険な場面を跳ね返し", "危険な場面を跳ね返す", "クリアの回数は少なめ"), "組み立て": ("後ろから攻撃を組み立て", "後ろから攻撃を組み立てる", "配球は簡単にさばく"),
    "セーブ": ("シュートを止め", "シュートを止める", "セーブ率は低め"), "ハイボール処理": ("高いボールに出て処理し", "高いボールに出て処理する", "高いボールはあまり出ない"),
    "足元": ("足元でつなぎ", "足元でつなぐ", "つなぐより大きく蹴る"), "ロングキック": ("長いキックで前線へ届け", "長いキックで前線へ届ける", "長いキックの精度は低め"),
    "飛び出し": ("エリアを飛び出して守り", "エリアを飛び出して守る", "ゴール前にとどまる"),
}
ROLE = {"FW": "ストライカー", "WG": "ウイング", "DM": "守備的MF", "CM": "中盤の選手", "AM": "攻撃的MF", "SB": "サイドバック", "CB": "センターバック", "GK": "GK"}


def style_comment(group, ability):      # データから見たプレースタイルの要約
    order = [(n, "SABCDEFG".index(g)) for n, g, _ in ability if g in tuple("SABCDEFG")]
    if not order:
        return "出場が少なく、プレースタイルはまだ読み取れません。"
    order.sort(key=lambda x: x[1])
    strong = [n for n, r in order if r <= 2]
    weak = [n for n, r in reversed(order) if r >= 4]
    role = ROLE[group]
    if len(strong) >= 2:
        text = f"{STYLE[strong[0]][0]}、{STYLE[strong[1]][1]}{role}。"
    elif strong:
        text = f"{STYLE[strong[0]][1]}ことが持ち味の{role}。"
    else:
        text = f"はっきりした武器はまだ少ない{role}。"
    if len(strong) >= 3:
        text += f"{STYLE[strong[2]][1]}力もある。" if len(strong) == 3 else "できることの多い万能型。"
    if weak:
        text += f"一方、{STYLE[weak[0]][2]}。"
    elif len(strong) >= 2:
        text += "目立つ弱点はない。"
    return text


def main():
    src = load(HUB / "texts.json")
    hand, clubs = src["players"], src["clubs"]
    ja_names = load(HUB / "names_ja.json") if (HUB / "names_ja.json").exists() else {}
    videos = load(HUB / "videos.json") if (HUB / "videos.json").exists() else {}
    places = load(HUB / "birthplace.json") if (HUB / "birthplace.json").exists() else {}
    wiki = load(HUB / "wiki.json") if (HUB / "wiki.json").exists() else {}
    stats = load(HUB / "stats.json") if (HUB / "stats.json").exists() else {}
    # 記事名が名前と違う選手
    TITLE = {"田中碧": "田中碧 (サッカー選手)", "ティボ・クルトワ": "ティボ・クルトゥワ", "ブルーノ・フェルナンデス": "ブルーノ・フェルナンデス (1994年生のサッカー選手)"}
    club = lambda t: clubs.get(t, t)
    jnames = load(HUB / "jnames.json") if (HUB / "jnames.json").exists() else {}
    P, pools = defaultdict(lambda: defaultdict(list)), {}
    for y in range(2021, 2027):
        cards = [load(f) for f in glob.glob(str(D / "games" / str(y) / "*" / "*.json")) if not f.endswith("index.json")]
        for c in cards:
            P["w" + c["id"].split("_")[0]][y].append(c)
        for g in AX:
            pool = [c for c in cards if kind(c) == g and c["minutes"] >= MIN(y)]
            if pool:
                pools[y, g] = Pool(pool, g)
    names = defaultdict(list)
    for pid, ys in P.items():
        names[norm(ys[max(ys)][0]["name"])].append(pid)
    espn, updated = [], ""
    for f in sorted(glob.glob(str(D / "espn" / "2026" / "*.json"))):
        d = load(f)
        updated = max(updated, d["updated"][:10])
        espn += [(d["league"], p) for p in d["players"]]
    # ESPNのクラブ名 → カードのクラブ名(名前が一致した選手の多数決)
    vote = defaultdict(Counter)
    for lg, p in espn:
        for pid in names.get(norm(p["name"]), []):
            for y in (2025, 2026):
                for c in P[pid].get(y, []):
                    vote[p["team"]][c["team"]] += 1
    team_map = {t: v.most_common(1)[0][0] for t, v in vote.items()}
    now, extra = defaultdict(list), {}
    for lg, p in espn:
        team, cands = team_map.get(p["team"], p["team"]), names.get(norm(p["name"]), [])
        same = [i for i in cands if any(c["team"] == team for cs in P[i].values() for c in cs)]
        recent = [i for i in cands if max(P[i]) >= 2024]
        pid = same[0] if same else recent[0] if len(recent) == 1 else None
        if lg == "J1":      # J1は同じ名前の別人が混ざりやすいので、記事が同じときだけ欧州の選手とつなぐ
            title = jnames.get(p["name"])
            hit = [i for i in cands if title and (ja_names.get(P[i][max(P[i])][0]["name"]) or {}).get("ja") == title]
            pid = hit[0] if hit else None
        if pid is None:
            pid = "e" + p["id"]
            extra[pid] = p
        now[pid].append((lg, team, p))
    # 同じ名前の別の選手が1人にまとまった場合は、出場の多いほうだけを残し、ほかは別の選手にする
    for pid, rows in list(now.items()):
        keep = max(rows, key=lambda x: x[2]["matches"])[2]["id"]
        for x in [x for x in rows if x[2]["id"] != keep]:
            rows.remove(x)
            extra["e" + x[2]["id"]] = x[2]
            now["e" + x[2]["id"]].append(x)
    # 手で書いた紹介の相手
    by_hand = {}
    for t in hand:
        cands = [i for i in names.get(norm(t["en"]), []) if not t.get("hist") or any(c["team"] in t["hist"] for cs in P[i].values() for c in cs)]
        if not cands:
            cands = [i for i, p in extra.items() if norm(p["name"]) == norm(t["en"])]
        if cands:
            by_hand[max(cands, key=lambda i: (max(P[i], default=2026), sum(c["minutes"] for cs in P[i].values() for c in cs) if i in P else 0))] = t
        else:
            print("手書きの相手が見つからない:", t["en"])
    espn_pos = defaultdict(list)      # ESPNの選手id → 先発した位置
    for f in glob.glob(str(ROOT / "soccer" / "espn_cache" / "2026" / "*.json")):
        for m in load(f)["matches"].values():
            for r in m["rows"]:
                if r.get("st") and r["pos"] in ESPN_POS:
                    espn_pos[r["id"]].append((ESPN_POS[r["pos"]], r["min"]))
    index, shards = [], [dict() for _ in range(SHARDS)]
    years = {y: {} for y in range(2021, 2027)}
    for pid in sorted(set(P) | set(extra)):
        ys, t, cur = P.get(pid, {}), by_hand.get(pid), now.get(pid, [])
        latest = max(ys) if ys else None
        c = max(ys[latest], key=lambda x: x["minutes"]) if ys else None
        en = c["name"] if c else extra[pid]["name"]
        w = ja_names.get(en) or {}
        if not w and en in jnames:      # J1の選手: 記事名がそのまま日本語の名前
            kanji = bool(re.search("[一-龠ぁ-ん]", jnames[en]))
            w = {"ja": jnames[en], "jp": kanji, "born": (wiki.get(jnames[en]) or {}).get("born")}
        ja = t["ja"] if t else re.sub(r"\s*[(（].*", "", w.get("ja") or "")
        if not t and " " not in en and "・" in ja:      # 愛称で登録されている選手は、本名ではなく愛称で出す
            ja = NICK.get(en, "")
        ja = ja or en
        group = c["group"] if c else extra[pid]["group"]
        if cur:
            lg, team = max(cur, key=lambda x: x[2]["minutes"])[:2]
            team = club(team)
        elif t:
            lg, team = t["league"], t["team"]
        else:
            lg, team = c["league"], club(c["team"])
        age = c and (c["stats"].get("age") or [None])[0]
        born = w.get("born") or (int(latest - age[0]) if age else None)
        if t and t.get("birth"):
            born = int(t["birth"][:4])
        last_year = 2026 if cur else latest
        height = c and (c["stats"].get("height") or [None])[0]
        # ポジション: WhoScoredの記録がある選手はそれを使い、ない選手はESPNの記録を使う
        pos_list = positions([x for cs in ys.values() for x in cs])
        if sum(g for _, g in pos_list) < 10:      # 記録が少ない選手は、今季のESPNのほうが多ければそちらを使う
            mins, games = Counter(), Counter()
            for _, _, p in cur:
                for n, mn in espn_pos.get(p["id"], []):
                    mins[n] += mn
                    games[n] += 1
            if sum(games.values()) > sum(g for _, g in pos_list):
                pos_list = [[n, games[n]] for n, _ in mins.most_common()]
        main_pos = pos_list[0][0] if pos_list else GROUP_NAME[group]
        # 年度別成績
        gk, seasons = group == "GK", []
        for y in sorted(ys):
            if y == 2026:
                continue
            for x in ys[y]:
                log = x.get("game_log") or []
                a = sum(g.get("saves") or 0 for g in log) if gk else x["goals"]
                b = sum(g.get("goals_conceded") or 0 for g in log) if gk else x["assists"]
                seasons.append([season(y), club(x["team"]), x["matches"], a, b, f"{x['rating_avg']:.2f}" if x.get("rating_avg") else None])
        for _, team_, p in cur:
            seasons.append(["2026-27", club(team_), p["matches"], p["saves"] if gk else p["goals"], p["conceded"] if gk else p["assists"], None])
        # 能力(シーズンごと)。最初に表示するのは、終わったシーズンのうち最新。なければ今季
        abil = {}
        for y in range(2021, 2027):
            cs = [x for x in ys.get(y, []) if x["minutes"] >= MIN(y) and (y, kind(x)) in pools]
            if cs:
                x = max(cs, key=lambda z: z["minutes"])
                pool = pools[y, kind(x)]
                a = pool.ability(x)
                xp = positions([x])      # その年のクラブ・リーグ・いちばん多い位置
                abil[season(y)] = dict(club=club(x["team"]), lg=LG[x["league"]], main=xp[0][0] if xp else main_pos, a=a, n=len(pool.cards), pos=POS[kind(x)], intro=style_comment(kind(x), a),
                                       catch=None if t else auto_catch(kind(x), a, pid))
        done = [k for k in abil if k != "2026-27"]
        first = max(done) if done else next(iter(abil), None)
        # シーズンごとの一覧: [クラブ, リーグ, ポジション, 評価点, 得点, アシスト]
        for y, xs in ys.items():
            if y == 2026:
                continue
            x = max(xs, key=lambda z: z["minutes"])
            gk_ = x["group"] == "GK"
            py = positions(xs)
            years[y][pid] = [club(x["team"]), x["league"], x["group"], x.get("rating_avg"),
                             None if gk_ else sum(z["goals"] for z in xs), None if gk_ else sum(z["assists"] for z in xs), py[0][0] if py else main_pos]
        if cur:
            r26 = max(ys.get(2026, []), key=lambda z: z["minutes"], default=None)
            years[2026][pid] = [team, lg, group, r26 and r26.get("rating_avg"), None if gk else sum(p["goals"] for _, _, p in cur),
                                None if gk else sum(p["assists"] for _, _, p in cur), (positions(ys.get(2026, [])) or [[main_pos]])[0][0]]
        # 紹介文と歩み
        if t:
            catch, intro, history, person = t["catch"], t["intro"], t["history"], t["person"]
        else:
            person, history = [], []      # 経歴は手で書いた選手だけ(自動だと年度別成績のくり返しになる)
            if first:
                catch, intro = abil[first]["catch"], abil[first]["intro"]
            else:
                catch = f"{team}の{main_pos}"
                if lg == "J1" and cur:
                    g, a_ = sum(p["goals"] for _, _, p in cur), sum(p["assists"] for _, _, p in cur)
                    if g >= 5:
                        catch = f"今季{g}得点の、{team}の{main_pos}"
                    elif a_ >= 4:
                        catch = f"今季{a_}アシストの、{team}の{main_pos}"
                intro = "J1は詳しい数字がないため、能力ランクはありません。" if lg == "J1" else "5大リーグでの出場時間がまだ少なく、特徴は判断できません。"
        bp = places.get(en, {})
        a = wiki.get(w.get("ja") or "") or (t and wiki.get(TITLE.get(t["ja"], t["ja"])))
        if a and born and a["born"] and abs(a["born"] - born) > 1:      # 同じ名前の別の人の記事は使わない
            a = None
        extra_info = {}
        if a:
            years_ = {y for y, _ in history}
            mark = lambda s: re.sub("(史上最年少|史上最多|史上最速|史上初|得点王|アシスト王|年間最優秀選手|大会MVP|年間MVP|バロンドール)", r"【\1】", s, count=2)
            history = sorted(history + [[y, mark(s)] for y, s in a["history"] if y not in years_], key=lambda x: x[0])[:10] if history else [[y, mark(s)] for y, s in a["history"]]
            if not t:      # 手書きの選手は、自分で短くまとめたものだけを出す
                person = short_person(a["person"])
            extra_info = dict(style=a["style"], nick=a["nick"], weight=a["weight"],
                              number=a["number"], youth=a["youth"], wiki=a["title"])
        add_wiki_seasons(seasons, stats.get(a["title"], {}) if a else {}, gk)
        row = dict(**extra_info, positions=pos_list, videos=videos.get(pid, []), catch=catch, intro=intro, history=history, person=person, seasons=seasons, abil=abil, first=first, birth=(t and t["birth"]) or bp.get("birth") or (f"{born}年" if born else ""),
                   height=t["height"] if t else (f"{height[0]:.0f}cm" if height else (a or {}).get("height", "")), foot=t["foot"] if t else (a or {}).get("foot", ""),
                   nat=t["nat"] if t else ("日本" if w.get("jp") else ""),
                   **{"from": bp.get("from", "")}, lgJa=(t or {}).get("lgJa"))
        shards[zlib.crc32(pid.encode()) % SHARDS][pid] = row
        rating = next((float(s[5]) for s in reversed(seasons) if s[0] == "2025-26" and s[5]), None)
        goals = None if gk or not cur else sum(p["goals"] for _, _, p in cur)
        assists = None if gk or not cur else sum(p["assists"] for _, _, p in cur)
        jp = 1 if (t and t["jp"]) or w.get("jp") else 0
        # [id, 名前, 英語名, クラブ, リーグ, 大分類, 日本人, 昨季の評価点, 今季の得点, 今季のアシスト, 生まれ年, 最後に出たシーズン, 手書き, いちばん多いポジション]
        index.append([pid, ja, en, team, lg, group, jp, rating, goals, assists, born, last_year, 1 if t else 0, main_pos])
    dest = D / "hub"
    (dest / "d").mkdir(parents=True, exist_ok=True)
    (dest / "players.json").write_text(dump({"asof": updated, "players": index}), encoding="utf-8")
    for i, s in enumerate(shards):
        (dest / "d" / f"{i}.json").write_text(dump(s), encoding="utf-8")
    (dest / "y").mkdir(exist_ok=True)
    for y, m in years.items():
        (dest / "y" / f"{y}.json").write_text(dump(m), encoding="utf-8")
    print(len(index), "人 / 能力あり", sum(bool(r["abil"]) for s in shards for r in s.values()), "/ 手書き", sum(r[12] for r in index),
          "/ 今季だけ", len(extra), "/ 日本人", sum(r[6] for r in index))


if __name__ == "__main__":
    main()
