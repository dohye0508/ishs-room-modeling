#!/bin/sh
# 공간을 차례로 렌더하고 구운다. 진행은 queue.log 에 남는다.
cd "$(dirname "$0")"
for n in "$@"; do
  if [ ! -f "out_spaces/$n/Cam_Overview.png" ]; then
    echo "$(date +%T) render $n start" >> queue.log
    sh run_space.sh "$n" > /dev/null 2>&1; echo "$(date +%T) render $n exit $?" >> queue.log
  fi
  echo "$(date +%T) bake $n start" >> queue.log
  sh bake_space.sh "$n" > /dev/null 2>&1; c=$?
  if [ $c -ne 0 ]; then echo "$(date +%T) bake $n exit $c, retry" >> queue.log; sh bake_space.sh "$n" > /dev/null 2>&1; c=$?; fi
  echo "$(date +%T) bake $n exit $c" >> queue.log
done
echo "$(date +%T) QUEUE DONE" >> queue.log
