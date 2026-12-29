from check import *
pdf=root/'proof-1.768.pdf'
audit=json.loads((root/'audit.json').read_text())
assert audit['proof']['sha256']==hashlib.sha256(pdf.read_bytes()).hexdigest()
for dpi in ('300','600'):
    values=np.array(audit['proof'][dpi])
    assert values.shape==(8,3) and np.max(values)==0
    for n in [3,4]:
        worst=max(row[-1] for k,row in enumerate(stress(n,int(dpi))) if k in (1,2))
        assert (worst<5)==(n==3)
doc=fitz.open(pdf)
results={}
def measure(a,b):
    # Low pass only for displacement measurement to suppress the moving mask carrier.
    # Integrated light, including all black columns.
    def profile(im):
        return np.convolve(im,np.exp(-.5*(np.arange(-18,19)/5)**2),mode='same')
    out=[]
    for lo,hi in [(73,95),(120,302),(325,347)]:
        u,v=[profile(linear(frame[lo:hi]/255.).mean(axis=(0,2))) for frame in (a,b)]
        def loss(d):
            return np.mean(abs(u[70:-70]-v[70+d:510+d]))
        out.append(min(range(-54,55),key=loss)/4)
    return out
for number in range(1,9):
    slot=(number-1)%2
    page=doc[(number-1)//2]
    a,x=render(page,slot,300)
    ref=reference(page,slot,slot*3,300)
    # Negative control: select the next pose, but keep the initial reference.
    bad=mask(x,P/3)
    wrong=np.average(abs(a.astype(float)-ref).mean(axis=(0,2)),weights=bad)
    assert wrong>0.05
    data=np.array(Image.open(root/f'{number}.png'))
    vals=[data[:420,580*i:580*(i+1)] for i in range(3)]
    result={'wrong_pose_MAE':round(float(wrong),3)}
    if number in (6,7):
        steps=[(0,1),(1,2),(2,0)] if number==6 else [(0,1),(1,2),(2,1),(1,0)]
        result['motion_mm']=[]
        for start,end in steps:
            shift=measure(vals[start],vals[end])
            expected=P*(6 if number==6 else 4*(end-start))
            print(number,expected,shift)
            assert max(abs(np.array(shift)-expected))<P/2
            result['motion_mm'].append(shift)
        frozen=vals[1].copy()
        frozen[:100]=vals[0][:100]
        frozen[320:]=vals[0][320:]
        control=measure(vals[0],frozen)
        assert control[0]==control[2]==0 and control[1]>5
        result['fixed_holes_control']=control
    results[number]=result
print(results)
(root/'motion.json').write_text(json.dumps(results,indent=2))
