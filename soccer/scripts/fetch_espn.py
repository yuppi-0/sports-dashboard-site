"""ESPNの公開API(試合ごとの選手データ)から、進行中シーズンの選手成績を集計して docs/soccer/data/espn/ に書き出す。

WhoScored(評価・パス・守備の指標)はGitHub Actionsから取れないため、最新シーズンだけ、
ESPNで取れる範囲(出場・先発・出場時間・ゴール・アシスト・シュート・枠内・ファウル・警告・退場・GKのセーブ/失点)で簡易集計する。

- 試合ごとの選手データは soccer/espn_cache/<年>/<リーグ>.json に貯める（取得済みの試合は取り直さない）。
- 出場時間は、交代・退場の記録の時刻から計算する（前後半のアディショナルタイムは、試合終了の時刻で近似）。
使い方: python soccer/scripts/fetch_espn.py [--season 2026] [--leagues Premier LaLiga]
"""
import argparse
import datetime as dt
import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import requests
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "soccer" / "data" / "espn"
CACHE = ROOT / "soccer" / "espn_cache"
LEAGUES = {"Premier": "eng.1", "LaLiga": "esp.1", "Bundesliga": "ger.1", "SerieA": "ita.1", "Ligue1": "fra.1"}
BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}"
HEAD = {"User-Agent": "dashboard-fetch/1.0", "Accept": "application/json"}
POS = {"G": "GK", "GK": "GK", "CD": "CB", "CD-L": "CB", "CD-R": "CB", "SW": "CB", "D": "CB",
       "LB": "SB", "RB": "SB", "LWB": "SB", "RWB": "SB",
       "DM": "MF", "CM": "MF", "CM-L": "MF", "CM-R": "MF", "AM": "MF", "M": "MF",
       "LM": "WG", "RM": "WG", "LW": "WG", "RW": "WG", "AM-L": "WG", "AM-R": "WG",
       "F": "FW", "CF": "FW", "CF-L": "FW", "CF-R": "FW", "SS": "FW", "ST": "FW"}
CLOCK = re.compile(r"(\d+)'(?:\s*\+\s*(\d+)')?")


def get(url, params=None, tries=4):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=HEAD, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return None
        except requests.RequestException:
            pass
        time.sleep(1.5 * (i + 1))
    return None


def minute(clock):
    m = CLOCK.search(clock or "")
    return int(m.group(1)) + int(m.group(2) or 0) if m else None


def parse_match(slug, ev):
    sm = get(BASE.format(slug=slug) + "/summary", {"event": ev["id"]})
    if not sm or not sm.get("rosters"):
        return None
    length = max(90, minute(ev["status"].get("displayClock")) or 90)
    subs_on, subs_off, red = {}, {}, {}
    for k in sm.get("keyEvents") or []:
        t = (k.get("type") or {}).get("type", "")
        mn = minute((k.get("clock") or {}).get("displayValue"))
        ps = [(p.get("athlete") or {}).get("id") for p in (k.get("participants") or [])]
        if mn is None:
            continue
        if t == "substitution" and len(ps) >= 2:
            subs_on[ps[0]] = mn
            subs_off[ps[1]] = mn
        elif "red-card" in t and ps:
            red[ps[0]] = mn
    rows = []
    for ro in sm["rosters"]:
        team = (ro.get("team") or {}).get("displayName") or ""
        for p in ro.get("roster") or []:
            a = p.get("athlete") or {}
            pid = a.get("id")
            if not pid or not (p.get("starter") or p.get("subbedIn")):
                continue
            start = 0 if p.get("starter") else subs_on.get(pid, 60)
            end = min(length, subs_off.get(pid, length), red.get(pid, length))
            st = {s["name"]: s.get("value") or 0 for s in (p.get("stats") or []) if "name" in s}
            pos = ((p.get("position") or {}).get("abbreviation") or "")
            rows.append({
                "id": pid, "name": a.get("displayName") or a.get("fullName"), "team": team, "pos": pos,
                "st": 1 if p.get("starter") else 0, "min": max(0, end - start),
                "g": int(st.get("totalGoals", 0)), "a": int(st.get("goalAssists", 0)),
                "sh": int(st.get("totalShots", 0)), "sot": int(st.get("shotsOnTarget", 0)),
                "fc": int(st.get("foulsCommitted", 0)), "fs": int(st.get("foulsSuffered", 0)),
                "yc": int(st.get("yellowCards", 0)), "rc": int(st.get("redCards", 0)),
                "sv": int(st.get("saves", 0)), "ga": int(st.get("goalsConceded", 0)),
            })
    return {"date": ev["date"][:10], "rows": rows}


