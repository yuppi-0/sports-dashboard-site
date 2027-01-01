"""カレンダーに付ける動画を選ぶ。材料は、公式YouTubeチャンネルの2026年の投稿一覧 baseball/yt_uploads_2026.json.gz
(チャンネル名 → [[動画ID, 題名, 公開日], ...])。build_calendar.py から使う。"""
import ast, datetime as dt, gzip, json, os, re, unicodedata, urllib.parse, urllib.request

UP, SHAPE = "baseball/yt_uploads_2026.json.gz", "baseball/video_shape.json"
PAC_TV, CL_TV, NPB_OFF, MLB_OFF, MLB_JP = "パ・リーグ公式(PacificLeagueTV)", "セ・リーグ公式(CentralLeagueTV)", "NPB公式(日本野球機構)", "MLB公式", "MLB Japan公式"
TEAM_CH = {"DeNA": "横浜DeNAベイスターズ公式", "阪神": "阪神タイガース公式", "ヤクルト": "東京ヤクルトスワローズ公式", "巨人": "読売ジャイアンツ公式", "中日": "中日ドラゴンズ公式",
           "ソフトバンク": "福岡ソフトバンクホークス公式", "日本ハム": "北海道日本ハムファイターズ公式", "オリックス": "オリックス・バファローズ公式(BsTV)",
           "楽天": "東北楽天ゴールデンイーグルス公式", "西武": "埼玉西武ライオンズ公式", "ロッテ": "千葉ロッテマリーンズ公式"}
PACIFIC = ("ソフトバンク", "日本ハム", "オリックス", "楽天", "西武", "ロッテ")
ALIAS = {"巨人": ("巨人", "読売"), "ヤクルト": ("ヤクルト",), "DeNA": ("DeNA",), "阪神": ("阪神",), "中日": ("中日",), "広島": ("広島", "カープ"),
         "ソフトバンク": ("ソフトバンク",), "日本ハム": ("日本ハム",), "ロッテ": ("ロッテ",), "楽天": ("楽天",), "西武": ("西武",), "オリックス": ("オリックス",)}
MLB_EN = {"アスレチックス": "Athletics", "ブレーブス": "Braves", "Dバックス": "D-backs", "オリオールズ": "Orioles", "レッドソックス": "Red Sox", "カブス": "Cubs", "レッズ": "Reds",
          "ガーディアンズ": "Guardians", "ロッキーズ": "Rockies", "ホワイトソックス": "White Sox", "タイガース": "Tigers", "アストロズ": "Astros", "ロイヤルズ": "Royals", "エンゼルス": "Angels",
          "ドジャース": "Dodgers", "マーリンズ": "Marlins", "ブルワーズ": "Brewers", "ツインズ": "Twins", "メッツ": "Mets", "ヤンキース": "Yankees", "フィリーズ": "Phillies",
          "パイレーツ": "Pirates", "パドレス": "Padres", "マリナーズ": "Mariners", "ジャイアンツ": "Giants", "カージナルス": "Cardinals", "レイズ": "Rays", "レンジャーズ": "Rangers",
          "ブルージェイズ": "Blue Jays", "ナショナルズ": "Nationals"}
NOT_GAME = re.compile("ファーム|2軍|二軍|フェニックス|オープン戦|キャンプ|練習試合|ウエスタン|イースタン")
NOT_PLAY = re.compile(r"interview|インタビュー|会見|入団|自主トレ|キャンプ|舞台裏|企画|クイズ|誕生日|引退|セレモニー|メッセージ|ファンサ|サイン会|プレゼント|グッズ|練習|移籍|契約|更改|ドラフト|表彰|イベント|トーク|密着|#shorts", re.I)

nk = lambda s: re.sub(r"[\s　.．・]", "", unicodedata.normalize("NFKC", "".join(c for c in unicodedata.normalize("NFKD", s or "") if not "\u0300" <= c <= "\u036f"))).lower()
DATE = (re.compile(r"2026\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"), re.compile(r"2026[./／](\d{1,2})[./／](\d{1,2})"), re.compile(r"[(（](\d{1,2})/(\d{1,2})/(?:20)?26[)）]"))

MONTHS = "January February March April May June July August September October November December".split()
def title_date(t):
    m = re.search(r"\((%s) (\d{1,2})\)" % "|".join(MONTHS), t)
    if m: return f"2026-{MONTHS.index(m[1]) + 1:02d}-{int(m[2]):02d}"
    for p in DATE:
        m = p.search(unicodedata.normalize("NFKC", t))
        if m: return f"2026-{int(m[1]):02d}-{int(m[2]):02d}"
    return None

