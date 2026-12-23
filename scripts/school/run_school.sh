#!/bin/sh
# 합친 건물 만들기: sh run_school.sh "lobby stairs" (바꾼 구역만; 없으면 전부) — 구역을 동시에 만들고 한 장면으로 모은다
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
mkdir out_spaces/.lock 2>/dev/null || { echo LOCKED; exit 3; }
trap 'rmdir out_spaces/.lock' EXIT
mkdir -p out_school
X="$(cygpath -w "$PWD/../EX-CAD")"; O="$(cygpath -w "$PWD/out_school")"
for z in ${1:-lobby corridor1 stairs corridor2 aud classrooms study}; do
  "$B" -b --factory-startup --python-exit-code 1 --python school.py -- "$X" "$O" $z > out_school/$z.log 2>&1 &
done
wait
for z in ${1:-lobby corridor1 stairs corridor2 aud classrooms study}; do grep -E "^SAVED|Error|error:|line [0-9]+, in" out_school/$z.log | tail -8; done
"$B" -b --factory-startup --python-exit-code 1 --python join_school.py -- "$X" "$O" > out_school/join.log 2>&1
grep -E "^JOINED|Error|error:|line [0-9]+, in" out_school/join.log | tail -8
