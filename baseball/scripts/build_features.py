"""選手まとめの「選手特徴」(数値を載せない文章)を、球種別・打席の記録から作り、docs/baseball/data/hub/feat_*.json に書く。
基準: 同じ集団の中で上位2割=「かなり高い」、上位4割=「高い」、下位2割=弱み。真ん中は書かない。
対象: 2026年。投手は投球回10以上(球種の評価は100球以上)、野手は30打席以上。
使い方: python baseball/scripts/build_features.py"""
import bisect, glob, gzip, json, os, re, unicodedata
H = "docs/baseball/data/hub/"
BASE = {"npb": "docs/baseball/data/プロ野球/2026年/1軍/レギュラーシーズン/", "mlb": "docs/baseball/data/MLB/2026年/公式戦/"}
jl = lambda f: json.load(gzip.open(f, "rt", encoding="utf-8") if f.endswith(".gz") else open(f, encoding="utf-8"))
key = lambda s: re.sub(r"[\s_　.．]", "", unicodedata.normalize("NFKC", re.sub(r"^h_", "", s)))

def ranker(vals, n=30):
    s = sorted(v for v in vals if v is not None)
    return lambda v: None if v is None or len(s) < n else (bisect.bisect_left(s, v) + bisect.bisect_right(s, v)) / 2 / len(s)

def level(r, low=False):      # 2=かなり高い 1=高い -1=弱み 0=書かない
    if r is None: return 0
    if low: r = 1 - r
    return 2 if r >= .8 else 1 if r >= .6 else -1 if r <= .2 else 0

# ---- 投手 ----
PITCH = [  # 項目, かなり高い, 高い, 弱み
    ("swstr_pct", "空振りを奪う力がかなり高い", "空振りを奪う力が高い", "空振りは取りにくい"),
    ("chase_pct", "ボール球を振らせる力がかなり高い", "ボール球を振らせる力が高い", "ボール球には手を出されにくい"),
    ("gb_pct", "ゴロを打たせる力がかなり高い", "ゴロを打たせる力が高い", "打球が上がりやすい"),
    ("strike_pct", "ストライクがかなり取りやすく、カウントを整えられる", "ストライクが取りやすく、カウントを整えやすい", "ストライクが入りにくい"),
    ("hit_pct", "かなり打たれにくい", "打たれにくい", "打たれやすい")]

def pitch_value(r, k):
    if k == "gb_pct" and (r.get("gb_n") or 0) < 25: return None
    if k == "hit_pct" and (r.get("ab_n") or 0) < 40: return None
    return r.get(k)

