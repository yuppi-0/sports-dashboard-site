#!/usr/bin/env python3
"""公式YouTubeチャンネル(リーグ・クラブ・DAZN Japan)の投稿一覧を YouTube Data API v3 で取り、
タイトルに選手名がある動画を soccer/hub/videos.json に書く。検索APIは使わない(投稿一覧は50本で1ユニット)。
APIキーは実行環境(プロキシ)が付けるので、スクリプトには書かない。
使い方: python soccer/scripts/collect_videos.py  のあと python soccer/scripts/build_player_hub.py
"""
import json, re, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = "https://www.googleapis.com/youtube/v3/"
PER_PLAYER = 8
CHANNELS = "DAZNJapan premierleague LaLiga bundesliga seriea Ligue1 mancity LiverpoolFC arsenal manutd chelseafc TottenhamHotspur realmadrid FCBarcelona atleticodemadrid FCBayern bvb PSG inter juventus acmilan sscnapoli OfficialBHAFC OfficialCPFC LeedsUnited RealSociedadTV Eintracht Mainz05 SCFreiburg AVFCOfficial ASMonaco NUFC".split()
# 姓や愛称だけで題名に出る注目選手(ほかの選手は氏名がそろった題名だけ)
ALIAS = {"Erling Haaland": ["haaland"], "Mohamed Salah": ["salah"], "Bukayo Saka": ["saka"], "Lamine Yamal": ["yamal"], "Kylian Mbappé": ["mbappe"], "Vinícius Júnior": ["vinicius", "vini jr"],
         "Jude Bellingham": ["bellingham"], "Pedri": ["pedri"], "Raphinha": ["raphinha"], "Robert Lewandowski": ["lewandowski", "lewy"], "Harry Kane": ["kane"], "Michael Olise": ["olise"],
         "Ousmane Dembélé": ["dembele"], "Khvicha Kvaratskhelia": ["kvaratskhelia", "kvara"], "Achraf Hakimi": ["hakimi"], "Florian Wirtz": ["wirtz"], "Martin Ødegaard": ["odegaard"],
         "Virgil van Dijk": ["van dijk"], "Bruno Fernandes": ["bruno fernandes"], "Cole Palmer": ["cole palmer", "palmer"], "Alexander Isak": ["isak"], "Jamal Musiala": ["musiala"],
         "Joshua Kimmich": ["kimmich"], "Lautaro Martínez": ["lautaro"], "Kenan Yildiz": ["yildiz"], "Scott McTominay": ["mctominay"], "Gianluigi Donnarumma": ["donnarumma"],
         "Thibaut Courtois": ["courtois"], "Federico Valverde": ["valverde"], "Rayan Cherki": ["cherki"], "Julián Álvarez": ["julian alvarez"],
         "Kaoru Mitoma": ["mitoma"], "Takefusa Kubo": ["kubo", "take kubo"], "Wataru Endo": ["wataru endo"]}
SKIP = re.compile(r"interview|press conference|presser|training|quiz|challenge|unboxing|fifa 2\d|fc 2\d|efootball|trailer|podcast|q&a|reacts?\b|インタビュー|会見|クイズ|ゲーム", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s.replace("ø", "o").replace("Ø", "O").replace("ı", "i"))
    return re.sub(r"\s+", " ", "".join(c for c in s if not "\u0300" <= c <= "\u036f")).lower()


def api(path, **q):
    for t in range(3):
        try:
            with urllib.request.urlopen(API + path + "?" + urllib.parse.urlencode(q), timeout=40) as r:
                return json.load(r)
        except Exception as e:
            code = getattr(e, "code", None)
            if code in (403, 404):
                print("  失敗", path, code); return {}
            time.sleep(3 * (t + 1))
    return {}


def main():
    videos = []
    for h in CHANNELS:
        d = api("channels", part="snippet,statistics,contentDetails", forHandle="@" + h)
        c = (d.get("items") or [None])[0]
        if not c or int(c["statistics"].get("subscriberCount", 0)) < 10000:      # 同じ名前の別チャンネルを避ける
            print(h, "見つからないので飛ばす"); continue
        title, pl, tok, n = c["snippet"]["title"], c["contentDetails"]["relatedPlaylists"]["uploads"], None, 0
        limit = 5000 if h == "DAZNJapan" else 1500
        while n < limit:
            d = api("playlistItems", part="snippet", playlistId=pl, maxResults=50, **({"pageToken": tok} if tok else {}))
            for i in d.get("items", []):
                s = i["snippet"]
                videos.append((s["resourceId"]["videoId"], s["title"], title, s.get("publishedAt", "")[:10]))
                n += 1
            tok = d.get("nextPageToken")
            if not tok:
                break
        print(h, title, n, flush=True)
    videos = sorted({v[0]: v for v in videos if not SKIP.search(v[1]) and v[1] not in ("Private video", "Deleted video")}.values(), key=lambda v: v[3], reverse=True)
    # 題名の単語の並びから選手名を引く
    names = {}
    for pid, ja, en, *_ in json.load(open(ROOT / "docs/soccer/data/hub/players.json", encoding="utf-8"))["players"]:
        keys = {norm(en)} if " " in en else set()
        keys |= {norm(a) for a in ALIAS.get(en, [])}
        for k in keys:
            names.setdefault(k, set()).add(pid)
        if re.search("[ぁ-んァ-ヶ一-龠]", ja) and len(ja) >= 4:
            names.setdefault("ja:" + ja.replace("・", ""), set()).add(pid)
    ja_keys = [(k[3:], v) for k, v in names.items() if k.startswith("ja:")]
    out = {}
    for v in videos:
        words = re.findall(r"[a-z0-9]+(?:['-][a-z0-9]+)*", re.sub(r"'s\b", "", norm(v[1]).replace("’", "'")))
        hits = set()
        for size in (1, 2, 3, 4):
            for i in range(len(words) - size + 1):
                found = names.get(" ".join(words[i:i + size]))
                if found and len(found) == 1:      # 同じ名前の選手が2人いるときは付けない
                    hits |= found
        if re.search("[ぁ-んァ-ヶ一-龠]", v[1]):
            plain = v[1].replace("・", "").replace(" ", "")
            for k, ids in ja_keys:
                if k in plain and len(ids) == 1:
                    hits |= ids
        if len(hits) > 4:      # 大勢をまとめた動画は付けない
            continue
        for pid in hits:
            if len(out.get(pid, [])) < PER_PLAYER:
                out.setdefault(pid, []).append(list(v))
    (ROOT / "soccer/hub/videos.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("動画", len(videos), "本 / 動画のある選手", len(out))


if __name__ == "__main__":
    main()
