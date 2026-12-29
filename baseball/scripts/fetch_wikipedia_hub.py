"""NPB選手(手元の選手まとめの全投手・全野手)のWikipedia(ja)年度別成績表を、まとめて取得して手元データと照合する。
読み取り専用。50件ずつではなく20件ずつ、リクエスト間隔2秒。結果は wiki_hub_data.json(Wikipedia由来・CC BY-SA)に保存する。"""
import json, re, time, urllib.parse, urllib.request, collections

UA = "SportsDashboardResearch/0.1 (personal project; https://github.com/yuppi-0/sports-dashboard-site)"
API = "https://ja.wikipedia.org/w/api.php"
pit = json.load(open("docs/baseball/data/hub/npb_pitcher.json"))["players"]
bat = json.load(open("docs/baseball/data/hub/npb_batter.json"))["players"]
reqs = 0

def api(params):
    global reqs
    q = urllib.parse.urlencode(dict(params, format="json", formatversion=2))
    for t in range(4):
        reqs += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(API + "?" + q, headers={"User-Agent": UA}), timeout=60) as r:
                return json.load(r)
        except Exception as e:
            print("  通信エラー", repr(e)[:100], flush=True); time.sleep(15 * (t + 1))
    return {}

def fetch_pages(titles):
    """titles -> {入力title: {title, revid, ts, text}}"""
    out = {}
    titles = list(dict.fromkeys(titles))
    for i in range(0, len(titles), 20):
        chunk = titles[i:i + 20]
        d = api({"action": "query", "titles": "|".join(chunk), "prop": "revisions", "rvprop": "ids|timestamp|content", "rvslots": "main", "redirects": 1})
        q = d.get("query", {})
        nm = {x["from"]: x["to"] for x in q.get("normalized", [])}
        rd = {x["from"]: x["to"] for x in q.get("redirects", [])}
        pages = {p["title"]: p for p in q.get("pages", [])}
        for t in chunk:
            u = nm.get(t, t); u = rd.get(u, u)
            p = pages.get(u)
            if p and not p.get("missing") and p.get("revisions"):
                rv = p["revisions"][0]
                out[t] = {"title": p["title"], "revid": rv["revid"], "ts": rv["timestamp"], "text": rv["slots"]["main"]["content"]}
        time.sleep(2)
        if (i // 20) % 10 == 0: print(f"  取得 {i + len(chunk)}/{len(titles)} (リクエスト {reqs})", flush=True)
    return out

def clean(s):
    s = re.sub(r"<ref[^>]*?/>|<ref.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"'''|''", "", s)
    s = re.sub(r"\{\{(?:npby|by2|by)\|(\d{4})[^}]*\}\}", r"\1", s, flags=re.I)
    return s

def table_rows(wt, head):
    m = re.search(r"^=+\s*" + head + r"\s*=+\s*$", wt, re.M)
    if not m: return None
    rest = wt[m.end():]
    nx = re.search(r"^=+[^=].*?=+\s*$", rest, re.M)
    rest = rest[:nx.start()] if nx else rest
    t = re.search(r"\{\|.*?\n\|\}", rest, re.S)
    if not t: return None
    rows, team = [], None
    for r in re.split(r"\n\|-[^\n]*", t.group(0))[1:]:
        r = clean(r).strip()
        parts = r.split("||")
        first = parts[0]
        head_part, _, firstval = first.rpartition("|")
        ym = re.search(r"(?<!\d)((?:19|20)\d\d)(?!\d)", head_part)
        if not ym: continue
        tm = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", head_part)
        if tm: team = re.sub(r"<br\s*/?>", "", tm.group(2) or tm.group(1))
        vals = [firstval.strip()] + [re.sub(r"<[^>]+>|\s+|\{\{.*?\}\}", "", x.split("|")[-1]) for x in parts[1:]]
        rows.append({"y": int(ym.group(1)), "t": team, "v": vals})
    return rows

def num(x):
    try: return float(x)
    except: return None

def ip_val(s):
    m = re.fullmatch(r"(\d+)(?:\.(\d))?", s or "")
    return round(int(m.group(1)) + int(m.group(2) or 0) / 3, 1) if m else None

def verify(kind, local, rows):
    ok = 0
    for s in local["seasons"]:
        for r in [r for r in rows if r["y"] == s["y"]]:
            v = r["v"]
            try:
                if kind == "pit": good = len(v) >= 23 and ip_val(v[11]) == s["ip"] and abs((num(v[22]) or -9) - s["era"]) < 0.011
                else: good = len(v) >= 22 and str(s["pa"]) == v[1] and str(s["hr"]) == v[7] and str(s["rbi"]) == v[9] and abs((num(v[19]) or -9) - s["avg"]) < 0.0011
            except Exception: good = False
            if good: ok += 1; break
    return ok

targets = [("pit", p) for p in pit] + [("bat", p) for p in bat]
names = {}
for kind, p in targets: names[p["id"] + "|" + kind] = p["name"].replace(" ", "").replace("　", "")
print("対象:", len(pit), "投手 /", len(bat), "野手", flush=True)
all_titles = sorted(set(names.values()))
pages = fetch_pages(all_titles)
miss = [t for t in all_titles if t not in pages]
print("1回目で見つからず:", len(miss), flush=True)
for suf in (" (野球)", " (投手)", " (野球選手)"):
    miss = [t for t in all_titles if t not in pages]
    if not miss: break
    got = fetch_pages([t + suf for t in miss])
    for t in miss:
        if t + suf in got: pages[t] = got[t + suf]
print("別名も試して見つからず:", len([t for t in all_titles if t not in pages]), flush=True)

result, stat = {}, collections.Counter(); problems = collections.defaultdict(list)
for kind, p in targets:
    key = p["id"] + "|" + kind; nm = names[key]; n_loc = len(p["seasons"])
    pg = pages.get(nm)
    if not pg: stat[kind + ":ページなし"] += 1; problems[kind + ":ページなし"].append(p["name"]); continue
    rows = table_rows(pg["text"], "年度別投手成績" if kind == "pit" else "年度別打撃成績")
    if not rows: stat[kind + ":表なし"] += 1; problems[kind + ":表なし"].append(p["name"] + "→" + pg["title"]); continue
    ok = verify(kind, p, rows); ratio = ok / n_loc
    cls = "全一致" if ok == n_loc else ("一部一致" if ratio >= 0.5 else "不一致(別人の可能性)")
    stat[f"{kind}:{cls}"] += 1
    if cls != "全一致": problems[f"{kind}:{cls}"].append(f"{p['name']}→{pg['title']} {ok}/{n_loc}")
    result[key] = {"name": p["name"], "page": pg["title"], "revid": pg["revid"], "ts": pg["ts"], "match": f"{ok}/{n_loc}", "class": cls, "rows": rows}

json.dump(result, open("wiki_hub_data.json", "w"), ensure_ascii=False)
print("\n##### 集計 (リクエスト %d)" % reqs)
for k, v in sorted(stat.items()): print(k, v)
for k, v in problems.items():
    print("\n[" + k + "] 先頭30件:"); print("  " + " / ".join(v[:30]))
