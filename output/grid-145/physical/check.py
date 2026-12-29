"""Run from this folder with the project venv. No dependency on the preview decoder."""
import re, hashlib, json, sys
from pathlib import Path
import pymupdf as fitz
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parent
P=1.768
W=.370
mm=72/25.4
pattern=re.compile(rb'^n (?:[-.0-9]+ 0 [.0-9]+ 105 re ){80,}W\* n$',re.M)
def grid(n):
    return [72.5+(np.arange(-40,41)+i/n)*P for i in range(n)]
def stress(n,dpi):
    # Area coverage at print dots, then exact overlap of each dot with each slit.
    dx=25.4/dpi
    rows=[]
    for pitch,width,angle,shift in [(P,W,0,0),(1.766,W,0,0),(1.770,W,0,0),(P,W,.05,0),(P,.4,0,0),(P,W,0,.05),(P*1.005,W,0,0),(1.770,.4,.05,0),(1.766,.4,-.05,0)]:
        measurements=[]
        for i,ideal in enumerate(grid(n)):
            # Coordinates centred on the middle of the card. Same registration for all poses.
            a=np.deg2rad(angle)
            yc=np.linspace(-52.5,52.5,43)[:,None]
            mid=72.5+((ideal-72.5)*pitch/P+shift+yc*np.sin(a))/np.cos(a)
            span=width/np.cos(a)
            dots=(np.floor((mid+32.5)/dx)[...,None]+np.arange(-8,9)+.5)*dx-32.5
            ink=np.clip((P/(2*n)+dx/2-abs(dots-ideal[:,None]))/dx,0,1)
            aperture=np.clip((span/2+dx/2-abs(dots-mid[...,None]))/dx,0,1)
            assert np.allclose(aperture.sum(axis=-1)*dx,span)
            measurements.append(1-(ink*aperture).sum(axis=-1)*dx/span)
        leaks=np.maximum(measurements,0)
        rows.append([pitch,width,angle,shift,*[round(100*v,3) for v in (leaks.mean(),np.percentile(leaks,95),leaks.max())]])
    return rows
if __name__=='__main__':
    data={f'{n}/{dpi}':stress(n,dpi) for dpi in [300,600] for n in [3,4]}
    print(json.dumps(data,indent=None))
    (root/'stress.json').write_text(json.dumps(data,indent=2))

def render(page,slot,dpi):
    top=(39,166)[slot]
    rect=fitz.Rect(32.5,top,177.5,top+105)*mm
    pix=page.get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72),clip=rect)
    a=np.frombuffer(pix.samples,dtype='uint8').reshape(pix.height,pix.width,3)
    x=(np.arange(pix.width)+pix.x+.5)*25.4/dpi-105
    return a,x

def mask(x,phase):
    dx=x[1]-x[0]
    dist=abs((x-phase+P/2)%P-P/2)
    return np.clip((W/2+dx/2-dist)/dx,0,1)
def reference(page,slot,keep,dpi):
    # Strip away all interlace masks. Clip every other pose to zero area.
    ref=fitz.open()
    ref.insert_pdf(page.parent,from_page=page.number,to_page=page.number)
    p=ref[0]
    raw=p.read_contents()
    seq=iter(range(len(pattern.findall(raw))))
    clean=pattern.sub(lambda m:b'' if next(seq)==keep else b'n 0 0 0 0 re W* n',raw)
    p.set_contents(p.get_contents()[0])
    ref.update_stream(p.get_contents()[0],clean)
    return render(p,slot,dpi)[0]
