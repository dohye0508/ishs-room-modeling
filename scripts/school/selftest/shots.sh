#!/bin/sh
# 여러 장면을 한꺼번에(네 개씩) 찍어 한 장으로 붙인다: sh selftest/shots.sh 결과이름 "이름=x,y,z,방향,기울기,문,걷기" ...
cd "$(dirname "$0")/.."
O="$1"; shift; L=""
i=0
for a in "$@"; do n="${a%%=*}"; L="$L $n"; sh selftest/shot.sh "$n" "${a#*=}" | grep -v ProtocolLaunch | grep . & i=$((i+1)); [ $((i%4)) = 0 ] && wait; done; wait
python - "$O" $L <<'PY'
import sys, cv2, numpy as np
ims=[cv2.resize(cv2.imread(f"out_school/shots/{n}.png"),(960,540),interpolation=cv2.INTER_AREA) for n in sys.argv[2:]]
for n,i in zip(sys.argv[2:],ims): cv2.putText(i,n,(6,20),0,.6,(0,0,255),2)
while len(ims)%2: ims.append(np.zeros_like(ims[0]))
cv2.imwrite(f"out_school/shots/{sys.argv[1]}.jpg",np.vstack([np.hstack(ims[k:k+2]) for k in range(0,len(ims),2)]))
PY
