# 今日の知らなきゃ損ボード（一般公開版）
- data/deals.json …案件（id は変えない）／src/template.html …画面／static/ …favicon・ogp.png
- `python3 scripts/build.py` → dist/（検査NGなら作らない）。`--check` 検査だけ、`--prune` 締切3日過ぎを archive へ
- 公開：GitHub Pages（.github/workflows/deploy.yml。push と毎朝5:30JSTに作り直し）
- 毎朝の更新：scripts/morning_update.sh（Macのlaunchd 6:00・claude -p Sonnet が update/PROMPT.md どおり調べて直す→検査→push）
- 未：公開のOK待ち（2026-12-24）。OK後 ①GitHubに公開リポ作成 ②Pages有効化 ③ogp.png・apple-touch-icon.png をチャッピーで作る ④launchd登録 ⑤本体リポの .gitignore に deals_board/
