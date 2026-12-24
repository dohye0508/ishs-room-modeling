#!/bin/sh
# 휴대폰 크기(390x844)로 여러 화면을 나란히 찍는다: sh selftest/phone.sh 이름 "주소1|주소2" [기다릴 초]
cd "$(dirname "$0")/.."; E="/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"; SP="$(cygpath -m "${TEMP:-/tmp}")/school_edge"; mkdir -p "$SP"
timeout 100 "$E" --headless=new --use-angle=d3d11 --ignore-gpu-blocklist --no-first-run --disable-extensions --disable-sync --disable-background-networking --disable-component-update --no-default-browser-check --user-data-dir="$SP/phone_$1" --window-size=${4:-1200},844 --virtual-time-budget=${3:-20}000 --screenshot="$(cygpath -m "$PWD")/out_school/shots/$1.png" "http://127.0.0.1:8778/selftest/phone.html?u=$(python -c "import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))" "$2")" > "$SP/phone_$1.log" 2>&1
