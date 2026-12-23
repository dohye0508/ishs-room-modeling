#!/bin/sh
# 공간 하나를 조명까지 구워 GLB 로 내보낸다(잠금 공유: Blender 는 한 번에 하나만).
# 사용: sh bake_space.sh <이름>   (결과: out_3d_spaces/<이름>.glb, 로그: out_3d_spaces/<이름>.log)
cd "$(dirname "$0")"
mkdir -p out_3d_spaces
LOCK=out_spaces/.lock
i=0
until mkdir "$LOCK" 2>/dev/null; do
  sleep 5; i=$((i+1))
  if [ $i -gt 720 ]; then echo "LOCK TIMEOUT"; exit 3; fi
done
trap 'rmdir "$LOCK" 2>/dev/null' EXIT
BAKE_DENOISE=${BAKE_DENOISE:-0} BAKE_MAX=${BAKE_MAX:-1024} "/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b "out_spaces/$1/$1.blend" --python bake_glb.py -- "$(cygpath -w "$PWD/out_3d_spaces")" lit "$1" ${BAKE_SAMPLES:-24} > "out_3d_spaces/$1.log" 2>&1
code=$?
grep -E "EXPORTED|OIDN error|Traceback|line [0-9]+, in" "out_3d_spaces/$1.log" | tail -5
echo "EXIT $code"
exit $code
