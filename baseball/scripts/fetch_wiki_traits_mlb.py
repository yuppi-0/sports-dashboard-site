"""(取り込み版) NPB選手(手元の選手まとめの全投手・全野手)のWikipedia(ja)年度別成績表を、まとめて取得して手元データと照合する。
読み取り専用。50件ずつではなく20件ずつ、リクエスト間隔2秒。結果は wiki_hub_data.json(Wikipedia由来・CC BY-SA)に保存する。"""
import os, json, re, time, urllib.parse, urllib.request, collections

UA = "SportsDashboardResearch/0.1 (personal project; https://github.com/yuppi-0/sports-dashboard-site)"
API = "https://ja.wikipedia.org/w/api.php"
pit = json.load(open("docs/baseball/data/hub/mlb_pitcher.json"))["players"]
bat = json.load(open("docs/baseball/data/hub/mlb_batter.json"))["players"]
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

HEAD = re.compile(r"^(選手としての特徴|選手としての特徴・人物|プレースタイル|プレースタイル・人物|投球スタイル|打撃スタイル|投手としての特徴|打者としての特徴|特徴|選手像|プレースタイル・特徴|特徴・人物)$")
SKIP_SENT = re.compile(r"結婚|妻|夫人|離婚|不倫|子供|長男|長女|次男|次女|息子|娘|父|母|兄|弟|姉|妹|祖父|祖母|従兄|いとこ|家族|親族|趣味|好物|好きな|私生活|愛称|ニックネーム|逮捕|送検|事件|交際|恋人|彼女|飲酒|薬物|賭博|暴力|犯罪|訴訟|SNS|インスタ|Twitter|YouTube|ブログ|声優|俳優|タレント|出演|グルメ|愛車|ペット|登場曲|背番号|持病|不整脈|病気|疾患|病|がん|癌|診断|うつ|入院|入籍|誕生|第一子|第二子|報道|週刊|謝罪|炎上|批判|乗っ取り|被害|不祥事|処分|出場停止|スキャンダル|差別|暴言|ハラスメント|宗教|国籍|帰化|血液型|死去|亡く")
LIMIT = 520

def strip_markup(t):
    t = re.sub(r"<ref[^>]*?/>|<ref.*?</ref>", "", t, flags=re.S)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    for _ in range(6): t = re.sub(r"\{\{[^{}]*\}\}", "", t)
    t = re.sub(r"\{\|.*?\n\|\}", "", t, flags=re.S)
    t = re.sub(r"\[\[(?:ファイル|File|画像|Image):[^\]]*(?:\[\[[^\]]*\]\][^\]]*)*\]\]", "", t)
    t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", t)
    t = re.sub(r"'{2,5}|<[^>]+>", "", t)
    return t

def trait_text(wt):
    hs = [(m.start(), m.end(), len(m.group(1)), m.group(2).strip()) for m in re.finditer(r"^(={2,5})\s*(.+?)\s*\1\s*$", wt, re.M)]
    best = None
    for i, (a, b, lv, title) in enumerate(hs):
        if not HEAD.match(title): continue
        end = next((h[0] for h in hs[i + 1:] if h[2] <= lv), len(wt))
        sub = [(h, ) for h in hs[i + 1:] if h[0] < end]
        body = wt[b:end]
        # 小見出しは【】にして残す。「人物」「私生活」などの小見出しの下は除く
        parts, last, drop = [], 0, False
        for (s0, e0, l0, t0) in [h for h in hs[i + 1:] if h[0] < end]:
            parts.append((drop, body[last:s0 - b])); last = e0 - b; drop = bool(re.search(r"人物|私生活|家族|エピソード|趣味|交友", t0)); parts.append((None, t0))
        parts.append((drop, body[last:]))
        out, drop_now = [], False
        for flag, txt in parts:
            if flag is None:
                out.append(("H", txt)); continue
            out.append(("T", "" if flag else txt))
        sents, n = [], 0
        cur_head = None
        for kind, txt in out:
            if kind == "H": cur_head = txt; continue
            txt = strip_markup(txt)
            txt = "\n".join(l for l in txt.split("\n") if l.strip() and not l.lstrip().startswith(("|", "!", "*", ";", ":", "#", "=")))
            ss = [x.strip() + "。" for x in re.split(r"。", txt.replace("\n", " ")) if len(x.strip()) >= 6 and not SKIP_SENT.search(x)]
            if ss:
                if cur_head and len(hs) > 1: sents.append("【" + strip_markup(cur_head).strip() + "】")
                sents += ss
        text = ""; trunc = 0
        for s in sents:
            if s.startswith("【"):
                text += ("\n" if text else "") + s; continue
            if len(text) + len(s) > LIMIT and text.replace("\n", "").strip("【】") : trunc = 1; break
            text += s
        text = re.sub(r"【[^】]*】(?=\n|$)", "", text).strip()
        if len(text) >= 40 and (best is None or len(text) > len(best[1])): best = (title, text, trunc)
    return best


