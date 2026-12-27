#!/bin/bash
# Build a temporary Korean/English fixture using macOS system voices.
set -euo pipefail
cd "$(dirname "$0")/.."
folder=$(mktemp -d "$PWD/work/desktop/language.XXXXXX")
app="$PWD/outputs/desktop/NotaScribe.app/Contents/MacOS/NotaScribe"
say -v Yuna -o "$folder/ko.aiff" '오늘은 강화 학습에서 보상과 상태가 어떤 역할을 하는지 살펴보겠습니다.'
say -v Samantha -o "$folder/en.aiff" 'The agent chooses an action and receives a reward from the environment.'
(cd "$folder" && zip -q pair.zip ko.aiff en.aiff)
"$app" --smoke "$folder/check" "$folder/pair.zip" --language=ko "$folder/ko.aiff" --language=en --deep "$folder/en.aiff"
work/desktop/venv/bin/python - "$folder/check" <<'PY'
import json,sys
from pathlib import Path
jobs=json.loads((Path(sys.argv[1])/'jobs.json').read_text())
assert [j['language'] for j in jobs]==['auto','ko','en']
assert all(j['state']=='Done' for j in jobs),jobs
pair=Path(jobs[0]['result'])
for i,(name,term) in enumerate([('ko','강화'),('en','agent')],1):
    for path in (next(pair.glob(name+' *.txt')),Path(jobs[i]['result'])):
        assert term in path.read_text().casefold(),path
print('Verified Auto, Korean, English, a multi-track ZIP and full review.')
PY
