#!/usr/bin/env python3
"""公式YouTubeチャンネル(リーグ・クラブ・DAZN Japan・U-NEXT フットボール・WOWOW)の投稿一覧を YouTube Data API v3 で取り、
タイトルに選手名があるプレー動画(横向きだけ)と、その選手が得点・アシスト(GKは5セーブ以上)した今季の試合のハイライトを
soccer/hub/videos.json に書く。1本は [id, 題名, チャンネル, 日付, その試合での活躍]。検索APIは使わない(投稿一覧は50本で1ユニット)。
APIキーは実行環境(プロキシ)が付けるので、スクリプトには書かない。
使い方: python soccer/scripts/collect_videos.py [--cache 取得した一覧の保存先]  のあと python soccer/scripts/build_player_hub.py
"""
import datetime as dt, glob, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = "https://www.googleapis.com/youtube/v3/"
PER_PLAYER = 8
CHANNELS = "DAZNJapan jleaguechannel JLEAGUEinternational unext_football wowowsoccer premierleague LaLiga bundesliga seriea Ligue1 mancity LiverpoolFC arsenal manutd chelseafc TottenhamHotspur realmadrid FCBarcelona atleticodemadrid FCBayern bvb PSG inter juventus acmilan sscnapoli OfficialBHAFC OfficialCPFC LeedsUnited RealSociedadTV Eintracht Mainz05 SCFreiburg AVFCOfficial ASMonaco NUFC".split()
# 姓や愛称だけで題名に出る注目選手(ほかの選手は氏名がそろった題名だけ)
ALIAS = {"Erling Haaland": ["haaland"], "Mohamed Salah": ["salah"], "Bukayo Saka": ["saka"], "Lamine Yamal": ["yamal"], "Kylian Mbappé": ["mbappe"], "Vinícius Júnior": ["vinicius", "vini jr"],
         "Jude Bellingham": ["bellingham"], "Pedri": ["pedri"], "Raphinha": ["raphinha"], "Robert Lewandowski": ["lewandowski", "lewy"], "Harry Kane": ["kane"], "Michael Olise": ["olise"],
         "Ousmane Dembélé": ["dembele"], "Khvicha Kvaratskhelia": ["kvaratskhelia", "kvara"], "Achraf Hakimi": ["hakimi"], "Florian Wirtz": ["wirtz"], "Martin Ødegaard": ["odegaard"],
         "Virgil van Dijk": ["van dijk"], "Bruno Fernandes": ["bruno fernandes"], "Cole Palmer": ["cole palmer", "palmer"], "Alexander Isak": ["isak"], "Jamal Musiala": ["musiala"],
         "Joshua Kimmich": ["kimmich"], "Lautaro Martínez": ["lautaro"], "Kenan Yildiz": ["yildiz"], "Scott McTominay": ["mctominay"], "Gianluigi Donnarumma": ["donnarumma"],
         "Thibaut Courtois": ["courtois"], "Federico Valverde": ["valverde"], "Rayan Cherki": ["cherki"], "Julián Álvarez": ["julian alvarez"],
         "Kaoru Mitoma": ["mitoma"], "Takefusa Kubo": ["kubo", "take kubo"], "Wataru Endo": ["wataru endo"]}


# プレーの動画だけを残す: 題名にプレーを表す言葉があり、企画・取材・移籍などの言葉がないもの
PLAY = re.compile(r"\b(goals?|golazos?|goles?|gol|assists?|asistencias?|highlights?|resumen|saves?|paradas?|parate|tackles?|dribbl\w*|nutmegs?|free[- ]?kicks?|hat[- ]?tricks?|brace|"
                  r"winner|equali[sz]er|volley|header|screamer|scores?|scored|scoring|strikes?|finish(?:es)?|worldie|stunner|rocket|bicycle kick|overhead|solo|chip|curler|every touch|all touches|best moments|"
                  r"masterclass)\b|ゴール|アシスト|ハイライト|セーブ|ドリブル|得点|弾|決勝点|同点|先制|ハットトリック|プレー集|全タッチ|活躍", re.I)
