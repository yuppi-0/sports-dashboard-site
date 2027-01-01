#!/usr/bin/env python3
"""日本語版Wikipediaの記事の成績表とタイトル欄(stats.json.gz)から、soccer/hub/stats.json を作る。
rows: [シーズン, クラブ, リーグ戦の出場, 得点] / awards: [賞の名前, [年やシーズン]](個人の賞だけ)
使い方: python soccer/scripts/parse_stats.py <stats.json.gz>
"""
import gzip, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEASON = re.compile(r"^((?:19|20)\d\d)(?:\s*[-–/]\s*(?:\d\d)?(\d\d))?年?(?:度|シーズン)?$")


def plain(s):
    s = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"\{\{(?:仮リンク|[Ii]ll2|ill)\|([^|{}]*)[^{}]*\}\}", r"\1", s)
    s = re.sub(r"\{\{(?:[Nn]owrap)\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", r"\1", s)
    for _ in range(3):
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:ファイル|File|画像):[^\]]*\]\]", "", s, flags=re.I)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return re.sub(r"'{2,}|<br\s*/?>|<[^>]+>|&nbsp;", " ", s)


def grid(table):
    """表をマス目にする(rowspan・colspan を展開)"""
    rows, out, carry = re.split(r"\n\s*\|-[^\n]*", plain(table)), [], {}
    for raw in rows:
        cells = []
        for line in raw.split("\n"):
            line = line.strip()
            if line.startswith(("{|", "|}", "|+")):
                continue
            if line.startswith(("|", "!")):
                for c in re.split(r"\|\||!!", line[1:]):
                    rs, cs, head = 1, 1, line[0] == "!"
                    m = re.match(r"^([^|]*=[^|]*)\|(.*)$", c)
                    if m:
                        a, c = m[1], m[2]
                        rs = int((re.search(r'rowspan\s*=\s*"?(\d+)', a) or [0, 1])[1])
                        cs = int((re.search(r'colspan\s*=\s*"?(\d+)', a) or [0, 1])[1])
                    cells.append([c.strip(), rs, cs])
            elif cells and line:
                cells[-1][0] = (cells[-1][0] + " " + line).strip()
        if not cells:
            continue
        row, col, it = [], 0, iter(cells)
        cell = next(it, None)
        while cell is not None or any(k >= col for k in carry):
            if col in carry:
                text, left = carry[col]
                row.append(text)
                if left > 1:
                    carry[col] = (text, left - 1)
                else:
                    del carry[col]
                col += 1
                continue
            if cell is None:
                row.append("")
                col += 1
                continue
            for _ in range(min(cell[2], 30)):
                row.append(cell[0])
                if cell[1] > 1:
                    carry[col] = (cell[0], cell[1] - 1)
                col += 1
            cell = next(it, None)
        out.append(row)
    return out


def season_of(s):
    m = SEASON.match(s.strip())
    return (f"{m[1]}-{m[2]}" if m[2] else m[1]) if m else None


def stat_rows(table):
    g = grid(table)
    first = next((i for i, r in enumerate(g) if any(season_of(c) for c in r)), None)
    if not first:
        return []
    width = max(len(r) for r in g[:first])
    head = [" ".join(dict.fromkeys(r[i] for r in g[:first] if i < len(r))) for i in range(width)]
    find = lambda pat, cond=lambda h: True: next((i for i, h in enumerate(head) if re.search(pat, h) and cond(h)), None)
    ys, cl = find("シーズン|年度|^年$"), find("クラブ|チーム")
    league = lambda h: "リーグ戦" in h
    ap = find("出場|試合", league)
    go = find("得点|ゴール", league)
    if ap is None:      # 「リーグ戦」の見出しがない表は、カップ戦の列がないものだけ
        if any("カップ" in h for h in head):
            return []
        ap, go = find("出場|試合"), find("得点|ゴール")
    if None in (ys, cl, ap, go):
        return []
    out = []
    for r in g[first:]:
        if len(r) <= max(ys, cl, ap, go):
            continue
        y, club = season_of(r[ys]), re.sub(r"\s+", " ", r[cl]).strip(" →")
        a, b = r[ap].strip(), r[go].strip()
        if y and club and not re.search("通算|合計|総", club) and re.fullmatch(r"\d{1,3}", a) and len(club) <= 30:
            out.append([y, club, int(a), int(b) if re.fullmatch(r"\d{1,3}", b) else 0])
    return out


def jp_rows(text):
    """日本語版の「サッカー選手国内成績表」テンプレートの表。列: 年度・クラブ・背番号・リーグ・出場・得点…"""
    out = []
    for body in re.findall(r"\{\{サッカー選手国内成績表 top[^\n]*\n(.*?)(?=\{\{サッカー選手国内成績表 通算|^\|\}|\Z)", text, re.S | re.M):
        body = re.sub(r"^\{\{サッカー選手国内成績表[^\n]*$", "|-", body, flags=re.M)
        for r in grid(body):
            if len(r) < 6:
                continue
            y, club = season_of(r[0]), re.sub(r"\s+", " ", r[1]).strip(" →")
            a, b = r[4].strip(), r[5].strip()
            if y and club and re.fullmatch(r"\d{1,3}", a) and len(club) <= 30:
                out.append([y, club, int(a), int(b) if re.fullmatch(r"\d{1,3}", b) else 0])
    return out


def awards(text):
    m = re.search(r"={3,}\s*個人[^=\n]*={3,}(.*?)(?=\n={2,3}[^=]|\Z)", text, re.S) or re.search(r"\n;\s*個人[^\n]*\n(.*?)(?=\n;|\n=|\Z)", text, re.S)
    body, strict = (m[1], False) if m else (text, True)
    out = []
    for line in body.split("\n"):
        t = re.sub(r"\s+", " ", plain(line)).strip(" *:;・")
        if not t or re.search("月間|週間|栄誉賞|市民|県民|=", t):
            continue
        if strict and not re.search("得点王|ベストイレブン|MVP|最優秀|アシスト王|新人王|バロンドール|ゴールデン|ワールドイレブン", t):
            continue
        parts = re.split(r"[:：]", t, maxsplit=1) if re.search(r"[:：]", t) else re.split(r"(?=[（(]?(?:19|20)\d\d)", t, maxsplit=1)
        if len(parts) < 2:
            continue
        name = re.sub(r"[（(][^（）()]*[）)]|\d回|受賞|\s*[（(]\s*$", "", parts[0]).strip(" ・-–（(")
        when = [f"{a}-{b}" if b else a for a, b in re.findall(r"((?:19|20)\d\d)(?:[-–/](?:\d\d)?(\d\d)(?!\d))?", parts[1])]
        if 2 < len(name) <= 30 and when:
            out.append([name, when[:12]])
    return out[:30]


def main():
    A = json.load(gzip.open(sys.argv[1], "rt", encoding="utf-8"))
    out = {}
    for title, a in A.items():
        rows = {}
        text = a.get("stats", "")
        tables = a["tables"] + re.findall(r"^\{\|.*?^\|\}", text, re.S | re.M)
        for r in jp_rows(text) + [r for t in tables for r in stat_rows(t)]:
            rows.setdefault((r[0], r[1]), r)
        aw = awards(a["awards"])
        if rows or aw:
            out[title] = {"rows": list(rows.values()), "awards": aw}
    (ROOT / "soccer/hub/stats.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(out), "人 / 成績表", sum(bool(v["rows"]) for v in out.values()), "個人の賞", sum(bool(v["awards"]) for v in out.values()))


if __name__ == "__main__":
    main()
