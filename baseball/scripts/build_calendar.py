"""カレンダー画面のデータ docs/baseball/data/hub/cal_{npb,mlb}.json を作る。
公式戦とポストシーズンの試合記録から、日ごと・週(月〜日)ごとの活躍選手と名試合を選ぶ。
選び方(点数)は bat_score / pit_score / rate_game を参照。
使い方: python baseball/scripts/build_calendar.py  (試合記録を更新したら作り直す)"""
import datetime as dt, glob, gzip, json, re, unicodedata

R = "docs/baseball/data/"
ROOT = {"npb": R + "プロ野球/2026年/1軍/", "mlb": R + "MLB/2026年/"}
KINDS = {"npb": ("レギュラーシーズン", "ポストシーズン"), "mlb": ("公式戦", "ポストシーズン")}
MLB_TEAM = {"ATH": "アスレチックス", "ATL": "ブレーブス", "AZ": "Dバックス", "BAL": "オリオールズ", "BOS": "レッドソックス", "CHC": "カブス", "CIN": "レッズ", "CLE": "ガーディアンズ",
            "COL": "ロッキーズ", "CWS": "ホワイトソックス", "DET": "タイガース", "HOU": "アストロズ", "KC": "ロイヤルズ", "LAA": "エンゼルス", "LAD": "ドジャース", "MIA": "マーリンズ",
            "MIL": "ブルワーズ", "MIN": "ツインズ", "NYM": "メッツ", "NYY": "ヤンキース", "PHI": "フィリーズ", "PIT": "パイレーツ", "SD": "パドレス", "SEA": "マリナーズ",
            "SF": "ジャイアンツ", "STL": "カージナルス", "TB": "レイズ", "TEX": "レンジャーズ", "TOR": "ブルージェイズ", "WSH": "ナショナルズ"}