import unicodedata
API_EN = "https://en.wikipedia.org/w/api.php"
TEAMS = {"ARI": ["Diamondbacks"], "AZ": ["Diamondbacks"], "ATL": ["Braves"], "BAL": ["Orioles"], "BOS": ["Red Sox"], "CHC": ["Cubs"], "CWS": ["White Sox"], "CIN": ["Reds"], "CLE": ["Guardians", "Indians"], "COL": ["Rockies"], "DET": ["Tigers"], "HOU": ["Astros"], "KC": ["Royals"], "LAA": ["Angels"], "LAD": ["Dodgers"], "MIA": ["Marlins"], "MIL": ["Brewers"], "MIN": ["Twins"], "NYM": ["Mets"], "NYY": ["Yankees"], "OAK": ["Athletics"], "ATH": ["Athletics"], "PHI": ["Phillies"], "PIT": ["Pirates"], "SD": ["Padres"], "SEA": ["Mariners"], "SF": ["Giants"], "STL": ["Cardinals"], "TB": ["Rays"], "TEX": ["Rangers"], "TOR": ["Blue Jays"], "WSH": ["Nationals"], "WAS": ["Nationals"]}

def proper(n):
    n = re.sub(r"\s+", " ", n.strip())
    n = re.sub(r"(^|[\s\-'\u2019])([a-z\u00e0-\u00ff])", lambda m: m.group(1) + m.group(2).upper(), n)
    return re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), n)

def fetch_en(titles):
    out = {}
    titles = list(dict.fromkeys(titles))
    for i in range(0, len(titles), 20):
        chunk = titles[i:i + 20]
        q = urllib.parse.urlencode({"action": "query", "titles": "|".join(chunk), "prop": "revisions|langlinks", "rvprop": "ids|content", "rvslots": "main", "lllang": "ja", "lllimit": 500, "redirects": 1, "format": "json", "formatversion": 2})
        d = {}
        for t in range(4):
            global reqs
            reqs += 1
            try:
                with urllib.request.urlopen(urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q, headers={"User-Agent": UA}), timeout=60) as r: d = json.load(r); break
            except Exception as e: print("  通信エラー", repr(e)[:100], flush=True); time.sleep(15 * (t + 1))
        qq = d.get("query", {}); nm = {x["from"]: x["to"] for x in qq.get("normalized", [])}; rd = {x["from"]: x["to"] for x in qq.get("redirects", [])}
        pages = {p["title"]: p for p in qq.get("pages", [])}
        for t in chunk:
            u = nm.get(t, t); u = rd.get(u, u); p = pages.get(u)
            if p and not p.get("missing") and p.get("revisions"):
                out[t] = {"title": p["title"], "text": p["revisions"][0]["slots"]["main"]["content"], "ja": next((l["title"] for l in p.get("langlinks", []) if l["lang"] == "ja"), None)}
        time.sleep(2)
        if (i // 20) % 20 == 0: print(f"  英語版 {i + len(chunk)}/{len(titles)}", flush=True)
    return out

targets = [("pitcher", p) for p in pit] + [("batter", p) for p in bat]
cnt = collections.Counter((k, nk) for k, p in targets for nk in [p["name"].lower().strip()])
cand = {}
for kind, p in targets:
    if cnt[(kind, p["name"].lower().strip())] > 1: continue
    cand[(kind, p["id"])] = proper(p["name"])
en = fetch_en(sorted(set(cand.values())))
miss = {t for t in set(cand.values()) if t not in en}
def ok_page(e, p):
    head5 = e["text"][:6000]
    if not re.search(r"infobox baseball biography", head5, re.I): return False
    teams = {s["t"] for s in p["seasons"] if s.get("t")}
    kws = [k for t in teams for k in TEAMS.get(t, [])]
    return not kws or any(k in head5 for k in kws)
for suf in (" (baseball)", " (pitcher)"):
    again = sorted({t for (kind, pid), t in cand.items() if (t not in en or not en[t]["text"][:6000].lower().count("infobox baseball")) and t + suf not in en})
    if again: en.update(fetch_en([t + suf for t in again]))
stat = collections.Counter(); ja_t = {}
pl = {(k, p["id"]): p for k, p in targets}
for key, t in cand.items():
    p = pl[key]; stat[key[0] + ":対象"] += 1
    e = next((en[x] for x in (t, t + " (baseball)", t + " (pitcher)") if x in en and ok_page(en[x], p)), None)
    if not e: stat[key[0] + ":英語版ページ確認できず"] += 1; continue
    stat[key[0] + ":英語版ページ確認"] += 1
    if not e["ja"]: stat[key[0] + ":日本語版なし"] += 1; continue
    stat[key[0] + ":日本語版あり"] += 1; ja_t[key] = e["ja"]
pages = fetch_pages(sorted(set(ja_t.values())))
res = {}
for key, jt in ja_t.items():
    pg = pages.get(jt)
    if not pg: stat[key[0] + ":日本語版取得失敗"] += 1; continue
    r = trait_text(pg["text"])
    if not r: stat[key[0] + ":特徴の文なし"] += 1; continue
    stat[key[0] + ":取り込み"] += 1
    res[f"{key[0]}|{key[1]}"] = {"t": pg["title"], "r": pg["revid"], "h": r[0], "x": r[1], "m": r[2]}
os.makedirs("baseball/wiki", exist_ok=True)
json.dump(res, open("baseball/wiki/wiki_traits_mlb.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("\n##### 集計 (リクエスト %d)" % reqs)
for k, v in sorted(stat.items()): print(k, v)
import random; random.seed(2)
for key in random.sample(sorted(res), min(4, len(res))): print("例:", key, pl[tuple(key.split("|"))]["name"], "→", res[key]["t"], res[key]["x"][:140].replace("\n", " / "))
