#!/usr/bin/env python3
"""今日の知らなきゃ損ボード：data/deals.json を検査して dist/ に公開用ファイルを作る。

  python3 scripts/build.py            # 検査＋dist/ を作る
  python3 scripts/build.py --check    # 検査だけ（毎朝の更新で push する前に通す）
  python3 scripts/build.py --prune    # 締切から3日以上過ぎた案件を data/archive.json へ移す

公開URLは環境変数 SITE_URL（無ければ site.json の siteUrl）。
"""
import datetime as dt
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "deals.json"
ARCHIVE = ROOT / "data" / "archive.json"
REGISTRY = ROOT / "data" / "id_registry.json"
TEMPLATE = ROOT / "src" / "template.html"
STATIC = ROOT / "static"
DIST = ROOT / "dist"
JST = dt.timezone(dt.timedelta(hours=9))

GENRES = {"food", "cvs", "point", "daily"}
FORMS = {"誰でも", "全員プレゼント", "先着", "抽選"}
EFFORTS = {"なし", "登録あり", "応募あり", "買い物が条件"}
IMPACT_TEXT = {1: "ちょっと", 2: "まあまあ", 3: "かなり"}
REQUIRED = ["id", "title", "genre", "benefit", "discountPct", "discountText", "impact",
            "impactText", "form", "deadline", "deadlineNote", "effort", "area", "national",
            "addedAt", "steps", "note", "url"]
WEEK = "月火水木金土日"
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,80}$")


def today_jst():
    return dt.datetime.now(JST).date()


def ymd(s, field, did, errs):
    try:
        return dt.date.fromisoformat(s)
    except Exception:
        errs.append(f"{did}: {field} が YYYY-MM-DD ではない（{s!r}）")
        return None


def validate(doc):
    errs, warns = [], []
    deals = doc.get("deals")
    if not isinstance(deals, list) or not deals:
        return ["deals が空"], warns
    ymd(doc.get("updatedAt", ""), "updatedAt", "(全体)", errs)
    seen = set()
    registry = json.loads(REGISTRY.read_text("utf8")) if REGISTRY.exists() else {}
    for d in deals:
        did = d.get("id", "(idなし)")
        for k in REQUIRED:
            if k not in d:
                errs.append(f"{did}: {k} が無い")
        if errs and any(e.startswith(did + ":") for e in errs):
            continue
        if not ID_RE.match(did):
            errs.append(f"{did}: id は英小文字・数字・ハイフンだけ")
        if did in seen:
            errs.append(f"{did}: id が重複")
        seen.add(did)
        if d["genre"] not in GENRES:
            errs.append(f"{did}: genre は food/cvs/point/daily だけ（{d['genre']}）")
        if d["national"] is not True or d["area"] != "全国":
            errs.append(f"{did}: 全国向けだけ載せる（national=true・area=全国）")
        if d["form"] not in FORMS:
            errs.append(f"{did}: form が不正（{d['form']}）")
        if d["effort"] not in EFFORTS:
            errs.append(f"{did}: effort が不正（{d['effort']}）")
        if d["impact"] not in IMPACT_TEXT:
            errs.append(f"{did}: impact は 1〜3")
        elif d["impactText"] != IMPACT_TEXT[d["impact"]]:
            errs.append(f"{did}: impactText は「{IMPACT_TEXT[d['impact']]}」")
        p = d["discountPct"]
        if p is not None and not (isinstance(p, (int, float)) and 0 < p <= 100):
            errs.append(f"{did}: discountPct は 1〜100 か null")
        if not str(d["url"]).startswith("https://"):
            errs.append(f"{did}: url は https:// で始める")
        if not isinstance(d["steps"], list) or not d["steps"]:
            errs.append(f"{did}: steps が空")
        dl = ymd(d["deadline"], "deadline", did, errs)
        ad = ymd(d["addedAt"], "addedAt", did, errs)
        if dl and ad and ad > dl:
            warns.append(f"{did}: addedAt が締切より後")
        # id を変えて載せ直していないか（閲覧者の「やった」が消える）
        for old_id, title in registry.items():
            if title == d["title"] and old_id != did:
                errs.append(f"{did}: 同じタイトルが id「{old_id}」で載っていた。id を戻す")
    return errs, warns