def load(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", encoding="utf-8") as f: return json.load(f)

def norm(s): return re.sub(r"[\s　.．'’\-_,]", "", unicodedata.normalize("NFKC", s)).lower()
def first_last(n): return " ".join(x.strip() for x in reversed(n.split(",", 1))) if "," in n else n
def outs(ip):
    a, _, b = str(ip or "0").partition(".")
    return int(a or 0) * 3 + int(b or 0)

def bat_score(b):
    return b.get("hr", 0) * 4 + b.get("rbi", 0) * 1.5 + b.get("h", 0) + b.get("dbl", 0) * .5 + b.get("tpl", 0) + b.get("sb", 0) * .5 + b.get("bb", 0) * .3
def pit_score(p):
    s = outs(p.get("ip")) * .5 + p.get("k", 0) * .5 - p.get("er", 0) * 2 - p.get("h", 0) * .3 - p.get("bb", 0) * .3
    s += {"勝": 2, "Ｓ": 2, "H": 1}.get(p.get("result"), 0)
    if outs(p.get("ip")) >= 27: s += 3 + (3 if p.get("r") == 0 else 0)
    return s

def rate_game(g):
    """(点数, 札のリスト)。接戦・サヨナラ・逆転・延長・無安打などを加点"""
    hs, aw = g["homeScore"], g["awayScore"]
    inn = g.get("innings") or {}
    h, a = [x or 0 for x in inn.get("home") or []], [x or 0 for x in inn.get("away") or []]
    s, tags, diff = 0.0, [], abs(hs - aw)
    if diff == 0: s += 1
    elif diff == 1: s += 3; tags.append("1点差")
    elif diff == 2: s += 1.5
    hw = hs > aw
    # NPBの記録は、回の得点が12回分まで0で埋まっている。ホーム投手のアウト数から、実際の回数に切る
    n = -(-sum(outs(p.get("ip")) for p in (g.get("pitchers") or {}).get("home", [])) // 3)
    if n: h, a = h[:n], a[:n]
    # NPBの記録は、サヨナラの回の点が欠けている(回の合計が得点より少ない)ので、最後の回に足す
    if hw and h and len(h) == len(a) and sum(h) < hs: h[-1] += hs - sum(h)
    lead = changes = behind = 0; th = ta = 0
    for i in range(max(len(h), len(a))):
        for side, arr in (("a", a), ("h", h)):
            if i >= len(arr): continue
            if side == "a": ta += arr[i]
            else: th += arr[i]
            now = (th > ta) - (th < ta)
            if now and lead and now != lead: changes += 1
            if now: lead = now
            behind = max(behind, (ta - th) if hw else (th - ta))
    if len(h) >= 9 and hw and len(h) == len(a) and h[-1] > 0 and hs - h[-1] <= aw: s += 5; tags.append("サヨナラ")
    if diff and behind >= 1:
        s += behind * 1.2 + changes * 1.2
        tags.append(f"{behind}点差を逆転" if behind >= 3 else "逆転")
    if len(a) >= 10: s += 3; tags.append(f"延長{len(a)}回")
    rhe = g.get("rhe") or {}
    for side, other in (("home", "away"), ("away", "home")):
        r = rhe.get(side) or []
        if len(r) > 1 and r[1] == 0 and len(a) >= 9: s += 10; tags.append("無安打試合")
    if hs + aw <= 3 and diff and min(hs, aw) == 0: s += 2; tags.append("投手戦")
    if hs + aw >= 15: s += 2; tags.append("打撃戦")
    return s, tags

def bat_line(x):
    t = f'{x["ab"]}打数{x["h"]}安打'
    if x["hr"]: t += f' {x["hr"]}本塁打'
    if x["rbi"]: t += f' {x["rbi"]}打点'
    if x["sb"]: t += f' {x["sb"]}盗塁'
    return t
def pit_line(x, npb):
    o = x["outs"]; t = f'{o // 3}{"回" + str(o % 3) + "/3" if o % 3 else "回"} {x["k"]}奪三振 {x["er"]}自責'
    if npb:
        for k, lab in (("w", "勝"), ("s", "セーブ"), ("hd", "ホールド")):
            if x[k]: t = f'{x[k]}{lab} ' + t
    return t

def build(lg):
    npb = lg == "npb"
    hub = {k: json.load(open(R + f"hub/{lg}_{k}.json", encoding="utf-8"))["players"] for k in ("batter", "pitcher")}
    vids = {k: json.load(open(R + f"hub/videos_{lg}_{k}.json", encoding="utf-8")) for k in ("batter", "pitcher")}
    ids = {k: {norm(p["id"]): p["id"] for p in v} for k, v in hub.items()}
    days, ja = {}, {}
    for kind in KINDS[lg]:
        for f in sorted(glob.glob(ROOT[lg] + kind + "/games/json/2026-*.json*")):
            j = load(f)
            for d, v in j.items():
                if not d.startswith("2026"): continue
                day = days.setdefault(d, {"games": [], "hl": [], "post": kind == "ポストシーズン"})
                day["games"] += [g for g in v if isinstance(g, dict) and (npb or g.get("home") in MLB_TEAM)]
            for d, v in (j.get("highlights") or {}).items():
                if d in days: days[d]["hl"] += [x for x in v if isinstance(x, dict)]
                for x in v:
                    if isinstance(x, dict) and x.get("player_en"): ja[norm(first_last(x["player_en"]))] = x["player"]

    def show(name):
        if npb: return name
        fl = first_last(name)
        return ja.get(norm(fl)) or " ".join(w.capitalize() for w in fl.split())
    def pid(name, kind):
        return ids[kind].get(norm(name if npb else first_last(name)))
    def team(t): return t if npb else MLB_TEAM.get(t, t)

    out, weeks = {}, {}
    for d in sorted(days):
        day = days[d]
        if not day["games"]: continue
        people, games = {}, []      # (kind, team, name) → その日の成績
        week = (dt.date.fromisoformat(d) - dt.timedelta(days=dt.date.fromisoformat(d).weekday())).isoformat()
        w = weeks.setdefault(week, {"p": {}, "games": []})
        for g in day["games"]:
            sc, tags = rate_game(g)
            item = {"h": team(g["home"]), "a": team(g["away"]), "hs": g["homeScore"], "as": g["awayScore"], "tags": tags}
            if g.get("highlight"): item["txt"] = g["highlight"]
            games.append((sc, item)); w["games"].append((sc, d, item))
            for side in ("home", "away"):
                t = team(g[side])
                for b in g.get("batters", {}).get(side, []):
                    x = {"ab": b.get("ab", 0), "h": b.get("h", 0), "hr": b.get("hr", 0), "rbi": b.get("rbi", 0), "sb": b.get("sb", 0), "sc": bat_score(b)}
                    for bag in (people, w["p"]):
                        y = bag.setdefault(("batter", t, b["name"]), dict.fromkeys(x, 0))
                        for k in x: y[k] += x[k]
                for p in g.get("pitchers", {}).get(side, []):
                    r = p.get("result")
                    x = {"outs": outs(p.get("ip")), "k": p.get("k", 0), "er": p.get("er", 0), "w": int(r == "勝"), "s": int(r == "Ｓ"), "hd": int(r == "H"), "sc": pit_score(p)}
                    for bag in (people, w["p"]):
                        y = bag.setdefault(("pitcher", t, p["name"]), dict.fromkeys(x, 0))
                        for k in x: y[k] += x[k]

        def person(key, x, text=None):
            kind, t, name = key
            e = {"n": show(name), "t": t, "k": kind, "line": bat_line(x) if kind == "batter" else pit_line(x, npb)}
            i = pid(name, kind)
            if i: e["id"] = i
            if text: e["txt"] = text
            return e

        stars = []
        for x in day["hl"][:6]:
            en = x.get("player_en")
            want = norm(first_last(en)) if en else norm(x["player"])
            c = [(k, v) for k, v in people.items() if norm(first_last(k[2])) == want]
            if not c: continue
            key, val = max(c, key=lambda kv: kv[1]["sc"])
            e = person(key, val, x.get("detail")); e["n"] = x["player"]
            stars.append(e)
        if not stars:
            stars = [person(k, v) for k, v in sorted(people.items(), key=lambda kv: -kv[1]["sc"])[:5]]

        video = []      # 活躍選手の、当日から2日後までに公開された公式動画
        end = (dt.date.fromisoformat(d) + dt.timedelta(days=2)).isoformat()
        for s in stars:
            c = [v for v in vids[s["k"]].get(s.get("id"), []) if d <= v.get("p", "") <= end]
            if c:
                v = max(c, key=lambda v: v.get("n") or 0)
                if v["v"] not in [y["v"] for y in video]: video.append({"v": v["v"], "t": v["t"], "c": v.get("c", "")})
        games.sort(key=lambda g: -g[0])
        out[d] = {"stars": stars, "games": [g for _, g in games], "best": sum(sc >= 6 for sc, _ in games[:3])}
        if video: out[d]["video"] = video
        if day["post"]: out[d]["post"] = 1

    wk = {}
    for monday, w in weeks.items():
        e = {}
        for kind in ("batter", "pitcher"):
            top = sorted(((k, v) for k, v in w["p"].items() if k[0] == kind), key=lambda kv: -kv[1]["sc"])[:5]
            lst = []
            for k, v in top:
                x = {"n": show(k[2]), "t": k[1], "k": kind, "line": bat_line(v) if kind == "batter" else pit_line(v, npb)}
                if pid(k[2], kind): x["id"] = pid(k[2], kind)
                lst.append(x)
            e[kind] = lst
        e["games"] = [dict(g, d=d) for _, d, g in sorted(w["games"], key=lambda x: (-x[0], x[1]))[:5]]
        wk[monday] = e
    with open(R + f"hub/cal_{lg}.json", "w", encoding="utf-8") as f:
        json.dump({"days": out, "weeks": wk}, f, ensure_ascii=False, separators=(",", ":"))
    st = [s for v in out.values() for s in v["stars"]]
    print(lg, "日", len(out), "週", len(wk), "活躍選手", len(st), "うち選手ページあり", sum("id" in s for s in st), "動画", sum(len(v.get("video", [])) for v in out.values()))

for lg in ("npb", "mlb"): build(lg)
