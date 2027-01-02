"""球団などの「…の選手」カテゴリに載る全ページから年度別成績の節を集める。GitHub Actions 上で実行する。
名前の検索では取りこぼす選手(同姓同名・登録名が短い外国人など)があるため、ページを丸ごと集めて手元で突き合わせる。"""
import collections, gzip, json, re, sys, time
sys.path.insert(0, "tools/wiki")
from fetch import api, pages
from years import sections

OUT = "tools/wiki/pool.json.gz"
START = time.time()
LIMIT = 5 * 3600
HOST = "ja.wikipedia.org"

def categories(titles):
    n = collections.Counter()
    for i in range(0, len(titles), 50):
        cont = {}
        while True:
            j = api(HOST, action="query", titles="|".join(titles[i:i + 50]), prop="categories", cllimit="max", redirects="1", **cont)
            for p in j.get("query", {}).get("pages", []):
                for c in p.get("categories", []): n[c["title"]] += 1
            cont = j.get("continue") or {}
            if not cont: break
    return n

def members(cat):
    out, cont = [], {}
    while True:
        j = api(HOST, action="query", list="categorymembers", cmtitle=cat, cmlimit="500", cmnamespace="0", **cont)
        out += [x["title"] for x in j.get("query", {}).get("categorymembers", [])]
        cont = j.get("continue") or {}
        if not cont: return out

def save(out):
    with gzip.open(OUT, "wt", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, separators=(",", ":"))

def main():
    with gzip.open("tools/wiki/years_matched.json.gz", "rt", encoding="utf-8") as f: m = json.load(f)
    known = sorted({x["title"] for d in m.values() for x in d.values() if x.get("title")})
    n = categories(known)
    use = [c for c, k in n.items() if k >= 3 and re.search(r"(選手|の野球選手)$", c)]
    titles = set()
    for c in use:
        got = members(c); print(c, len(got), flush=True)
        if len(got) < 8000: titles.update(got)
    titles = sorted(titles)
    print("カテゴリ", len(use), "ページ", len(titles), flush=True)
    out = {}
    for i in range(0, len(titles), 50):
        if time.time() - START > LIMIT: print("時間切れ", i, flush=True); break
        got = pages(HOST, titles[i:i + 50], prop="revisions|langlinks", rvprop="content", rvslots="main", lllang="en", lllimit="max")
        for t, page in got.items():
            try: text = page["revisions"][0]["slots"]["main"]["content"]
            except (KeyError, IndexError): continue
            sec = sections(text)
            if not ("投手成績" in sec or "打撃成績" in sec): continue
            born = re.search(r"\{\{(?:生年月日と年齢|生年月日|[Bb]irth date and age)\|(\d{4})\|(\d+)\|(\d+)", text)
            ll = page.get("langlinks") or []
            out[page["title"]] = {"born": "-".join(f"{int(x):02d}" for x in born.groups()) if born else None, "en": ll[0]["title"] if ll else None, "text": sec}
        if i % 2000 == 0: save(out); print("取得", i, "表あり", len(out), flush=True)
    save(out)
    print("表のあるページ", len(out))

if __name__ == "__main__": main()
