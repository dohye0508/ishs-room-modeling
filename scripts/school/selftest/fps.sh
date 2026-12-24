#!/bin/sh
# 한 장 그리는 시간: sh selftest/fps.sh 이름:x,y,z,방향,기울기 [추가 주소]   (본관 좌표, 진짜 그래픽카드 1440x900)
cd "$(dirname "$0")/.."; Q="$(python -X utf8 selftest/near.py ${NEAR:-12} "$1" | tr -d '\r')"; A="${1#*:}"; IFS="
"; LIMIT=${LIMIT:-50} node selftest/cdp.mjs out_c/fps "_load|http://127.0.0.1:8778/selftest/school.html?hold=1&$Q$2|1440x900|40000" "_warm|=|1440x900|800|at($A)" "t|=|x|100|(()=>{const g=document.querySelector('#host canvas').getContext('webgl2'),b=new Uint8Array(4),T=[];for(let i=0;i<60;i++){const t=performance.now();w.simulate({forward:.3},.016);w.render();g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,b);T.push(performance.now()-t)}T.sort((a,c)=>a-c);return 'ms '+T[30].toFixed(1)+' 느린 '+T[55].toFixed(1)+' '+g.canvas.width+'x'+g.canvas.height+' '+JSON.stringify(w.info())})()"
