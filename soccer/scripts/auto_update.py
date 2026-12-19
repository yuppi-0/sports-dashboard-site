"""PC上で、WhoScoredの取得 → 結合xlsx → データリポジトリへpush までを1本で行う。
push後は、GitHub Actions の soccer-update（毎週火曜 JST 12:00）が、サイトのカードJSONを作り直す。

使い方（例）:
    python soccer/scripts/auto_update.py --data-repo ~/sports-dashboard-data
    --season 2025   開幕年を指定（省略時は、いま進行中のシーズン）
    --leagues Premier LaLiga   対象リーグ（省略で全リーグ）

定期実行の例:
    Mac/Linux (cron, 毎週火曜10時):  0 10 * * 2  cd ~/sports-dashboard-site && python3 soccer/scripts/auto_update.py --data-repo ~/sports-dashboard-data >> ~/soccer_auto.log 2>&1
    Windows: タスクスケジューラで上のコマンドを毎週火曜10時に実行
前提: pip install soccerdata pandas numpy openpyxl / データリポジトリをcloneして push できる状態。
CAPTCHAが出て取得に失敗した日は、何もpushせず異常終了する（次の日にまた試す）。
"""
import argparse
import datetime as dt
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(cmd, cwd=None):
    print("+", " ".join(map(str, cmd)), flush=True)
    return subprocess.run(cmd, cwd=cwd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-repo", required=True, help="sports-dashboard-data のclone先")
    ap.add_argument("--season", type=int, help="開幕年（省略で進行中のシーズン）")
    ap.add_argument("--leagues", nargs="*")
    a = ap.parse_args()

    today = dt.date.today()
    season = a.season or (today.year if today.month >= 7 else today.year - 1)
    repo = Path(a.data_repo).expanduser()
    out = HERE.parent / "output"

    cmd = [sys.executable, str(HERE / "run.py"), "--seasons", str(season), "--out", str(out)]
    if a.leagues:
        cmd += ["--leagues", *a.leagues]
    run(cmd)  # 取得済みの試合は取り直さず、新しく終わった試合だけ足す

    run(["git", "pull", "--rebase", "-q"], cwd=repo)  # 先に最新を取り込む（コピー後だと作業ツリーが汚れてpullできない）
    src = out / "結合" / f"{season}年"
    dst = repo / "soccer" / f"{season}年"
    dst.mkdir(parents=True, exist_ok=True)
    files = list(src.glob("all_leagues_*.xlsx"))
    if not files:
        sys.exit(f"結合xlsxが見つかりません: {src}")
    for f in files:
        shutil.copy2(f, dst / f.name)

    run(["git", "add", f"soccer/{season}年"], cwd=repo)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=repo).returncode == 0:
        print("変更なし")
        return
    run(["git", "commit", "-q", "-m", f"サッカー自動取得: {today} ({season})"], cwd=repo)
    run(["git", "push", "-q"], cwd=repo)
    print("push完了。サイト側は火曜12:00(JST)の自動更新で反映されます")


if __name__ == "__main__":
    main()
