# 찍을 자리에서 가까운 구역만 고른다: python near.py 반경 "이름:x,y,z,..." ... → sets=..&zones=..   (좌표는 본관 좌표)
import json,sys,os
os.chdir(os.path.dirname(os.path.abspath(__file__))+"/../viewer/assets"); R=float(sys.argv[1]); P=[[float(v) for v in a.split(":")[1].split(",")[:3]] for a in sys.argv[2:]]; S=[];Z=[]
for s in ("school","main","lab","lab1"):
    d=json.load(open(s+"/school.json",encoding="utf-8")); o=[0,0,0] if d.get("off") else [71.71,-23.55,-7.81]
    for z in d["zones"]:
        lo,hi=[[c+q for c,q in zip(b,o)] for b in z["cube"][:2]]
        if any(sum(max(l-c,0,c-h)**2*w for l,c,h,w in zip(lo,(x,y,h_+1.6),hi,(1,1,float(os.environ.get("VW","16")))))**.5<R for x,y,h_ in P): Z.append(z["id"]); S+= [s] if s not in S else []
print("sets="+",".join(S)+"&zones="+",".join(Z))
