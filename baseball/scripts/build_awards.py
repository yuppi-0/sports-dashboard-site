"""2021〜2026年の主な受賞・タイトルを、選手まとめのJSONの aw([[年, 賞の名前], ...])に反映する。何度実行してもよい。
出典: 日本語版Wikipediaの各賞・各タイトルのページ(2026-12に確認、CC BY-SA 4.0)。
NPBの本塁打王・打点王・盗塁王は、一覧ページを取得できなかったため、手元の年度別成績のリーグ最多を採用(2021〜2025年は既知の受賞者と一致)。
載せていないもの: MLBの最多勝・最多セーブ、ホールド王、ベストナイン、ゴールデングラブ。
使い方: python baseball/scripts/build_awards.py"""
import json, re, unicodedata
H = "docs/baseball/data/hub/"
# 賞の名前 -> 2021..2026 の受賞者(同じ年に複数いる場合は「/」で区切る。該当者なしは空)
NPB = {
 "MVP": "村上宗隆/山本由伸|村上宗隆/山本由伸|村上頌樹/山本由伸|菅野智之/近藤健介|佐藤輝明/モイネロ|佐藤輝明/栗原陵矢",
 "新人王": "栗林良吏/宮城大弥|大勢/水上由伸|村上頌樹/山下舜平大|船迫大雅/武内夏暉|荘司宏太/西川史礁|竹丸和幸/前田悠伍",
 "沢村賞": "山本由伸|山本由伸|山本由伸||伊藤大海|髙橋遥人",
 "首位打者": "鈴木誠也/吉田正尚|村上宗隆/松本剛|宮﨑敏郎/頓宮裕真|オースティン/近藤健介|小園海斗/牧原大成|佐藤輝明/レイエス",
 "本塁打王": "岡本和真/村上宗隆/杉本裕太郎|村上宗隆/山川穂高|岡本和真/ポランコ/浅村栄斗/近藤健介|村上宗隆/山川穂高|佐藤輝明/レイエス|佐藤輝明/栗原陵矢",
 "打点王": "岡本和真/島内宏明|村上宗隆/山川穂高|牧秀悟/近藤健介|村上宗隆/山川穂高|佐藤輝明/レイエス|佐藤輝明/栗原陵矢",
 "盗塁王": "中野拓夢/和田康士朗/源田壮亮/荻野貴司/西川遥輝|近本光司/髙部瑛斗|近本光司/周東佑京/小深田大翔|近本光司/周東佑京|近本光司/周東佑京|岩田幸宏/周東佑京",
 "最多勝": "九里亜蓮/青柳晃洋/山本由伸|青柳晃洋/山本由伸|東克樹/山本由伸|菅野智之/伊藤大海/有原航平|村上頌樹/東克樹/伊藤大海/有原航平|髙橋遥人/エスピノーザ/北山亘基",
 "最優秀防御率": "柳裕也/山本由伸|青柳晃洋/山本由伸|村上頌樹/山本由伸|髙橋宏斗/モイネロ|才木浩人/モイネロ|村上頌樹/平良海馬",
 "最多奪三振": "柳裕也/山本由伸|戸郷翔征/山本由伸|今永昇太/山本由伸|戸郷翔征/今井達也|村上頌樹/伊藤大海|才木浩人/荘司康誠",
 "最多セーブ": "R.スアレス/益田直也|R.マルティネス/松井裕樹|岩崎優/松井裕樹|R.マルティネス/則本昂大|松山晋也/R.マルティネス/杉山一樹/平良海馬|R.マルティネス/杉山一樹/マチャド/横山陸人",
}
MLB = {
 "MVP": "shohei ohtani/bryce harper|aaron judge/paul goldschmidt|shohei ohtani/ronald acuna|aaron judge/shohei ohtani|aaron judge/shohei ohtani|yordan alvarez/pete crow-armstrong",
 "新人王": "randy arozarena/jonathan india|julio rodriguez/michael harris|gunnar henderson/corbin carroll|luis gil/paul skenes|nick kurtz/drake baldwin|kevin mcgonigle/sal stewart",
 "サイ・ヤング賞": "robbie ray/corbin burnes|justin verlander/sandy alcantara|gerrit cole/blake snell|tarik skubal/chris sale|tarik skubal/paul skenes|cam schlittler/jacob misiorowski",
 "首位打者": "yuli gurriel/trea turner|luis arraez/jeff mcneil|yandy diaz/luis arraez|bobby witt/luis arraez|aaron judge/trea turner|yordan alvarez/gabriel moreno",
 "本塁打王": "salvador perez/vladimir guerrero/fernando tatis|aaron judge/kyle schwarber|shohei ohtani/matt olson|aaron judge/shohei ohtani|cal raleigh/kyle schwarber|pete alonso/kyle schwarber/pete crow-armstrong",
 "打点王": "salvador perez/adam duvall|aaron judge/pete alonso|kyle tucker/matt olson|aaron judge/shohei ohtani|cal raleigh/kyle schwarber|pete alonso/alec burleson",
 "盗塁王": "whit merrifield/trea turner|jorge mateo/jon berti|esteury ruiz/ronald acuna|jose caballero/elly de la cruz|jose caballero/juan soto/oneil cruz|chandler simpson/nasim nunez",
 "最優秀防御率": "robbie ray/corbin burnes|justin verlander/julio urias|gerrit cole/blake snell|tarik skubal/chris sale|tarik skubal/paul skenes|cam schlittler/jacob misiorowski",
 "最多奪三振": "robbie ray/zack wheeler|gerrit cole/corbin burnes|kevin gausman/spencer strider|tarik skubal/chris sale|garrett crochet/logan webb|gavin williams/jacob misiorowski",
}
# 2020年以前の沢村賞・MVP・新人王(2026年に在籍するNPB選手ぶん)。出典は同じWikipediaの各賞のページ
NPB_OLD = {"沢村賞": {"前田健太": [2010, 2015], "大野雄大": [2020], "涌井秀章": [2009], "田中将大": [2011, 2013]},
 "MVP": {"坂本勇人": [2019], "山川穂高": [2018], "山田哲人": [2015], "柳田悠岐": [2015, 2020], "田中将大": [2013]},
 "新人王": {"京田陽太": [2017], "則本昂大": [2013], "坂本勇人": [2008], "大瀬良大地": [2014], "小川泰弘": [2013], "山﨑康晃": [2015], "平良海馬": [2020], "戸郷翔征": [2020], "有原航平": [2015],
            "森下暢仁": [2020], "源田壮亮": [2017], "田中将大": [2007], "益田直也": [2012], "石川雅規": [2002], "近本光司": [2019], "高梨裕稔": [2016]}}
