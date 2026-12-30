"""選手まとめの「ひと目でわかる紹介」(見本10人)を docs/baseball/data/hub/profile_npb_pitcher.json に作る。
能力の5段階は、2026年の同じ役割の投手の中の順位(上位2割=5、以下2割ずつ)。文章はAIが成績をもとに書いたもの。
小話は日本語版Wikipediaの本文にある事実を短くまとめたもの(2026-12確認)。
使い方: python baseball/scripts/build_profiles.py"""
import gzip, json, os, re, unicodedata
R = "docs/baseball/data/"
BASE = R + "プロ野球/2026年/1軍/レギュラーシーズン/pitcher_cards_numeric/"
hub = json.load(open(R + "hub/npb_pitcher.json", encoding="utf-8"))["players"]
files = {re.sub(r"^h_|[\s_.．]", "", unicodedata.normalize("NFKC", f[:-8])): f for f in os.listdir(BASE) if f.endswith(".gz")}
def role(s): return "先発" if s.get("r") == "先発" else "救援"
def dots(rank, total):
    q = rank / total
    return 5 if q <= .2 else 4 if q <= .4 else 3 if q <= .6 else 2 if q <= .8 else 1
W = "https://ja.wikipedia.org/wiki/"
P = {  # 名前: (ひとこと, 武器, 弱点, 見どころ, 小話[], Wikipediaのページ名)
 "村上 頌樹": ("四球を出さない、阪神の大黒柱", "チェンジアップで空振りを取る", "打球が上がりやすい方", "速さで押すタイプではないが、四球を出さずに長い回を投げ切る",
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
 "Ｒ．マルティネス": ("セーブ王を何度も取った守護神", "速いストレートとスプリット", "目立つ弱点は少ない", "リードして迎えた9回の登板",
   ["育成選手として中日と契約し、支配下登録をつかんだ。", "2026年に通算250セーブ。育成出身と外国人投手では史上初。"], "ライデル・マルティネス"),
 "大勢": ("試合終盤を任される、速球とフォークの右腕", "空振りを奪うフォーク", "打たれた時は長打になりやすい", "追い込んでからのフォーク", [], None),
}
NOTE = {
 "制球": ["四球がかなり多い", "四球はやや多い", "四球の数は平均的", "四球が少ない", "四球をほとんど出さない"],
 "奪三振": ["打たせて取る", "三振は少なめ", "三振の数は平均的", "三振を多く取れる", "三振の山を築く"],
 "空振り": ["空振りは取りにくい", "空振りはやや少ない", "空振りの数は平均的", "空振りを取れる", "バットに当てさせない"],
 "ゴロ": ["打球がよく上がる", "打球は上がりやすい", "ゴロとフライは平均的", "ゴロを打たせる", "ゴロを打たせる名手"],
 "球の速さ": ["速さでは勝負しない", "速球は遅め", "速球は平均的", "速球が速い", "球界屈指の速球"],
 "投げる量": ["投げた回は少ない", "投げた回はやや少ない", "投げた回は平均的", "長い回を任される", "先発の柱として投げ抜く"],
 "登板の多さ": ["登板は少なかった", "登板はやや少ない", "登板数は平均的", "登板が多い", "ほぼ毎試合に備える働き"],
}
seas = [(p, p["seasons"][-1]) for p in hub if p["seasons"][-1]["y"] == 2026]
out = {}
for name, (catch, weapon, weak, watch, trivia, page) in P.items():
    p, s = next((p, s) for p, s in seas if p["name"] == name)
    k = re.sub(r"[\s_.．]", "", unicodedata.normalize("NFKC", name))
    f = files.get(k) or next(v for kk, v in files.items() if k.lstrip("R") and kk.startswith(k.lstrip("R")))
    d = json.load(gzip.open(BASE + f, "rt", encoding="utf-8"))
    rk = d["rankings"]
    stats = [[lab, dots(rk[key]["rank"], rk[key]["total"])] for lab, key in (("制球", "bb_pct"), ("奪三振", "k_pct"), ("空振り", "swstr_pct"), ("ゴロ", "gb_pct"))]
    fb = next((r for r in d["season_pitch_detail"]["all"] if r["name"] == "ストレート"), None)
    v = (fb or {}).get("ranks", {}).get("avg_vel")
    if v: stats.append(["球の速さ", dots(v["rank"], v["total"])])
    col = "ip" if role(s) == "先発" else "g"
    peers = [x.get(col) or 0 for _, x in seas if role(x) == role(s) and (x.get("ip") or 0) >= 30]
    stats.append(["投げる量" if col == "ip" else "登板の多さ", dots(1 + sum(x > s[col] for x in peers), max(len(peers), 1))])
    stats = [[n_, lv, NOTE[n_][lv - 1]] for n_, lv in stats]      # 観点ごとの一言(段階1〜5)
    out[p["id"]] = {"catch": catch, "stats": stats, "weapon": weapon, "weak": weak, "watch": watch, "trivia": trivia, "src": (W + page) if page and trivia else None}
    print(name, stats)
json.dump(out, open(R + "hub/profile_npb_pitcher.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
