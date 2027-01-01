"""Wikipedia(日本語版)の各選手ページから、基本情報欄・冒頭の説明・人物の節・来歴の節を取り出して
docs/rizin/data/wikiprofiles.json に保存する（選手紹介 stories.json の材料。build_stories.py が使う）。
GitHub Actions 上で実行する。私生活（家族・結婚・交際・病気・事件など）に当たる文は入れない。
テキストの出典: Wikipedia (CC BY-SA 4.0)。"""
import json, os, re, sys, time
import requests

API = "https://ja.wikipedia.org/w/api.php"
WH = {"User-Agent": "sports-dashboard-research/1.0 (batch, low rate)"}
D = "docs/rizin/data/"

# 入れない文: 結婚・交際・出産・病気・事件・お金など（私生活）
PRIVATE = re.compile(r"結婚|離婚|再婚|入籍|婚約|妻|夫人|旦那|夫が|出産|妊娠|交際|恋人|彼女|彼氏|不倫|熱愛|"
                     r"病気|入院|癌|がん|死去|死亡|逝去|自殺|うつ|鬱|逮捕|起訴|書類送検|容疑|有罪|不祥事|事件|暴行|薬物|大麻|覚醒剤|違法|賭博|炎上|パワハラ|セクハラ|訴訟|裁判|借金|年収|資産|純資産|身長は|血液型|誕生日|出典|要出典|参照")
# 家族の話は、相手が格闘家・スポーツ選手などの場合だけ入れる（例:「叔父は総合格闘家の山本“KID”徳郁」）
FAMILY = re.compile(r"父|母|祖父|祖母|叔父|叔母|伯父|伯母|兄|弟|姉|妹|従兄|従弟|甥|姪|長男|次男|三男|長女|次女|息子|娘|親族|家族|一族")
ATHLETE = re.compile(r"格闘家|選手|ボクサー|レスラー|キックボクサー|力士|王者|チャンピオン|柔道|レスリング|相撲|空手|ムエタイ|オリンピック|五輪|アスリート|元プロ|ジム|道場|指導")


def get(params):
    for k in range(5):
        try:
            r = requests.post(API, data=params, headers=WH, timeout=60)
            j = r.json()
            if "query" in j:
                return j
        except Exception as ex:
            print("  再試行", str(ex)[:60])
        time.sleep(4 + 5 * k)
    return {}


def fetch(titles):
    """titles → {依頼した名前: (ページ名, wikitext)}"""
    out = {}
    for i in range(0, len(titles), 40):
        ch = titles[i:i + 40]
        j = get({"action": "query", "titles": "|".join(ch), "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": 1, "format": "json", "formatversion": 2, "maxlag": 5})
        q = j.get("query", {})
        alias = {}
        for key in ("normalized", "redirects"):
            for x in q.get(key, []):
                alias[x["from"]] = x["to"]
        pages = {p["title"]: p for p in q.get("pages", []) if p.get("revisions")}
        for t in ch:
            u = t
            for _ in range(3): u = alias.get(u, u)
            if u in pages:
                out[t] = (u, pages[u]["revisions"][0]["slots"]["main"]["content"])
        print("  取得", min(i + 40, len(titles)), "/", len(titles), "見つかった", len(out)); time.sleep(1.5)
    return out


def is_fighter(w):
    return bool(re.search(r"総合格闘家|キックボクサー|格闘家|プロレスラー|ボクサー|柔道家|空手家|レスラー|Infobox martial artist|MMA recordbox|Fight-cont|RIZIN", w[:6000]))


def strip_templates(v):
    v = re.sub(r"\{\{(?:生年月日と年齢|生年月日|birth date and age|Birth date and age|birth date|Birth date)\|(\d{4})\|(\d+)\|(\d+)[^}]*\}\}", r"\1年\2月\3日", v)
    v = re.sub(r"\{\{(?:仮リンク|ill2?|lang|Lang)\|([^}|]*)[^}]*\}\}", r"\1", v)
    for _ in range(6):
        n = re.sub(r"\{\{[^{}]*\}\}", "", v)
        if n == v: break
        v = n
    return v