NOT_PLAY = re.compile(r"interview|press conference|presser|training|train\b|session|quiz|challenge|guess|questions?|answers?|asks?\b|q&a|reacts?\b|reaction|unboxing|vlog|behind the scenes|tunnel cam|unlocked|"
                      r"my journey|day (?:in|with)|un d[ií]a|welcome|signs?\b|signing|transfer|announce\w*|arriv\w+|presentation|medical|farewell|ciao|goodbye|contract|renew\w*|birthday|podcast|documentary|"
                      r"kit\b|shirt|merch|fan(?:s)? meet|awards? (?:night|ceremony)|fifa|ea sports fc|fc ?2\d\b|efootball|power level|two touch|crossbar|this or that|rank(?:ing)?\b|tier list|emoji|"
                      r"routine|ritual|celebrat\w*|walk(?:s|ing)?[- ]?out|warm(?:ing)?[- ]?up|mindset|aura|funny|meme|dance|haircut|outfit|mic'?d|when you|pov\b|finish the sentence|"
                      r"awards?\b|player of the|potm\b|ballon|trophy|interacts?|meets\b|message|chess|young fans|"
                      r"preview|build[- ]?up|pre[- ]?match|post[- ]?match|reflects?|speaks?\b|talks?\b|says|explains|celebrat\w+ (?:with|across)|trailer|"
                      r"インタビュー|会見|クイズ|ゲーム|企画|質問|練習|移籍|加入|就任|誕生日|密着|舞台裏|コメント|語る|トーク|プレビュー|ルーティン|セレブレーション|ゴールパフォ|受賞|今夜対決|直前|見どころ|DAZN TIMES|やべっち|FOOTBALL BUDDY", re.I)


def is_play(title):
    return bool(PLAY.search(title)) and not NOT_PLAY.search(title)


def norm(s):
    s = unicodedata.normalize("NFKD", s.replace("ø", "o").replace("Ø", "O").replace("ı", "i"))
    return re.sub(r"\s+", " ", "".join(c for c in s if not "\u0300" <= c <= "\u036f")).lower()


def api(path, **q):
    for t in range(3):
        try:
            with urllib.request.urlopen(API + path + "?" + urllib.parse.urlencode(q), timeout=40) as r:
                return json.load(r)
        except Exception as e:
            code = getattr(e, "code", None)
            if code in (403, 404):
                print("  失敗", path, code); return {}
            time.sleep(3 * (t + 1))
    return {}


# 試合ハイライトの題名に出る、クラブの別の呼び方
SHORT = {"G大阪": "ガンバ", "C大阪": "セレッソ", "川崎F": "川崎|フロンターレ", "横浜FM": "横浜F・マリノス|横浜FM|マリノス", "東京V": "ヴェルディ", "浦和": "レッズ", "鹿島": "アントラーズ", "神戸": "ヴィッセル", "広島": "サンフレッチェ",
         "マンチェスター・C": "マンC|マンチェスターC|マンチェスター・シティ|Man City", "マンチェスター・U": "マンU|マンチェスターU|マンチェスター・ユナイテッド|Man United|Man Utd", "レアル・ソシエダ": "ソシエダ",
         "アトレティコ・マドリード": "アトレティコ|アトレチコ|Atleti", "レアル・マドリード": "R・マドリード|Rマドリード|レアル・マドリー", "パリ・サンジェルマン": "パリSG|PSG|パリ・SG",
         "ボルシアMG": "ボルシアMG|グラードバッハ|グラートバッハ|Gladbach", "アスレティック・ビルバオ": "アスレティック|ビルバオ|Athletic", "RBライプツィヒ": "ライプツィヒ|Leipzig", "ACミラン": "ミラン|Milan", "インテル": "Inter",
         "ユヴェントス": "ユベントス", "ウルヴァーハンプトン": "ウルブス|Wolves", "ノッティンガム・フォレスト": "ノッティンガム|N・フォレスト|Forest", "クリスタル・パレス": "C・パレス|パレス|Palace", "トッテナム": "スパーズ|Spurs",
         "ニューカッスル": "Newcastle", "ウェストハム": "ウエストハム|West Ham", "アストン・ヴィラ": "アストン・ビラ|A・ヴィラ|Villa", "リヴァプール": "リバプール", "エヴァートン": "エバートン", "レバークーゼン": "レヴァークーゼン|Leverkusen",
         "ブライトン": "Brighton", "バイエルン": "Bayern", "ドルトムント": "Dortmund", "シュトゥットガルト": "Stuttgart", "フランクフルト": "Frankfurt", "セビージャ": "セビリア", "ランス": "RCランス", "リーズ": "Leeds",
         "バルセロナ": "Barça|Barca", "ボーンマス": "Bournemouth", "ハンブルク": "ハンブルガー", "ホッフェンハイム": "ホッフェンハイム|Hoffenheim", "ウニオン・ベルリン": "ウニオン", "ヴェローナ": "ベローナ", "ナポリ": "Napoli"}