def update_league(lg, slug, season, today):
    path = CACHE / str(season) / f"{lg}.json"
    cache = json.loads(path.read_text()) if path.exists() else {"lastDate": f"{season}-07-31", "matches": {}}
    day0 = dt.date.fromisoformat(cache["lastDate"]) - dt.timedelta(days=3)
    days = [day0 + dt.timedelta(days=i) for i in range((today - day0).days + 1)]

    def scoreboard(d):
        sb = get(BASE.format(slug=slug) + "/scoreboard", {"dates": d.strftime("%Y%m%d"), "limit": 100})
        return [e for e in (sb or {}).get("events", []) if e["status"]["type"].get("completed")]

    with ThreadPoolExecutor(8) as ex:
        evs = [e for lst in ex.map(scoreboard, days) for e in lst if e["id"] not in cache["matches"]]
        print(f"[{lg}] 日数 {len(days)} / 取る試合 {len(evs)}", flush=True)
        new = 0
        for ev, m in zip(evs, ex.map(lambda e: parse_match(slug, e), evs)):
            if m:
                cache["matches"][ev["id"]] = m
                new += 1
    cache["lastDate"] = today.isoformat()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")))
    print(f"[{lg}] 新しく取った試合: {new} / 累計: {len(cache['matches'])}", flush=True)
    return cache


def aggregate(lg, season, cache):
    P = {}
    last = {}
    poscnt = defaultdict(Counter)
    for m in sorted(cache["matches"].values(), key=lambda x: x["date"]):
        for r in m["rows"]:
            p = P.setdefault(r["id"], {"id": r["id"], "name": r["name"], "team": r["team"], "matches": 0, "starts": 0, "minutes": 0,
                                        "goals": 0, "assists": 0, "shots": 0, "sot": 0, "fouls": 0, "fouled": 0, "yellow": 0, "red": 0,
                                        "saves": 0, "conceded": 0})
            p["team"] = r["team"]
            p["matches"] += 1
            p["starts"] += r["st"]
            p["minutes"] += r["min"]
            for k, s in (("goals", "g"), ("assists", "a"), ("shots", "sh"), ("sot", "sot"), ("fouls", "fc"), ("fouled", "fs"),
                         ("yellow", "yc"), ("red", "rc"), ("saves", "sv"), ("conceded", "ga")):
                p[k] += r[s]
            g = POS.get(r["pos"])
            if g:
                poscnt[r["id"]][g] += 1
    out = []
    for pid, p in P.items():
        p["group"] = poscnt[pid].most_common(1)[0][0] if poscnt[pid] else "MF"
        n = p["minutes"] / 90 if p["minutes"] else None
        for k, s in (("goals_p90", "goals"), ("assists_p90", "assists"), ("shots_p90", "shots"), ("sot_p90", "sot"),
                     ("fouls_p90", "fouls"), ("fouled_p90", "fouled"), ("saves_p90", "saves"), ("conceded_p90", "conceded")):
            p[k] = round(p[s] / n, 3) if n else None
        if p["group"] != "GK":
            p["saves_p90"] = p["conceded_p90"] = None
        out.append(p)
    out.sort(key=lambda x: -x["minutes"])
    return {"league": lg, "season": season, "games": len(cache["matches"]), "updated": dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M"),
            "source": "ESPN", "players": out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int)
    ap.add_argument("--leagues", nargs="*")
    a = ap.parse_args()
    today = dt.date.today()
    season = a.season or (today.year if today.month >= 7 else today.year - 1)
    idx = {}
    for lg, slug in LEAGUES.items():
        if a.leagues and lg not in a.leagues:
            continue
        cache = update_league(lg, slug, season, today)
        res = aggregate(lg, season, cache)
        d = OUT / str(season)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{lg}.json").write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
        idx[lg] = {"games": res["games"], "updated": res["updated"]}
    ipath = OUT / "index.json"
    cur = json.loads(ipath.read_text()) if ipath.exists() else {"seasons": {}}
    cur["seasons"].setdefault(str(season), {}).update(idx)
    OUT.mkdir(parents=True, exist_ok=True)
    ipath.write_text(json.dumps(cur, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
