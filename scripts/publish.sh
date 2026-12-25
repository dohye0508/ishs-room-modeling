#!/bin/sh
# 뷰어를 저장소에 올린다. 사용: sh publish.sh "커밋 메시지"
cd "$(dirname "$0")"
python make_spaces.py || exit 1
R=../ishs-room-modeling
rm -rf $R/docs && cp -r viewer $R/docs && touch $R/docs/.nojekyll
# 학교 구조 화면(방 배치 자료)은 공개본에 넣지 않는다: 사용자가 공개해도 된다고 하면 이 줄을 뺀다
rm -f $R/docs/assets/school/struct.json $R/docs/plan.html $R/docs/plan.css $R/docs/plan.js $R/docs/plan3d.js $R/docs/nav.js
# 사이트에는 건물만: 예전 오브젝트 화면의 그림과 모델은 올리지 않는다(화면은 viewer_objects/ 에, 모델은 저장소 models/objects/ 에 있다)
rm -rf $R/docs/assets/3d $R/docs/assets/obj $R/docs/assets/ref
if grep -rqE "D[1-4]_[A-Z]|$USERNAME|gmail" $R/docs --include=*.js --include=*.json --include=*.html --include=*.glb; then echo "공개하면 안 되는 이름이 남아 있음"; grep -rlE "D[1-4]_[A-Z]|$USERNAME|gmail" $R/docs | head; exit 1; fi
mkdir -p $R/models/school $R/scripts/spaces $R/scripts/school
for z in lobby hall corr2 aud c31 c32 c33 study; do cp out_school/$z.glb $R/models/school/; done
rm -f $R/scripts/building.py $R/scripts/build_building.py $R/scripts/bake_building.sh $R/scripts/walk_test.py $R/scripts/queue.sh
cp kit.py KIT.md make_spaces.py publish.sh $R/scripts/
cp sk.py lobby_parts.py school.py join_school.py run_school.sh render_school.py pattern_tex.py school_bake.py bake_school.sh lm_fill.py lm_oidn.py lm_encode.py export_school.py $R/scripts/school/
cp -r selftest $R/scripts/school/ 2>/dev/null; rm -f $R/scripts/school/selftest/main_routes.js $R/scripts/school/selftest/cdp.mjs.bak $R/scripts/school/selftest/routes.js $R/scripts/school/selftest/index.html $R/scripts/school/selftest/run.sh
cp spaces/*.py $R/scripts/spaces/
cd $R && git add -A 2>/dev/null && git commit -q -m "$1

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>" && git push -q 2>/dev/null
H=$(git rev-parse HEAD)
for i in $(seq 1 40); do s=$(gh api repos/dohye0508/ishs-room-modeling/pages/builds/latest -q '.status+" "+.commit'); [ "$s" = "built $H" ] && break; sleep 6; done
echo "$s"
