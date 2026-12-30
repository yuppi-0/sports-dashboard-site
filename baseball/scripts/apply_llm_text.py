"""baseball/llm_text/*.json(LLMが書いた、数値を含まない特徴・概要)を、選手まとめのJSONの ai に反映する。何度実行してもよい。
・元のAI解説にあった数値入りの strengths / weaknesses / pitches / intro は、公開用のJSONから取り除く。
・利き腕(右腕・左腕)は手元のデータで確かめられず、誤りがあったため「投手」に置き換える。
・野手データに混ざった「投手が打席に立った成績」を外す(投手と同名・守備位置の記録なし・最大打席100未満・登板あり)。
使い方: python baseball/scripts/apply_llm_text.py"""
import json, os, re, unicodedata
H = "docs/baseball/data/hub/"
load = lambda f: json.load(open(H + f + ".json", encoding="utf-8"))
nz = lambda s: re.sub(r"[\s\u3000]", "", s)
nk = lambda s: re.sub(r"[\s.．・]", "", unicodedata.normalize("NFKC", s)).lower()
def dedupe(players, w):
    """表記ゆれ(異体字・全角英字など)で2件に分かれた同一選手を1件にまとめる。
    名前をそろえると同じで、同じ球団の経歴があり、同じ年の成績が食い違わないものだけ。"""
    groups = {}
    for p in players: groups.setdefault(nk(p["name"]), []).append(p)
    drop = set()
    for g in groups.values():
        g.sort(key=lambda p: (-len(p["seasons"]), p["id"].startswith("h_")))
        main = g[0]
        for other in g[1:]:
            ys = {x["y"]: x for x in main["seasons"]}
            if not {x["t"] for x in main["seasons"]} & {x["t"] for x in other["seasons"]}: continue
            if any(x["y"] in ys and ys[x["y"]].get(w) != x.get(w) for x in other["seasons"]): continue
            for x in other["seasons"]:
                if x["y"] in ys: ys[x["y"]].update({k: v for k, v in x.items() if k not in ys[x["y"]]})
                else: main["seasons"].append(x)
            main["seasons"].sort(key=lambda x: x["y"])
            for k, v in other.items():
                if k not in main: main[k] = v
            drop.add(id(other))
    return [p for p in players if id(p) not in drop]
for lg in ("npb", "mlb"):
    ip = {}
    for kind in ("pitcher", "batter"):
        d = load(f"{lg}_{kind}"); src = f"baseball/llm_text/{lg}_{kind}_2026.json"
        txt = json.load(open(src, encoding="utf-8")) if os.path.exists(src) else {}
        if kind == "pitcher": ip = {nz(p["name"]): max(s.get("ip") or 0 for s in p["seasons"]) for p in d["players"]}
        elif lg == "npb":
            n0 = len(d["players"])
            d["players"] = [p for p in d["players"] if any(s.get("pos") for s in p["seasons"]) or ip.get(nz(p["name"]), 0) < 5 or max(s.get("pa") or 0 for s in p["seasons"]) >= 100]
            print("野手から外した投手の打撃成績:", n0 - len(d["players"]))
        n0 = len(d["players"]); d["players"] = dedupe(d["players"], "ip" if kind == "pitcher" else "pa")
        if n0 != len(d["players"]): print(lg, kind, "表記ゆれの重複を統合:", n0 - len(d["players"]))
        n = 0
        for p in d["players"]:
            tag = re.sub("右腕|左腕", "投手", (p.get("ai") or {}).get("tag", "")); t = txt.get(p["id"])
            if t: p["ai"] = {"tag": tag, **t}; n += 1
            elif tag: p["ai"] = {"tag": tag}
            else: p.pop("ai", None)
        json.dump(d, open(f"{H}{lg}_{kind}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print(lg, kind, "文章を反映", n, "/", len(txt))
