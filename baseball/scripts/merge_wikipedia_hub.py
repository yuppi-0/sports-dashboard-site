"""(取り込み版) NPB選手(手元の選手まとめの全投手・全野手)のWikipedia(ja)年度別成績表を、まとめて取得して手元データと照合する。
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

def to_int(x):
    return int(x) if re.fullmatch(r"\d+", x or "") else None

def match_row(kind, s, rows):
    """手元の1年度と一致する Wikipedia の行を返す(投手=投球回と防御率、野手=打席・本塁打・打点・打率が一致)。"""
    for r in rows:
        if r["y"] != s["y"]: continue
        v = r["v"]
        try:
            if kind == "pit": ok = len(v) >= 23 and ip_val(v[11]) == s["ip"] and abs((num(v[22]) or -9) - s["era"]) < 0.011
            else: ok = len(v) >= 22 and str(s["pa"]) == v[1] and str(s["hr"]) == v[7] and str(s["rbi"]) == v[9] and abs((num(v[19]) or -9) - s["avg"]) < 0.0011
        except Exception: ok = False
        if ok: return r
    return None

# 取り込む項目: 手元データのキー名 -> (行の位置)。手元に既にある項目は上書きしない。
PIT_FIELDS = {"g": 0, "cg": 2, "sho": 3, "w": 5, "l": 6, "s": 7, "hld": 8, "bbn": 14, "so": 17}
BAT_FIELDS = {"g": 0, "h": 4, "d2": 5, "d3": 6}

targets = [("pit", p) for p in pit] + [("bat", p) for p in bat]
names = {p["id"] + "|" + k: p["name"].replace(" ", "").replace("\u3000", "") for k, p in targets}
all_titles = sorted(set(names.values()))
print("対象:", len(pit), "投手 /", len(bat), "野手", flush=True)
pages = fetch_pages(all_titles)
for suf in (" (野球)", " (投手)", " (野球選手)"):
    miss = [t for t in all_titles if t not in pages]
    if not miss: break
    got = fetch_pages([t + suf for t in miss])
    for t in miss:
        if t + suf in got: pages[t] = got[t + suf]

stat = collections.Counter(); added = collections.Counter()
for kind, p in targets:
    nm = names[p["id"] + "|" + kind]; pg = pages.get(nm)
    stat[kind + ":対象"] += 1
    if not pg: stat[kind + ":ページなし"] += 1; continue
    rows = table_rows(pg["text"], "年度別投手成績" if kind == "pit" else "年度別打撃成績")
    if not rows: stat[kind + ":表なし"] += 1; continue
    fields = PIT_FIELDS if kind == "pit" else BAT_FIELDS
    got = 0
    for s in p["seasons"]:
        r = match_row(kind, s, rows)
        if not r: stat[kind + ":年度不一致"] += 1; continue
        got += 1; stat[kind + ":年度一致"] += 1
        for k, i in fields.items():
            if k in s or i >= len(r["v"]): continue
            x = to_int(r["v"][i])
            if x is not None: s[k] = x; added[kind + ":" + k] += 1
    if got:
        p["wp"] = {"t": pg["title"], "r": pg["revid"]}
        stat[kind + ":選手に反映"] += 1

out = "docs/baseball/data/hub/"
for lg_kind, lst in (("npb_pitcher", pit), ("npb_batter", bat)):
    open(out + lg_kind + ".json", "w", encoding="utf-8").write(json.dumps({"players": lst}, ensure_ascii=False, separators=(",", ":")))
print("\n##### 集計 (リクエスト %d)" % reqs)
for k, v in sorted(stat.items()): print(k, v)
print("追加した項目:", dict(added))
