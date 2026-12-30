"""公式YouTubeチャンネルの投稿一覧を YouTube Data API v3 で取得し、選手ごとの動画リストを作る(docs/baseball/data/hub/videos_{リーグ}_{投手|野手}.json)。
・YouTubeの検索ページのスクレイピングは使わない。APIキーは環境側(プロキシ)が付けるので、スクリプトには書かない。
・プレーの動画だけを残す(インタビュー・企画・複数選手の絡み・入団/自主トレ/キャンプ等は除く)。
使い方: python collect_videos_api.py [--cache cache.json] [--per-player 40] [--dry] [--sample N]"""
import argparse, ast, bisect, json, os, re, time, unicodedata, urllib.parse, urllib.request
from collections import defaultdict

API = "https://www.googleapis.com/youtube/v3/"
HUB = "docs/baseball/data/hub/"
MAX_VIDEOS = {"UCoLrcjPV5PbUrUyXq5mjc_A": 30000, "UCJrBiHVYO_jiFU1avGUCm3w": 12000, "UC0v-pxTo1XamIDE-f__Ad0Q": 45000, "UC1FNdHnvCNJXrxmoDLnw-cw": 45000}
src = open("baseball/scripts/build_player_hub.py", encoding="utf-8").read()
OFFICIAL = ast.literal_eval(re.sub(r"#[^\n]*", "", re.search(r"OFFICIAL = (\{.*?\n\})", src, re.S).group(1)))
TEAMS = ["DeNA", "楽天", "ソフトバンク", "阪神", "ロッテ", "ヤクルト", "日本ハム", "オリックス", "西武", "巨人", "中日", "広島"]
TEAM_KEY = {"巨人": "ジャイアンツ", "広島": "カープ"}
def nk(s):      # 照合用に正規化(空白・点を除き、英字のアクセント記号を外す)
    d = unicodedata.normalize("NFKD", s or "")
    d = "".join(c for c in d if not "\u0300" <= c <= "\u036f")
    return re.sub(r"[\s.．・]", "", unicodedata.normalize("NFKC", d)).lower()
strip_initial = lambda n: re.sub(r"^[A-Za-zＡ-Ｚａ-ｚ]+[.．]", "", n.strip())
PACIFIC = {"ソフトバンク", "日本ハム", "ロッテ", "楽天", "オリックス", "西武"}
# --- タイトルによる選別 ---
EXCLUDE = re.compile(r"\btalks?\b|interview|speaks on|press conference|On the Links|(?<!背中で)語る|語った|インタビュー|対談|座談|トーク|質問|ノック|密着|会見|入団|自主トレ|キャンプ|オフ|舞台裏|ドッキリ|企画|クイズ|ゲーム|誕生日|引退|セレモニー|メッセージ|ファンサ|サイン|プレゼント|私服|グルメ|ランチ|おでかけ|バラエティ|テレビ出演|出演|ラジオ|ベンチ裏|ロッカー|お立ち台|取材|コメント|喜びの声|歓喜の声|就任|契約|更改|入寮|ドラフト|表彰|イベント|ファンフェス|OB|レジェンド|ものまね|デスターシャ|チャレンジ|vlog|ルーティン|ヒーローインタビュー|仲良し|同級生|世代|先輩|後輩|社長|名言|素顔|裏側|ファン感|ユニフォーム姿|差し入れ|差入れ|撮影|グッズ|公開練習|練習|移籍|獲得|トレード|発表|記者|質問|アフター|ガチャ|ランキング|ルール|ver\.|歌|ダンス|ラップ|クリスマス|お正月|ハロウィン|バレンタイン|水着|ユニ|似顔|似てる|そっくり|コラボ|MV|トレーニング|リハビリ|オーラ|ミーティング|円陣|声出し|ダイジェスト(?=.*(?:シーズン|年間))", re.I)
PLAY = re.compile(r"ハイライト|勝目|マウンド|開幕投手|ホームラン|本塁打|HR|打点|安打|ヒット(?!マン)|タイムリー|サヨナラ|決勝|逆転|満塁|好投|快投|完封|完投|無失点|無安打|ノーヒット|奪三振|三振|勝利|初勝利|勝ち投手|セーブ|ホールド|登板|先発|好守|ファインプレー|ダイビング|盗塁|送球|牽制|ピンチ|抑え|ピッチング|投球|打撃|守備|プレー|球速|最速|フォーク|スライダー|カーブ|ストレート|直球|変化球|ホームイン|アーチ|スーパー|名シーン|好プレー|フルスイング|Highlights?|home ?run|strike ?out|walk-?off|save|RBI|double|triple|steal|catch|robs|grand slam|shutout|no-?hitter|complete game|punch ?out|K['’]?s|dinger|bomb|gem|dominant|throw|\\bplay|homer|\\bhits?\\b|single|\\bgrab|\\bdiv|snag|\\bslam|blast|goes deep|strikes? out|pitch|inning|\\bscore|\\bslide|\\btag|nasty|filthy", re.I)
HIGH = re.compile(r"ハイライト|Highlights?", re.I)
calls = 0

