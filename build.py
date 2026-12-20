"""朝6時のニュース帳: data/*.json をまとめて index.html を作る。
使い方:  python build.py
- data/YYYY-MM-DD.json が1日1号。新しい日付が先頭に並ぶ。
- index.html はダブルクリックでも開ける(サーバー不要)。
"""
import json, sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).parent
CATS = {"tech", "politics", "science", "business"}
REGIONS = {"jp", "world"}


def check(issue, name):
    errs = []
    for k in ("date", "items"):
        if k not in issue:
            errs.append(f"{name}: '{k}' がありません")
    for n, it in enumerate(issue.get("items", []), 1):
        where = f"{name} #{n} {it.get('title', '')[:20]}"
        if it.get("cat") not in CATS:
            errs.append(f"{where}: cat は {sorted(CATS)} のどれか")
        if it.get("region") not in REGIONS:
            errs.append(f"{where}: region は jp / world")
        for k in ("title", "summary", "tag"):
            if not it.get(k):
                errs.append(f"{where}: '{k}' が空")
        if not it.get("sources") or not all(s.get("url", "").startswith("http") for s in it["sources"]):
            errs.append(f"{where}: sources に URL が必要")
        for f in it.get("facts", []):
            if not (f.get("v") and f.get("l")):
                errs.append(f"{where}: facts は {{\"v\": 数字, \"l\": 説明}} の形で")
        for t in it.get("terms", []):
            if not (t.get("w") and t.get("d")):
                errs.append(f"{where}: terms は {{\"w\": 用語, \"d\": 解説}} の形で")
    return errs


def main():
    issues, errs = [], []
    for p in sorted((HERE / "data").glob("*.json"), reverse=True):
        issue = json.loads(p.read_text(encoding="utf-8"))
        errs += check(issue, p.name)
        issues.append(issue)
    if errs:
        print("データに問題があります:\n  " + "\n  ".join(errs))
        sys.exit(1)
    tpl = (HERE / "template.html").read_text(encoding="utf-8")
    data = json.dumps(issues, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    dump = lambda name: json.dumps(json.loads((HERE / "ref" / name).read_text(encoding="utf-8")), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = (tpl.replace("/*__DATA__*/[]", data)
              .replace("/*__GLOSSARY__*/{}", dump("glossary.json"))
              .replace("/*__MEDIA__*/[]", dump("media.json")))
    (HERE / "index.html").write_text(out, encoding="utf-8")
    latest = issues[0] if issues else {}
    counts = {c: sum(1 for it in latest.get("items", []) if it["cat"] == c) for c in ("tech", "politics", "science", "business")}
    print(f"index.html を作りました: {len(issues)}号 / 最新 {latest.get('date')} {counts}")


if __name__ == "__main__":
    main()
