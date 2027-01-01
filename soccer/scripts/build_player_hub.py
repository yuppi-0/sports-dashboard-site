#!/usr/bin/env python3
"""サッカー選手まとめ(docs/soccer/player-hub.html)のデータ docs/soccer/data/hub/players.json を作る。

- 紹介文・経歴・プロフィール: soccer/hub/texts.json(手で書いたもの。対象の選手もこのファイルで決まる)
- 能力ランク: 2025-26のカードデータ。5大リーグで900分以上出た同じポジションの選手内の順位(S〜G)
- 年度別成績: 2021-22〜2025-26はカードデータ、2026-27はESPNの集計
使い方: python soccer/scripts/build_player_hub.py
"""
import glob, json, re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "docs" / "soccer" / "data"
load = lambda f: json.load(open(f, encoding="utf-8"))
LG = {"Premier": "プレミアリーグ", "LaLiga": "ラ・リーガ", "Bundesliga": "ブンデスリーガ", "SerieA": "セリエA", "Ligue1": "リーグ・アン"}
POS = {"FW": "センターFW", "WG": "ウイング", "MF": "中盤の選手", "SB": "サイドバック", "CB": "センターバック", "GK": "GK"}
# 能力: (名前, [(項目, 表示名, 小さいほど良い)])
KP = [("key_passes_p90", "キーパス/90", 0), ("big_chances_created_p90", "決定機を作った数/90", 0)]
GOAL = [("np_goals_p90", "PK以外の得点/90", 0), ("shots_p90", "シュート/90", 0)]
CARRY = [("progressive_carries_p90", "前へ運ぶドリブル/90", 0)]
DRIB = [("take_ons_won_p90", "ドリブル成功/90", 0), ("take_on_pct", "ドリブル成功率(%)", 0)]
AERIAL = [("aerials_won_p90", "空中戦の勝ち/90", 0), ("aerial_win_pct", "空中戦の勝率(%)", 0)]
AX = {
    "FW": [("得点", GOAL[:1]), ("シュート数", [("shots_p90", "シュート/90", 0), ("touches_att_pen_p90", "相手エリア内のタッチ/90", 0)]),
           ("決定力", [("np_goal_conversion_pct", "シュート決定率(PK以外・%)", 0)]), ("空中戦", AERIAL), ("チャンス作り", KP)],
    "WG": [("ドリブル", DRIB), ("チャンス作り", KP), ("得点", GOAL), ("ボール運び", CARRY),
           ("前線の守備", [("tackles_won_p90", "タックル成功/90", 0), ("def_actions_att_third_p90", "敵陣での守備/90", 0)])],
    "MF": [("パス配球", [("progressive_passes_p90", "前へ進めるパス/90", 0), ("pass_pct", "パス成功率(%)", 0)]), ("チャンス作り", KP),
           ("ボール奪取", [("tackles_padj_p90", "タックル/90(保持率補正)", 0), ("interceptions_padj_p90", "パスカット/90(保持率補正)", 0)]),
           ("ボール運び", CARRY), ("得点", GOAL)],
    "SB": [("守備", [("tackle_win_pct", "タックル成功率(%)", 0), ("tackles_padj_p90", "タックル/90(保持率補正)", 0), ("interceptions_padj_p90", "パスカット/90(保持率補正)", 0)]),
           ("ドリブル", DRIB), ("クロス", [("crosses_p90", "クロス/90", 0), ("cross_pct", "クロス成功率(%)", 0)]), ("チャンス作り", KP), ("ボール運び", CARRY)],
    "CB": [("対人守備", [("tackle_win_pct", "タックル成功率(%)", 0), ("dribbled_past_pct", "ドリブルで抜かれた割合(%)", 1)]), ("空中戦", AERIAL),
           ("読み", [("interceptions_padj_p90", "パスカット/90(保持率補正)", 0)]), ("跳ね返し", [("clearances_padj_p90", "クリア/90(保持率補正)", 0)]),
           ("組み立て", [("progressive_passes_p90", "前へ進めるパス/90", 0), ("pass_pct", "パス成功率(%)", 0)])],
    "GK": [("セーブ", [("gk_save_pct", "セーブ率(%)", 0)]), ("失点の少なさ", [("goals_conceded_p90", "失点/90", 1)]),
           ("足元", [("pass_pct", "パス成功率(%)", 0)]), ("ロングキック", [("long_ball_pct", "ロングパス成功率(%)", 0)]),
           ("飛び出し", [("gk_sweeper_actions_p90", "エリア外での対応/90", 0)])],
}


