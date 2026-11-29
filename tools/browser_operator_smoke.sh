#!/usr/bin/env bash
# Only operates on the signed-in disposable inert-SDK acceptance server.
set -euo pipefail
python -c 'import json,urllib.request;assert json.load(urllib.request.urlopen("http://127.0.0.1:8001/__qa",timeout=2))=={"fixture":"inert-sdk-operator-test"}'

b=coderabbit-agent-browser
base=http://127.0.0.1:8001
screens="${QA_SCREEN_DIR:?Set QA_SCREEN_DIR to an empty screenshot directory}"
mkdir -p "$screens"
"$b" open "$base/" >/dev/null
"$b" wait --text "Refresh account and market snapshot"
button(){ "$b" find role button click --name "$1"; }
open(){ "$b" open "$base/$1" >/dev/null; }
waittext(){ "$b" wait --text "$1" --timeout 15000; }
button 'Refresh account and market snapshot'
button 'Pause'
waittext 'SUCCEEDED'
$b wait --text 'Resume' --timeout 15000
button 'Resume'
waittext 'SUCCEEDED'
open positions
waittext 'Manage'
$b eval "window.confirm=()=>true;document.querySelectorAll('details').forEach(d=>d.open=true)"
$b fill 'input[name=amount]' '0.1'
button 'Apply'
$b wait --fn "document.querySelector('tbody')?.rows[0]?.cells[2]?.innerText==='0.1'"
$b select 'select[name=action]' sl
$b fill 'input[name=amount]' '100'
button 'Apply'
$b wait --fn "document.querySelector('tbody')?.rows[0]?.cells[5]?.innerText.startsWith('100.')"
$b select 'select[name=action]' tp
$b fill 'input[name=amount]' '120'
button 'Apply'
$b wait --fn "document.querySelector('tbody')?.rows[0]?.cells[6]?.innerText.startsWith('120.')"
$b screenshot "$screens/synthetic-position.png"
button 'Close'
waittext 'No Open Positions'
button 'Cancel order'
waittext 'Cancellation confirmed by broker history'
open history
waittext 'Review trade'
$b fill 'input[placeholder="Ticket, direction, strategy..."]' '100'
$b eval "Array.from(document.querySelectorAll('tbody details')).find(d=>d.querySelector('summary').textContent.startsWith('Review')).open=true"
$b fill 'textarea[name=note]' 'Synthetic acceptance: checked closing price'
button 'Save decision'
waittext 'Synthetic acceptance: checked closing price'
button 'Save 1 records for export'
waittext 'SUCCEEDED'
open journal
waittext 'Search requests'
$b fill 'input[placeholder="Status, time, symbol or ticket"]' '707'
$b eval "Array.from(document.querySelectorAll('tbody details')).find(d=>d.querySelector('summary').textContent.startsWith('Review')).open=true"
$b select 'select[name=action]' acknowledge
$b fill 'textarea[name=note]' 'Synthetic acceptance: cancellation verified'
$b fill 'input[name=related_trade]' 1
button 'Save decision'
waittext 'Synthetic acceptance: cancellation verified'
$b screenshot "$screens/synthetic-journal.png"
open plans
waittext '#1'
$b eval "window.confirm=()=>true;document.querySelector('details.card').open=true;document.querySelector('details.card details').open=true"
$b select 'select[name=action]' reject
$b fill 'textarea[name=note]' 'Synthetic setup withdrawn'
button 'Save decision'
waittext 'INVALIDATED'
open performance
waittext 'Apply filters'
$b fill 'input[name=strategy]' 'SYNTHETIC'
button 'Apply filters'
button 'Generate and save report'
waittext 'Net realized'
open strategies
waittext 'BUY permitted'
$b eval "window.confirm=()=>true;document.querySelector('article button[aria-pressed]').click()"
waittext 'BUY blocked'
$b eval "Array.from(document.querySelectorAll('article details')).find(d=>d.querySelector('summary').textContent==='Additional volume ceiling').open=true"
$b fill 'article input[type=number]' 0.13
button 'Save limit'
