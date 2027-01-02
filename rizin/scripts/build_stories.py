"""RIZINの選手紹介 docs/rizin/data/stories.json を作る。試合データ(戦績表・大会結果)と、
Wikipediaの基本情報欄(basic.json があれば)から自動で組み立てる。
使い方: python rizin/scripts/build_stories.py"""
import collections, json, os, re
D = "docs/rizin/data/"
load = lambda f: json.load(open(D + f, encoding="utf-8")) if os.path.exists(D + f) else {}
F = load("fighters.json")["fighters"]; EV = load("events.json")["events"]
AI = load("profiles.json")
WP = load("wikiprofiles.json")      # fetch_wiki_profiles.py が集めた、Wikipediaの基本情報・冒頭・人物・来歴
WIKI = json.load(open("tools/wiki/basic.json", encoding="utf-8")).get("rizin", {}) if os.path.exists("tools/wiki/basic.json") else {}
multi = lambda n: bool(re.search(r"[＆&、]|\s&\s", n)) or bool(re.match(r"^:?[a-z]{2,3}:", n))

# 大会結果から、選手ごとの RIZIN の試合
riz = collections.defaultdict(list); flags = {}
for e in EV:
    for f in e["fights"]:
        for me, you in (("a", "b"), ("b", "a")):
            n = f[me]["n"]
            if not n or multi(n): continue
            flags.setdefault(n, f[me].get("f"))
            riz[n].append({"r": f[me].get("r") or "", "o": f[you]["n"], "m": f.get("m") or "", "e": e["title"], "d": e["date"], "n": (f.get("card") or "") + " " + (f.get("rule") or ""), "rizin": True, "mma": f.get("mma") is not False})

def title_of(x):      # その試合の格(王座戦・決勝)。戦績表の備考と、大会の札・ルールから
    t = x.get("n") or ""
    m = re.search(r"(RIZIN[^ 　（(]*?級[^ 　（(]*?タイトルマッチ)", t)
    if m: return ("rizin", m.group(1))
    m = re.search(r"([^ 　（(]*(?:タイトルマッチ|王座決定戦))", t)
    if m and "オープニング" not in t: return ("belt", m.group(1))
    m = re.search(r"([^ 　（(]*(?:GRAND ?PRIX|グランプリ|トーナメント|GP|ワールドGP)[^（(]*?決勝(?:戦)?)(?!.*準)", t)
    if m and "準" not in m.group(1): return ("final", m.group(1).strip())
    return (None, "")

# 有名な相手: RIZINの出場が多い選手と、RIZINの王座戦で勝った選手
champs = {n for n, v in F.items() for x in v["fights"] if x["r"] == "W" and title_of(x)[0] == "rizin"}
star = {n: len(v) for n, v in riz.items()}

def finish(m, win):
    r = re.match(r"(\d)R", m or ""); rd = f"{r.group(1)}Rに" if r else ""
    if re.search(r"TKO", m): k = "TKO"
    elif re.search(r"KO", m): k = "KO"
    elif re.search(r"判定", m): return "判定勝ちした" if win else "判定で敗れた"
    elif re.search(r"チョーク|固め|ロック|十字|絞め|サブミッション|一本|ギブアップ|タップ|ホールド|クラッチ", m): k = "一本"
    else: return "勝利した" if win else "敗れた"
    return f"{rd}{k}勝ちした" if win else f"{rd}{k}で敗れた"

