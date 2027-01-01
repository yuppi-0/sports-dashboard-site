#!/usr/bin/env python3
"""日本語版Wikipediaの記事の抜き出し(articles.json.gz)から、選手紹介の材料 soccer/hub/wiki.json を作る。
文章は記事の文をそのまま抜き出したもの(CC BY-SA 4.0。画面に記事名と出典を出す)。
事件・交際などの話題と、健康・家庭の私的な話は載せない。
使い方: python soccer/scripts/parse_articles.py <articles.json.gz>
"""
import gzip, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HUB = ROOT / "soccer" / "hub"
NG = re.compile("逮捕|暴行|容疑|起訴|訴訟|裁判|性的|強姦|差別|薬物|ドーピング|飲酒|不倫|離婚|交際|妊娠|出産|第[一二三1-3]子|長男|長女|息子|娘|死去|死亡|自殺|殺|癌|がん|うつ|脱税|炎上|批判|謝罪|処分|出場停止|差し押さえ|入籍|結婚|既婚|挙式|夫人|恋人|子供がいる|子どもがいる|が誕生した|メンタルヘルス|恋愛|亡くな|を患|宗教|政治|選挙|戦争")
# 発言の切れ端(一人称や話し言葉)は載せない
TALK = re.compile(r"俺|僕|我々|私た?ちは|私は|だから|んだ|です。|ます。|だろう。|よう。$|とう。$|ね。$|よ。$|だ。$")
SKIP_SEC = re.compile("法的|問題|事件|不祥事|疑惑|騒動|論争|出演|CM|脚注|出典|外部|関連|成績|試合数|ゴール$")
BAD_HEAD = re.compile(r"^(この|その|同|これ|それ|ここ|こう|そう|そこ|一方|しかし|だが|ただ|なお|また|そして|さらに|加えて|すると|結果|最終的|後に|のちに|翌|前述|上記|先述)")
SCORE = [(r"史上(初|最年少|最多|最速|最高|\d+人目|\d+番目)|最年少記録|新記録", 6), (r"得点王|アシスト王|年間最優秀|年間MVP|バロンドール|大会MVP|新人王|ベストイレブン", 4), (r"自身初|自身最多|自身\d度目|\d度目の", 4),
         (r"優勝|[2-4二三四]冠", 3), (r"ワールドカップ|W杯|欧州選手権|EURO|五輪|オリンピック|アジアカップ|コパ・アメリカ", 2), (r"代表デビュー|代表に初|プロ契約|プロデビュー", 3), (r"完全移籍|移籍した|加入した|移籍することが", 2), (r"ハットトリック|\d+得点", 2)]


def clean(s):
    s = re.sub(r"\{\{[^{}]*\}\}|\[\d+\]", "", s)
    s = re.sub(r"[（(](?:英語版|ドイツ語版|フランス語版|スペイン語版|イタリア語版|独|英|仏|西|伊|葡)[^（）()]*[）)]|[（(]\s*[、,;]?\s*[）)]", "", s)
    return re.sub(r"\s+", " ", s).strip(" *・:;")


def sentences(text):
    for line in text.split("\n"):
        line = clean(line)
        for s in re.split(r"(?<=。)(?![」』）)])", line):
            s = s.strip()
            if s:
                yield s


def ok(s, low=14, high=120):
    return low <= len(s) <= high and s.endswith("。") and not NG.search(s) and not TALK.search(s) and s.count("「") == s.count("」") and s.count("（") == s.count("）") and not s.startswith(("「", "（", "="))


