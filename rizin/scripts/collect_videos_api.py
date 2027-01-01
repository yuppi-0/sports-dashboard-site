"""RIZIN公式YouTubeチャンネルの投稿一覧を YouTube Data API v3 で取得し、試合ごとの動画(docs/rizin/data/videos.json)を作る。
・YouTubeの検索ページのスクレイピングは使わない（利用規約で禁止されている自動アクセスのため）。
・APIキーは実行環境(プロキシ)が付けるので、スクリプトには書かない。GitHub Actionsでは動かせないため、キーのある環境で手動実行する。
・使い方: python rizin/scripts/collect_videos_api.py [--cache yt_cache.json]
"""
import argparse, datetime, json, os, re, time, unicodedata, urllib.parse, urllib.request

API = "https://www.googleapis.com/youtube/v3/"
CHANNEL = "UCZZ0UGjWsRdM8_5bsqtxYaQ"        # RIZIN FIGHTING FEDERATION（公式）
EXCLUDE = re.compile(r"ハイライト|highlight|インタビュー|interview|入場|計量|weigh|記者会見|press conference|予告|trailer|ダイジェスト|digest|vlog|裏側|舞台裏|番組|CONFESSIONS|滞在記|切り抜き", re.I)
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
    while True:
        d = api("playlistItems", part="snippet", playlistId=pl, maxResults=50, **({"pageToken": tok} if tok else {}))
        for i in d.get("items", []):
            s = i["snippet"]; vid = s.get("resourceId", {}).get("videoId")
            if vid and s.get("title") not in ("Private video", "Deleted video"):
                out.append([vid, s["title"], s.get("publishedAt", "")[:10]])
        tok = d.get("nextPageToken")
        if not tok:
            break
    return out


def add_stats(vids):
    """見つかった動画の再生数を取得して、各エントリに vc として足す（ピックアップ試合の選定に使う）"""
    ids = sorted({v["id"] for v in vids.values()})
    cnt = {}
    for i in range(0, len(ids), 50):
        d = api("videos", part="statistics", id=",".join(ids[i:i + 50]))
        for it in d.get("items", []):
            vc = it.get("statistics", {}).get("viewCount")
            if vc is not None:
                cnt[it["id"]] = int(vc)
    for v in vids.values():
        if v["id"] in cnt:
            v["vc"] = cnt[v["id"]]
    print("再生数を取得:", len(cnt), "/", len(ids), "本")


def norm(s):
    return re.sub(r"[\s・･.\-'’“”\"]", "", unicodedata.normalize("NFKC", s or "")).lower()


def hit(title, name):
    t, n = norm(title), norm(name)
    if n and n in t:
        return True
    parts = [norm(p) for p in re.split(r"[・\s]", name) if len(norm(p)) >= 3]
    return bool(parts) and parts[-1] in t


def days(a, b):
    f = lambda s: datetime.date.fromisoformat(s)
    return (f(a) - f(b)).days


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="yt_cache.json")
    ap.add_argument("--out", default="docs/rizin/data")
    a = ap.parse_args()
    if os.path.exists(a.cache):
        vs = json.load(open(a.cache, encoding="utf-8"))
    else:
        vs = list_channel(CHANNEL)
        json.dump(vs, open(a.cache, "w", encoding="utf-8"), ensure_ascii=False)
    print("公式チャンネルの動画", len(vs), "本 / API呼び出し", calls)
    evs = json.load(open(os.path.join(a.out, "events.json"), encoding="utf-8"))["events"]
    vids, n = {}, 0
    for e in evs:
        for f in e["fights"]:
            n += 1
            if re.search(r"[＆&、]", f["a"]["n"] + f["b"]["n"]):
                continue
            best = None
            for vid, title, pub in vs:
                ha = hit(title, f["a"]["n"]) or (f["a"].get("o") and hit(title, f["a"]["o"]))
                hb = hit(title, f["b"]["n"]) or (f["b"].get("o") and hit(title, f["b"]["o"]))
                if EXCLUDE.search(title) or not (ha and hb):
                    continue
                d = days(pub, e["date"])
                if d < -1 or d > 900:
                    continue
                score = (0 if re.match(r"\s*full fight", title, re.I) else 1, d)
                if best is None or score < best[0]:
                    best = (score, vid, title)
            if best:
                vids["%s|%s|%s" % (e["date"], f["a"]["n"], f["b"]["n"])] = {"id": best[1], "t": best[2]}
    add_stats(vids)
    json.dump(vids, open(os.path.join(a.out, "videos.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("試合", n, "動画が見つかった", len(vids))