def history(name, fights):
    """fights: 古い順。重要な順に7件まで選び、古い順に返す"""
    cand = []      # (点, 日付, 文)
    first_riz = next((i for i, x in enumerate(fights) if x.get("rizin") or x["e"].startswith(("RIZIN", "超RIZIN"))), None)
    streak = 0
    for i, x in enumerate(fights):
        w, opp = x["r"] == "W", x["o"]
        if x["r"] not in ("W", "L"): streak = 0; continue
        kind, label = title_of(x)
        fin = finish(x["m"], w); is_riz = x["e"].startswith(("RIZIN", "超RIZIN")) or x.get("rizin")
        streak = streak + 1 if w else 0
        if kind == "rizin": cand.append((100 if w else 72, x["d"], f"*{label}*で{opp}に{fin}。" if w else f"{label}で{opp}に{fin}。", i))
        elif kind == "final" and w: cand.append((88, x["d"], f"*{label}*で{opp}に{fin}。", i))
        elif kind == "belt" and w: cand.append((64, x["d"], f"*{label}*で{opp}に{fin}。", i))
        elif w and (opp in champs or star.get(opp, 0) >= 8): cand.append((50 + min(star.get(opp, 0), 20), x["d"], f"*{opp}*に{fin}。", i))
        if i == first_riz: cand.append((44, x["d"], f"*RIZINに初参戦*し、{opp}に{fin}。", i))
        if i == 0 and len(fights) > 1 and first_riz != 0: cand.append((30, x["d"], f"最初の公式戦で{opp}に{fin}。", i))
        if w and re.search(r"KO", x["m"]) and re.search(r"(?<!\d)0:(0\d|1\d|2\d)(?!\d)", x["m"]) and re.match(r"1R", x["m"]):
            sec = int(re.search(r"0:(\d\d)", x["m"]).group(1)); cand.append((46, x["d"], f"{opp}を*開始{sec}秒*でKOした。", i))
        nxt = fights[i + 1]["r"] if i + 1 < len(fights) else None
        if streak >= 5 and nxt != "W": cand.append((56 + streak, x["d"], f"*{streak}連勝*を記録した。", -i - 1))
        if w and x["d"].endswith("12-31") and is_riz: cand.append((34, x["d"], f"大晦日の大会で{opp}に{fin}。", i))
    out, used = [], set()
    for s, d, t, i in sorted(cand, key=lambda c: (-c[0], c[1])):
        if i in used: continue
        used.add(i); out.append((d, t))
        if len(out) == 7: break
    return [[d[:4], t] for d, t in sorted(out)]

def is_riz(x):
    return bool(x.get("rizin")) or x["e"].startswith(("RIZIN", "超RIZIN", "THE MATCH"))

def ym(d):
    return f"{d[:4]}年{int(d[5:7])}月"

def one_line(name, fights, rec):
    """「ひとこと」: 戦績カードと重なる数字は書かず、その選手の事実を1つ入れる。fightsは古い順"""
    W, L = rec["W"], rec["L"]
    wins = [x for x in fights if x["r"] == "W"]
    rz = [x for x in fights if is_riz(x)]
    # 同じ相手に2回以上戦って全勝 → 「◯◯キラー」。相手が実績のある選手(通算15勝以上)のときだけ
    vs = collections.defaultdict(list)
    for x in fights:
        vs[x["o"]].append(x["r"])
    kil = [(len(r), o) for o, r in vs.items() if len(r) >= 2 and all(v == "W" for v in r) and (F.get(o, {}).get("rec", {}).get("W", 0) >= 15)]
    if kil:
        n, o = max(kil)
        return f"{o}に{n}戦{n}勝。「{o}キラー」と呼べる戦績を持つ。"
    titles = [title_of(x) for x in wins]
    t = next((l for k, l in titles if k == "rizin"), None)
    if t: return f"{t.replace('タイトルマッチ', '王座戦')}で勝った経験を持つ選手"
    res = lambda x: {"D": "引き分けた", "N": "ノーコンテストとなった"}.get(x["r"]) or re.sub(r"^\dRに", "", finish(x["m"], x["r"] == "W"))
    def pred(x):      # 「相手に〜」の言い切り。引き分け・ノーコンテストは助詞を変える
        if x["r"] == "D": return f"{x['o']}と引き分けた"
        if x["r"] == "N": return f"{x['o']}との試合はノーコンテストだった"
        return f"{x['o']}に{res(x)}"
    if W + L <= 3 or not wins:
        if not rz:
            x = fights[-1]; return f"{ym(x['d'])}の{x['e']}で{x['o']}と対戦し、{res(x)}。"
        if len(rz) == 1:
            x = rz[0]; return f"{ym(x['d'])}のRIZINで{x['o']}と対戦し、{res(x)}。"
        x = rz[-1]; return f"RIZINで{len(rz)}試合を戦った。直近は{ym(x['d'])}の{x['o']}戦で、{res(x)}。"
    ko = sum(bool(re.search("KO", x["m"])) for x in wins); sub = sum(finish(x["m"], True).endswith("一本勝ちした") for x in wins); dec = sum("判定" in x["m"] for x in wins)
    n = len(wins)
    if ko / n >= .5: kind = "KOで勝つことが多い打撃派"
    elif sub / n >= .4: kind = "一本勝ちが多い寝技派"
    elif dec / n >= .6: kind = "判定まで戦い切って勝つ試合が多い"
    else: kind = "KO・一本・判定のどれでも勝てる"
    notable = [x for x in wins if x["o"] in champs or star.get(x["o"], 0) >= 8]
    if notable:
        x = notable[-1]; return f"{kind}。{x['o']}に勝った経験がある。"
    if rz:
        x = rz[-1]; return f"{kind}。直近のRIZINは{ym(x['d'])}、{pred(x)}。"
    return f"{kind}。"

