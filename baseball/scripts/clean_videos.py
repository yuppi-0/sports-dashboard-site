"""選手まとめの動画から、縦型(ショート)の動画と、試合に関係ない企画ものを除く。collect_videos_api.py のあとに実行する。
縦型かどうかは YouTube Data API の player(埋め込み枠の縦横比)で調べる。結果は baseball/video_shape.json に残して、次回は新しい動画だけを調べる。
使い方: python baseball/scripts/clean_videos.py"""
import json, os, re, time, urllib.parse, urllib.request
H, CACHE = "docs/baseball/data/hub/", "baseball/video_shape.json"
OFF = re.compile(r"Dragons_Inside|どらほー|潜入|ウラ話|裏話|改造中|特訓|ブルペン|広報|カメラ|Victory|特別企画|舞台裏|vlog|behind|#shorts", re.I)
HIGH = re.compile(r"ハイライト|Highlights?", re.I)
# パ・リーグ球団のチャンネルは、パ・リーグTVと内容が近いので除く(その選手の動画がほかにない場合は残す)
PAC_TEAM = re.compile("^(福岡ソフトバンクホークス|北海道日本ハムファイターズ|オリックス・バファローズ|東北楽天ゴールデンイーグルス|埼玉西武ライオンズ|千葉ロッテマリーンズ)公式")
def drop_pac(vs): return [v for v in vs if not PAC_TEAM.search(v.get("c", ""))] or vs
files = [f"videos_{lg}_{k}" for lg in ("npb", "mlb") for k in ("pitcher", "batter")]
data = {f: json.load(open(H + f + ".json", encoding="utf-8")) for f in files}
shape = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
keep_title = lambda v: not OFF.search(v["t"]) and not (v.get("d", 0) > 600 and not HIGH.search(v["t"]))
need = sorted({v["v"] for d in data.values() for vs in d.values() for v in vs if keep_title(v) and v["v"] not in shape})
print("縦横を調べる動画:", len(need), flush=True)
calls = fail = 0
for i in range(0, len(need), 50):
    ids = need[i:i + 50]
    url = "https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode({"part": "player", "maxHeight": 360, "id": ",".join(ids)})
    for t in range(3):
        try:
            with urllib.request.urlopen(url, timeout=40) as r: d = json.load(r)
            calls += 1
            for it in d.get("items", []):
                p = it.get("player", {}); w, h = int(p.get("embedWidth", 0)), int(p.get("embedHeight", 0))
                if w and h: shape[it["id"]] = 1 if h > w else 0      # 1=縦型
            break
        except Exception as e:
            fail += 1; print("  API失敗", repr(e)[:90], flush=True); time.sleep(5 * (t + 1))
json.dump(shape, open(CACHE, "w"), separators=(",", ":"))
print("API呼び出し:", calls, "失敗:", fail)
for f, d in data.items():
    n0 = sum(map(len, d.values())); out = {}
    for k, vs in d.items():
        vs = [v for v in vs if keep_title(v) and shape.get(v["v"]) != 1]
        if vs: out[k] = drop_pac(vs)
    json.dump(out, open(H + f + ".json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f, n0, "->", sum(map(len, out.values())))
