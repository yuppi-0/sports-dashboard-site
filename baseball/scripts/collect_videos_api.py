"""公式YouTubeチャンネルの投稿一覧を YouTube Data API v3 で取得し、選手まとめのJSONの videos を作り直す。
YouTubeの検索ページのスクレイピングは使わない。APIキーは環境側(プロキシ)が付けるので、スクリプトには書かない。
使い方: python collect_videos_api.py [--cache cache.json] [--per-player 6] [--dry]"""
import argparse, ast, bisect, json, os, re, time, unicodedata, urllib.parse, urllib.request
from collections import defaultdict

API = "https://www.googleapis.com/youtube/v3/"
HUB = "docs/baseball/data/hub/"
MAX_VIDEOS = {"UCoLrcjPV5PbUrUyXq5mjc_A": 12000, "UCJrBiHVYO_jiFU1avGUCm3w": 12000}     # MLB公式は膨大なので、新しい方から
src = open("baseball/scripts/build_player_hub.py", encoding="utf-8").read()
OFFICIAL = ast.literal_eval(re.search(r"OFFICIAL = (\{.*?\n\})", src, re.S).group(1).split("#")[0] if False else re.sub(r"#[^\n]*", "", re.search(r"OFFICIAL = (\{.*?\n\})", src, re.S).group(1)))
TEAM_KEY = {"巨人": "ジャイアンツ"}
nk = lambda s: re.sub(r"[\s.．・]", "", unicodedata.normalize("NFKC", s or "")).lower()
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

ap = argparse.ArgumentParser(); ap.add_argument("--cache", default="yt_cache.json"); ap.add_argument("--per-player", type=int, default=8); ap.add_argument("--dry", action="store_true"); ap.add_argument("--sample", type=int, default=0)
a = ap.parse_args()
cache = json.load(open(a.cache)) if os.path.exists(a.cache) else {}
meta = {k: tuple(v) for k, v in cache.pop("_meta", {}).items()}
for cid, label in OFFICIAL.items():
    if cid not in cache:
        cache[cid] = list_channel(cid); print(f"{label}: {len(cache[cid])}本 (API呼び出し累計 {calls})", flush=True)
        json.dump(cache, open(a.cache, "w"), ensure_ascii=False)
    else: print(f"{label}: キャッシュ {len(cache[cid])}本")

# 検索用: チャンネルごとに、正規化したタイトルを1本の文字列にしておく
idx = {}
for cid, vs in cache.items():
    txt, offs = "", []
    for v in vs: offs.append(len(txt)); txt += nk(v[1]) + "\u0001"
    idx[cid] = (txt, offs)

def find_all(cid, needle):
    txt, offs = idx[cid]; out, p = set(), txt.find(needle)
    while p != -1:
        out.add(bisect.bisect_right(offs, p) - 1); p = txt.find(needle, p + 1)
    return out

namecount = defaultdict(int)
files = ["npb_pitcher", "npb_batter", "mlb_pitcher", "mlb_batter"]
data = {f: json.load(open(HUB + f + ".json", encoding="utf-8")) for f in files}
for f in files:
    for p in data[f]["players"]: namecount[(f, nk(p["name"]))] += 1

cands = {}      # (file, id) -> {vid: (title, channel, date)}
for f in files:
    lg = f.split("_")[0]
    for p in data[f]["players"]:
        full = nk(p["name"]); fam = nk(re.split(r"[\s\u3000]", p["name"].strip())[0]); has_given = len(re.split(r"[\s\u3000]+", p["name"].strip())) > 1
        teams = {s["t"] for s in p["seasons"] if s.get("t")}
        if namecount[(f, full)] > 1: continue      # 同じ名前の選手が2人以上いるときは、取り違え防止のため付けない
        got = {}
        for cid, label in OFFICIAL.items():
            is_team = any((TEAM_KEY.get(t, t) in label) for t in ["DeNA", "楽天", "ソフトバンク", "阪神", "ロッテ", "ヤクルト", "日本ハム", "オリックス", "西武", "巨人", "中日"])
            mine = is_team and any((TEAM_KEY.get(t, t) in label) for t in teams)
            hit = set()
            if len(full) >= (5 if re.search(r"[a-z]", full) else 3) and (has_given or mine): hit |= find_all(cid, full)      # フルネームの一致
            for i in hit: got[cache[cid][i][0]] = (cache[cid][i][1], label, cache[cid][i][2])
        if got: cands[(f, p["id"])] = got

need = sorted({v for d in cands.values() for v in d})
print("候補の動画:", len(need), "本 / 選手:", len(cands), flush=True)
need_api = [v for v in need if v not in meta]
for i in range(0, len(need_api), 50):
    d = api("videos", part="contentDetails,statistics", id=",".join(need_api[i:i + 50]))
    for it in d.get("items", []):
        m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", it["contentDetails"]["duration"])
        sec = (int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)) if m else 0
        meta[it["id"]] = (sec, int(it.get("statistics", {}).get("viewCount", 0)))
print("API呼び出し累計:", calls, flush=True)
json.dump({**cache, "_meta": meta}, open(a.cache, "w"), ensure_ascii=False)
if a.sample:
    import random; random.seed(3)
    ks = random.sample(sorted(cands), a.sample)
    for f, pid in ks:
        p = next(x for x in data[f]["players"] if x["id"] == pid); print("##", f, p["name"], "/", {s["t"] for s in p["seasons"]})
        for v, (t, c, d) in sorted(cands[(f, pid)].items(), key=lambda kv: -meta.get(kv[0], (0, 0))[1])[:3]: print("    ", c[:8], "|", t[:70])

stat = {}
for f in files:
    before = sum(1 for p in data[f]["players"] if p.get("videos")); after = 0
    for p in data[f]["players"]:
        d = cands.get((f, p["id"]), {})
        vs = sorted(((meta[v][1], v, t, c, meta[v][0], dt) for v, (t, c, dt) in d.items() if v in meta and meta[v][0] >= 20), reverse=True)[:a.per_player]
        if vs: p["videos"] = [{"v": v, "t": t[:80], "c": c, "d": dur, "p": dt, "n": n} for n, v, t, c, dur, dt in vs]; after += 1
        else: p.pop("videos", None)
    stat[f] = (before, after, len(data[f]["players"]))
    if not a.dry: open(HUB + f + ".json", "w", encoding="utf-8").write(json.dumps(data[f], ensure_ascii=False, separators=(",", ":")))
for f, (b, af, n) in stat.items(): print(f"{f}: 動画あり {b} → {af} / {n}人")
