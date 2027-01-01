"""年度別成績の表がまだ取れていないNPB選手を、Wikipedia(日本語版)の検索も使って探す。GitHub Actions 上で実行する。
どのページがその選手かは、取ったあとに手元の成績との一致で判定する(ここでは候補の節を集めるだけ)。"""
import json, re, sys, time, unicodedata
sys.path.insert(0, "tools/wiki")
from fetch import api, pages
from years import sections

H = "docs/baseball/data/hub/"
load = lambda f: json.load(open(f, encoding="utf-8"))
VARIANT = str.maketrans("髙﨑邊邉濵濱德瀨栁𠮷", "高崎辺辺浜浜徳瀬柳吉")

def main():
    todo, teams, last = {}, {}, {}
    for kind in ("pitcher", "batter"):
        wy = load(H + f"wy_npb_{kind}.json")
        for p in load(H + f"npb_{kind}.json")["players"]:
            w = wy.get(p["id"])
            if not w or all(r.get("own") for r in w["rows"]):
                todo.setdefault(p["id"], (p["name"], kind)); teams[p["id"]] = p["seasons"][-1].get("t"); last[p["id"]] = p["seasons"][-1]["y"]
    todo = dict(sorted(todo.items(), key=lambda kv: -last[kv[0]]))      # 今の選手から調べる
    print("対象", len(todo), flush=True)
    start = time.time(); cand = {}
    for i, (name, kind) in todo.items():      # まず、名前と「(野球)」などの付いた名前をまとめて確かめる(1回で50件)
        base = re.sub(r"[\s　]|[（(].*?[）)]", "", name)
        short = re.sub(r"^[A-Za-zＡ-Ｚａ-ｚ]+[.．・]", "", base)
        titles = []
        for t in dict.fromkeys([base, base.translate(VARIANT), short]):
            titles += [t, t + " (野球)", t + " (投手)", t + " (内野手)", t + " (外野手)", t + " (捕手)"]
        cand[i] = (list(dict.fromkeys(titles)), short, "投手" if kind == "pitcher" else "野手")
    first = sorted({t for ts, _, _ in cand.values() for t in ts})
    print("候補のページ名", len(first), flush=True)
    got = pages("ja.wikipedia.org", first, prop="revisions", rvprop="content", rvslots="main")
    print("直接の取得", len(got), "ページ", int(time.time() - start), "秒", flush=True)
    TEAM = {"巨人": "読売ジャイアンツ", "阪神": "阪神タイガース", "中日": "中日ドラゴンズ", "DeNA": "横浜DeNAベイスターズ", "横浜": "横浜ベイスターズ", "広島": "広島東洋カープ", "ヤクルト": "ヤクルトスワローズ",
            "ソフトバンク": "ソフトバンクホークス", "日本ハム": "日本ハムファイターズ", "ロッテ": "千葉ロッテマリーンズ", "楽天": "東北楽天ゴールデンイーグルス", "西武": "西武ライオンズ", "オリックス": "オリックス・バファローズ"}
    extra = {}
    for n, (i, (ts, short, role)) in enumerate(cand.items()):      # チーム名を加えて、広めに検索する
        if time.time() - start > 2700: print("検索は時間切れ", n, flush=True); break
        j = api("ja.wikipedia.org", action="query", list="search", srsearch=f"{short} {TEAM.get(teams.get(i), '')} 野球選手", srlimit="20", srprop="")
        v = short.translate(VARIANT)
        extra[i] = [x["title"] for x in j.get("query", {}).get("search", []) if v[:2] in x["title"].translate(VARIANT) or v[-2:] in x["title"].translate(VARIANT)][:6]
        if n % 50 == 0: print("検索", n, flush=True)
    more = sorted({t for ts in extra.values() for t in ts} - set(first))
    print("検索で増えたページ名", len(more), flush=True)
    got.update(pages("ja.wikipedia.org", more, prop="revisions", rvprop="content", rvslots="main"))
    cand = {i: list(dict.fromkeys(ts + extra.get(i, []))) for i, (ts, _, _) in cand.items()}
    out = {"pages": {}, "cand": {}}
    for i, ts in cand.items():
        for t in ts:
            try: page = got[t]; text = page["revisions"][0]["slots"]["main"]["content"]
            except (KeyError, IndexError): continue
            sec = sections(text)
            if not sec: continue
            born = re.search(r"\{\{(?:生年月日と年齢|生年月日|[Bb]irth date and age)\|(\d{4})\|(\d+)\|(\d+)", text)
            out["pages"][page["title"]] = {"born": "-".join(f"{int(x):02d}" for x in born.groups()) if born else None, "text": sec}
            if page["title"] not in out["cand"].setdefault(i, []): out["cand"][i].append(page["title"])
    print("候補が見つかった選手", len(out["cand"]), "ページ", len(out["pages"]))
    json.dump(out, open("tools/wiki/years_more.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__": main()
