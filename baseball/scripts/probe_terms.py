"""各サイトの利用規約ページを取得し、転載・二次利用・商用などに関する文だけを抜き出す読み取り専用スクリプト(少数・間隔あり)。"""
import re, sys, time, urllib.request, urllib.parse, html

UA = "SportsDashboardResearch/0.1 (personal project; https://github.com/yuppi-0/sports-dashboard-site)"
KW = re.compile(r"転載|二次利用|商用|営利|複製|改変|引用|無断|許諾|承諾|禁止|個人|私的|再配布|データベース|スクレイピング|自動|ロボット|クローラ|サムネイル|埋め込み|リンク|"
                r"commercial|redistribut|reproduc|prohibit|non-commercial|noncommercial|personal use|scrap|crawl|automat|thumbnail|embed|attribution|share ?alike|ShareAlike|public domain|license", re.I)
SEEDS = {
 "Yahoo系": ["https://policies.yahoo.co.jp/agreement/", "https://about.yahoo.co.jp/docs/info/terms/", "https://baseball.yahoo.co.jp/npb/schedule/"],
 "ja版Wikipedia 二次利用": ["https://ja.wikipedia.org/wiki/Wikipedia:ウィキペディアを二次利用する", "https://ja.wikipedia.org/wiki/Wikipedia:著作権"],
 "npbbasement": ["https://npbbasement.com/"],
 "Lahman": ["https://sabr.org/lahman-database/"],
 "Retrosheet": ["https://www.retrosheet.org/notice.txt"],
 "NPB公式 トップ": ["https://npb.jp/"],
}
FULL = {"https://npbbasement.com/", "https://www.retrosheet.org/notice.txt"}
ANCH = re.compile(r"規約|ポリシー|著作権|ご利用|利用条件|免責|terms|policy|copyright|legal", re.I)

def get(url):
    try:
        req = urllib.request.Request(urllib.parse.quote(url, safe=":/?=&%#"), headers={"User-Agent": UA, "Accept-Language": "ja,en;q=0.8"})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read(1_500_000); ct = r.headers.get_content_charset() or "utf-8"
            return r.status, raw.decode(ct, "replace")
    except Exception as e:
        return getattr(e, "code", 0), repr(e)[:120]

def text(h):
    h = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", h)
    h = re.sub(r"(?s)<[^>]+>", "\n", h)
    return re.sub(r"[ \t\u3000]+", " ", html.unescape(h))

def sentences(t, limit=16):
    out, seen = [], set()
    for s in re.split(r"[。\n]|(?<=[.!?])\s+", t):
        s = s.strip()
        if 12 <= len(s) <= 400 and KW.search(s) and s not in seen:
            seen.add(s); out.append(s[:230])
        if len(out) >= limit: break
    return out

for site, urls in SEEDS.items():
    print("\n" + "#" * 8, site, flush=True)
    todo, done = list(urls), set()
    while todo and len(done) < 6:
        u = todo.pop(0)
        if u in done: continue
        done.add(u); time.sleep(2)
        st, body = get(u)
        print(f"--- {u}  [{st}]  {len(body)}文字", flush=True)
        if st != 200: continue
        if u in urls[:1] and site in ("npbbasement",) and "<a" in body:
            for m in re.finditer(r'(?is)<a [^>]*href="([^"#]+)"[^>]*>(.*?)</a>', body):
                label = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                if ANCH.search(label) or ANCH.search(m.group(1)):
                    link = urllib.parse.urljoin(u, html.unescape(m.group(1)))
                    if link not in done and link not in todo and urllib.parse.urlparse(link).netloc == urllib.parse.urlparse(u).netloc:
                        print("   リンク発見:", label[:30], link[:120]); todo.append(link)
        if body.lstrip().startswith("<") or "<html" in body[:500].lower(): t = text(body)
        else: t = body
        if u in FULL: print("   [全文]", re.sub(r"\s+", " ", t)[:1800])
        if "lahman" in u: [print("   ・" + x[:200]) for x in re.findall(r"[^。.\n]{0,100}(?:Creative Commons|CC BY|CC-BY|licen[sc]e)[^。.\n]{0,120}", t, re.I)[:8]]
        if "npb.jp" in u: [print("   ・" + re.sub(r"\s+", " ", x)) for x in re.findall(r"[^\n]{0,80}二次利用[^\n]{0,160}", t)[:3]]
        for s in sentences(t): print("   ・" + s)
