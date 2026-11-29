#!/usr/bin/env bash
# Requires authenticated shared Preview, BACKTEST, and a disposable synthetic fixture.
set -euo pipefail
: "${RESEARCH_FIXTURE:?directory containing synthetic prices.csv and profile.json}"
key="smoke-$(date +%s)"
base=http://127.0.0.1:8000
browser=coderabbit-agent-browser
"$browser" open "$base/historical-data"
"$browser" eval "Array.from(document.querySelectorAll('details')).find(d=>d.textContent.includes('Reviewed JSON profile')).open=true"
"$browser" fill 'input[name=name]' "$key"
"$browser" upload 'input[name=profile]' "$RESEARCH_FIXTURE/profile.json"
"$browser" upload 'input[name=prices]' "$RESEARCH_FIXTURE/prices.csv"
"$browser" find role button click --name 'Import dataset'
"$browser" wait --text "$key ·" --timeout 2000 >/dev/null 2>&1 || "$browser" wait "a[href='/backtesting?dataset=$key']"
"$browser" open "$base/backtesting?dataset=$key"
"$browser" wait --text 'I reviewed the source'
"$browser" eval "document.querySelector('#configure input[type=checkbox]').click()"
for n in 1 2 3 4 5 6 7; do
 "$browser" eval "(()=>{let b=document.querySelector('#configure .btn-primary');if(b.textContent!=='Continue')throw Error('Wizard did not advance');b.click()})()"
done
"$browser" eval "(()=>{let b=document.querySelector('#configure .btn-primary');if(b.textContent!=='Run Backtest'||b.disabled)throw Error('Cannot launch');b.click()})()"
for n in {1..90}; do
  if "$browser" snapshot | grep -F "$key · completed" >/dev/null; then break; fi
  sleep 1
done
"$browser" snapshot | grep -F "$key · completed" >/dev/null
"$browser" eval "(()=>{const table=document.querySelector('#ledger table'),row=table?.tBodies[0].rows[0];if(!row||row.cells.length!==table.tHead.rows[0].cells.length)throw Error('Fixture ledger rows must have one cell per header');row.querySelector('button').click()})()"
"$browser" wait --text 'Execution history ·'
"$browser" find role button click --name 'Pin to comparison'
ref=$("$browser" snapshot -i | sed -n 's/.*button "summary.pdf" \[ref=\(e[0-9]*\)\].*/\1/p' | head -1)
test -n "$ref"
"$browser" download "@$ref" "/tmp/$key.pdf"
test -s "/tmp/$key.pdf"
