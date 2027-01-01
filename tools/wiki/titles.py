"""Wikipedia(日本語版)の各選手ページから「タイトル・表彰」の節だけを取り出す。GitHub Actions 上で実行する。"""
import json, re, sys
sys.path.insert(0, "tools/wiki")
from fetch import pages

def sections(text):
    """見出しにタイトル・表彰を含む節を、下の小見出しごと取り出す"""
    lines, out, level = text.split("\n"), [], 0
    for line in lines:
        m = re.match(r"^(={2,6})\s*(.*?)\s*\1\s*$", line)
        if m:
            n = len(m[1])
            if level and n <= level: level = 0
            if not level and re.search("タイトル|表彰|受賞|記録|節目", m[2]): level = n
        if level: out.append(re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", line))
    return "\n".join(out)[:20000]

def main():
    W = json.load(open("tools/wiki/basic.json", encoding="utf-8"))
    want = {lg: {i: w["title"] for i, w in W[lg].items() if (w.get("kind") or "").startswith("Infobox baseball")} for lg in ("npb", "mlb")}
    for lg in ("npb", "mlb"):      # 手で書いた紹介は basic.json にないので、紹介が参照するページを足す
        for i, v in json.load(open(f"docs/baseball/data/hub/story_{lg}.json", encoding="utf-8")).items():
            if v.get("page"): want[lg].setdefault(i, v["page"])
    got = pages("ja.wikipedia.org", sorted({t for m in want.values() for t in m.values()}), prop="revisions", rvprop="content", rvslots="main")
    out = {}
    for lg, m in want.items():
        out[lg] = {}
        for i, t in m.items():
            try: text = got[t]["revisions"][0]["slots"]["main"]["content"]
            except (KeyError, IndexError): continue
            out[lg][i] = sections(text)
        print(lg, len(out[lg]), "/", len(m), "節あり", sum(bool(v) for v in out[lg].values()))
    json.dump(out, open("tools/wiki/titles_raw.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__": main()
