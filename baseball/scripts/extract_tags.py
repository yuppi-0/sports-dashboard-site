"""Wikipedia「選手としての特徴」の抜粋(wiki_traits*.json)から、文に書かれている特徴語(投げ方・利き腕・打撃/守備/走塁のスタイル)を取り出し、
選手まとめのJSONに tg(特徴語の配列)として入れる。書かれていない特徴語は付けない。使い方: python baseball/scripts/extract_tags.py"""
import json, re

H = "docs/baseball/data/hub/"
W = "baseball/wiki/"      # Wikipedia抜粋の作業ファイル(公開しない)
NEG = r"(?!ではな|とは言え|でもな|ではあるが|とは言い|ほどではな|とまでは)"
def has(pat, t): return re.search(pat + NEG, t)

PIT_FORM = [("サイドスロー", r"サイドスロー|横手投げ"), ("アンダースロー", r"アンダースロー|下手投げ"), ("スリークォーター", r"スリー[・ー]?クォーター"), ("オーバースロー", r"オーバースロー|上手投げ")]
PIT_STYLE = [("本格派", r"本格派"), ("技巧派", r"技巧派"), ("軟投派", r"軟投派"), ("変則派", r"変則(?:的|派|投手|フォーム)"), ("奪三振型", r"奪三振(?:率が高|能力|マシン|王)|三振(?:の山を築|を量産)"), ("制球型", r"制球(?:力)?(?:が|に)?(?:高く|良く|抜群|に定評|は安定|に優れ)|コントロール(?:が|に)(?:良|定評|抜群)"), ("ゴロ型", r"ゴロ(?:の多|を打たせ|率が高)|グラウンドボーラー")]
BAT_STYLE = [("スイッチヒッター", r"スイッチ(?:ヒッター|ヒット)|両打ち"), ("長距離砲", r"長距離(?:砲|打者|ヒッター)|ホームランバッター|本塁打を量産|パワーヒッター|長打力(?:が|に)(?:高|優|定評|ある)"), ("巧打者", r"巧打者|アベレージヒッター|ミート力(?:が|に)?(?:高|優|定評|抜群|ある)|バットコントロール"), ("選球眼", r"選球眼(?:が|に)?(?:良|優|定評|高|ある|抜群)"), ("俊足", r"俊足|足が速|走力(?:が|に)(?:高|優|定評|ある)|盗塁(?:が|を)得意"), ("強肩", r"強肩"), ("守備の名手", r"守備(?:の名手|力が高|に定評|が上手|範囲が広)|名手|ゴールドグラブ"), ("ユーティリティ", r"ユーティリティ|複数(?:の)?ポジション|(?:内野|外野)(?:の)?全(?:ての)?ポジション")]

FORMS = {"サイドスロー": r"サイドスロー|横手投げ", "アンダースロー": r"アンダースロー|下手投げ", "スリークォーター": r"スリー[・ー]?クォーター", "オーバースロー": r"オーバースロー|上手投げ"}
ANYF = "(?:" + "|".join(FORMS.values()) + ")"
def form_of(t):
    """現在の投げ方。『AからBへ』『Bに転向』はBを採る。『〜気味』は採らない。"""
    def which(x): return next((n for n, p in FORMS.items() if re.fullmatch(p, x)), None)
    m = re.search("(" + ANYF + ")から(" + ANYF + ")(?:へ|に)", t)
    if m: return which(m.group(2))
    m = re.search("(" + ANYF + ")(?:へ(?:の)?(?:フォーム)?(?:を)?(?:変更|転向|改造)|に(?:フォーム)?(?:を)?(?:変更|転向|改造))", t)
    if m: return which(m.group(1))
    for m in re.finditer(ANYF, t):
        if re.match(r"気味|寄り|に近い|も(?:時折|時々|交え)|を(?:試|交)", t[m.end():m.end() + 4]): continue
        if re.search(r"(?:時代|頃|まで)は[^。]{0,6}$", t[max(0, m.start() - 8):m.start()]): continue
        return which(m.group(0))
    return None

def tags(kind, t):
    head = "。".join(t.replace("\n", "").split("。")[:3])      # 冒頭の3文(その選手自身のスタイルを述べている部分)
    if kind == "pitcher":
        out = []; f = form_of(head)
        if f: out.append(f)
        out += [n for n, p in PIT_STYLE if has(p, head)][:1]
        return out
    return [n for n, p in BAT_STYLE if has(p, t)][:2]

def vmax(t):
    c = []
    for m in re.finditer(r"最速(?:は|で)?(?:約)?(\d{3}(?:\.\d)?)\s*(?:km/h|キロ|㌔)", t): c.append(float(m.group(1)))
    for m in re.finditer(r"最速(?:は|で)?(?:約)?(\d{2,3}(?:\.\d)?)\s*(?:mph|マイル)(?:[（(]約?(\d{3}(?:\.\d)?)\s*km/h)?", t): c.append(float(m.group(2)) if m.group(2) else round(float(m.group(1)) * 1.609))
    c = [x for x in c if 130 <= x <= 170]
    return int(round(max(c))) if c else None

tot = {}
for lg, tf in (("npb", "wiki_traits"), ("mlb", "wiki_traits_mlb")):
    tr = json.load(open(f"{W}{tf}.json", encoding="utf-8"))
    for kind in ("pitcher", "batter"):
        f = f"{H}{lg}_{kind}.json"; d = json.load(open(f, encoding="utf-8")); n = 0
        for p in d["players"]:
            e = tr.get(f"{kind}|{p['id']}"); tg = tags(kind, e["x"]) if e else []
            if tg: p["tg"] = tg; n += 1
            else: p.pop("tg", None)
            v = vmax(e["x"]) if (e and kind == "pitcher") else None
            if v: p["vm"] = v
            else: p.pop("vm", None)
        open(f, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        tot[f"{lg}_{kind}"] = (n, len(d["players"]))
print(tot)
