"""RIZIN以外の団体（RISE・K-1・DEEP・パンクラス・修斗・ROAD FC・GLORY・THE OUTSIDER）の公式YouTubeチャンネルの投稿一覧を
YouTube Data API v3 で取得し、選手ページの戦績表にある試合（日付・対戦相手）に動画を結びつける。→ docs/rizin/data/videos_other.json
キー: "開催日|選手A|選手B"（両方向を登録）。YouTubeの検索ページのスクレイピングは使わない。APIキーは実行環境が付ける。
使い方: python rizin/scripts/collect_videos_other.py [--cache-dir DIR]
"""
import argparse, datetime, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(__file__))
from collect_videos_api import api, list_channel, EXCLUDE, add_stats   # noqa: E402

CHANNELS = {"RISE": "UCcPVn1ydbDjcBmUE9nWrfsA", "K-1": "UCW2pBx8MXfDCcwUfjLHMIFA", "DEEP": "UCrzcqokfdjCm0JiqzYJZxeA",
            "パンクラス": "UC2ENxhP3eiSmkLUa3aax7AA", "修斗": "UCeU0BOmDWDFCqi9qSCt-Sog", "ROAD FC": "UCQ2TX8Q2iVhXhJ0G3NuyEbA",
            "GLORY": "UCKj5FIgxeihLRLDpVqKp_aA", "THE OUTSIDER": "UCw-Mut4L-trFWIZdYP86szA"}
ORG = [("RISE", r"^RISE"), ("K-1", r"^K-?1|^Krush|^KRUSH"), ("DEEP", r"^DEEP"), ("パンクラス", r"^パンクラス|^PANCRASE|^Pancrase"),
       ("修斗", r"^修斗|^SHOOTO|^プロフェッショナル修斗"), ("ROAD FC", r"^ROAD ?FC"), ("GLORY", r"^GLORY"), ("THE OUTSIDER", r"^THE OUTSIDER")]
nk = lambda s: re.sub(r"[\s・･.\-'’“”\"＂]", "", unicodedata.normalize("NFKC", s or "")).lower()


def org_of(t):
    for name, pat in ORG:
        if re.search(pat, t or "", re.I):
            return name
    return None


def days(a, b):
    return (datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--cache-dir", default="."); ap.add_argument("--out", default="docs/rizin/data")
    a = ap.parse_args()
    car = json.load(open(os.path.join(a.out, "fighters.json"), encoding="utf-8"))["fighters"]
    vids = {}
    for org, cid in CHANNELS.items():
        cp = os.path.join(a.cache_dir, "yt_%s.json" % cid)
        if os.path.exists(cp):
            vs = json.load(open(cp, encoding="utf-8"))
        else:
            vs = list_channel(cid); json.dump(vs, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
        vs = [v for v in vs if not EXCLUDE.search(v[1]) and not re.search(r"煽り|プロモ|PV|ティザー|teaser", v[1], re.I)]
        vids[org] = (vs, [nk(v[1]) for v in vs])
        print(org, len(vs), "本", flush=True)
    rows = []                                     # (日付, 選手, 相手, 団体 / 団体が分からない大会は None=全チャンネルから探す)
    for n, c in car.items():
        for r in c["fights"]:
            if re.match(r"(超)?RIZIN|THE MATCH", r["e"]):
                continue                          # RIZINの試合は collect_videos_api.py で扱う
            rows.append((r["d"], n, r["o"], org_of(r["e"])))
    names = {x for _, n, o, _ in rows for x in (n, o)}
    idx = {}
    for org, (vs, nt) in vids.items():
        idx[org] = {nm: {i for i, t in enumerate(nt) if nk(nm) in t} for nm in names if len(nk(nm)) >= 3}
    out, seen = {}, set()
    for d, n, o, org in rows:
        key = (d, frozenset((n, o)))
        if key in seen or n == o:
            continue
        seen.add(key)
        best = None
        for og in ([org] if org else list(vids)):
            sa, sb = idx[og].get(n, set()), idx[og].get(o, set())
            for i in sa & sb:
                vid, title, pub = vids[og][0][i]
                dd = days(pub, d)
                if dd < -1 or dd > 900:
                    continue
                score = (0 if re.search(r"試合映像|full ?fight|フル", title, re.I) else 1, dd)
                if best is None or score < best[0]:
                    best = (score, vid, title)
        if best:
            v = {"id": best[1], "t": best[2]}
            out["%s|%s|%s" % (d, n, o)] = v; out["%s|%s|%s" % (d, o, n)] = v
    add_stats({k: v for k, v in out.items()})      # 両方向のキーは同じ辞書を指すので、再生数は両方に入る
    json.dump(out, open(os.path.join(a.out, "videos_other.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("他団体の試合", len(seen), "動画が見つかった", len(out) // 2)
