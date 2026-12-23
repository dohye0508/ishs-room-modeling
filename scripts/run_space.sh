#!/bin/sh
# 공간 하나를 Blender 로 만든다. 메모리가 작아 한 번에 하나만 돌도록 잠금을 건다.
# 사용: sh run_space.sh <이름> [norender]   (결과: out_spaces/<이름>/, 로그: out_spaces/<이름>.log)
cd "$(dirname "$0")"
LOCK=out_spaces/.lock
i=0
until mkdir "$LOCK" 2>/dev/null; do
  sleep 5; i=$((i+1))
  if [ $i -gt 240 ]; then echo "LOCK TIMEOUT"; exit 3; fi
done
trap 'rmdir "$LOCK" 2>/dev/null' EXIT
"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 --python build_space.py -- "$(cygpath -w "$PWD/../EX-CAD")" "$(cygpath -w "$PWD/out_spaces")" "$@" > "out_spaces/$1.log" 2>&1
code=$?
if [ $code -eq 0 ] && [ "$2" != "norender" ]; then
  "/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b "out_spaces/$1/$1.blend" --python-exit-code 1 --python render_space.py >> "out_spaces/$1.log" 2>&1
  code=$?
fi
grep -E "^(BUILD|SAVED|RENDER)|Error|error:|Traceback|line [0-9]+, in|RuntimeError" "out_spaces/$1.log" | tail -25
echo "EXIT $code"
exit $code
