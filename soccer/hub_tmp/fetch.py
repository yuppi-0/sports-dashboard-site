import json, re, time, requests
from list_ import P
UA = {"User-Agent": "SportsPlayerNotes/1.0 (hobby player guide; python-requests)"}
def api(titles):
    for i in range(5):
        r = requests.get("https://ja.wikipedia.org/w/api.php", headers=UA, timeout=60, params={
            "action": "query", "format": "json", "formatversion": 2, "prop": "revisions", "rvprop": "content", "rvslots": "main",
            "redirects": 1, "titles": "|".join(titles), "maxlag": 5})
        if r.status_code == 200 and "query" in r.json(): return r.json()["query"]
        print("retry", r.status_code, r.text[:200]); time.sleep(30 * (i + 1))
    raise SystemExit("fetch failed")
def plain(s):
    s = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    for _ in range(6): s = re.sub(r"\{\{(?:仮リンク|ill2)\|([^|{}]*)[^{}]*\}\}", r"\1", s); s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\{\|.*?\|\}", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:ファイル|File|画像|Category)[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?:[^\]]*\]|<[^>]+>|'{2,}", "", s)
    return re.sub(r"\n{2,}", "\n", s)
KEY = re.compile("史上|最年少|初めて|初の|記録|受賞|得点王|MVP|あだ名|愛称|幼少|少年時代|父|母|兄|弟")
def extract(w):
    box = {}
    for k in ("生年月日", "身長", "利き足", "愛称"):
        m = re.search(r"\|\s*%s\s*=\s*([^\n]*)" % k, w)
        if m: box[k] = m[1].strip()[:80]
    body = w[w.find("\n'''"):] if "\n'''" in w else w
    t = plain(body)
    secs = re.split(r"\n(==[^=].*?==)\s*\n", "\n" + t)
    lead = secs[0].strip()[:600]
    person = ""
    for h, c in zip(secs[1::2], secs[2::2]):
        if re.search("人物|プレースタイル|エピソード|特徴", h): person += h + c.strip()[:700] + "\n"
    sents = [x.strip() for x in re.split(r"(?<=。)|\n", "".join(secs[2::2])) if KEY.search(x) and 15 < len(x.strip()) < 160]
    picks, n = [], 0
    for x in sents:
        if x not in picks and n + len(x) < 1200: picks.append(x); n += len(x)
    return {"box": box, "lead": lead, "person": person[:1100], "picks": picks}
out = json.load(open("wiki.json"))
Q = {"田中碧": "田中碧 サッカー選手 デュッセルドルフ リーズ", "ハフィーニャ": "ハフィーニャ ブラジル バルセロナ サッカー選手", "ヴィチーニャ": "ヴィチーニャ ポルトガル パリ・サンジェルマン", "ティボ・クルトワ": "クルトワ ベルギー ゴールキーパー レアル・マドリード",
     "ブルーノ・フェルナンデス (1994年生のサッカー選手)": "ブルーノ・フェルナンデス ポルトガル代表 マンチェスター・ユナイテッド", "ルイス・ディアス (1997年生のサッカー選手)": "ルイス・ディアス コロンビア バイエルン", "マイケル・オリーセ": "オリーセ フランス代表 バイエルン"}
found = {}
for name, query in Q.items():
    r = requests.get("https://ja.wikipedia.org/w/api.php", headers=UA, timeout=60, params={"action": "query", "format": "json", "list": "search", "srsearch": query, "srlimit": 3}).json()
    hits = [h["title"] for h in r["query"]["search"]]
    print(name, hits)
    if hits: found[name] = hits[0]
    time.sleep(3)
titles = list(found.values())
for i in range(0, len(titles), 20):
    chunk = titles[i:i + 20]
    todo = list(chunk)
    while todo:
        q = api(todo)
        back = {}
        for k in ("normalized", "redirects"):
            for x in q.get(k, []): back[x["to"]] = back.get(x["from"], x["from"])
        got = []
        for pg in q["pages"]:
            t = back.get(pg["title"], pg["title"])
            if pg.get("missing"): out[t] = None; got.append(t)
            elif pg.get("revisions"):
                w = pg["revisions"][0]["slots"]["main"]["content"]
                out[t] = {"title": pg["title"], **extract(w)}; got.append(t)
        new = [t for t in todo if t not in got]
        if len(new) == len(todo): break     # 応答の容量で返らなかった分は、次の回で取り直す
        todo = new
        time.sleep(3)
    time.sleep(5)
for name, t in found.items():
    if out.get(t): out[name] = out[t]
json.dump(out, open("wiki.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(len(out), [t for t, v in out.items() if v is None])