def check_page(page,nums,dpi,preview):
    assert np.allclose(np.array(page.rect)[2:]/mm,[210,297],atol=.001)
    raw=page.read_contents()
    clips=pattern.findall(raw)
    assert len(clips)==sum(nums)
    for base in [26,153]:
        assert f'1 0 0 1 32.5 {base} cm'.encode() in raw
    assert raw.count(b'n 146 105 m 149 105 l S')==2 and raw.count(b'n -1 0 m -4 0 l S')==2
    for slot,n in enumerate(nums):
        a,x=render(page,slot,dpi)
        errors=[]
        for i in range(n):
            k=sum(nums[:slot])+i
            strips=np.array(re.findall(rb'([-.0-9]+) 0 ([.0-9]+) 105 re',clips[k]),float)
            assert np.allclose(strips[:,1],P/n,atol=1e-6)
            assert np.allclose(np.diff(strips[:,0]),P,atol=.00011)
            centres=strips[:,0]+P/(2*n)
            assert np.max(abs((centres-72.5-i*P/n+P/2)%P-P/2))<.0001
            assert centres.min()<0 and centres.max()>145
            ideal=reference(page,slot,k,dpi)
            # Compare the printed composite and a full unstriped reference under the SAME slit.
            w=mask(x,i*P/n)
            valid=(w>0)&(abs(x)<69)
            dif=np.abs(a[:,valid].astype('float32')-ideal[:,valid]).mean(axis=(0,2))
            errors.append(round(float(np.average(dif,weights=w[valid])),4))
        if preview:
            yield errors,animate(a,x,n)
        else:yield errors,None

def linear(z):
    return np.where(z<=.04045,z/12.92,((z+.055)/1.055)**2.4)
def srgb(z):
    return np.where(z<=.0031308,12.92*z,1.055*z**(1/2.4)-.055)

def animate(a,x,n):
    # Integrate linear light over each screen pixel. The bars are opaque.
    lut=linear(np.arange(256)/255).astype('float32')
    b=np.stack([np.asarray(Image.fromarray(lut[a[:,:,k]]).resize((len(x),420),Image.Resampling.BOX)) for k in range(3)],axis=2)
    frames=[]
    for j in range(25):
        trans=mask(x,P*j/24)
        # Finite overlay edge moves with the film, registration starts flush.
        trans[x< -72.5+P*j/24]=1
        val=b*trans.astype('float32')[None,:,None]
        bands=[np.asarray(Image.fromarray(val[:,:,k]).resize((580,420),Image.Resampling.BOX)) for k in range(3)]
        frames.append(Image.fromarray(np.rint(255*srgb(np.stack(bands,axis=2))).clip(0,255).astype('uint8')))
    assert np.array_equal(np.array(frames[0])[:,12:-12],np.array(frames[24])[:,12:-12])
    return frames

def run():
    layout={'studio':[(4,4),(4,4),(4,3)],'film':[(3,4)],'camera':[(3,4)],'proof':[(3,3)]*4}
    report={}
    for name in ['proof','film','studio','camera']:
        pdf=(root if name=='proof' else root.parent/'v2')/f'{name}-1.768.pdf'
        doc=fitz.open(pdf)
        assert len(doc)==len(layout[name])
        result={'sha256':hashlib.sha256(pdf.read_bytes()).hexdigest()}
        report[name]=result
        for dpi in (600,300):
            errors=[]
            for page,nums in zip(doc,layout[name]):
                for slot,(err,frames) in enumerate(check_page(page,nums,dpi,dpi==600 and name=='proof')):
                    errors.append(err)
                    if frames:
                        number=2*page.number+slot+1
                        sequence=list(range(24)) if number==6 else [*range(17),*range(15,0,-1)]
                        views=[frames[j] for j in sequence]
                        views[0].save(root/f'{number}.gif',save_all=True,append_images=views[1:],duration=80,loop=0)
                        sheet=Image.new('RGB',(580*3,420*2))
                        for col in range(3):
                            for row in range(2):
                                sheet.paste(frames[8*col+4*row],(col*580,row*420))
                        sheet.save(root/f'{number}.png')
            result[str(dpi)]=errors
            print(name,dpi,errors,flush=True)
            (root/'audit.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':run()
