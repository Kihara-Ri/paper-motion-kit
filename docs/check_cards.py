"""Compare normal-incidence previews without touching the artwork or PDFs."""
import base64
import hashlib
import json
import pymupdf as fitz
from pathlib import Path
import re
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parents[1]
art = root/'idea-cards'
base = 'http://127.0.0.1:4175'
names = dict(re.findall(r"\('(\d\d)','[^']+','([^']+)'", ''.join((art/f).read_text() for f in ['art.py','remake.py'])))
out = root/'output/quality/cards.json'
records = json.loads(out.read_text()) if out.exists() else {}
pdf = (art/'idea-cards-2L.pdf').read_bytes()
pdf_hash = hashlib.sha256(pdf).hexdigest()
doc = fitz.open(stream=pdf,filetype='pdf')
pattern = re.compile(rb'^n (?:[-.0-9]+ 0 [.0-9]+ 105 re ){80,}W\* n$',re.M)
for page in doc:
    key=f'{page.number+1:02}'
    if key in ('07','09'):
        continue
    raw=page.read_contents()
    assert len(pattern.findall(raw))==3
    frames=[]
    for i in range(3):
        nums=iter(range(3))
        clean=pattern.sub(lambda m:b'' if next(nums)==i else b'n 0 0 0 0 re W* n',raw)
        doc.update_stream(page.get_contents()[0],clean)
        pixel=page.get_pixmap(matrix=fitz.Matrix(2.54,2.54),clip=fitz.Rect(16.5,11,161.5,116)*(72/25.4))
        frames.append(pixel.tobytes('png'))
    digest=hashlib.sha256(b''.join(frames)).hexdigest()
    if records.get(key,{}).get("sha256")==digest:
        continue
    job=dict(settings={'mode':'fixed'},frames=[base64.b64encode(f).decode() for f in frames])
    req=Request(base+'/quality',data=json.dumps(job).encode(),headers={'Origin':base,'Content-Type':'application/json'})
    with urlopen(req,timeout=120) as response:
        result=json.load(response)
    assert result["full"]
    for opt in result["options"]:
        for f in opt['frames']:
            for field in ('thumb','covered','crop'):
                f.pop(field)
    records[key]=dict(name=names[key],sha256=digest,**result)
    out.write_text(json.dumps(records,ensure_ascii=False,indent=2))
    print(key,names[key],result['best'],flush=True)
assert len(records)==26
rows=[]
for key,r in sorted(records.items()):
    frames=r['options'][0]['frames']
    idx=max(range(3),key=lambda i:frames[i]['peak'])
    f=frames[idx]
    severity='优先复查' if f['peak']>=.08 else '留意' if f['peak']>=.05 else '较低'
    rows.append(f"|{key} {r['name']}|"+'|'.join(f"{v['peak']:.1%}" for v in frames)+
                f"|第 {idx+1} 帧 · {f['region']}|{severity}|"+r['options'][r['best']]['label']+"|")
(root/'docs/cards-check.md').write_text('''# 145 mm 彩卡画面复查

使用已有膜预设，对 [彩卡](../idea-cards/README.md) 的 2L PDF 单独解除交织，以每毫米约 7.2 像素的三幅原图计算局部灰度误差峰值。越高越需要注意，不等于黑条比例或串帧率。未修改画稿。07 与 09 的效果依赖刻意倾斜，正贴模型不适用，单独留给斜膜验证。表中“当前”表示没有达到 2% 的综合改善。它与是否需要修画是两个独立判断。

|卡片|第一帧|第二帧|第三帧|峰值位置|优先级|全组构图建议|
|---|---:|---:|---:|---|---|---|
'''+ '\n'.join(rows)+f'\n\n2L PDF 的 SHA-256 为 {pdf_hash}。\n\n[逐帧数据与输入摘要](../output/quality/cards.json) · [复算脚本](check_cards.py) · [评估方法](advisor.md)\n')
