#!/bin/sh
# 뷰어를 저장소에 올린다. 사용: sh publish.sh "커밋 메시지"
cd "$(dirname "$0")"
python make_spaces.py || exit 1
R=../ishs-room-modeling
rm -rf $R/docs && cp -r viewer $R/docs && touch $R/docs/.nojekyll
mkdir -p $R/models/school $R/scripts/spaces $R/scripts/school
cp out_school/lobby.glb out_school/hall.glb out_school/corr2.glb out_school/aud.glb $R/models/school/
rm -f $R/scripts/building.py $R/scripts/build_building.py $R/scripts/bake_building.sh $R/scripts/walk_test.py $R/scripts/queue.sh
cp kit.py KIT.md make_spaces.py publish.sh $R/scripts/
cp sk.py lobby_parts.py school.py join_school.py run_school.sh render_school.py pattern_tex.py school_bake.py bake_school.sh lm_fill.py lm_oidn.py lm_encode.py export_school.py $R/scripts/school/
cp -r selftest $R/scripts/school/ 2>/dev/null; rm -f $R/scripts/school/selftest/routes.js $R/scripts/school/selftest/index.html $R/scripts/school/selftest/run.sh
cp spaces/*.py $R/scripts/spaces/
cd $R && git add -A 2>/dev/null && git commit -q -m "$1

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>" && git push -q 2>/dev/null
H=$(git rev-parse HEAD)
for i in $(seq 1 40); do s=$(gh api repos/dohye0508/ishs-room-modeling/pages/builds/latest -q '.status+" "+.commit'); [ "$s" = "built $H" ] && break; sleep 6; done
echo "$s"
