"""baseball/llm_text/*.json(LLMが書いた、数値を含まない特徴・概要)を、選手まとめのJSONの ai に反映する。
元のAI解説にあった数値入りの strengths / weaknesses / pitches / intro は、公開用のJSONから取り除く。使い方: python baseball/scripts/apply_llm_text.py"""
import json
H = "docs/baseball/data/hub/"
for lg in ("npb", "mlb"):
    txt = json.load(open(f"baseball/llm_text/{lg}_pitcher_2026.json", encoding="utf-8"))
    f = f"{H}{lg}_pitcher.json"; d = json.load(open(f, encoding="utf-8")); n = m = 0
    for p in d["players"]:
        a = p.get("ai")
        if not a: continue
        new = {"tag": a.get("tag", "")}
        t = txt.get(p["id"])
        if t: new["ov"] = t["ov"]; new["f"] = t["f"]; n += 1
        p["ai"] = new; m += 1
    open(f, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
    print(lg, "ai", m, "人 / 文章あり", n, "人")