def match_highlights(videos):
    """今季の試合ハイライトを、その試合で活躍した選手に紐づける"""
    players = json.load(open(ROOT / "docs/soccer/data/hub/players.json", encoding="utf-8"))["players"]
    now = json.load(open(ROOT / "docs/soccer/data/hub/y/2026.json", encoding="utf-8"))
    by_name = {}
    for p in players:
        if p[0] in now:
            by_name.setdefault(norm(p[2]), []).append((p[0], now[p[0]][0]))
    caches = [json.load(open(f, encoding="utf-8"))["matches"] for f in glob.glob(str(ROOT / "soccer/espn_cache/2026/*.json"))]
    vote, names_en = {}, {}
    for ms in caches:
        for m in ms.values():
            for r in m["rows"]:
                for _, club in by_name.get(norm(r["name"]), []):
                    vote.setdefault(r["team"], {}).setdefault(club, 0)
                    vote[r["team"]][club] += 1
    club_of = {t: max(v, key=v.get) for t, v in vote.items()}
    alias = {}
    for t, c in club_of.items():
        for a in [c, t] + SHORT.get(c, "").split("|"):
            if a:
                alias[norm(a)] = c
    matches = {}      # 対戦の組み合わせ → [(日付, 行)]
    for ms in caches:
        for m in ms.values():
            clubs = frozenset(club_of.get(r["team"], r["team"]) for r in m["rows"])
            matches.setdefault(clubs, []).append((dt.date.fromisoformat(m["date"]), m["rows"]))

    def club_in(side):      # いちばん長く一致する呼び方のクラブ
        side = norm(side)
        hit = max((a for a in alias if a in side), key=len, default=None)
        return alias.get(hit)

    out = {}
    japanese = ("DAZN", "U-NEXT", "WOWOW")
    for v in sorted(videos, key=lambda v: (not v[2].startswith(japanese), v[3])):
        if not re.search("ハイライト|highlights?", v[1], re.I) or not v[3]:
            continue
        pair = None
        for seg in re.split(r"[｜|【】\[\]（）()#！!？?]", v[1]):
            sides = re.split(r"×|✕|\bvs?\b\.?|対|\d+\s*[-–]\s*\d+", seg, maxsplit=1, flags=re.I)
            if len(sides) == 2:
                a, b = club_in(sides[0]), club_in(sides[1])
                if a and b and a != b:
                    pair = frozenset((a, b))
                    break
        day = dt.date.fromisoformat(v[3])
        found = [(d, rows) for d, rows in matches.get(pair, []) if 0 <= (day - d).days <= 5]
        if not found:
            continue
        d, rows = max(found, key=lambda x: x[0])
        for r in rows:
            note = "".join(f"{n}{u}" for n, u in ((r["g"], "得点"), (r["a"], "アシスト")) if n)
            if not note and r["sv"] >= 5:
                note = f"{r['sv']}セーブ"
            ids = [i for i, club in by_name.get(norm(r["name"]), []) if club == club_of.get(r["team"])]
            if note and len(ids) == 1:
                out.setdefault(ids[0], {}).setdefault(d, list(v) + [f"この試合で{note}"])      # 1試合につき1本(日本語の局を優先)
    return {k: list(v.values()) for k, v in out.items()}


def horizontal(videos):
    """横向きの動画だけを残す(縦型のショートは除く)。縦横比は videos.list の埋め込みサイズで分かる。
    調べた結果は soccer/hub/video_shape.json に残し、次からは新しい動画だけを調べる"""
    path = ROOT / "soccer/hub/video_shape.json"
    shape = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    todo = [v[0] for v in videos if v[0] not in shape]
    print("縦横比を調べる動画", len(todo), flush=True)
    for i in range(0, len(todo), 50):
        d = api("videos", part="player", maxHeight=720, id=",".join(todo[i:i + 50]))
        if "items" not in d:      # 利用上限などで取れないときは、消してしまわないように止める
            path.write_text(json.dumps(shape, separators=(",", ":")), encoding="utf-8")
            raise SystemExit("縦横比を取得できないので中止しました")
        for item in d["items"]:
            pl = item.get("player", {})
            shape[item["id"]] = 1 if int(pl.get("embedWidth") or 0) > int(pl.get("embedHeight") or 0) else 0
    path.write_text(json.dumps(shape, separators=(",", ":")), encoding="utf-8")
    return [v for v in videos if shape.get(v[0])]


