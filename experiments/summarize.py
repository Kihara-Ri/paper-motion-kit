"""Read-only checks on per-frame measurements and paper tables without GPU dependencies."""
import csv
import json
import math
import statistics as stats
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "output/quality"
METRICS = ("mse", "ssim", "vgg", "vgg_sum")
BASE = (3,20,.25,True)
SETS = [f"{category}{k:02}" for category in ("icons","motion") for k in range(15)]


def load():
    rows = defaultdict(dict)
    metadata = []
    for name in SETS:
        meta = json.loads((DATA/f"{name}.json").read_text())
        assert meta["side"]==600
        metadata.append(meta["sha256"])
        expected = set()
        for shape in ("4x1","2x2"):
            for spacing in range(1,11):
                expected.add((shape,spacing,*BASE[1:]))
        expected.add(("3x3",*BASE))
        expected.update(("2x2",3,d,g,c) for d in (10,20,40) for g in (.125,.25,.5)
                        for c in (False,True))
        with (DATA/f"{name}.csv").open() as f:
            for r in csv.DictReader(f):
                key=(r["rows"]+"x"+r["cols"],int(r["spacing"]),float(r["distance"]),
                     float(r["gap"]),r["corrected"]=="True")
                assert key in expected
                obs=rows[key].setdefault(name,{})
                idx=int(r["frame"])
                assert idx not in obs
                values={k:float(r[k]) for k in METRICS}
                assert 0<=values["mse"]<=1 and -1<=values["ssim"]<=1
                raw=[float(r["l"+str(i)]) for i in (0,5,10,19,28)]
                assert all(v>=0 and math.isfinite(v) for v in raw)
                assert math.isclose(sum(raw),values["vgg"],rel_tol=1e-5)
                assert math.isclose(sum(v*n*n*c for v,n,c in zip(raw,[600,300,150,75,37],[64,128,256,512,512])),values["vgg_sum"],rel_tol=1e-5)
                obs[idx]=values
        for key in expected:
            assert set(rows[key][name])==set(range(9 if key[0]=="3x3" else 4))
    assert len(set(metadata))==30
    return rows


def table(row,subset="all"):
    obs=[v for name,group in row.items() if subset=="all" or name.startswith(subset) for v in group.values()]
    result={"n":len(obs)}
    for key in METRICS:
        x=[v[key] for v in obs]
        result[key]=dict(mean=stats.mean(x),median=stats.median(x),std=stats.pstdev(x),low=min(x),high=max(x))
    return result


def main():
    rows=load()
    summary=[]
    for key,obs in sorted(rows.items()):
        for subset in ("all","motion","icons"):
            summary.append(dict(zip(["layout","spacing","distance","gap","corrected"],key),
                                subset=subset,**table(obs,subset)))
    (DATA/"summary.json").write_text(json.dumps(summary,indent=1))
    with (DATA/"summary.csv").open("w") as f:
        w=csv.writer(f)
        fields=["layout","spacing","distance","gap","corrected","subset","n"]
        w.writerow(fields+[m+"_"+k for m in METRICS for k in summary[0][m]])
        for row in summary:
            w.writerow([row[k] for k in fields]+[v for m in METRICS for v in row[m].values()])
    for shape in ("4x1","2x2","3x3"):
        t=table(rows[shape,*BASE])
        print(shape,t["n"],[t[m]["mean"] for m in METRICS])
    draw(rows)


def draw(rows):
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="360" viewBox="0 0 1020 360">',
         '<rect width="1020" height="360" fill="#faf9f4"/>',
         '<g font-family="sans-serif" fill="#153631" font-size="13">',
         '<text x="42" y="37" font-size="21" font-weight="bold">透明单元宽度与模拟画质</text>',
         '<text x="676" y="36" fill="#057265">●　单轴直条 4×1</text>',
         '<text x="843" y="36" fill="#ad431b">●　双轴格栅 2×2</text>']
    for j,(metric,label) in enumerate([("mse","MSE ↓"),("ssim","SSIM ↑"),("vgg","VGG 层均损失 ↓  /  10⁶")]):
        x=66+334*j
        out.append(f'<text x="{x}" y="80" font-size="16">{label}</text>')
        curves=[[table(rows[(shape,s,20,.25,True)])[metric]["mean"]/(1e6 if metric=="vgg" else 1) for s in range(1,11)] for shape in ("4x1","2x2")]
        low=min(min(c) for c in curves)
        high=max(max(c) for c in curves)
        pad=(high-low)*.14
        low,high=low-pad,high+pad
        for k in range(5):
            y=290-47*k
            out.append(f'<path d="M{x} {y}h252" stroke="#d9e0dc"/><text x="{x-8}" y="{y+4}" text-anchor="end">{low+(high-low)*k/4:.3f}</text>')
        for k in range(10):
            out.append(f'<text x="{x+k*28}" y="312" text-anchor="middle">{k+1}</text>')
        for curve,color in zip(curves,["#057265","#ad431b"]):
            coords=[(x+k*28,290-188*(v-low)/(high-low)) for k,v in enumerate(curve)]
            pts=" ".join(f"{u:.1f},{v:.1f}" for u,v in coords)
            out.append(f'<polyline points="{pts}" stroke="{color}" stroke-width="2.5" fill="none"/>')
            out.extend(f'<circle cx="{u}" cy="{v:.1f}" r="3.4" fill="{color}"/>' for u,v in coords)
    out.append('<text x="510" y="342" text-anchor="middle">透明单元宽度（像素） · 每个点取 30 组 × 4 帧的均值 · 纵轴局部放大</text></g></svg>')
    (ROOT/"docs/quality.svg").write_text("\n".join(out))


if __name__=="__main__":
    main()
