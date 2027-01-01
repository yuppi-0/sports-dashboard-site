import gzip, json, re, time, unicodedata, requests, mwparserfromhell
UA = {"User-Agent": "SportsPlayerNotes/1.0 (hobby player guide; python-requests)"}
N = list(json.load(open("names.json", encoding="utf-8")))
CLUBS = ["アビスパ福岡","セレッソ大阪","FC東京","ファジアーノ岡山","ガンバ大阪","ジェフユナイテッド市原・千葉","鹿島アントラーズ","柏レイソル","川崎フロンターレ","京都サンガF.C.",
         "FC町田ゼルビア","水戸ホーリーホック","名古屋グランパスエイト","サンフレッチェ広島F.C","清水エスパルス","東京ヴェルディ","浦和レッドダイヤモンズ","V・ファーレン長崎","ヴィッセル神戸","横浜F・マリノス"]
def query(params):
    for i in range(7):
        r = requests.get("https://ja.wikipedia.org/w/api.php", headers=UA, timeout=90, params=params)
        if r.status_code == 200 and "query" in r.json(): return r.json()
        print("retry", r.status_code, r.text[:150], flush=True); time.sleep(30 * (i + 1))
    raise SystemExit("fetch failed")
def pages(titles):
    for i in range(0, len(titles), 20):
        base = {"action": "query", "format": "json", "formatversion": 2, "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": 1, "titles": "|".join(titles[i:i + 20]), "maxlag": 5}
        cont = {}
        while True:
            j = query({**base, **cont})
            for pg in j["query"]["pages"]:
                if pg.get("revisions"): yield pg["title"], pg["revisions"][0]["slots"]["main"]["content"]
            if "continue" not in j: break
            cont = j["continue"]; time.sleep(1.5)
        time.sleep(3)
def plain(s):
    s = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"\{\{(?:仮リンク|[Ii]ll2|ill)\|([^|{}]*)[^{}]*\}\}", r"\1", s)
    s = re.sub(r"\{\|.*?\n\|\}", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:ファイル|File|画像|Category|カテゴリ):(?:[^\[\]]|\[\[[^\]]*\]\])*\]\]", "", s, flags=re.I)
    return mwparserfromhell.parse(s).strip_code(normalize=True, collapse=True).strip()
def extract_article(w):
    code = mwparserfromhell.parse(w)
    info = {}
    for t in code.filter_templates(recursive=False):
        name = str(t.name).strip()
        if "サッカー選手" in name or "Infobox" in name and t.has("クラブ1"):
            for p in t.params:
                v = plain(str(p.value))
                if not v and "生年月日" in str(p.name): v = re.sub(r"\s+", "", str(p.value))[:80]
                if v: info[str(p.name).strip()] = v[:120]
            break
    secs, total = [], 0
    parts = re.split(r"^(={2,4}[^=\n].*?={2,4})\s*$", w, flags=re.M)
    lead = plain(parts[0])[:700]
    path = []
    for head, body in zip(parts[1::2], parts[2::2]):
        level = len(head) - len(head.lstrip("="))
        path = path[:level - 2] + [plain(head.strip("= "))]
        top = path[0] if path else ""
        if re.search("脚注|出典|関連項目|外部リンク|個人成績|クラブ成績|代表成績|試合数|参考文献", " ".join(path)): continue
        text = plain(body)
        if not text: continue
        limit = 2500 if re.search("人物|エピソード|プレースタイル|特徴|タイトル|表彰|記録", " ".join(path)) else 1800
        secs.append(["/".join(path), text[:limit]]); total += len(text[:limit])
        if total > 12000: break
    return {"info": info, "lead": lead, "sections": secs}
def extract_stats(w):
    w = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", w, flags=re.S | re.I)
    tables = [t for t in re.findall(r"^\{\|.*?^\|\}", w, flags=re.S | re.M) if re.search("出場|試合|Apps", t) and re.search(r"(19|20)\d\d", t)]
    awards = []
    parts = re.split(r"^(={2,5}[^=\n].*?={2,5})\s*$", w, flags=re.M)
    level0 = 0
    for head, body in zip(parts[1::2], parts[2::2]):
        level = len(head) - len(head.lstrip("="))
        if level0 and level <= level0: level0 = 0
        if re.search("タイトル|表彰|受賞|個人", head) and not re.search("成績", head): level0 = level0 or level
        if level0: awards.append(head + "\n" + body[:4000])
    stats, lv = [], 0
    for head, body in zip(parts[1::2], parts[2::2]):
        level = len(head) - len(head.lstrip("="))
        if lv and level <= lv: lv = 0
        if re.search("成績", head) and not re.search("代表", head): lv = lv or level
        if lv: stats.append(head + "\n" + body)
    return {"tables": [t[:20000] for t in tables[:6]], "awards": "\n".join(awards)[:8000], "stats": "\n".join(stats)[:24000]}

def keys(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not "\u0300" <= c <= "\u036f").lower()
    out = []
    for w in re.findall(r"[a-z]+", s):      # ヘボン式と訓令式・長音の違いを吸収する
        w = re.sub(r"oh(?![aiueo])", "o", re.sub(r"ou|oo", "o", w)).replace("uu", "u")
        for a, b in (("shi", "si"), ("chi", "ti"), ("tsu", "tu"), ("fu", "hu"), ("ji", "zi"), ("sh", "sy"), ("ch", "ty"), ("j", "zy"), ("z", "s")):
            w = w.replace(a, b)
        out.append(w)
    return frozenset(out)
found = json.load(gzip.open("jnames.json.gz", "rt", encoding="utf-8"))
arts = json.load(gzip.open("jarticles.json.gz", "rt", encoding="utf-8"))
stats = json.load(gzip.open("jstats.json.gz", "rt", encoding="utf-8"))
want = {keys(n): n for n in N if n not in found}
for k, name in list(want.items()):
    hits = [h["title"] for h in query({"action": "query", "format": "json", "list": "search", "srsearch": name + " サッカー選手", "srlimit": 5, "maxlag": 5})["query"]["search"]]
    time.sleep(1.5)
    if not hits: continue
    for title, w in pages(hits):
        if not re.search(r"\{\{\s*サッカー選手", w): continue
        m = re.search(r"\|\s*アルファベット表記\s*=\s*([^\n|}<]+)", w)
        if not m or keys(m[1]) != k: continue
        arts[title] = {"title": title, **extract_article(w)}; stats[title] = extract_stats(w); found[name] = title
        break
for fn, d in (("jnames.json.gz", found), ("jarticles.json.gz", arts), ("jstats.json.gz", stats)):
    with gzip.open(fn, "wt", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
print("matched", len(found), "of", len(N))
