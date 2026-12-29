import numpy as np
from PIL import Image

def decode(a,x,pitch,phase,size):
    # Reconstruct at physical slit centres. Stretching a variable number
    # of visible columns to full width makes fixed artwork wobble.
    centres=phase+pitch*np.arange(-52,53)
    centres=centres[(centres>=x[0]-.185)&(centres<=x[-1]+.185)]
    dx=x[1]-x[0]
    cols=[]
    for mid in centres:
        lo,hi=np.searchsorted(x,[mid-.185-dx/2,mid+.185+dx/2])
        w=np.clip((.185+dx/2-abs(x[lo:hi]-mid))/dx,0,1)
        cols.append(np.average(a[:,lo:hi],axis=1,weights=w))
    data=np.stack(cols,axis=1)
    xx=(np.arange(size[0])+.5)*145/size[0]-72.5
    pos=np.clip((xx-centres[0])/pitch,0,len(cols)-1.00001)
    left=pos.astype(int)
    frac=(pos-left)[None,:,None]
    small=np.asarray(Image.fromarray(data.astype('uint8')).resize((len(cols),size[1]),Image.Resampling.BOX))
    return Image.fromarray((small[:,left]*(1-frac)+small[:,left+1]*frac).astype('uint8'))
