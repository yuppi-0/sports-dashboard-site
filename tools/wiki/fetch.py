"""Wikipedia(日本語版)の各選手ページから、基本情報欄と登場曲だけを取り出す。GitHub Actions 上で実行する。"""
import json, re, time, urllib.parse, urllib.request

UA = {"User-Agent": "sports-dashboard-research/1.0 (batch, low rate)"}

def api(host, **q):
    q.update(format="json", formatversion="2", maxlag="5")
    for i in range(8):
        try:
            data = urllib.parse.urlencode(q).encode()
            with urllib.request.urlopen(urllib.request.Request(f"https://{host}/w/api.php", data=data, headers=UA), timeout=60) as r:
                j = json.load(r)
            if "error" not in j:
                time.sleep(1.5); return j
            print("api error", j["error"].get("code"))
        except Exception as e:
            print("retry", e)
        time.sleep(10 * (i + 1))
    return {}

def pages(host, titles, **q):
    """title → page。正規化と転送をたどって、頼んだ名前で引けるようにする"""
    out = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]; cont = {}; got = {}; alias = {}
        while True:
            j = api(host, action="query", titles="|".join(chunk), redirects="1", **q, **cont)
            qq = j.get("query", {})
            for key in ("normalized", "redirects"):
                for x in qq.get(key, []): alias[x["from"]] = x["to"]
            for p in qq.get("pages", []):
                got.setdefault(p["title"], {}).update(p)
            cont = j.get("continue") or {}
            if not cont: break
        for t in chunk:
            u = t
            for _ in range(3): u = alias.get(u, u)
            if u in got and not got[u].get("missing"): out[t] = got[u]
        print(host, i + len(chunk), "/", len(titles), "found", len(out))
    return out

def clean(v):
    v = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", v, flags=re.S)
    v = re.sub(r"\{\{(?:生年月日と年齢|生年月日|birth date and age|Birth date and age)\|(\d{4})\|(\d+)\|(\d+)[^}]*\}\}", r"\1年\2月\3日", v)
    v = re.sub(r"\{\{(?:flagicon|Flagicon|flag|JPN|USA)[^}]*\}\}", "", v)
    v = re.sub(r"\[\[(?:File|ファイル|画像):[^\]]*\]\]", "", v)
    v = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", v)
    v = re.sub(r"\{\{(?:和暦|仮リンク|ill2?|lang)\|([^}|]*)[^}]*\}\}", r"\1", v)
    for _ in range(3): v = re.sub(r"\{\{[^{}]*\}\}", "", v)
    v = re.sub(r"<br\s*/?>", "\n", v); v = re.sub(r"<[^>]+>|'''?", "", v)
    return re.sub(r"[ \t　]+", " ", v).strip()

def infobox(text):
    m = re.search(r"\{\{\s*(?:Infobox[ _]|基礎情報|格闘家|野球選手|メジャーリーガー)[^\n|]*", text, re.I)
    if not m: return None, {}
    depth, i = 0, m.start()
    while i < len(text):
        if text.startswith("{{", i): depth += 1; i += 2
        elif text.startswith("}}", i):
            depth -= 1; i += 2
            if not depth: break
        else: i += 1
    body = text[m.end():i - 2]
    params, cur, d = [], "", 0
    j = 0
    while j < len(body):
        two = body[j:j + 2]
        if two in ("{{", "[["): d += 1; cur += two; j += 2; continue
        if two in ("}}", "]]"): d -= 1; cur += two; j += 2; continue
        if body[j] == "|" and d == 0: params.append(cur); cur = ""
        else: cur += body[j]
        j += 1
    params.append(cur)
    out = {}
    for p in params:
        if "=" in p:
            k, v = p.split("=", 1); v = clean(v)
            if v: out[k.strip()] = v[:600]
    return m.group(0)[2:].strip(), out

def songs(text):
    m = re.search(r"\n(={2,4})\s*(?:登場曲|入場曲|使用曲)[^=\n]*\1[^\n]*\n(.*?)(?=\n={2,4}[^=]|\Z)", text, re.S)
    if not m: return []
    return [clean(x.lstrip("*#:; "))[:120] for x in m.group(2).split("\n") if x.startswith("*")][:12]

def parse(page):
    try: text = page["revisions"][0]["slots"]["main"]["content"]
    except (KeyError, IndexError): return None
    kind, box = infobox(text)
    return {"title": page["title"], "kind": kind, "box": box, "songs": songs(text),
            "baseball": bool(re.search(r"Category:.*(?:野球選手|の選手)|プロ野球", text)), "fight": bool(re.search(r"総合格闘|キックボクサー|格闘家|プロレス|ボクサー|柔道", text))}

def main():
    T = json.load(open("tools/wiki/targets.json", encoding="utf-8"))
    en = [v["en"] for v in T["mlb"].values() if not v["ja"]]
    links = pages("en.wikipedia.org", en, prop="langlinks", lllang="ja", lllimit="500")
    for v in T["mlb"].values():
        ll = links.get(v["en"], {}).get("langlinks")
        if not v["ja"] and ll: v["ja"] = ll[0]["title"]
    want = {"npb": T["npb"], "rizin": T["rizin"], "mlb": {k: v["ja"] for k, v in T["mlb"].items() if v["ja"]}}
    titles = sorted({t for m in want.values() for t in m.values()})
    got = pages("ja.wikipedia.org", titles, prop="revisions", rvprop="content", rvslots="main")
    out = {}
    for lg, m in want.items():
        out[lg] = {}
        for i, t in m.items():
            d = parse(got[t]) if t in got else None
            if d: out[lg][i] = d
        print(lg, len(out[lg]), "/", len(m))
    json.dump(out, open("tools/wiki/basic.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__": main()
