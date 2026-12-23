#!/bin/sh
# 건물 전체를 굽는다 → out_3d_building/building_<구역>.glb
cd "$(dirname "$0")"
mkdir -p out_3d_building
until mkdir out_spaces/.lock 2>/dev/null; do sleep 5; done
trap 'rmdir out_spaces/.lock 2>/dev/null' EXIT
GLB_SPLIT=F1,AV,ST,F2,F3 BAKE_RULE=building BAKE_DENOISE=0 BAKE_MAX=${BAKE_MAX:-2048} "/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b out_building/building.blend --python bake_glb.py -- "$(cygpath -w "$PWD/out_3d_building")" lit building ${BAKE_SAMPLES:-24} > out_3d_building/building.log 2>&1
c=$?; grep -E "EXPORTED" out_3d_building/building.log; echo "EXIT $c"; exit $c