def clean(v):
    v = re.sub(r"<!--.*?-->", "", v, flags=re.S)
    v = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", v, flags=re.S)
    v = strip_templates(v)
    v = re.sub(r"\[\[(?:File|ファイル|画像|Category|カテゴリ)[^\]]*\]\]", "", v, flags=re.I)
    v = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", v)
    v = re.sub(r"\[https?://\S+\s+([^\]]*)\]|\[https?://\S+\]", r"\1", v)
    v = re.sub(r"<br\s*/?>", " ", v); v = re.sub(r"<[^>]+>", "", v); v = re.sub(r"'{2,}", "", v)
    v = re.sub(r"\s+", " ", v).strip()
    return v


def infobox(w):
    m = re.search(r"\{\{\s*(?:Infobox|(?:MMA|Kickboxing|Boxing|Muay Thai)\s*statsbox\d*)", w, re.I)
    if not m: return {}
    old_style = "statsbox" in m.group(0).lower()      # 古い書式(MMA statsbox3など): 項目名が違う
    i, depth, j = m.start(), 0, m.start()
    while j < len(w):
        if w.startswith("{{", j): depth += 1; j += 2
        elif w.startswith("}}", j):
            depth -= 1; j += 2
            if depth == 0: break
        else: j += 1
    body = w[i + 2:j - 2]
    parts, cur, d2, k = [], "", 0, 0
    while k < len(body):        # 最上位の | で分ける
        if body.startswith(("{{", "[["), k): d2 += 1; cur += body[k:k + 2]; k += 2
        elif body.startswith(("}}", "]]"), k): d2 -= 1; cur += body[k:k + 2]; k += 2
        elif body[k] == "|" and d2 == 0: parts.append(cur); cur = ""; k += 1
        else: cur += body[k]; k += 1
    parts.append(cur)
    box = {}
    for p in parts[1:]:
        if re.search("[=＝]", p):
            a, b = re.split("[=＝]", p, 1)
            b = clean(b) if "生年月日" not in a and "birth_date" not in a else clean(b)
            if b: box[a.strip().lower().replace(" ", "")] = b
    if old_style:
        rn = {"birth": "birth_date", "place": "birth_place", "cm": "height", "kg": "weight", "weight": "weight_class", "realname": "birth_name"}
        box = {rn.get(k, k): v for k, v in box.items()}
    return box


def sections(w):
    """[(見出し, 本文)]。冒頭は見出し ''"""
    out, cur, buf = [], "", []
    for line in w.split("\n"):
        m = re.match(r"^=+\s*(.+?)\s*=+\s*$", line)
        if m:
            out.append((cur, "\n".join(buf))); cur, buf = clean(m.group(1)), []
        else:
            buf.append(line)
    out.append((cur, "\n".join(buf)))
    return out


def sentences(text, name):
    """本文から、私生活でなく読みやすい文を取り出す"""
    res = []
    for para in re.split(r"\n+", text):
        p = para.strip()
        if not p or p.startswith(("{{", "|", "}}", "!", ":", "<", "[[File", "[[ファイル", "__")) or p.startswith("{|"):
            continue
        p = clean(re.sub(r"^[*#]+\s*", "", p))
        for s in re.findall(r"[^。]+。", p):
            s = s.strip()
            if not (14 <= len(s) <= (170 if FAMILY.search(s) and ATHLETE.search(s) else 110)): continue
            if PRIVATE.search(s) or re.search(r"[?？]|\d+位|〔|\]|\[|http", s): continue
            if FAMILY.search(s) and not ATHLETE.search(s): continue
            res.append(s)
    return res


def lead_sentence(text):
    """冒頭の定義文。最初の（…）（読み・生年月日）は外す"""
    for para in re.split(r"\n+", text):
        p = clean(para)
        if len(p) < 20 or p.startswith(("{{", "|")): continue
        p = re.sub(r"^([^（(]{1,30})[（(][^）)]*[）)]", r"\1", p, count=1)
        ss = [s for s in re.findall(r"[^。]+。", p) if not PRIVATE.search(s) and not (FAMILY.search(s) and not ATHLETE.search(s))]
        return [s.strip() for s in ss[:4] if 12 <= len(s) <= (170 if FAMILY.search(s) and ATHLETE.search(s) else 110)]
    return []


YEAR = re.compile(r"^(?:(\d{4})年)")
KEEP = re.compile(r"王座|優勝|デビュー|参戦|移籍|引退|獲得|初の|初め|入門|入団|転向|復帰|契約|チャンピオン|防衛|戴冠|出場|勝利|敗れ|始め")


