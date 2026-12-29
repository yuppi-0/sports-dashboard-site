"""Wikipedia(ja)の「年度別投手成績」表を読み取り、手元の選手まとめデータと照合する(読み取り専用・少数・間隔あり)。"""
import json, random, re, sys, time, urllib.parse, urllib.request

UA = "SportsDashboardResearch/0.1 (personal project; https://github.com/yuppi-0/sports-dashboard-site)"
LOCAL = json.load(open("docs/baseball/data/hub/npb_pitcher.json"))["players"]
byname = {p["name"].replace(" ", ""): p for p in LOCAL}
NAMED = ["今永昇太", "山本由伸", "佐々木朗希", "大谷翔平", "菅野智之"]
rnd = random.Random(7)
pool = [p["name"].replace(" ", "") for p in LOCAL if "." not in p["name"] and len(p["seasons"]) >= 3 and p["seasons"][-1]["y"] < 2026]
RANDOM = rnd.sample(pool, 9)
reqs = 0

def fetch(title):
    global reqs
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "wikitext", "format": "json", "formatversion": 2, "redirects": 1})
    for t in range(3):
        reqs += 1
        try:
            with urllib.request.urlopen(urllib.request.Request("https://ja.wikipedia.org/w/api.php?" + q, headers={"User-Agent": UA}), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            print("   通信エラー", repr(e)[:120]); time.sleep(10)
    return {"error": {"code": "fetch-failed"}}

def clean(s):
    s = re.sub(r"<ref.*?(</ref>|/>)", "", s, flags=re.S)
    s = re.sub(r"'''|''", "", s)
    s = re.sub(r"\{\{(?:npby|By2|By)\|(\d{4})[^}]*\}\}", r"\1", s)
    return s

def section_table(wt):
    m = re.search(r"^=+\s*年度別投手成績\s*=+\s*$", wt, re.M)
    if not m: return None
    rest = wt[m.end():]
    nxt = re.search(r"^=+[^=].*?=+\s*$", rest, re.M)
    rest = rest[:nxt.start()] if nxt else rest
    t = re.search(r"\{\|.*?\n\|\}", rest, re.S)
    return t.group(0) if t else None

def parse_rows(tbl):
    rows = []
    for r in re.split(r"\n\|-[^\n]*", tbl)[1:]:
        r = clean(r)
        ym = re.search(r"(?<!\d)(20[0-2]\d)(?!\d)", r)
        if not ym: continue
        nums = re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])", r.replace("||", " | "))
        rows.append((int(ym.group(1)), nums, r))
    return rows

def ip_forms(ip):
    w, f = divmod(round(ip * 3), 3)
    return {f"{ip:.1f}", f"{w}.{f}", f"{w}" if f == 0 else "", f"{w}+{f}/3", f"{w} {f}/3"}

summary = []
for n in NAMED + RANDOM:
    print("=" * 40, n)
    loc = byname.get(n)
    d = None
    for title in [n, n + " (投手)", n + " (野球)"]:
        d = fetch(title); time.sleep(5)
        if "error" not in d: break
    if "error" in d:
        print("ページ取得不可:", d["error"].get("code")); summary.append((n, "ページなし", 0, 0)); continue
    wt = d["parse"]["wikitext"]
    tbl = section_table(wt)
    print("ページ:", d["parse"]["title"], "/ 年度別投手成績の表:", "あり" if tbl else "なし")
    if not tbl:
        summary.append((n, "表なし", 0, 0)); continue
    rows = parse_rows(tbl)
    print("  読み取れた行:", len(rows), "/ 先頭行(整形後):", re.sub(r"\s+", " ", rows[0][2])[:260] if rows else "-")
    ok_era = ok_ip = tot = 0; ng = []
    for s in loc["seasons"]:
        tot += 1
        cands = [r for r in rows if r[0] == s["y"]]
        era = f"{s['era']:.2f}"
        e = any(era in r[1] for r in cands)
        i = any(ip_forms(s["ip"]) & set(r[1]) or any(f in r[2] for f in ip_forms(s["ip"]) if f) for r in cands)
        ok_era += e; ok_ip += i
        if not (e and i): ng.append((s["y"], s["t"], s["ip"], s["era"], "行なし" if not cands else ("ERA×" if not e else "") + ("IP×" if not i else "")))
    print(f"  照合(手元{tot}年度): 防御率一致 {ok_era} / 投球回一致 {ok_ip}")
    for x in ng[:4]: print("   不一致:", x)
    summary.append((n, "表あり", tot, min(ok_era, ok_ip)))

print("\n##### まとめ(リクエスト数 %d)" % reqs)
for s in summary: print(s)
