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
    "UC9SoTt4kJ_qhyBF9k9OGl3g": "NPB公式(日本野球機構)", "UC1FNdHnvCNJXrxmoDLnw-cw": "セ・リーグ公式(CentralLeagueTV)",
}
norm = lambda s: re.sub(r"[\s　.．・]", "", s or "").lower()
strip_init = lambda s: re.sub(r"^[A-Za-z]\.", "", s or "")


# 強みの文章（数値だらけ）から、数値を使わない短い言い回しに言い換える。上から順に当てはまったものを最大2つ使う。
INTRO_RULES = [
    (r"制球|四球|BB%", "制球力が高い"),
    (r"ゴロ", "ゴロを打たせて長打を防ぐ"),
    (r"空振|三振|K%|K-BB", "三振を奪う力がある"),
    (r"多彩|複数の変化球|球種", "球種が多彩"),
    (r"緩急", "緩急を使える"),
    (r"被本塁打|一発", "被本塁打が少ない"),
    (r"防御率|失点|成績", "安定した投球を続けている"),
]


def make_intro(tag, strengths):
    phrases = []
    for st in strengths:
        for pat, ph in INTRO_RULES:
            if re.search(pat, st) and ph not in phrases:
                phrases.append(ph); break
    body = "、".join(phrases[:2])
    return (tag + "。" if tag else "") + (body + "。" if body else "")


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


def load_births(path):
    """npb_players.csv → {名前: 生年月日(YYYY-MM-DD)}。同名が複数いる名前は、取り違え防止のため入れない。"""
    out, dup = {}, set()
    if not path or not os.path.exists(path):
        return out
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        k = norm(r["_name"]); m = re.match(r"(\d{4})\.(\d{2})\.(\d{2})", r.get("生年月日", ""))
        if not m:
            continue
        if k in out: dup.add(k)
        out[k] = "-".join(m.groups())
    return {k: v for k, v in out.items() if k not in dup}


def merge_history(players, kind, path):
    """NPB: player_history.json(1軍の年度別 2005年〜) を土台にし、2021年以降は cards_numeric の値を重ねる。
    履歴の列: 投手 [年,軍,チーム,登板,投球回,防御率,K-BB%,K%,BB%,勝,敗,S] / 打者 [年,軍,チーム,打席,打率,本塁打,打点,OPS,ISO,K%,BB%]"""
    hist = json.load(open(path, encoding="utf-8"))["p" if kind == "pitcher" else "b"]
    by = {}
    for name, rows, _ in hist:
        by.setdefault(norm(name), []).append((name, rows))
    num_by_name = {}
    for pid, q in players.items():
        num_by_name.setdefault(norm(q["name"]), []).append(pid)
    out, used = {}, set()
    for key, ents in by.items():
        for name, rows in ents:
            seas = {}
            for r in rows:
                if r[1] != 1:
                    continue
                if kind == "pitcher":
                    row = {"y": r[0], "t": r[2], "g": r[3], "ip": r[4], "era": r[5], "kbb": r[6], "k": r[7], "bb": r[8], "w": r[9], "l": r[10], "s": r[11]}
                else:
                    row = {"y": r[0], "t": r[2], "pa": r[3], "avg": r[4], "hr": r[5], "rbi": r[6], "ops": r[7], "k": r[9], "bb": r[10]}
                if r[0] in seas:        # 同じ年に複数行(移籍など)ある場合は、投球回・打席の多い方
                    w = "ip" if kind == "pitcher" else "pa"
                    if (row[w] or 0) <= (seas[r[0]][w] or 0):
                        continue
                seas[r[0]] = row
            pid, extra = "h_" + name, None
            if len(ents) == 1 and len(num_by_name.get(key, [])) == 1:      # 名前が1人に決まるときだけ、2021年以降の詳しい値を重ねる
                pid = num_by_name[key][0]; used.add(pid)
                for r2 in players[pid]["seasons"]:
                    base = seas.setdefault(r2["y"], {"y": r2["y"]})
                    base.update({k: v for k, v in r2.items() if v is not None})
                name = players[pid]["name"]
            if seas:
                out[pid] = {"id": pid, "name": name, "seasons": [seas[y] for y in sorted(seas)]}
    for pid, q in players.items():      # 履歴にいない選手(2026年の新人など)は、cards_numericのみ
        if pid not in used and pid not in out:
            out[pid] = q
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", help="player_history.json（NPBの2005年以降の年度別成績）"); ap.add_argument("--players-csv", help="npb_players.csv（生年月日）"); ap.add_argument("--npb-videos"); ap.add_argument("--mlb-videos"); ap.add_argument("--per-player", type=int, default=6)
    ap.add_argument("--out", default=str(DATA / "hub"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for lg, (dirn, sub) in LEAGUES.items():
        births = load_births(a.players_csv) if lg == "npb" else {}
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
            if lg == "npb" and a.history:
                players = merge_history(players, kind, a.history)
            res = []
            for q in players.values():
                n = norm(q["name"])
                x = {"id": q["id"], "name": q["name"], "seasons": sorted(q["seasons"], key=lambda r: r["y"])}
                if kind == "batter":      # K%・BB%と打席数から、三振数・四球数を割り戻す（小数1桁の率からの推計）
                    for r in x["seasons"]:
                        if r.get("pa") and r.get("k") is not None: r["so"] = round(r["k"] / 100 * r["pa"])
                        if r.get("pa") and r.get("bb") is not None: r["bbn"] = round(r["bb"] / 100 * r["pa"])
                if lg == "npb" and norm(q["name"]) in births:
                    x["bd"] = births[norm(q["name"])]
                if kind == "pitcher":
                    m = llm.get(n) or llm.get(norm(strip_init(q["name"])))
                    if m:
                        pt = m.get("player_type") or {}
                        x["ai"] = {"tag": pt.get("tag", ""), "intro": make_intro(pt.get("tag", ""), (m.get("strengths") or [])[:3]), "strengths": (m.get("strengths") or [])[:3], "weaknesses": (m.get("weaknesses") or [])[:2],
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
