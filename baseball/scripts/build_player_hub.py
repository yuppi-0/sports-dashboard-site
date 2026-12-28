"""「選手まとめ集」用のデータを作る。NPB(1軍)・MLB の 投手/野手 × 2021〜2026 の全選手を、選手ごとの年度別成績にまとめる。
あわせて、2026年の投手のAI解説（あれば）と、公式チャンネルのYouTube動画（リンク用の情報のみ。動画そのものは保存しない）をつける。

入力: docs/baseball/data/<プロ野球|MLB>/<年>年/<1軍/レギュラーシーズン|公式戦>/<pitcher|batter>_cards_numeric/index.json
      docs/baseball/data/.../pitcher_cards_llm/batches/*.json（AI解説）
      動画の情報CSV（npb_videos_raw.csv / mlb_videos_raw.csv）
出力: docs/baseball/data/hub/<npb|mlb>_<pitcher|batter>.json
"""
import argparse, csv, glob, json, os, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "docs/baseball/data"
YEARS = range(2021, 2027)
LEAGUES = {"npb": ("プロ野球", "1軍/レギュラーシーズン"), "mlb": ("MLB", "公式戦")}
# 成績の項目: 出力の短いキー -> 元データのキー
P_COLS = {"ip": "innings_num", "era": "era", "k": "k_pct", "bb": "bb_pct", "kbb": "k_bb_pct", "war": "war", "gb": "gb_pct", "sw": "swstr_pct"}
B_COLS = {"g": "games", "pa": "pa", "avg": "avg", "obp": "obp", "slg": "slg", "ops": "ops", "hr": "hr", "rbi": "rbi", "sb": "sb", "k": "k_pct", "bb": "bb_pct", "war": "war"}
OFFICIAL = {  # YouTubeの公式チャンネル（球団・リーグ・MLB）。ファンチャンネル・テレビ局・まとめ系は載せない
    "UC0v-pxTo1XamIDE-f__Ad0Q": "パ・リーグ公式(PacificLeagueTV)", "UChJI9KrjSgPzv_kfX6yuqhA": "横浜DeNAベイスターズ公式",
    "UC7DjQdai62xSVfCUhiP5Oiw": "東北楽天ゴールデンイーグルス公式", "UCbDAmhyRx9bakv-0Gucglgg": "福岡ソフトバンクホークス公式",
    "UCqm35j3ustKFyXQVnX5tlXw": "阪神タイガース公式", "UC6qnjAoknKc6nUwhxVYL_DA": "千葉ロッテマリーンズ公式",
    "UCt7cNctKXoKece38M9gJV7A": "東京ヤクルトスワローズ公式", "UCIEmSQYznT9cuTZzBN-x3SQ": "北海道日本ハムファイターズ公式",
    "UCE_pCd9bB79Tf8eC_QZHkpA": "オリックス・バファローズ公式(BsTV)", "UChLK3zS3-kR21JVTaNovPIg": "埼玉西武ライオンズ公式",
    "UCXxg0igSYUp0tqdd6luPEnQ": "読売ジャイアンツ公式", "UC57LcTUKgjDg_K_VJXnmCTg": "中日ドラゴンズ公式",
    "UCoLrcjPV5PbUrUyXq5mjc_A": "MLB公式", "UCJrBiHVYO_jiFU1avGUCm3w": "MLB Japan公式",
}
norm = lambda s: re.sub(r"[\s　.．・]", "", s or "").lower()
strip_init = lambda s: re.sub(r"^[A-Za-z]\.", "", s or "")


def load_llm(lg):
    d = {}
    for f in sorted(glob.glob(str(DATA / LEAGUES[lg][0] / f"2026年/{LEAGUES[lg][1]}/pitcher_cards_llm/batches/*.json"))):
        try:
            batch = json.load(open(f, encoding="utf-8"))
        except ValueError:
            print("※ 読めないAI解説ファイルを飛ばしました:", os.path.basename(f)); continue
        if not isinstance(batch, dict):
            print("※ 形式の違うAI解説ファイルを飛ばしました:", os.path.basename(f)); continue
        for k, v in batch.items():
            if isinstance(v, list):
                v = next((x for x in v if isinstance(x, dict)), {})
            if not isinstance(v, dict):
                continue
            cur = d.setdefault(norm(k), {})
            for field, val in v.items():     # 同じ選手が複数バッチにあるので、項目ごとに中身のあるものを残す（後のバッチ優先）
                if val:
                    cur[field] = val
    return {k: v for k, v in d.items() if (v.get("player_type") or {}).get("tag")}