def board_updated(doc):
    d = dt.date.fromisoformat(doc["updatedAt"])
    return f"{d.year}年{d.month}月{d.day}日（{WEEK[d.weekday()]}）更新 · 4ジャンル"


def update_registry(doc):
    reg = json.loads(REGISTRY.read_text("utf8")) if REGISTRY.exists() else {}
    for d in doc["deals"]:
        reg.setdefault(d["id"], d["title"])
    REGISTRY.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", "utf8")


def prune(doc, days=3):
    t = today_jst()
    keep, gone = [], []
    for d in doc["deals"]:
        (gone if (t - dt.date.fromisoformat(d["deadline"])).days >= days else keep).append(d)
    if gone:
        arc = json.loads(ARCHIVE.read_text("utf8")) if ARCHIVE.exists() else []
        arc.extend(gone)
        ARCHIVE.write_text(json.dumps(arc, ensure_ascii=False, indent=2) + "\n", "utf8")
        doc["deals"] = keep
        DATA.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", "utf8")
    print(f"prune: {len(gone)}件を archive へ／残り {len(keep)}件")


def build(doc):
    site = json.loads((ROOT / "site.json").read_text("utf8"))
    url = (os.environ.get("SITE_URL") or site["siteUrl"]).rstrip("/")
    t = today_jst()
    # 公開ページには「まだ締切前」のものだけ入れる（画面側でも期限切れは隠す）
    live = [d for d in doc["deals"] if dt.date.fromisoformat(d["deadline"]) >= t - dt.timedelta(days=1)]
    label = board_updated(doc)
    desc = site["description"]
    ver = dt.datetime.now(JST).strftime("%Y%m%d%H%M")
    js = json.dumps(live, ensure_ascii=False, indent=2).replace("</", "<\\/")
    html = TEMPLATE.read_text("utf8")
    for k, v in {
        "__DEALS_JSON__": js,
        "__BOARD_UPDATED_JSON__": json.dumps(label, ensure_ascii=False),
        "__BOARD_UPDATED_TEXT__": label,
        "__DESC__": desc,
        "__SITE_URL__": url,
        "__VER__": ver,
    }.items():
        html = html.replace(k, v)
    left = re.findall(r"__[A-Z_]+__", html)
    if left:
        sys.exit(f"埋め忘れ: {left}")
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    (DIST / "index.html").write_text(html, "utf8")
    for f in STATIC.iterdir():
        if f.is_file():
            shutil.copy2(f, DIST / f.name)
    (DIST / "deals.json").write_text(json.dumps({"updatedAt": doc["updatedAt"], "deals": live},
                                                ensure_ascii=False, indent=2), "utf8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {url}/sitemap.xml\n", "utf8")
    (DIST / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"<url><loc>{url}/</loc><lastmod>{doc['updatedAt']}</lastmod><changefreq>daily</changefreq></url></urlset>\n",
        "utf8")
    (DIST / ".nojekyll").write_text("", "utf8")
    for need in ["ogp.png", "apple-touch-icon.png"]:
        if not (DIST / need).exists():
            print(f"注意: static/{need} がまだ無い（チャッピーで作って static/ に置く）")
    print(f"build: {len(live)}件 → dist/  {label}  {url}")


def main():
    doc = json.loads(DATA.read_text("utf8"))
    if "--prune" in sys.argv:
        prune(doc)
        doc = json.loads(DATA.read_text("utf8"))
    errs, warns = validate(doc)
    for w in warns:
        print("注意:", w)
    if errs:
        print("\n".join("NG: " + e for e in errs))
        sys.exit(1)
    upd = dt.date.fromisoformat(doc["updatedAt"])
    if (today_jst() - upd).days > 2:
        print(f"注意: updatedAt が {upd}（2日より前）。毎朝の更新が止まっていないか見る")
    print(f"check OK: {len(doc['deals'])}件")
    if "--check" in sys.argv:
        return
    update_registry(doc)
    build(doc)


if __name__ == "__main__":
    main()
