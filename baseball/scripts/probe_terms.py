"""各サイトの利用規約ページを取得し、転載・二次利用・商用などに関する文だけを抜き出す読み取り専用スクリプト(少数・間隔あり)。"""
import re, sys, time, urllib.request, urllib.parse, html

UA = "SportsDashboardResearch/0.1 (personal project; https://github.com/yuppi-0/sports-dashboard-site)"
KW = re.compile(r"転載|二次利用|商用|営利|複製|改変|引用|無断|許諾|承諾|禁止|個人|私的|再配布|データベース|スクレイピング|自動|ロボット|クローラ|サムネイル|埋め込み|リンク|"
                r"commercial|redistribut|reproduc|prohibit|non-commercial|noncommercial|personal use|scrap|crawl|automat|thumbnail|embed|attribution|share ?alike|ShareAlike|public domain|license", re.I)
SEEDS = {
 "NPB公式": ["https://npb.jp/", "https://npb.jp/policy/", "https://npb.jp/terms/", "https://npb.jp/copyright/"],
 "Yahoo!プロ野球": ["https://baseball.yahoo.co.jp/npb/", "https://policies.yahoo.co.jp/agreement/", "https://baseball.yahoo.co.jp/info/rule/"],
 "MLB": ["https://www.mlb.com/official-information/terms-of-use", "http://gdx.mlb.com/components/copyright.txt", "https://baseballsavant.mlb.com/"],
 "npbbasement": ["https://npbbasement.com/"],
 "Wikipedia(ja)": ["https://ja.wikipedia.org/wiki/Wikipedia:ウィキペディアを二次利用する", "https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use"],
 "YouTube": ["https://developers.google.com/youtube/terms/api-services-terms-of-service", "https://www.youtube.com/static?template=terms"],
 "Retrosheet": ["https://www.retrosheet.org/notice.txt"],
 "Lahman": ["https://sabr.org/lahman-database/"],
}
ANCH = re.compile(r"規約|ポリシー|著作権|ご利用|利用条件|免責|terms|policy|copyright|legal", re.I)

def get(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja,en;q=0.8"})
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
        if u in urls[:1] and site in ("NPB公式", "Yahoo!プロ野球", "npbbasement", "MLB") and "<a" in body:
            for m in re.finditer(r'(?is)<a [^>]*href="([^"#]+)"[^>]*>(.*?)</a>', body):
                label = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                if ANCH.search(label) or ANCH.search(m.group(1)):
                    link = urllib.parse.urljoin(u, html.unescape(m.group(1)))
                    if link not in done and link not in todo and urllib.parse.urlparse(link).netloc == urllib.parse.urlparse(u).netloc:
                        print("   リンク発見:", label[:30], link[:120]); todo.append(link)
        if body.lstrip().startswith("<") or "<html" in body[:500].lower(): t = text(body)
        else: t = body
        for s in sentences(t): print("   ・" + s)
