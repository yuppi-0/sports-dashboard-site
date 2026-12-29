"""Wikipedia(ja)の選手ページに年度別成績の表があるかを調べる読み取り専用スクリプト(少数・間隔あり)。"""
import json, re, sys, time, urllib.parse, urllib.request

UA = "SportsDashboardResearch/0.1 (personal project; https://github.com/yuppi-0/sports-dashboard-site)"
NAMES = sys.argv[1:] or ["山本由伸", "佐々木朗希", "村上宗隆", "柳田悠岐", "今永昇太", "大谷翔平"]

def wikitext(title):
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "wikitext", "format": "json", "formatversion": 2, "redirects": 1})
    req = urllib.request.Request("https://ja.wikipedia.org/w/api.php?" + q, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

for n in NAMES:
    print("=" * 50, n)
    try:
        d = wikitext(n)
    except Exception as e:
        print("取得失敗:", repr(e)[:200]); time.sleep(5); continue
    if "error" in d:
        print("ページなし/エラー:", d["error"].get("code")); time.sleep(5); continue
    wt = d["parse"]["wikitext"]
    print("ページ:", d["parse"]["title"], "/ 文字数:", len(wt))
    heads = re.findall(r"^=+\s*(.*?)\s*=+\s*$", wt, re.M)
    print("見出し(成績関連):", [h for h in heads if re.search("成績|記録|タイトル|表彰", h)])
    tables = re.findall(r"\{\|.*?\n\|\}", wt, re.S)
    print("表の数:", len(tables))
    for t in tables:
        if re.search(r"年度|防御率|打率", t):
            rows = [r for r in t.split("\n|-") if r.strip()]
            print("  成績表らしきもの: 行数", len(rows))
            for r in rows[:4]:
                print("   ", re.sub(r"\s+", " ", r)[:200])
            break
    time.sleep(5)