def norm(s):
    return re.sub("[^a-z]", "", unicodedata.normalize("NFKD", s.replace("ø", "o").replace("ı", "i")).lower())


def val(p, key):
    x = p["stats"].get(key)
    if x and x[0]:
        return x[0][0]
    for m in p.get("core") or []:      # GKの一部の項目は core にだけある
        if m["key"] == key and m.get("all"):
            return m["all"]["v"]
    return None


def grade(q):      # q: 0(一番上)〜1。区切りは野球の選手まとめと同じ
    return next((g for lim, g in ((.05, "S"), (.15, "A"), (.30, "B"), (.50, "C"), (.65, "D"), (.80, "E"), (.90, "F")) if q <= lim), "G")


def ability(card, pool):
    out = []
    for name, metrics in AX[card["group"]]:
        cols = []
        for key, label, low in metrics:
            vals = [(-1 if low else 1) * v for v in (val(o, key) for o in pool) if v is not None]
            v = val(card, key)
            if v is not None and vals:
                cols.append((key, label, low, v, sorted(vals)))
        if not cols:
            continue
        def score(o):      # 各項目で「自分より下の選手の割合」の平均
            r = []
            for key, _, low, _, vals in cols:
                x = val(o, key)
                if x is not None:
                    x = -x if low else x
                    r.append(sum(a < x for a in vals) / len(vals))
            return sum(r) / len(r) if r else None
        scores = [s for s in map(score, pool) if s is not None]
        me = score(card)
        rows = [[label, round(v, 2), 1 + sum(a > (-v if low else v) for a in vals), len(vals)] for _, label, low, v, vals in cols]
        out.append([name, grade(sum(a > me for a in scores) / max(len(scores) - 1, 1)), rows])
    return out


def main():
    src = load(ROOT / "soccer" / "hub" / "texts.json")
    texts, clubs = src["players"], src["clubs"]
    years = {y: [load(f) for f in glob.glob(str(D / "games" / str(y) / "*" / "*.json")) if not f.endswith("index.json")] for y in range(2021, 2026)}
    by = {y: {} for y in years}
    for y, cards in years.items():
        for c in cards:
            by[y].setdefault(norm(c["name"]), []).append(c)
    pools = {g: [c for c in years[2025] if c["group"] == g and c["minutes"] >= 900] for g in AX}
    now, updated = {}, ""
    for f in glob.glob(str(D / "espn" / "2026" / "*.json")):
        d = load(f)
        updated = max(updated, d["updated"][:10])
        for p in d["players"]:
            now.setdefault(norm(p["name"]), []).append((d["league"], p))
    out = []
    for t in texts:
        key = norm(t["en"])
        cards = {y: [c for c in by[y].get(key, []) if t.get("hist") is None or c["team"] in t["hist"]] for y in years}
        card = next((c for c in cards[2025]), None)
        esp = [x for x in now.get(key, []) if t.get("espn") in (None, x[1]["team"])]
        gk = t["group"] == "GK"
        seasons = []
        for y in sorted(years):
            for c in cards[y]:
                g = [x for x in c.get("game_log") or []]
                sv = sum(x.get("saves") or 0 for x in g) if gk else c["goals"]
                ga = sum(x.get("goals_conceded") or 0 for x in g) if gk else c["assists"]
                seasons.append([f"{y}-{(y + 1) % 100:02d}", clubs.get(c["team"], c["team"]), c["matches"], sv, ga, f"{c['rating_avg']:.2f}" if c.get("rating_avg") else None])
        for lg, p in esp:
            seasons.append(["2026-27", t["team"], p["matches"], p["saves"] if gk else p["goals"], p["conceded"] if gk else p["assists"], None])
        row = {k: t[k] for k in ("en", "ja", "team", "league", "group", "jp", "birth", "height", "foot", "nat", "catch", "intro", "history", "person")}
        row.update(id=key, posJa=POS[t["group"]], lgJa=t.get("lgJa") or LG[t["league"]], seasons=seasons, ability=None, pool=None)
        if card:
            row["group"], row["posJa"], row["pool"] = card["group"], POS[card["group"]], len(pools[card["group"]])
            row["ability"] = ability(card, pools[card["group"]])
        out.append(row)
    dest = D / "hub" / "players.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps({"asof": updated, "players": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(out), "人", sum(bool(r["ability"]) for r in out), "人に能力", dest.stat().st_size)


if __name__ == "__main__":
    main()
