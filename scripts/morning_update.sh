#!/bin/bash
# 毎朝6:00（launchd）：全国キャンペーンを調べ直して data/deals.json を更新 → 検査 → push。
# push すると GitHub Actions が作り直して公開する。検査NGなら push しない（前日の版のまま）。
set -u
cd "$(dirname "$0")/.."
LOG=logs/$(date +%F).log; mkdir -p logs
exec >>"$LOG" 2>&1
echo "== $(date) start"
git pull --ff-only -q || { echo "pull NG"; exit 1; }
python3 scripts/build.py --prune --check >/dev/null || { echo "prune/check NG（昨日の版で止める）"; git checkout -- data; exit 1; }
cp data/deals.json /tmp/deals_before.json
claude -p "$(cat update/PROMPT.md)" --model sonnet \
  --allowedTools "Read,Edit,Write,WebSearch,WebFetch,Bash(python3 scripts/build.py --check)" \
  --max-turns 80 || echo "claude 失敗"
if python3 scripts/build.py --check; then
  git add data && git commit -qm "deals: $(date +%F) 朝の更新" && git push -q && echo "push OK"
else
  echo "check NG → 元に戻す"; cp /tmp/deals_before.json data/deals.json
fi
echo "== $(date) end"