def pick(box, *keys):
    for k in keys:
        for kk, v in box.items():
            if kk.replace(" ", "") == k: return v.replace("\n", "、")
    return None

def basic(w):
    if not w or not w.get("fight") or not re.search("martial|プロレス|格闘|boxer|judo|sumo", w.get("kind") or "", re.I): return []
    b = w.get("box", {}); out = []
    bd = pick(b, "生年月日", "birth_date")
    if bd:
        m = re.search(r"(\d{4})年\s*(\d+)月\s*(\d+)日", bd) or re.search(r"(\d{4})\D(\d{1,2})\D(\d{1,2})", bd)
        if m: out.append(["生年月日", f"{int(m[1])}年{int(m[2])}月{int(m[3])}日"])
    for lab, keys in (("出身", ("出身地", "出身", "birth_place")), ):
        v = pick(b, *keys)
        if v and len(v) < 40: out.append([lab, re.sub(r"^日本\s*", "", v)])
    h, wt = pick(b, "身長", "height"), pick(b, "体重", "weight")
    size = "・".join(x for x in (h and re.search(r"\d{3}(\.\d)?", h) and re.search(r"\d{3}(\.\d)?", h)[0] + "cm", wt and re.search(r"\d{2,3}(\.\d)?", wt) and re.search(r"\d{2,3}(\.\d)?", wt)[0] + "kg") if x)
    if size: out.append(["体格", size])
    for lab, keys in (("階級", ("階級", "weight_class")), ("所属", ("所属", "チーム", "team")), ("格闘の土台", ("バックボーン", "style"))):
        v = pick(b, *keys)
        if v: out.append([lab, v.split("\n")[0].replace("、", "・")[:40]])
    if w.get("songs"): out.append(["入場曲", w["songs"][0][:50]])
    return out

NOISE = re.compile(r"趣味|好き|親友|友人|マネージャー|初対面|ファン|尊敬|稼|収入|ファイトマネー|年収|と話し|と語|と述べ|と明か|と発言|と言|とコメント|『|^(?:それ|これ|その|この|あの|また、|なお、|ただし、)")

def good(s):
    if s.count("「") != s.count("」") or NOISE.search(s): return False
    return True

def nick_of(box):
    v = box.get("nickname") or box.get("通称") or box.get("愛称") or box.get("ニックネーム") or box.get("別名") or ""
    v = re.sub(r"https?://\S+", "", v).strip()
    return v.split(" ")[0][:20] if v else ""

def basic_wp(wp, name):
    """Wikipediaの基本情報欄から、表示用の項目"""
    b = wp.get("box", {}) if wp else {}
    g = lambda *ks: next((b[k] for k in ks if b.get(k)), "")
    out = []
    bd = g("birth_date", "生年月日")
    m = re.search(r"(\d{4})年\s*(\d+)月\s*(\d+)日", bd) or re.search(r"(\d{4})\D(\d{1,2})\D(\d{1,2})", bd)
    if m: out.append(["生年月日", f"{int(m[1])}年{int(m[2])}月{int(m[3])}日"])
    bn = re.sub(r"\s+", "", g("birth_name", "本名"))
    if bn and re.sub(r"[\s・.]", "", name) != bn and len(bn) <= 24 and not re.search(r"[A-Za-z]{12}", bn): out.append(["本名", bn])
    bp = g("birth_place", "出身地", "出身")
    if bp and len(bp) < 40: out.append(["出身", re.sub(r"^日本\s*", "", bp)])
    hh, ww, rr = g("height", "身長"), g("weight", "体重"), g("reach", "リーチ")
    h = re.search(r"\d{3}(\.\d)?", hh or ""); wt = re.search(r"\d{2,3}(\.\d)?", ww or "")
    size = "・".join(x for x in (h and h[0] + "cm", wt and wt[0] + "kg") if x)
    if size: out.append(["体格", size])
    r = re.search(r"\d{3}(\.\d)?", rr or "")
    if r: out.append(["リーチ", r[0] + "cm"])
    for lab, ks in (("階級", ("weight_class", "階級")), ("所属", ("team", "所属", "チーム")), ("格闘の土台", ("style", "バックボーン"))):
        v = g(*ks)
        if v: out.append([lab, (re.sub(r"\s*→\s*", " → ", v) if lab == "所属" else re.sub(r"[・\s]*→[・\s]*", " → ", v.replace(" ", "・")))[:40]])
    return out