def history(secs, born):
    found, year = [], None
    for path, text in secs:
        top = path.split("/")[0]
        if not re.match("経歴|来歴|略歴|クラブ経歴|クラブ歴|代表経歴|代表歴|クラブ来歴|代表", top) or SKIP_SEC.search(path.split("/")[-1]):
            continue
        year = None
        for raw in sentences(text):
            m = re.search(r"((?:19|20)\d\d)\s*[-–/]\s*(\d\d)(?:シーズン)", raw) or re.search(r"((?:19|20)\d\d)年", raw)
            if m and m.start() <= 12:      # 文の途中の年は、別の人の記録の年のことがある
                year = f"{m[1]}-{m[2]}" if m.lastindex == 2 else m[1]
            s = re.sub(r"^(?:また|なお|そして|さらに|その後|同年|この年|同シーズン|このシーズン)[、は]?", "", raw)
            if s != raw:
                s = s.lstrip("、 ")
            if not year or (born and int(year[:4]) < born + 8) or len(set(re.findall(r"(?:19|20)\d\d年", raw))) > 1 or BAD_HEAD.match(s) or not ok(s, 18, 110) or "月間" in s or "と語" in s or "コメント" in s:
                continue
            score = sum(p for pat, p in SCORE if re.search(pat, s))
            if score >= 3:
                if s.startswith(f"{year}年") :
                    s = re.sub(r"^(?:19|20)\d\d年(?:\d{1,2}月(?:\d{1,2}日)?)?(?:、|に(?!は))", "", s) or s
                found.append((score - len(s) / 200, len(found), year, s))
    per, picked = {}, []
    for sc, i, y, s in sorted(found, reverse=True):
        if per.get(y, 0) < 2 and len(picked) < 9 and all(s[:24] != p[2][:24] for p in picked):
            per[y] = per.get(y, 0) + 1
            picked.append((int(y[:4]), i, s, y))
    return [[y, s] for _, _, s, y in sorted(picked)]


def bullets(secs, pattern, limit, top_only=False, drop=None):
    out = []
    for path, text in secs:
        parts = path.split("/")
        if not re.search(pattern, parts[0] if top_only else path) or any(SKIP_SEC.search(p) for p in parts):
            continue
        for line in text.split("\n"):
            item = ""
            for s in sentences(line):
                if not ok(s, 10, 150) or (not item and BAD_HEAD.match(s)) or (drop and re.search(drop, s)):
                    if item:
                        break
                    continue
                if len(item) + len(s) > 150:
                    break
                item += s
            if item and len(item) >= 14 and item not in out:
                out.append(item)
            if len(out) >= limit:
                return out
    return out


def titles(secs):
    out = []
    for path, text in secs:
        if not re.search("タイトル|表彰|受賞", path):
            continue
        for line in text.split("\n"):
            t = clean(line)
            if t and not NG.search(t) and "月間" not in t and "週間" not in t and len(t) <= 90 and re.search(r"(?:19|20)\d\d|\d回", t) and t not in out:
                out.append(t)
    return out[:12]


def box(info):
    g = lambda k: clean(info.get(k, ""))
    youth = [g(f"ユースクラブ{i}") for i in range(1, 12) if g(f"ユースクラブ{i}")]
    clubs = [[g(f"年{i}"), g(f"クラブ{i}").replace("（loan）", "(期限付き)").replace("(loan)", "(期限付き)"), g(f"出場{i}"), g(f"得点{i}")] for i in range(1, 25) if g(f"クラブ{i}")]
    nick = re.split(r"[\n]", g("愛称"))[0]
    return dict(nick=nick if len(nick) <= 40 and not NG.search(nick) else "", weight=g("体重")[:8], number=g("背番号")[:4], youth=youth[:8], clubs=clubs,
                asof=g("クラブ成績更新日")[:16], foot=g("利き足")[:3], height=g("身長")[:8])


def main():
    A = json.load(gzip.open(sys.argv[1], "rt", encoding="utf-8"))
    out = {}
    for name, a in A.items():
        secs = a["sections"]
        person = bullets(secs, "人物|エピソード|生い立ち|幼少期|私生活|家族|プライベート", 8, drop=r"第\d+節|回戦|準決勝|決勝戦")
        if len(person) < 3:      # 人物の節が薄い記事は、冒頭の紹介文も使う
            person += [s for s in list(sentences(a["lead"]))[1:] if ok(s, 14, 150) and not re.search("所属。|ポジションは", s) and s not in person][:3]
        born = re.search(r"(19|20)\d\d", a["info"].get("生年月日", "")) or re.search(r"((?:19|20)\d\d)年[^）)]{0,14}日", a["lead"])
        born = int(born[0][:4]) if born else None
        out[name] = dict(title=a["title"], born=born, history=history(secs, born), person=person,
                         style=bullets(secs, "プレースタイル|プレイスタイル|特徴", 4, True, "彼|昨季|今季|今シーズン|昨シーズン|もし|「.{30,}」"), titles=titles(secs), **box(a["info"]))
    (HUB / "wiki.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = lambda k: sum(bool(v[k]) for v in out.values())
    print(len(out), "人 / 経歴", n("history"), "人物", n("person"), "プレースタイル", n("style"), "タイトル", n("titles"), "クラブ歴", n("clubs"))


if __name__ == "__main__":
    main()
