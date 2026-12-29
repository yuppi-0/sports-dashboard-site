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

TRAIT = re.compile(r"特徴|プレースタイル|投球スタイル|打撃スタイル|選手としての|スタイル")

def sections(wt):
    """(見出し, 本文の文字数, 本文の先頭) の一覧。本文は、次の同じ階層以上の見出しまで。"""
    hs = [(m.start(), m.end(), len(m.group(1)), m.group(2).strip()) for m in re.finditer(r"^(={2,5})\s*(.+?)\s*\1\s*$", wt, re.M)]
    out = []
    for i, (a, b, lv, title) in enumerate(hs):
        end = next((h[0] for h in hs[i + 1:] if h[2] <= lv), len(wt))
        body = wt[b:end]
        body = re.sub(r"<ref[^>]*?/>|<ref.*?</ref>", "", body, flags=re.S)
        body = re.sub(r"\{\{[^{}]*\}\}", "", body)
        body = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", body)
        body = re.sub(r"\s+", " ", re.sub(r"'{2,3}|<[^>]+>", "", body)).strip()
        out.append((title, len(body), body[:130]))
    return out

targets = [("pit", p) for p in pit] + [("bat", p) for p in bat]
names = {p["id"] + "|" + k: p["name"].replace(" ", "").replace("\u3000", "") for k, p in targets}
all_titles = sorted(set(names.values()))
pages = fetch_pages(all_titles)
for suf in (" (野球)", " (投手)", " (野球選手)"):
    miss = [t for t in all_titles if t not in pages]
    if not miss: break
    got = fetch_pages([t + suf for t in miss])
    for t in miss:
        if t + suf in got: pages[t] = got[t + suf]

stat = collections.Counter(); heads = collections.Counter(); ex = []; lens = []
seen = set()
for kind, p in targets:
    nm = names[p["id"] + "|" + kind]; pg = pages.get(nm)
    stat[kind + ":対象"] += 1
    if not pg: stat[kind + ":ページなし"] += 1; continue
    stat[kind + ":ページあり"] += 1
    secs = sections(pg["text"])
    tr = [s for s in secs if TRAIT.search(s[0])]
    if tr:
        best = max(tr, key=lambda s: s[1])
        stat[kind + ":特徴の節あり"] += 1
        if best[1] >= 150: stat[kind + ":特徴の節150字以上"] += 1
        if best[1] >= 400: stat[kind + ":特徴の節400字以上"] += 1
        if nm not in seen: lens.append(best[1])
        if len(ex) < 4 and best[1] >= 200 and nm not in seen: ex.append((nm, best[0], best[1], best[2]))
    if nm not in seen:
        for s in secs:
            if s[0] not in ("脚注", "注釈", "出典", "関連項目", "外部リンク", "参考文献"): heads[s[0]] += 1
    seen.add(nm)

print("\n##### 集計 (リクエスト %d)" % reqs)
for k, v in sorted(stat.items()): print(k, v)
lens.sort(); print("特徴の節の文字数 中央値:", lens[len(lens) // 2] if lens else None, " 件数:", len(lens))
print("見出しの上位:", heads.most_common(25))
for e in ex: print("例:", e)
