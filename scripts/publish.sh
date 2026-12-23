#!/bin/sh
# 구워진 공간을 뷰어에 넣고 저장소에 올린다. 사용: sh publish.sh "커밋 메시지"
cd "$(dirname "$0")"
python make_spaces.py || exit 1
R=../ishs-room-modeling
rm -rf $R/docs && cp -r viewer $R/docs && touch $R/docs/.nojekyll
mkdir -p $R/models/spaces $R/scripts/spaces
cp out_3d_spaces/*.glb $R/models/spaces/
cp kit.py build_space.py render_space.py run_space.sh bake_space.sh bake_glb.py make_spaces.py queue.sh publish.sh KIT.md build_building.py bake_building.sh building.py denoise_glb.py walk_test.py $R/scripts/
cp spaces/*.py $R/scripts/spaces/
cd $R && git add -A 2>/dev/null && git commit -q -m "$1

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>" && git push -q 2>/dev/null
H=$(git rev-parse HEAD)
for i in $(seq 1 40); do s=$(gh api repos/dohye0508/ishs-room-modeling/pages/builds/latest -q '.status+" "+.commit'); [ "$s" = "built $H" ] && break; sleep 6; done
echo "$s"
