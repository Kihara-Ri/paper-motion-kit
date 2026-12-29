"""Generate a frame-by-frame report on the four local regression samples."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

base = 'http://127.0.0.1:4175'
rows = []
for key, label in [('train','山手线'),('snow','北海道'),('sumo','两国站'),('whale','蓝鲸吞珠')]:
    body = dict(settings={'mode':'fixed'},frames=[f'{key}{i}.png' for i in range(3)])
    req = Request(base+'/quality',data=json.dumps(body).encode(),
                  headers={'Origin':base,'Content-Type':'application/json'})
    with urlopen(req,timeout=120) as response:
        report = json.load(response)
    assert report['full'] and len(report['options'])==5
    options = report['options']
    for option in options:
        for f in option['frames']:
            for field in ('thumb','covered','crop'):
                del f[field]
    print(label,options[report['best']]['label'],[(f['region'],round(f['peak']*100,2),f['detail']) for f in options[0]['frames']])
    rows.append(dict(name=label,report=report))
out=Path(__file__).resolve().parents[1]/'output/quality/studio.json'
out.write_text(json.dumps(rows,ensure_ascii=False,indent=2))