def pitchers(lg, hub):
    files = glob.glob(BASE[lg] + "pitcher_cards_numeric/*.json.gz")
    P = {key(os.path.basename(f)[:-8]): jl(f) for f in files}
    pool = {}
    for p in P.values():
        for r in p["season_pitch_detail"]["all"]:
            if r["count"] >= 100:
                for k, *_ in PITCH: pool.setdefault((r["name"], k), []).append(pitch_value(r, k))
    pr = {k: ranker(v) for k, v in pool.items()}
    seas = {key(p["id"]): p["seasons"][-1] for p in hub if p["seasons"][-1]["y"] == 2026}
    role = lambda s: "先発" if (s.get("r") or "") == "先発" else "救援"
    peers = {}      # 役割ごと・投球回30以上
    for i, p in P.items():
        s = seas.get(i)
        if not s or (s.get("ip") or 0) < 30: continue
        d = peers.setdefault(role(s), {})
        t = p["season_totals"]
        for k in ("空振り率", "ゴロ率", "被打率", "被長打割合"): d.setdefault(k, []).append(t["all"].get(k))
        for h in ("vsR", "vsL"): d.setdefault(h, []).append((t.get(h) or {}).get("被打率"))
        for k in ("k", "bb"): d.setdefault(k, []).append(s.get(k))
    sr = {ro: {k: ranker(v) for k, v in d.items()} for ro, d in peers.items()}
    out = {}
    for p in hub:
        s = p["seasons"][-1]; x = P.get(key(p["id"]))
        if s["y"] != 2026 or (s.get("ip") or 0) < 10 or not x: continue
        R, t = sr.get(role(s), {}), x["season_totals"]
        rk = lambda k, v: R[k](v) if k in R else None
        rows = sorted(x["season_pitch_detail"]["all"], key=lambda r: -r["count"])
        total = sum(r["count"] for r in rows) or 1
        # 選手詳細
        cand = []      # (目立ち度, 文)
        def add(r, low, hi2, hi1, weak):
            l = level(r, low)
            if not l: return
            q = 1 - r if low else r
            cand.append((abs(q - .5) - (0.1 if l == 1 else 0), hi2 if l == 2 else hi1 if l == 1 else weak))
        add(rk("k", s.get("k")), False, "三振を奪う力がかなり高い", "三振を奪う力が高い", "三振は多くない")
        add(rk("bb", s.get("bb")), True, "四球がかなり少ない", "四球が少ない", "四球の多さが課題")
        add(rk("空振り率", t["all"].get("空振り率")), False, "空振り率がかなり高い", "空振り率が高め", "空振りは取りにくい")
        add(rk("ゴロ率", t["all"].get("ゴロ率")), False, "ゴロ率がかなり高いのが特徴", "ゴロを打たせることが多い", "フライを打たれることが多い")
        add(rk("被打率", t["all"].get("被打率")), True, "ヒットをかなり打たれにくい", "ヒットを打たれにくい", "ヒットを打たれやすい")
        add(rk("被長打割合", t["all"].get("被長打割合")), True, "長打をかなり許しにくい", "長打を許しにくい", "長打を浴びやすい")
        items = [c[1] for c in sorted(cand, key=lambda c: -c[0])]
        first = []
        best = [(pr[(r["name"], "swstr_pct")](r.get("swstr_pct")), r["name"]) for r in rows if r["count"] >= 100 and (r["name"], "swstr_pct") in pr]
        best = sorted([b for b in best if b[0] is not None and b[0] >= .8], reverse=True)
        if best: first.append(best[0][1] + ("が一級品" if best[0][0] >= .9 else "の空振りが武器"))
        ab = {h: sum(r.get("ab_n") or 0 for r in x["season_pitch_detail"].get(h) or []) for h in ("vsR", "vsL")}
        if min(ab.values()) >= 60:
            l, r_ = rk("vsL", t["vsL"].get("被打率")), rk("vsR", t["vsR"].get("被打率"))
            if l is not None and r_ is not None:
                if l >= .65 and l - r_ >= .35: first.append("対左打者を苦手としている")
                elif r_ >= .65 and r_ - l >= .35: first.append("対右打者を苦手としている")
        detail = (first + items)[:4] or ["目立った偏りがなく、平均的な内容"]
        # 球種構成
        mix = []
        main = rows[0]
        share = lambda r: r["count"] / total
        if share(main) >= .3:
            others = [r["name"] for r in rows[1:] if share(r) >= .1][:3]
            mix.append(f"{main['name']}が軸")
            if others: mix.append("、".join(others) + "を交える")
        else:
            mix.append("、".join(r["name"] for r in rows[:3]) + "などを散らして組み立てる")
        two = {}
        for r in rows:
            two[r["name"]] = sum((c.get("c") or 0) for k, c in (r.get("cbs") or {}).items() if k.endswith("-2"))
        if sum(two.values()) >= 80:
            n, c = max(two.items(), key=lambda kv: kv[1])
            if c / sum(two.values()) >= .3: mix.append(f"追い込んでからは{n}が多い")
        # 球種評価
        ev = []
        for r in rows[:6]:
            if r["count"] < 100: continue
            good, bad = [], []
            for k, hi2, hi1, weak in PITCH:
                f = pr.get((r["name"], k)); l = level(f(pitch_value(r, k)) if f else None)
                if k == "hit_pct": l = level(f(pitch_value(r, k)) if f else None, low=True)
                if l > 0: good.append((l, hi2 if l == 2 else hi1))
                elif l < 0: bad.append(weak)
            good = [g for _, g in sorted(good, key=lambda g: -g[0])][:2]
            lines = good + bad[:1]
            if lines: ev.append([r["name"], lines])
        sec = [["選手詳細", detail], ["球種構成", mix]]
        if ev: sec.append(["球種評価", ev])
        out[p["id"]] = sec
    return out

# ---- 野手 ----
FB, BR, OS = ("ストレート系", "シンカー系"), ("スライダー系", "カーブ系"), ("フォーク系",)

def agg(tree, fams=None):
    rows = [c for f, sp in (tree or {}).items() if not fams or f in fams for c in sp.values()]
    o = {"ab": sum(r.get("ab") or 0 for r in rows)}
    for k, w in (("ops", "pa"), ("whiff_pct", "count"), ("chase_pct", "count"), ("z_swing_pct", "count"), ("gb_pct", "ab"), ("hard_hit_pct", "ab"), ("pull_pct", "ab")):
        n = d = 0
        for r in rows:
            v, m = r.get(k), r.get(w) or 0
            if v is None or not m: continue
            n += v * m; d += m
        o[k] = n / d if d else None
    return o

