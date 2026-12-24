#!/bin/sh
# 합친 건물의 조명 계산: sh bake_school.sh <해상도> <샘플> [구역,구역|all]   (먼저 안 보이는 면을 찾고, 남은 면만 굽는다)
cd "$(dirname "$0")"
B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"
run() { "$B" -b out_school/school.blend --python-exit-code 1 --python school_bake.py -- out_school "$@" 2>&1 | grep -E "^(OBJ|VISIBLE|ZONE|BAKED|KEEP)|Error|line [0-9]+, in"; }
if [ ! -f out_school/keep.npy ] || [ out_school/school.blend -nt out_school/keep.npy ]; then for i in 0 1 2 3; do PART=$i/4 run 1024 1 all & done; wait; run 1024 16 all probe; fi
run "$1" "$2" "${3:-all}"
Z=$(echo "${3:-lobby,hall,corr2,aud,c31,c32,c33,study}" | sed 's/^all$/lobby,hall,corr2,aud,c31,c32,c33,study/' | tr ',' ' ')
python lm_fill.py out_school $Z
"$B" -b --factory-startup --python-exit-code 1 --python lm_oidn.py -- out_school $Z 2>&1 | grep -E "^OIDN|Error|line [0-9]+, in"
python lm_encode.py out_school $Z
python export_school.py; python -X utf8 recolor.py | grep school
