"""Wikipedia(日本語版)の各選手ページから「年度別成績」の節だけを取り出す。GitHub Actions 上で実行する。
ページ名は、これまでに照合できた名前を使い、ない選手は選手名そのもの(と「(野球)」付き)を試す。"""
import json, re, sys
sys.path.insert(0, "tools/wiki")
from fetch import pages

H = "docs/baseball/data/hub/"
load = lambda f: json.load(open(f, encoding="utf-8"))

def sections(text):
    """見出しに「年度別」と「成績」を含む節を、下の小見出しごと取り出す(守備成績は除く)"""
    out, level = [], 0
    for line in text.split("\n"):
        m = re.match(r"^(={2,6})\s*(.*?)\s*\1\s*$", line)
        if m:
            n = len(m[1])
            if level and n <= level: level = 0
            if not level and "年度別" in m[2] and "成績" in m[2] and "守備" not in m[2]: level = n
        if level: out.append(re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", line))
    return "\n".join(out)[:60000]

def main():
    W = load("tools/wiki/basic.json")
    want = {}
    for lg in ("npb", "mlb"):
        story = load(H + f"story_{lg}.json")
        players = {}
        for kind in ("pitcher", "batter"):
            for p in load(H + f"{lg}_{kind}.json")["players"]:
                if p["seasons"][-1]["y"] == 2026 or lg == "npb": players.setdefault(p["id"], p)
        want[lg] = {}
        for i, p in players.items():
            t = (W.get(lg, {}).get(i) or {}).get("title") or (story.get(i) or {}).get("page") or (p.get("wp") or {}).get("t")
            if t: want[lg][i] = [t]
            elif lg == "npb":
                n = p["name"].replace(" ", "").replace("\u3000", "")
                want[lg][i] = [n, n + " (野球)"]
    titles = sorted({t for m in want.values() for ts in m.values() for t in ts})
    print("ページ候補", len(titles))
    got = pages("ja.wikipedia.org", titles, prop="revisions", rvprop="content", rvslots="main")
    out = {}
    for lg, m in want.items():
        out[lg] = {}
        for i, ts in m.items():
            for t in ts:
                try: page = got[t]; text = page["revisions"][0]["slots"]["main"]["content"]
                except (KeyError, IndexError): continue
                sec = sections(text)
                if not sec: continue
                born = re.search(r"\{\{(?:生年月日と年齢|生年月日|[Bb]irth date and age)\|(\d{4})\|(\d+)\|(\d+)", text)
                out[lg][i] = {"title": page["title"], "born": "-".join(f"{int(x):02d}" for x in born.groups()) if born else None, "text": sec}
                break
        print(lg, "節あり", len(out[lg]), "/", len(m))
    json.dump(out, open("tools/wiki/years_raw.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__": main()