def batters(lg, hub):
    piv = {key(k): v for k, v in jl(BASE[lg] + "batter_cards_numeric/pivot_population_2026.json.gz")["players"].items()}
    G = {i: {"all": agg(p.get("all")), "fb": agg(p.get("all"), FB), "br": agg(p.get("all"), BR), "os": agg(p.get("all"), OS), "vl": agg(p.get("vsL")), "vr": agg(p.get("vsR"))} for i, p in piv.items()}
    need = {"all": 150, "fb": 80, "br": 50, "os": 30, "vl": 50, "vr": 100}
    br = {(g, k): ranker([v[g][k] for v in G.values() if v[g]["ab"] >= m]) for g, m in need.items() for k in next(iter(G.values()))[g] if k != "ab"}
    seas = [p["seasons"][-1] for p in hub if p["seasons"][-1]["y"] == 2026 and (p["seasons"][-1].get("pa") or 0) >= 200]
    sr = {k: ranker([s.get(k) for s in seas]) for k in ("avg", "obp", "slg", "hr", "k", "bb", "sb")}
    out = {}
    for p in hub:
        s = p["seasons"][-1]
        if s["y"] != 2026 or (s.get("pa") or 0) < 30: continue
        g = G.get(key(p["id"]))
        cand = []
        def add(k, low, hi2, hi1, weak, scale=1):
            v = s.get(k)
            if v is None: return
            if scale != 1: v = v * 600 / max(s.get("pa") or 0, 200)      # 本塁打・盗塁は打席数の差をならす
            r = sr[k](v); l = level(r, low)
            if not l or (l < 0 and not weak): return
            q = 1 - r if low else r
            cand.append((abs(q - .5) - (0.1 if l == 1 else 0), hi2 if l == 2 else hi1 if l == 1 else weak))
        add("avg", False, "打率を残す力がかなり高い", "打率を残せる", "打率が課題")
        add("obp", False, "出塁する力がかなり高い", "出塁が多い", "出塁が課題")
        add("slg", False, "長打力がかなり高い", "長打力がある", "長打は少なめ")
        add("hr", False, "本塁打がかなり多い", "本塁打が打てる", "", scale=2)
        add("k", True, "三振がかなり少ない", "三振が少ない", "三振の多さが課題")
        add("bb", False, "四球をかなり多く選ぶ", "四球を選べる", "四球は少ない")
        add("sb", False, "走力がかなり高い", "足が使える", "", scale=2)
        sec = [["選手詳細", [c[1] for c in sorted(cand, key=lambda c: -c[0])][:4] or ["目立った偏りがなく、平均的な内容"]]]
        if g:
            def rank(gr, k): return br[(gr, k)](g[gr][k]) if g[gr]["ab"] >= need[gr] else None
            def pick(gr, k, hi2, hi1, weak, low=False):
                l = level(rank(gr, k), low)
                return (hi2 if l == 2 else hi1 if l == 1 else weak) if l else None
            def both(k, hi, lo):      # どちらとも言える傾向は、上位2割と下位2割だけを書く
                r = rank("all", k)
                return None if r is None else hi if r >= .8 else lo if r <= .2 else None
            trend = [x for x in (
                both("pull_pct", "引っ張る打球がかなり多い", "反対方向への打球が多い"),
                both("hard_hit_pct", "強い打球がかなり多い", "打球の力強さは控えめ"),
                both("gb_pct", "ゴロの打球がかなり多い", "フライを打ち上げることが多い"),
                both("chase_pct", "ボール球に手が出やすい", "ボール球をかなり見極められる"),
                both("whiff_pct", "空振りが多め", "バットに当てるのがかなりうまい"),
                both("z_swing_pct", "ストライクを積極的に振る", "じっくり球を選ぶ")) if x]
            fam = []
            for gr, name in (("fb", "速球"), ("br", "曲がる球(スライダー・カーブ)"), ("os", "落ちる球")):
                t = pick(gr, "ops", "かなり得意にしている", "得意にしている", "苦手にしている")
                if t: fam.append(f"{name}を{t}")
            lr, l, r = [], rank("vl", "ops"), rank("vr", "ops")
            if l is not None and r is not None:
                if l >= .65 and l - r >= .3: lr.append("左投手を得意にしている")
                elif l <= .35 and r - l >= .3: lr.append("左投手を苦手にしている")
                elif r >= .65 and r - l >= .3: lr.append("右投手を得意にしている")
                elif r <= .35 and l - r >= .3: lr.append("右投手を苦手にしている")
                elif l >= .7 and r >= .7: lr.append("投手の左右を問わず打てる")
            for name, items in (("打撃の傾向", trend), ("球種への対応", fam), ("左右", lr)):
                if items: sec.append([name, items])
        out[p["id"]] = sec
    return out

if __name__ == "__main__":
    for lg in ("npb", "mlb"):
        for kind, fn in (("pitcher", pitchers), ("batter", batters)):
            hub = jl(H + f"{lg}_{kind}.json")["players"]
            d = fn(lg, hub)
            json.dump(d, open(H + f"feat_{lg}_{kind}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            print(lg, kind, len(d))
