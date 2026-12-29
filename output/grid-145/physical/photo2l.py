from check import *
src=root/'proof-1.768.pdf'
assert hashlib.sha256(src.read_bytes()).hexdigest()==json.loads((root/'audit.json').read_text())['proof']['sha256']
doc=fitz.open(src)
out=fitz.open()
for i in range(8):
    y=[39,166][i%2]
    pg=out.new_page(width=178*mm,height=127*mm)
    pg.show_pdf_page(fitz.Rect(12.5,7,165.5,120)*mm,doc,i//2,clip=fitz.Rect(28.5,y-4,181.5,y+109)*mm)
    pg.draw_line((39*mm,6*mm),(139*mm,6*mm),width=.4)
    for x in [39,139]:pg.draw_line((x*mm,5*mm),(x*mm,7*mm),width=.4)
    pg.insert_text((142*mm,7*mm),f'100 mm   /   0{i+1}',fontsize=7)
path=root/'photo-2L-1.768.pdf'
out.save(path,garbage=4,deflate=True)
d=fitz.open(path)
for i,p in enumerate(d):
    assert np.allclose(np.array(p.rect)[2:]/mm,[178,127],atol=.001)
    y=[39,166][i%2]
    for dpi in (300,600):
        m=fitz.Matrix(dpi/72,dpi/72)
        target=fitz.Rect(16.5,11,161.5,116)*mm
        r=fitz.Rect(32.5,y,177.5,y+105)*mm
        a=doc[i//2].get_pixmap(matrix=m,clip=r)
        b=p.get_pixmap(matrix=m*fitz.Matrix(1,0,0,1,16*dpi/25.4,(y-11)*dpi/25.4),clip=target)
        assert (a.x,a.y,a.width,a.height)==(b.x,b.y,b.width,b.height)
        x=(np.arange(a.width)+a.x+.5)*25.4/dpi-105
        diff=abs(np.frombuffer(a.samples,np.uint8).astype('int16')-np.frombuffer(b.samples,np.uint8)).reshape(a.height,a.width,3)
        errors=[np.average(diff.mean(axis=(0,2)),weights=mask(x,P*j/24)) for j in range(25)]
        print(i+1,dpi,round(max(errors),5))
        assert max(errors)<0.1
