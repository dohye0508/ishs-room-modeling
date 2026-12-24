#!/bin/sh
# 한 번만 불러와서 걷기 시험 여러 개를 이어서: sh selftest/rt.sh "14 15 16" [추가 주소]
cd "$(dirname "$0")/.."; L=""; for p in $1; do L="$L
p$p|=|x|50|(()=>{const r=[],t=Date.now();($p>5?window.runMainTests:window.runSchoolTests)(w,r,'$p');return r.join('\\n')+'  ['+((Date.now()-t)/1000).toFixed(1)+'초]'})()"; done; IFS="
"; node selftest/cdp.mjs out_c/rt "_load|http://127.0.0.1:8778/selftest/school.html?hold=1$2|640x360|60000" $L