BAT = {"首位打者", "本塁打王", "打点王", "盗塁王"}
PIT = {"沢村賞", "サイ・ヤング賞", "最多勝", "最優秀防御率", "最多奪三振", "最多セーブ"}

def key(n):
    d = unicodedata.normalize("NFKD", n)
    d = "".join(c for c in d if not "\u0300" <= c <= "\u036f")
    d = unicodedata.normalize("NFKC", d).lower()
    d = re.sub(r"\s+(jr\.?|ii)$", "", d)
    return re.sub(r"[\s.'\-]", "", d)

for lg, table in (("npb", NPB), ("mlb", MLB)):
    data = {k: json.load(open(f"{H}{lg}_{k}.json", encoding="utf-8")) for k in ("pitcher", "batter")}
    idx = {}
    for kind, d in data.items():
        for p in d["players"]:
            p.pop("aw", None)
            n = key(p["name"]); idx.setdefault((kind, n), []).append(p)
            short = re.sub(r"^[a-z](?=[ァ-ヶ])", "", n)      # 「R.マルティネス」は「マルティネス」でも引けるようにする
            if short != n: idx.setdefault((kind, short), []).append(p)
    missing = []
    for title, row in table.items():
        cols = row.split("|"); assert len(cols) == 6, title
        for y, col in zip(range(2021, 2027), cols):
            for name in filter(None, col.split("/")):
                kinds = ["batter"] if title in BAT else ["pitcher"] if title in PIT else ["pitcher", "batter"]
                hit = [p for k in kinds for p in idx.get((k, key(name)), []) if any(s["y"] == y for s in p["seasons"])]
                if not hit: missing.append(f"{y} {title} {name}")
                elif len({key(p["name"]) for p in hit}) > 1: missing.append(f"{y} {title} {name}(候補が複数)")
                else:
                    for p in hit: p.setdefault("aw", []).append([y, title])
    for title, who in (NPB_OLD.items() if lg == "npb" else []):
        for name, years in who.items():
            hit = [p for k in ("pitcher", "batter") for p in idx.get((k, key(name)), []) if any(x["y"] == 2026 for x in p["seasons"])]
            if not hit: missing.append(f"旧 {title} {name}")
            for p in hit: p.setdefault("aw", []).extend([y, title] for y in years)
    for kind, d in data.items():
        for p in d["players"]:
            if "aw" in p: p["aw"].sort(key=lambda a: -a[0])
        json.dump(d, open(f"{H}{lg}_{kind}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print(lg, kind, "受賞者", sum("aw" in p for p in d["players"]), "人")
    print(" 照合できない", len(missing), missing)
