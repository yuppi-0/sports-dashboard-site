"""wiki_traits*.json の抜粋を整える: ①「」()の中の「。」で文を切らない ②括弧がつり合わない文・助詞で始まる断片を除く
③動画・番組・出演・書籍などの話題の文を除く。取り込み(fetch_wiki_traits*.py)のあとに実行する。"""
import json, re

H = "docs/baseball/data/hub/"
W = "baseball/wiki/"      # Wikipedia抜粋の作業ファイル(公開しない)
OFFTOPIC = re.compile(r"動画|チャンネル|ユーチューブ|youtube|twitter|instagram|インスタ|ツイッター|ブログ|番組|テレビ|ラジオ|出演|(?-i:CM)|書籍|著書|自伝|写真集|DVD|ゲーム|グッズ|ファンクラブ|イベント|サイン会", re.I)

ATH = re.compile(r"球|投手|投げ|投球|打者|打撃|打席|打率|打線|打順|打球|守備|守り|走塁|走力|盗塁|塁|速|変化|制球|コントロール|フォーム|スイング|ミート|長打|本塁打|ホームラン|安打|三振|四球|登板|先発|救援|リリーフ|クローザー|セットアップ|ブルペン|出塁|強肩|俊足|ポジション|内野|外野|捕手|遊撃|ゴロ|フライ|ボール|km|mph|イニング|試合|防御|勝利|セーブ|ホールド|起用|スカウト|評価|武器|持ち味|得意|苦手|課題|特徴|レギュラー|主力|エース|二軍|一軍|昇格|スタメン|代打|代走|ユーティリティ|キャッチャー|ショート|セカンド|ファースト|サード|レフト|ライト|センター|パワー|アベレージ|選球|ストライク|ワインドアップ|セットポジション|クイック|牽制|リード|配球|肘|肩|球団|チーム|リーグ|シーズン|成績|記録|タイトル|最多|通算")

def split_sents(t):
    """「」()の中の「。」では切らない。ただし、閉じていない括弧が長く続くときは、保護をやめる。"""
    out, buf, depth, opened = [], "", 0, 0
    for ch in t:
        buf += ch
        if ch in "「『": depth += 1; opened = len(buf)
        elif ch in "」』": depth = max(0, depth - 1)
        elif ch == "。" and (depth == 0 or len(buf) - opened > 160): out.append(buf.strip()); buf = ""; depth = 0
    if buf.strip(): out.append(buf.strip())
    return out

def trim_fragment(s):
    """助詞などで始まる断片は、最初の読点までを削る(20字以内に読点がなければ捨てる)。"""
    if re.match(r"[とがでのをにはもやへなだ、]", s):
        i = s.find("、")
        return s[i + 1:].strip() if 0 <= i <= 20 else ""
    return s

def fix_brackets(s):
    """markupの残りかす(]] [[ }} {{ |)を除き、先頭の対応のない閉じ括弧までの断片を落とす。"""
    s = re.sub(r"\]\]|\[\[|\}\}|\{\{|\|", "", s).strip()
    depth = 0
    for i, ch in enumerate(s):
        if ch in "「『（(": depth += 1
        elif ch in "」』）)":
            depth -= 1
            if depth < 0: return s[i + 1:].strip()
    return s

def balanced(s): return all(s.count(a) == s.count(b) for a, b in (("「", "」"), ("『", "』"), ("（", "）"), ("(", ")")))

def clean(x):
    lines = []
    for ln in x.split("\n"):
        if ln.startswith("【"): lines.append(ln); continue
        keep = [s for s in (trim_fragment(fix_brackets(x)) for x in split_sents(ln)) if len(s) >= 6 and balanced(s) and ATH.search(s) and not OFFTOPIC.search(s)]
        lines.append("".join(keep))
    res = []
    for i, ln in enumerate(lines):
        if ln.startswith("【") and (i + 1 >= len(lines) or lines[i + 1].startswith("【") or not lines[i + 1]): continue
        if ln: res.append(ln)
    return "\n".join(res)

for f in ("wiki_traits", "wiki_traits_mlb"):
    d = json.load(open(f"{W}{f}.json", encoding="utf-8")); out, dropped, changed = {}, 0, 0
    for k, v in d.items():
        x = clean(v["x"])
        if len(re.sub(r"【[^】]*】", "", x).replace("\n", "")) < 40: dropped += 1; continue
        if x != v["x"]: changed += 1
        v["x"] = x; out[k] = v
    json.dump(out, open(f"{W}{f}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f, "文を整えた", changed, "/ 短くなりすぎて外した", dropped, "/ 残り", len(out))
