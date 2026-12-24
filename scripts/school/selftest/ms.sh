#!/bin/sh
# 본관 좌표로 여러 자리를 한 번에 찍는다: sh selftest/ms.sh 폴더 이름:x,y,z,방향,기울기 ...
cd "$(dirname "$0")/.."; O="$1"; shift; Q="sets=${SETS:-main}"; [ -n "$NEAR" ] && Q="$(python -X utf8 selftest/near.py "$NEAR" "$@" | tr -d '\r')" && echo "$Q"; [ "$ANGLE" = swiftshader ] && Q="$Q&half=${HALF:-1}"; L=""; for a in "$@"; do n="${a%%:*}"; set -- "$@"; L="$L
$n|=|1280x720|250|at(${a#*:})"; done; IFS="
"; node selftest/cdp.mjs "$O" "_load|http://127.0.0.1:8778/selftest/school.html?hold=1&$Q$EXTRA|1280x720|60000" "_warm|=|1280x720|1500|at(${1#*:})" $L
