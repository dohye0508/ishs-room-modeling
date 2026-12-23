#!/bin/sh
# 실제 브라우저(소프트웨어 WebGL)로 합친 건물 화면을 찍는다: sh selftest/shot.sh 이름 "x,y,z,방향,기울기" ["&추가"]  /  검사: sh selftest/shot.sh test 0
cd "$(dirname "$0")/.."
E="/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
SP="$(cygpath -m "${TEMP:-/tmp}")/school_edge"; mkdir -p "$SP"
U="http://127.0.0.1:8778/selftest/school.html"
if [ "$1" = test ]; then EXTRA="--dump-dom"; Q="?part=$2"; N="t$2"; else mkdir -p out_school/shots; EXTRA="--screenshot=$(cygpath -m "$PWD")/out_school/shots/$1.png"; Q="?quiet=1&shot=$2$3"; N="$1"; fi
timeout ${LIMIT:-60} "$E" --headless=new ${GL:---use-angle=d3d11 --ignore-gpu-blocklist} --no-first-run --disable-extensions --disable-sync --disable-background-networking --disable-component-update --no-default-browser-check --user-data-dir="$SP/edge_$N" --window-size=1280,720 --enable-logging=stderr --virtual-time-budget=${VT:-60000} $EXTRA "$U$Q" 2>"$SP/edge_$N.log" | python -c "import sys,re; d=sys.stdin.buffer.read().decode('utf-8','replace'); m=re.search(r'<pre id=.out.>(.*?)</pre>', d, re.S); print(m.group(1) if m else '')"
grep "CONSOLE" "$SP/edge_$N.log" | grep -iv "deprecat\|GL Driver" | cut -c1-400 | head -4
