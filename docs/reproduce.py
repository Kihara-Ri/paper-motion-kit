"""Recheck existing print masters without rewriting any of them."""
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
base = here.parent / 'output/grid-145/physical'
sys.path.insert(0, str(base))
import check

stress = json.loads((base / 'stress.json').read_text())
for key, expected in stress.items():
    assert check.stress(*map(int, key.split('/'))) == expected, key

for dpi in (300, 600):
    errors = []
    for path in ('proof-1.768.pdf', 'journey/journey-A4.pdf', '../../../archive-mono/output/grid-145/physical/blue/blue-A4.pdf'):
        with check.fitz.open(base / path) as document:
            for page in document:
                for values, _ in check.check_page(page, [3, 3], dpi, False):
                    errors.extend(values)
    assert len(errors) == 42 and max(errors) < 0.1
    print(dpi, len(errors), max(errors))

# Use the same worst sampled position as the stress table, not the mean.
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="322" viewBox="0 0 760 322">',
       '<rect width="760" height="322" fill="#faf8f2"/>',
       '<g font-family="sans-serif" font-size="15" fill="#14293b">',
       '<text x="24" y="32" font-size="19" font-weight="bold">帧中心最大串帧率（模拟，600 dpi）</text>']
for i, (label, k) in enumerate([('标称',0),('周期 +0.002 mm',2),('偏转 0.05°',3),('横移 0.05 mm',5),('组合偏差',7)]):
    y = 67 + i * 46
    svg.append(f'<text x="24" y="{y+5}">{label}</text>')
    for n, color, offset in [(3,'#00756c',-14),(4,'#b83f16',3)]:
        value = stress[f'{n}/600'][k][-1]
        width = value * 17
        svg.append(f'<rect x="166" y="{y+offset}" width="{width}" height="12" fill="{color}"/>')
        svg.append(f'<text x="{173+width}" y="{y+offset+12}" fill="{color}">{value:g}%</text>')
svg += ['<text x="166" y="301" fill="#00756c">上行 · 三帧</text>',
        '<text x="320" y="301" fill="#b83f16">下行 · 四帧</text></g></svg>']
(here / 'leakage.svg').write_text('\n'.join(svg))
