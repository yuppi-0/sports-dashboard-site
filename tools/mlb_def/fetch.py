"""選手まとめの守備力用に、Baseball Savant から2026年の守備指標を取り直す(規定に届かない選手も含める)。GitHub Actions 上で実行する。"""
import io, json, sys, time
import pandas as pd
import requests
from pybaseball import statcast_outs_above_average

H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) sports-dashboard batch"}
def csv(url):
    for i in range(4):
        try:
            t = requests.get(url, headers=H, timeout=60).content.decode("utf-8-sig")
            if t.strip() and not t.lstrip().startswith("<"): return pd.read_csv(io.StringIO(t))
            print("html/empty", url)
        except Exception as e:
            print("retry", e)
        time.sleep(5 * (i + 1))
    return pd.DataFrame()

def run(Y):
    out = {"oaa": [], "framing": [], "blocking": []}
    for pos in range(3, 10):
        d = statcast_outs_above_average(Y, pos, min_att=1)
        print("oaa", pos, len(d), list(d.columns)[:8])
        for _, r in d.iterrows():
            v = r.get("fielding_runs_prevented")
            if pd.notna(v): out["oaa"].append([int(r["player_id"]), str(r.get("last_name, first_name", "")), int(v)])
        time.sleep(2)
    B = "https://baseballsavant.mlb.com/leaderboard/"
    for key, url, cols in (("framing", f"{B}catcher-framing?type=catcher&seasonStart={Y}&seasonEnd={Y}&team=&min=1&csv=true", ("rv_tot",)),
                           ("blocking", f"{B}catcher-blocking?type=catcher&seasonStart={Y}&seasonEnd={Y}&team=&min=1&csv=true", ("catcher_blocking_runs", "blocking_runs", "runs_total"))):
        d = csv(url)
        print(key, len(d), list(d.columns))
        col = next((c for c in cols if c in d.columns), None)
        ic = next((c for c in ("id", "player_id", "catcher_id", "entity_id") if c in d.columns), None)
        nc = next((c for c in ("name", "last_name, first_name", "player_name", "entity_name") if c in d.columns), None)
        if col and ic and nc:
            for _, r in d.iterrows():
                if pd.notna(r[col]) and pd.notna(r[ic]): out[key].append([int(r[ic]), str(r[nc]), float(r[col])])
        print(key, "採用", len(out[key]), col, ic, nc)
    json.dump(out, open(f"tools/mlb_def/def_{Y}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print({k: len(v) for k, v in out.items()})

for y in ([int(a) for a in sys.argv[1:]] or [2026]):
    run(y)
