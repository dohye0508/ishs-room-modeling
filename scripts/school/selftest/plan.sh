#!/bin/sh
# 구조 뷰어 화면: sh selftest/plan.sh 이름 "쿼리" [가로,세로]  /  검사: sh selftest/plan.sh test "test=1"
cd "$(dirname "$0")/.."; E="/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"; SP="$(cygpath -m "${TEMP:-/tmp}")/school_edge"; mkdir -p "$SP" out_school/shots
[ "$1" = test ] && X="--dump-dom" || X="--screenshot=$(cygpath -m "$PWD")/out_school/shots/$1.png"
timeout 60 "$E" --headless=new --use-angle=d3d11 --ignore-gpu-blocklist --no-first-run --disable-extensions --disable-sync --disable-background-networking --disable-component-update --no-default-browser-check --user-data-dir="$SP/plan_$1" --window-size=${3:-1500,900} --enable-logging=stderr --virtual-time-budget=20000 $X "http://127.0.0.1:8778/selftest/plan.html?$2" 2>"$SP/plan_$1.log" | python -c "import sys,re; d=sys.stdin.buffer.read().decode('utf-8','replace'); m=re.search(r'<pre id=.out.>(.*?)</pre>', d, re.S); sys.stdout.reconfigure(encoding='utf-8'); print(m.group(1) if m else '')"
grep "CONSOLE" "$SP/plan_$1.log" | grep -iv "deprecat\|GL Driver" | cut -c1-400 | head -4