def api(path, **q):
    global calls
    calls += 1
    for t in range(4):
        try:
            with urllib.request.urlopen(API + path + "?" + urllib.parse.urlencode(q), timeout=40) as r:
                return json.load(r)
        except Exception as e:
            print("  API失敗", path, repr(e)[:90], flush=True); time.sleep(5 * (t + 1))
    return {}

def list_channel(cid):
    pl, out, tok = "UU" + cid[2:], [], None
    while len(out) < MAX_VIDEOS.get(cid, 10**9):
        d = api("playlistItems", part="snippet", playlistId=pl, maxResults=50, **({"pageToken": tok} if tok else {}))
        for i in d.get("items", []):
            s = i["snippet"]; vid = s.get("resourceId", {}).get("videoId")
            if vid and s.get("title") not in ("Private video", "Deleted video"): out.append([vid, s["title"], s.get("publishedAt", "")[:10]])
        tok = d.get("nextPageToken")
        if not tok: break
    return out

ap = argparse.ArgumentParser(); ap.add_argument("--cache", default="yt_cache.json"); ap.add_argument("--per-player", type=int, default=40); ap.add_argument("--dry", action="store_true"); ap.add_argument("--sample", type=int, default=0)
a = ap.parse_args()
cache = json.load(open(a.cache)) if os.path.exists(a.cache) else {}
meta = {k: tuple(v) for k, v in cache.pop("_meta", {}).items()}
done = set(cache.pop("_done", []))
for cid, label in OFFICIAL.items():
    if cid in done: print(f"{label}: キャッシュ {len(cache[cid])}本"); continue
    cache[cid] = list_channel(cid); done.add(cid); print(f"{label}: {len(cache[cid])}本 (API呼び出し累計 {calls})", flush=True)
    json.dump({**cache, "_meta": meta, "_done": sorted(done)}, open(a.cache, "w"), ensure_ascii=False)

idx = {}
for cid, vs in cache.items():
    if cid.startswith("_"): continue
    txt, offs = "", []
    for v in vs: offs.append(len(txt)); txt += nk(v[1]) + "\u0001"
    idx[cid] = (txt, offs)
def find_all(cid, needle):
    txt, offs = idx[cid]; out, p = set(), txt.find(needle)
    while p != -1: out.add(bisect.bisect_right(offs, p) - 1); p = txt.find(needle, p + 1)
    return out

files = [f"{lg}_{k}" for lg in ("npb", "mlb") for k in ("pitcher", "batter")]
data = {f: json.load(open(HUB + f + ".json", encoding="utf-8")) for f in files}
namecount, famteam = defaultdict(int), defaultdict(int)
for f in files:
    lg = f.split("_")[0]
    for p in data[f]["players"]:
        namecount[(f, nk(p["name"]))] += 1
for lg in ("npb",):      # 姓だけで照合するための、同じ球団内の姓の重複数(投手・野手をまとめ、同一人物は1人と数える)
    seen = defaultdict(set)
    for f in (f"{lg}_pitcher", f"{lg}_batter"):
        for p in data[f]["players"]:
            fam = nk(re.split(r"[\s\u3000]", p["name"].strip())[0])
            sur = nk(strip_initial(p["name"]))
            for t in {s["t"] for s in p["seasons"] if s.get("t")}:
                seen[(t, fam)].add(nk(p["name"]))
                if sur != fam: seen[(t, sur)].add(nk(p["name"]))
    for k, v in seen.items(): famteam[k] = len(v)

