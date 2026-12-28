"""「選手まとめ集」用のデータを作る: AIの特徴解説 + 公式チャンネルのYouTube動画（リンク用の情報のみ）。

入力: docs/baseball/data/プロ野球/<年>年/1軍/レギュラーシーズン/ の投手カード(llmバッチ・numeric index)
      動画の情報CSV（YouTube検索結果から集めた、タイトル・チャンネル・動画ID等。動画そのものは保存していない）
出力: docs/baseball/data/hub/players.json
動画は「公式チャンネル」(下の OFFICIAL)のものだけを残す。ファンチャンネル・テレビ局・まとめ系は載せない。
"""
import argparse, csv, glob, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OFFICIAL = {  # channel_id -> 表示名（球団・リーグ・MLBの公式）
    "UC0v-pxTo1XamIDE-f__Ad0Q": "パ・リーグ公式(PacificLeagueTV)",
    "UChJI9KrjSgPzv_kfX6yuqhA": "横浜DeNAベイスターズ公式",
    "UC7DjQdai62xSVfCUhiP5Oiw": "東北楽天ゴールデンイーグルス公式",
    "UCbDAmhyRx9bakv-0Gucglgg": "福岡ソフトバンクホークス公式",
    "UCqm35j3ustKFyXQVnX5tlXw": "阪神タイガース公式",
    "UC6qnjAoknKc6nUwhxVYL_DA": "千葉ロッテマリーンズ公式",
    "UCt7cNctKXoKece38M9gJV7A": "東京ヤクルトスワローズ公式",
    "UCIEmSQYznT9cuTZzBN-x3SQ": "北海道日本ハムファイターズ公式",
    "UCE_pCd9bB79Tf8eC_QZHkpA": "オリックス・バファローズ公式(BsTV)",
    "UChLK3zS3-kR21JVTaNovPIg": "埼玉西武ライオンズ公式",
    "UCXxg0igSYUp0tqdd6luPEnQ": "読売ジャイアンツ公式",
    "UC57LcTUKgjDg_K_VJXnmCTg": "中日ドラゴンズ公式",
}
norm = lambda s: re.sub(r"[\s　.．・]", "", s or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season-dir", default=str(ROOT / "docs/baseball/data/プロ野球/2026年/1軍/レギュラーシーズン"))
    ap.add_argument("--videos", required=True, help="npb_videos_raw.csv のパス")
    ap.add_argument("--out", default=str(ROOT / "docs/baseball/data/hub/players.json"))
    ap.add_argument("--per-player", type=int, default=6)
    a = ap.parse_args()
    sd = Path(a.season_dir)

    llm = {}
    for f in sorted(glob.glob(str(sd / "pitcher_cards_llm/batches/*.json"))):
        for k, v in json.load(open(f, encoding="utf-8")).items():
            if isinstance(v, list):
                v = next((x for x in v if isinstance(x, dict)), {})
            if not isinstance(v, dict):
                continue
            cur = llm.setdefault(norm(k), (k, {}))[1]
            for field, val in v.items():        # 同じ選手が複数バッチにあるので、項目ごとに中身のあるものを残す（後のバッチ優先）
                if val:
                    cur[field] = val
    llm = {k: x for k, x in llm.items() if (x[1].get("player_type") or {}).get("tag")}   # 解説のない項目は載せない
    pl = json.load(open(sd / "pitcher_cards_numeric/index.json", encoding="utf-8"))["players"]
    idx = {norm(p["name"]): p for p in pl}
    alt = {}   # 「E.ラミレス」→「ラミレス」のように、頭文字を除いた名前でも探せるようにする（同名が複数いれば使わない）
    for p in pl:
        k = norm(re.sub(r"^[A-Za-z]\.", "", p["name"]))
        alt.setdefault(k, []).append(p)

    vids = {}
    for r in csv.DictReader(open(a.videos, encoding="utf-8-sig")):
        if r["channel_id"] not in OFFICIAL:
            continue
        key = norm(r["player"])
        fam = re.split(r"[\s　]", r["player"].strip())[0]
        giv = norm(r["player"])[len(norm(fam)):]
        t = norm(r["title"])
        if not (key in t or (len(fam) >= 2 and fam in t) or (len(giv) >= 2 and giv in t)):
            continue   # 検索で出ただけで、タイトルに選手名がない動画は載せない
        vids.setdefault(key, {})[r["vid"]] = {"v": r["vid"], "t": r["title"][:80], "c": OFFICIAL[r["channel_id"]],
                                               "d": int(r["duration"] or 0), "n": int(r["views"] or 0)}
    out = []
    for key, (name, v) in llm.items():
        p = idx.get(key) or (alt[key][0] if len(alt.get(key, [])) == 1 else {})
        pt = v.get("player_type") or {}
        vs = sorted(vids.get(key, {}).values(), key=lambda x: -x["n"])[: a.per_player]
        out.append({
            "name": name, "team": p.get("team", ""), "role": p.get("role", ""),
            "ip": p.get("innings"), "era": p.get("era"),
            "tag": pt.get("tag", ""), "bullets": (pt.get("bullets") or [])[:2],
            "pitches": [{"n": e.get("name", ""), "g": e.get("tag", ""), "b": (e.get("bullets") or [""])[0]} for e in (v.get("pitch_evaluations") or [])[:5] if isinstance(e, dict)],
            "strengths": (v.get("strengths") or [])[:3], "weaknesses": (v.get("weaknesses") or [])[:2],
            "videos": [{k: x[k] for k in ("v", "t", "c", "d")} for x in vs],
        })
    out = [x for x in out if x["team"]]   # チームが特定できない選手（同名など）は、誤表示を避けて載せない
    out.sort(key=lambda x: (x["team"], -(float(x["ip"] or 0))))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"season": 2026, "players": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = sum(1 for x in out if x["videos"])
    print(f"選手 {len(out)}人 / 動画のある選手 {n}人 / 出力 {Path(a.out).stat().st_size//1024}KB")


if __name__ == "__main__":
    main()
