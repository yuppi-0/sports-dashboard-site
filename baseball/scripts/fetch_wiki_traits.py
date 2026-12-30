"""(取り込み版) NPB選手(手元の選手まとめの全投手・全野手)のWikipedia(ja)年度別成績表を、まとめて取得して手元データと照合する。
読み取り専用。50件ずつではなく20件ずつ、リクエスト間隔2秒。結果は wiki_hub_data.json(Wikipedia由来・CC BY-SA)に保存する。"""
import os, json, re, time, urllib.parse, urllib.request, collections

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

targets = [(("pit", "pitcher"), p) for p in pit] + [(("bat", "batter"), p) for p in bat]
titles = sorted({p["wp"]["t"] for _, p in targets if p.get("wp")})
print("対象ページ:", len(titles), flush=True)
pages = fetch_pages(titles)
res, stat = {}, collections.Counter()
for (k, kind), p in targets:
    wp = p.get("wp")
    if not wp: continue
    pg = pages.get(wp["t"])
    stat[kind + ":対象"] += 1
    if not pg: stat[kind + ":ページ取得失敗"] += 1; continue
    r = trait_text(pg["text"])
    if not r: stat[kind + ":特徴の文なし"] += 1; continue
    stat[kind + ":取り込み"] += 1
    res[f"{kind}|{p['id']}"] = {"t": pg["title"], "r": pg["revid"], "h": r[0], "x": r[1], "m": r[2]}
os.makedirs("baseball/wiki", exist_ok=True)
json.dump(res, open("baseball/wiki/wiki_traits.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("\n##### 集計 (リクエスト %d)" % reqs)
for k, v in sorted(stat.items()): print(k, v)
import random; random.seed(5)
for key in random.sample(sorted(res), 4): print("例:", key, res[key]["h"], res[key]["m"], res[key]["x"][:260].replace("\n", " / "))
print("平均文字数:", sum(len(v["x"]) for v in res.values()) // max(1, len(res)), " ファイルサイズ概算:", len(json.dumps(res, ensure_ascii=False)))