def person_wp(wp, name):
    """人物: 冒頭の説明(どんな選手か) → ニックネーム → 人物の節の文。私生活の文は取り込み側で除いてある"""
    if not wp: return []
    out = []
    for i, t in enumerate(wp.get("lead", [])[:2]):
        t = re.sub(r"^[^、。]{1,30}?は、", "", t) if i == 0 else t
        t = re.sub(r"（[^）]*）", "", t).strip()
        if len(t) >= 8 and good(t): out.append(t if t.endswith("。") else t + "。")
    bx = wp.get("box", {})
    rel = []      # 基本情報欄の「家族」「親族」。配偶者・子は入れない（私生活）。例: 山本徳郁（叔父）
    for k in ("family", "relative", "relatives", "家族", "親族"):
        for nm, rl in re.findall(r"([^\s（）()]{2,16})[（(]([^）)]{1,8})[）)]", bx.get(k, "")):
            if re.search(r"妻|夫|配偶|婚|子|娘|息子|孫|恋|彼", rl): continue
            rel.append(f"{nm}（{rl}）")
    if rel: out.append("親族に" + "、".join(list(dict.fromkeys(rel))[:6]) + "がいる。")
    nk = nick_of(bx)
    if nk: out.append(f"「{nk}」の呼び名がある。")
    out += [t for t in wp.get("person", []) if good(t)][:6]
    return list(dict.fromkeys(out))[:9]

def career_wp(wp):
    """Wikipediaの来歴から、試合結果以外の出来事(転向・移籍・王座など)"""
    out = []
    for y, t in (wp or {}).get("career", []):
        if re.search(r"判定|KO|一本|ギブアップ|TKO|敗れ|勝利", t) or not good(t): continue
        out.append([y, t])
    return out[:4]

out = {}
for name in sorted(set(F) | set(riz)):
    if multi(name): continue
    base = F.get(name)
    fights = [dict(x) for x in (base["fights"] if base else riz.get(name, []))]
    # 戦績表の試合に、大会結果の札(王座戦など)を足す
    extra = {(x["d"], x["o"]): x["n"] for x in riz.get(name, [])}
    for x in fights: x["n"] = ((x.get("n") or "") + " " + extra.get((x["d"], x["o"]), "")).strip()
    fights.sort(key=lambda x: x["d"])
    if not fights: continue
    if base: rec = base["rec"]
    else: rec = {"W": sum(x["r"] == "W" for x in fights), "L": sum(x["r"] == "L" for x in fights)}
    w = WIKI.get(name)
    ai = AI.get(name)
    wp = WP.get(name)
    hist = history(name, fights)
    extra = career_wp(wp)
    if extra:
        have = {h[0] for h in hist}
        hist = sorted(hist + [x for x in extra if x[0] not in have][:3], key=lambda h: h[0])
    e = {"one": ai["s"] if ai else one_line(name, fights, rec), "basic": basic_wp(wp, name) or basic(w), "history": hist, "person": person_wp(wp, name), "page": (wp or {}).get("t") or (w["title"] if w and w.get("fight") else (base or {}).get("w"))}
    if not e["person"]:
        nick = w and w.get("fight") and pick(w.get("box", {}), "通称", "ニックネーム", "愛称", "別名", "nickname")
        if nick: e["person"].append(f"「{re.split('[、,/]', nick)[0].strip()}」の呼び名がある。")
    out[name] = e
json.dump(out, open(D + "stories.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("紹介", len(out), "基本情報あり", sum(bool(x["basic"]) for x in out.values()), "経歴あり", sum(bool(x["history"]) for x in out.values()))