def main():
    videos = []
    cache = Path(sys.argv[sys.argv.index("--cache") + 1]) if "--cache" in sys.argv else None
    if cache and cache.exists():
        videos = [tuple(v) for v in json.load(open(cache, encoding="utf-8"))]
    for h in [] if videos else CHANNELS:
        d = api("channels", part="snippet,statistics,contentDetails", forHandle="@" + h)
        c = (d.get("items") or [None])[0]
        if not c or int(c["statistics"].get("subscriberCount", 0)) < 10000:      # 同じ名前の別チャンネルを避ける
            print(h, "見つからないので飛ばす"); continue
        title, pl, tok, n = c["snippet"]["title"], c["contentDetails"]["relatedPlaylists"]["uploads"], None, 0
        limit = {"DAZNJapan": 5000, "jleaguechannel": 6000, "unext_football": 4900, "wowowsoccer": 1300}.get(h, 1500)
        while n < limit:
            d = api("playlistItems", part="snippet", playlistId=pl, maxResults=50, **({"pageToken": tok} if tok else {}))
            for i in d.get("items", []):
                s = i["snippet"]
                videos.append((s["resourceId"]["videoId"], s["title"], title, s.get("publishedAt", "")[:10]))
                n += 1
            tok = d.get("nextPageToken")
            if not tok:
                break
        print(h, title, n, flush=True)
    if cache and not cache.exists():
        cache.write_text(json.dumps(videos, ensure_ascii=False), encoding="utf-8")
    videos = [v for v in videos if v[1] not in ("Private video", "Deleted video")]
    videos = horizontal([v for v in videos if is_play(v[1]) or re.search("ハイライト|highlights?", v[1], re.I)])
    highlights = match_highlights(videos)
    videos = sorted({v[0]: v for v in videos if is_play(v[1])}.values(), key=lambda v: v[3], reverse=True)
    # 題名の単語の並びから選手名を引く
    names = {}
    for pid, ja, en, *_ in json.load(open(ROOT / "docs/soccer/data/hub/players.json", encoding="utf-8"))["players"]:
        keys = {norm(en)} if " " in en else set()
        keys |= {norm(a) for a in ALIAS.get(en, [])}
        for k in keys:
            names.setdefault(k, set()).add(pid)
        if re.search("[ぁ-んァ-ヶ一-龠]", ja) and len(ja) >= 4:
            names.setdefault("ja:" + ja.replace("・", ""), set()).add(pid)
    ja_keys = [(k[3:], v) for k, v in names.items() if k.startswith("ja:")]
    out = {}
    for v in videos:
        words = re.findall(r"[a-z0-9]+(?:['-][a-z0-9]+)*", re.sub(r"'s\b", "", norm(v[1]).replace("’", "'")))
        hits = set()
        for size in (1, 2, 3, 4):
            for i in range(len(words) - size + 1):
                found = names.get(" ".join(words[i:i + size]))
                if found and len(found) == 1:      # 同じ名前の選手が2人いるときは付けない
                    hits |= found
        if re.search("[ぁ-んァ-ヶ一-龠]", v[1]):
            plain = v[1].replace("・", "").replace(" ", "")
            for k, ids in ja_keys:
                if k in plain and len(ids) == 1:
                    hits |= ids
        if len(hits) > 4:      # 大勢をまとめた動画は付けない
            continue
        for pid in hits:
            if len(out.get(pid, [])) < PER_PLAYER:
                out.setdefault(pid, []).append(list(v))
    # 試合ハイライトと合わせて、新しい順に並べる
    for pid, hl in highlights.items():
        seen = {v[0] for v in hl}
        out[pid] = sorted(hl + [v for v in out.get(pid, []) if v[0] not in seen], key=lambda v: v[3], reverse=True)[:PER_PLAYER]
    # 同じ日の試合ハイライトは、局が違っても1本にする
    for pid, vs in out.items():
        seen, kept = set(), []
        for v in sorted(vs, key=lambda v: len(v) < 5):      # 活躍の印があるほうを残す
            key = v[3] if re.search("ハイライト|highlights?", v[1], re.I) else None
            if key not in seen:
                kept.append(v)
                if key:
                    seen.add(key)
        out[pid] = sorted(kept, key=lambda v: v[3], reverse=True)
    print("試合ハイライトが付いた選手", len(highlights))
    (ROOT / "soccer/hub/videos.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("動画", len(videos), "本 / 動画のある選手", len(out))


if __name__ == "__main__":
    main()
