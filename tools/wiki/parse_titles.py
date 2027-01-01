"""titles.py で取った「タイトル・表彰・記録」の節から、受賞年と通算の節目を awards.json にまとめる。
使い方: python tools/wiki/parse_titles.py titles_raw.json"""
import json, re, sys

NAMES = [("最多勝", r"最多勝(利)?(投手)?"), ("最優秀防御率", r"最優秀防御率(投手)?"), ("最多奪三振", r"最多奪三振(投手|者)?"), ("最高勝率", r"最高勝率(投手)?|勝率第[一1]位投手"),
         ("最多セーブ", r"最多セーブ(投手)?|最優秀救援投手"), ("最優秀中継ぎ", r"最優秀中継ぎ(投手)?"), ("首位打者", r"首位打者"), ("本塁打王", r"本塁打王|最多本塁打(者)?"), ("打点王", r"打点王|最多打点(者)?"),
         ("盗塁王", r"盗塁王|最多盗塁(者)?"), ("最多安打", r"最多安打(者)?"), ("最高出塁率", r"最高出塁率(者)?"), ("新人王", r"新人王|最優秀新人(賞|選手)?"), ("MVP", r"最優秀選手(賞)?|MVP|シーズンMVP"),
         ("沢村賞", r"沢村(栄治)?賞"), ("ベストナイン", r"ベストナイン"), ("ゴールデングラブ賞", r"(三井)?ゴールデン・?グラブ賞"), ("サイ・ヤング賞", r"サイ・ヤング賞"), ("ゴールドグラブ賞", r"(ローリングス・)?ゴールド・?グラブ賞"),
         ("シルバースラッガー賞", r"シルバースラッガー賞")]
# 経歴に載せる通算の節目: 単位と、載せる数
MARKS = {"勝": (100, 150, 200), "奪三振": (1000, 2000, 3000), "セーブ": (100, 200, 250, 300), "ホールド": (100, 150, 200), "安打": (1000, 1500, 2000, 2500, 3000),
         "本塁打": (100, 200, 300, 400, 500), "打点": (1000, 1500), "盗塁": (200, 300, 400)}

def plain(t):
    t = re.sub(r"<ref.*?(</ref>|/>)|<!--.*?-->", "", t)
    t = re.sub(r"\{\{NPBオールスター[^{}]*\}\}", "", t)
    for _ in range(3): t = re.sub(r"\{\{[^{}]*\}\}", "", t)
    t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)
    return t.replace("'''", "")

def years(t):
    out = []
    for a, b in re.findall(r"((?:19|20)\d\d)年?(?:度)?\s*[-–〜～]\s*((?:19|20)\d\d)", t): out += range(int(a), int(b) + 1)
    out += [int(y) for y in re.findall(r"(?:19|20)\d\d", re.sub(r"(?:19|20)\d\d年?(?:度)?\s*[-–〜～]\s*(?:19|20)\d\d", "", t))]
    return sorted(set(y for y in out if 1950 <= y <= 2026))

def parse(raw, lg):
    home = "NPB" if lg == "npb" else "MLB"
    sec, league, sub, aw, marks = None, home, "", {}, []
    for line in raw.split("\n"):
        h = re.match(r"^(={2,6})\s*(.*?)\s*\1\s*$", line) or re.match(r"^(;+)\s*(.*)$", line)
        if h:
            title = plain(h[2])
            if h[1] in ("==", "===") or re.fullmatch(r"タイトル|表彰|記録|タイトル・表彰|獲得タイトル|受賞歴?|表彰・記録", title):
                sec = "記録" if "記録" in title and "表彰" not in title else "賞"; league, sub = home, ""
            if re.search("NPB|日本プロ野球|^日本", title): league = "NPB"
            elif re.search("MLB|メジャー", title) and "マイナー" not in title: league = "MLB"
            elif re.search("MiLB|マイナー|KBO|CPBL|韓国|台湾|メキシコ|独立|アマ|高校|大学|社会人|国際|代表|その他", title) and not (sec == "記録" and "その他" in title): league = None
            if re.search("日米|NPB[/・+＋]MLB|MLB[/・+＋]NPB", title): league = None      # 日米などの合算は、別の通算なので載せない
            sub = title; continue
        if not line.startswith("*") or not league: continue
        t = plain(line.lstrip("*: "))
        if sec == "記録":
            m = re.match(r"(?:NPB|MLB)?(?:通算)?([\d,]+)(勝利?|奪三振|セーブ|ホールド|安打|本塁打|打点|盗塁)[：:]\s*((?:19|20)\d\d)年", t)
            if m:
                n, unit = int(m[1].replace(",", "")), m[2].replace("勝利", "勝")
                if n in MARKS[unit]: marks.append([int(m[3]), league, f"通算{n}{unit}"])
                continue
            m = re.match(r"(ノーヒットノーラン|完全試合)(達成)?[：:]\s*((?:19|20)\d\d)年", t)
            if m: marks.append([int(m[3]), league, m[1]])
        elif sec == "賞":
            m = re.match(r"([^：:（(]+?)\s*[：:（(](.*)$", t)
            if not m: continue
            name = next((n for n, p in NAMES if re.fullmatch(p, re.sub(r"\s*[（(].*?[)）]", "", m[1]).strip())), None)
            if not name: continue
            for y in years(m[2]): aw.setdefault((league, name), set()).add(y)
    return {"aw": sorted([y, lgx, n] for (lgx, n), ys in aw.items() for y in ys), "marks": sorted({(lgx, w): [y, lgx, w] for y, lgx, w in sorted(marks)}.values())}      # 同じ節目が2回あるときは後の年(先の年は合算の記録)

def main():
    raw = json.load(open(sys.argv[1], encoding="utf-8"))
    out = {lg: {i: parse(t, lg) for i, t in raw[lg].items()} for lg in raw}
    out = {lg: {i: v for i, v in d.items() if v["aw"] or v["marks"]} for lg, d in out.items()}
    json.dump(out, open("tools/wiki/awards.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for lg, d in out.items(): print(lg, "受賞あり", sum(bool(v["aw"]) for v in d.values()), "節目あり", sum(bool(v["marks"]) for v in d.values()))

if __name__ == "__main__": main()