vid_players = defaultdict(set)      # 動画 -> 名前が出てくる選手(複数なら企画系の可能性)
cands = {}
for f in files:
    lg = f.split("_")[0]
    for p in data[f]["players"]:
        full = nk(p["name"]); parts = re.split(r"[\s\u3000]+", p["name"].strip()); has_given = len(parts) > 1; fam = nk(parts[0])
        teams = {s["t"] for s in p["seasons"] if s.get("t")}
        if namecount[(f, full)] > 1: continue
        got = {}
        for cid, label in OFFICIAL.items():
            mine = any(t in TEAMS and TEAM_KEY.get(t, t) in label for t in teams)
            is_team = any(TEAM_KEY.get(t, t) in label for t in TEAMS)
            hit = set()
            if len(full) >= (5 if re.search(r"[a-z]", full) else 3) and (has_given or mine): hit |= find_all(cid, full)
            if lg == "npb" and has_given and mine and len(fam) >= 2 and all(famteam[(t, fam)] == 1 for t in teams if t in TEAMS):      # 姓+投手/選手 は、同じ球団のチャンネルで、姓がその球団の中で一意のとき
                for role in ("投手", "選手", "捕手", "内野手", "外野手"): hit |= find_all(cid, fam + role)
            # 名前が1語の選手(外国人選手など)は、短すぎたりイニシャル付きだったりして題名と一致しないので、「名前+選手/投手/『」で照合する
            sur = nk(strip_initial(p["name"]))
            if lg == "npb" and not has_given and len(sur) >= 2 and all(famteam[(t, sur)] <= 1 for t in teams if t in TEAMS) and (mine or (label.startswith("パ・リーグ") and teams & PACIFIC)):
                txt, offs = idx[cid]
                for m in re.finditer(r"(?<![ァ-ヶー])" + re.escape(sur) + r"(?=投手|選手|『)", txt): hit.add(bisect.bisect_right(offs, m.start()) - 1)
            for i in hit: got[cache[cid][i][0]] = (cache[cid][i][1], label, cache[cid][i][2])
        for v in got: vid_players[v].add(full)
        if got: cands[(f, p["id"])] = got

def keep(v, title):
    if EXCLUDE.search(title): return False
    if not PLAY.search(title): return False
    if len(vid_players[v]) >= 2 and not HIGH.search(title): return False      # 複数の選手が絡む企画系
    return True

need = sorted({v for d in cands.values() for v, (t, c, dt) in d.items() if keep(v, t)})
print("候補の動画(選別後):", len(need), "本 / 選手:", len(cands), flush=True)
need_api = [v for v in need if v not in meta]
for i in range(0, len(need_api), 50):
    d = api("videos", part="contentDetails,statistics", id=",".join(need_api[i:i + 50]))
    for it in d.get("items", []):
        m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", it["contentDetails"]["duration"])
        meta[it["id"]] = ((int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)) if m else 0, int(it.get("statistics", {}).get("viewCount", 0)))
print("API呼び出し累計:", calls, flush=True)
json.dump({**cache, "_meta": meta, "_done": sorted(done)}, open(a.cache, "w"), ensure_ascii=False)

stat = {}; outs = {f: {} for f in files}
for f in files:
    for p in data[f]["players"]:
        d = cands.get((f, p["id"]), {})
        vs = sorted(((meta[v][1], v, t, c, meta[v][0], dt) for v, (t, c, dt) in d.items() if v in meta and keep(v, t) and meta[v][0] >= 20), reverse=True)[:a.per_player]
        if vs: outs[f][p["id"]] = [{"v": v, "t": t[:70], "c": c, "d": dur, "p": dt, "n": n} for n, v, t, c, dur, dt in vs]
        p.pop("videos", None)
    stat[f] = (len(outs[f]), len(data[f]["players"]), sum(len(x) for x in outs[f].values()))
    if not a.dry:
        open(HUB + f.replace("_", "_", 1).join(["videos_", ""]) + ".json", "w", encoding="utf-8").write(json.dumps(outs[f], ensure_ascii=False, separators=(",", ":")))
        open(HUB + f + ".json", "w", encoding="utf-8").write(json.dumps(data[f], ensure_ascii=False, separators=(",", ":")))
for f, (n, tot, nv) in stat.items(): print(f"{f}: 動画あり {n}/{tot}人, 動画 {nv}本 (平均 {nv / max(1, n):.1f}本)")
if a.sample:
    import random; random.seed(5)
    for f in files[:2]:
        for pid in random.sample(sorted(outs[f]), min(a.sample, len(outs[f]))):
            p = next(x for x in data[f]["players"] if x["id"] == pid); print("##", f, p["name"], len(outs[f][pid]), "本")
            for v in sorted(outs[f][pid], key=lambda x: -x["n"])[:4]: print("    ", v["c"][:6], "|", v["t"][:60])

import subprocess, sys
if not a.dry: subprocess.run([sys.executable, "baseball/scripts/clean_videos.py"], check=True)      # 縦型・企画ものを除く