def load_videos(path, per):
    out = {}
    if not path or not os.path.exists(path):
        return out
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        if r["channel_id"] not in OFFICIAL:
            continue
        fam = re.split(r"[\s　]", r["player"].strip())[0]
        full = norm(r["player"]); giv = full[len(norm(fam)):]
        t = norm(r["title"])
        if not (full in t or (len(fam) >= 2 and norm(fam) in t) or (len(giv) >= 2 and giv in t)):
            continue    # 検索で出ただけで、タイトルに選手名がない動画は載せない
        out.setdefault(full, {})[r["vid"]] = {"v": r["vid"], "t": r["title"][:80], "c": OFFICIAL[r["channel_id"]], "d": int(r["duration"] or 0), "n": int(r["views"] or 0)}
    return {k: [{x: v[x] for x in ("v", "t", "c", "d")} for x in [0] for v in sorted(d.values(), key=lambda a: -a["n"])[:per]] for k, d in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--npb-videos"); ap.add_argument("--mlb-videos"); ap.add_argument("--per-player", type=int, default=6)
    ap.add_argument("--out", default=str(DATA / "hub"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for lg, (dirn, sub) in LEAGUES.items():
        llm = load_llm(lg); vids = load_videos(a.npb_videos if lg == "npb" else a.mlb_videos, a.per_player)
        for kind, cols in (("pitcher", P_COLS), ("batter", B_COLS)):
            players = {}
            for y in YEARS:
                f = DATA / dirn / f"{y}年" / sub / f"{kind}_cards_numeric/index.json"
                if not f.exists():
                    continue
                for p in json.load(open(f, encoding="utf-8"))["players"]:
                    q = players.setdefault(p["id"], {"id": p["id"], "name": p["name"], "seasons": []})
                    row = {"y": y, "t": p.get("team", "")}
                    row["r" if kind == "pitcher" else "pos"] = p.get("role" if kind == "pitcher" else "pos", "")
                    for k, src in cols.items():
                        v = p.get(src)
                        if v is not None:
                            row[k] = round(v, 3) if isinstance(v, float) else v
                    q["name"] = p["name"]; q["seasons"].append(row)
            res = []
            for q in players.values():
                n = norm(q["name"])
                x = {"id": q["id"], "name": q["name"], "seasons": sorted(q["seasons"], key=lambda r: r["y"])}
                if kind == "pitcher":
                    m = llm.get(n) or llm.get(norm(strip_init(q["name"])))
                    if m:
                        pt = m.get("player_type") or {}
                        x["ai"] = {"tag": pt.get("tag", ""), "strengths": (m.get("strengths") or [])[:3], "weaknesses": (m.get("weaknesses") or [])[:2],
                                   "pitches": [{"n": e.get("name", ""), "g": e.get("tag", ""), "b": (e.get("bullets") or [""])[0]} for e in (m.get("pitch_evaluations") or [])[:5] if isinstance(e, dict) and (e.get("bullets") or [""])[0]]}
                v = vids.get(n) or vids.get(norm(strip_init(q["name"])))
                if v:
                    x["videos"] = v
                res.append(x)
            res.sort(key=lambda x: x["name"])
            (out / f"{lg}_{kind}.json").write_text(json.dumps({"players": res}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            print(f"{lg} {kind}: {len(res)}人 / AI解説 {sum('ai' in x for x in res)} / 動画あり {sum('videos' in x for x in res)} / {(out / f'{lg}_{kind}.json').stat().st_size // 1024}KB")


if __name__ == "__main__":
    main()