class Videos:
    def __init__(self):
        raw = json.load(gzip.open(UP, "rt", encoding="utf-8")) if os.path.exists(UP) else {}
        self.shape = json.load(open(SHAPE)) if os.path.exists(SHAPE) else {}
        self.by_date, self.by_pub = {}, {}
        for ch, vs in raw.items():
            for v, t, p in vs:
                d = title_date(t)
                if d: self.by_date.setdefault((ch, d), []).append((v, t))
                self.by_pub.setdefault((ch, p), []).append((v, t, nk(t)))

    def ok(self, v): return self.shape.get(v) != 1      # 縦型(ショート)は使わない

    def game(self, npb, d, home, away, post):
        """その日の、その対戦のハイライト。(動画ID, 題名) か None"""
        if npb:
            for ch in [PAC_TV, CL_TV] + [TEAM_CH[t] for t in (home, away) if t in TEAM_CH and t not in PACIFIC] + [NPB_OFF] + [TEAM_CH[t] for t in (home, away) if t in PACIFIC]:
                for v, t in self.by_date.get((ch, d), []):
                    if "ハイライト" in t and not NOT_GAME.search(t) and all(any(a in t for a in ALIAS[x]) for x in (home, away)) and self.ok(v): return v, t
            if post:      # 日本シリーズは題名にチーム名がないので、公開日で合わせる
                for k in (0, 1):
                    p = (dt.date.fromisoformat(d) + dt.timedelta(days=k)).isoformat()
                    for v, t, _ in self.by_pub.get((NPB_OFF, p), []):
                        if "ゲームハイライト" in t and "日本シリーズ" in t and (home in PACIFIC) != (away in PACIFIC) and self.ok(v): return v, t
            return None
        for v, t in self.by_date.get((MLB_JP, d), []):
            n = t.split("｜")[-1]
            if "ハイライト" in n and all(x in n or (x == "Dバックス" and "ダイヤモンドバックス" in n) for x in (home, away)) and self.ok(v): return v, t
        for v, t in self.by_date.get((MLB_OFF, d), []):
            if "Highlights" in t and " vs" in t and all(MLB_EN.get(x, "?").upper() in t.upper().split("HIGHLIGHTS")[0] for x in (home, away)) and self.ok(v): return v, t
        return None

    def player(self, npb, d, name, team, en, used, extra=False):
        """活躍選手本人の動画(当日から2日後まで)。extra=True はパ球団のチャンネルを見る"""
        full = nk(name); sur = nk(re.split(r"[\s　]+", name.strip())[0]) if npb else nk(name.split("・")[-1])
        if npb:
            chans = [TEAM_CH.get(team)] if extra else [PAC_TV, CL_TV, NPB_OFF] + ([TEAM_CH.get(team)] if team not in PACIFIC else [])
        else: chans = [MLB_JP, MLB_OFF]
        for k in range(3):
            p = (dt.date.fromisoformat(d) + dt.timedelta(days=k)).isoformat()
            for ch in chans:
                for v, t, n in self.by_pub.get((ch, p), []):
                    if v in used or NOT_PLAY.search(t) or NOT_GAME.search(t) or not self.ok(v): continue
                    td = title_date(t)
                    if td and td != d: continue
                    if npb: hit = full in n or (len(sur) >= 2 and any(sur + w in n for w in ("投手", "選手", "『")) and any(a in t for a in ALIAS.get(team, ())))
                    elif ch == MLB_JP: hit = full in n or (len(sur) >= 3 and sur in n and any(x in t for x in (team,)))
                    else: hit = bool(en) and nk(en) in n
                    if hit: return v, t
        return None

    def check_shapes(self, ids):
        """まだ調べていない動画の縦横を YouTube Data API で調べる(キーは環境側が付ける)"""
        need = [v for v in ids if v not in self.shape]
        for i in range(0, len(need), 50):
            u = "https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode({"part": "player", "maxHeight": 360, "id": ",".join(need[i:i + 50])})
            try:
                with urllib.request.urlopen(u, timeout=40) as r: d = json.load(r)
            except Exception as e:
                print("  API失敗", repr(e)[:80]); continue
            for it in d.get("items", []):
                x = it.get("player", {}); w, h = int(x.get("embedWidth", 0)), int(x.get("embedHeight", 0))
                if w and h: self.shape[it["id"]] = 1 if h > w else 0
        if need: json.dump(self.shape, open(SHAPE, "w"), separators=(",", ":"))
        return len(need)
