"""baseball/llm_text/*.json(LLMが書いた、数値を含まない特徴・概要)を、選手まとめのJSONの ai に反映する。何度実行してもよい。
・元のAI解説にあった数値入りの strengths / weaknesses / pitches / intro は、公開用のJSONから取り除く。
・利き腕(右腕・左腕)は手元のデータで確かめられず、誤りがあったため「投手」に置き換える。
・野手データに混ざった「投手が打席に立った成績」を外す(投手と同名・守備位置の記録なし・最大打席100未満・登板あり)。
使い方: python baseball/scripts/apply_llm_text.py"""
import json, os, re
H = "docs/baseball/data/hub/"
load = lambda f: json.load(open(H + f + ".json", encoding="utf-8"))
nz = lambda s: re.sub(r"[\s\u3000]", "", s)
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
        n = 0
        for p in d["players"]:
            tag = re.sub("右腕|左腕", "投手", (p.get("ai") or {}).get("tag", "")); t = txt.get(p["id"])
            if t: p["ai"] = {"tag": tag, **t}; n += 1
            elif tag: p["ai"] = {"tag": tag}
            else: p.pop("ai", None)
        json.dump(d, open(f"{H}{lg}_{kind}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print(lg, kind, "文章を反映", n, "/", len(txt))