def analyze(title, w):
    secs = sections(w)
    box = infobox(w)
    lead = lead_sentence(secs[0][1]) if secs else []
    person, career = [], []
    lead_txt = clean(secs[0][1])[:600] if secs else ""
    bm = re.search(r"[（(][^）)]*?(\d{4}年\s*\d+月\s*\d+日)", lead_txt)
    if bm and not (box.get("birth_date") or box.get("生年月日")): box["birth_date"] = bm.group(1).replace(" ", "")
    pm = re.search(r"[。、]([^。、（）「」]{2,12}?)出身", lead_txt)
    if pm and not (box.get("birth_place") or box.get("出身地") or box.get("出身")): box["birth_place"] = pm.group(1)
    for h, body in secs[1:]:
        if re.search(r"脚注|出典|関連|外部|獲得タイトル|表彰|入場曲|戦績|出演|著書|テレビ|CM|映画", h): continue
        if re.search(r"人物|エピソード|特徴|ファイトスタイル|選手像|ファイト|私生活|家族|親族|交友|関係|生い立ち|出自", h):
            person += sentences(body, title)
        if not re.search(r"人物|エピソード|特徴|ファイトスタイル|選手像|ファイト|私生活|家族|親族|交友|関係|生い立ち|出自", h):
            person += [x for x in sentences(body, title) if FAMILY.search(x) and ATHLETE.search(x)]      # 来歴の節にある「叔父は総合格闘家の…」のような文も拾う
        if False: pass
        elif re.search(r"来歴|経歴|略歴|生い立ち|格闘家として|プロ|デビュー|RIZIN|K-?1|UFC|DEEP|修斗|パンクラス|HERO|DREAM|PRIDE|全日本|国内|海外|キャリア|引退|アマチュア|新生|初期|王座|タイトル|GP|トーナメント", h):
            for s in sentences(body, title):
                m = YEAR.match(s)
                if m and KEEP.search(s): career.append([m.group(1), s])
    dedup = lambda xs: list(dict.fromkeys(xs))
    return {"t": title, "box": {k: v[:120] for k, v in box.items() if k in BOXKEYS}, "lead": lead, "person": dedup(person)[:12], "career": [list(x) for x in dict.fromkeys(tuple(c) for c in career)][:12]}


BOXKEYS = {"family", "relative", "relatives", "家族", "親族", "birth_date", "生年月日", "birth_place", "出身地", "出身", "height", "身長", "weight", "体重", "reach", "リーチ", "weight_class", "階級", "team", "所属", "チーム", "style", "バックボーン", "birth_name", "本名", "nickname", "通称", "愛称", "ニックネーム", "別名", "years_active", "活動期間", "stance", "fighting_out_of", "拠点"}


def main():
    F = json.load(open(D + "fighters.json", encoding="utf-8"))["fighters"]
    S = json.load(open(D + "stories.json", encoding="utf-8"))
    names = sorted(set(F) | set(S))
    names = [n for n in names if not re.search(r"[＆&、]|\s&\s|^:?[a-z]{2,3}:", n)]
    want = {n: (F.get(n, {}).get("w") or S.get(n, {}).get("page") or n) for n in names}
    titles = sorted(set(want.values()))
    print("対象", len(names), "ページ", len(titles))
    pg = fetch(titles)
    out, miss = {}, []
    for n in names:
        t = want[n]
        got = pg.get(t)
        if not got or not is_fighter(got[1]):
            miss.append(n); continue
        out[n] = analyze(got[0], got[1])
    # 同名の別人ページなどで見つからなかった選手は、(格闘家)などの付いたページを試す
    alt = {}
    for n in miss:
        for suf in ("(格闘家)", "(総合格闘家)", "(キックボクサー)", "(プロレスラー)"):
            alt[f"{n} {suf}"] = n
    if alt:
        pg2 = fetch(sorted(alt))
        for t, (title, w) in pg2.items():
            n = alt[t]
            if n not in out and is_fighter(w): out[n] = analyze(title, w)
    json.dump(out, open(D + "wikiprofiles.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("保存", len(out), "/", len(names), " 人物あり", sum(bool(v["person"]) for v in out.values()), " 冒頭あり", sum(bool(v["lead"]) for v in out.values()), " 来歴あり", sum(bool(v["career"]) for v in out.values()))


if __name__ == "__main__":
    main()
