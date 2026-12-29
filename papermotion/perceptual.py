"""Shared FabObscura-style metrics. Heavy dependencies are optional in the studio."""
import hashlib

import h5py
import numpy as np
import torch
from torch import nn
from scipy.ndimage import gaussian_filter


def network(weights, device):
    expected = "bde7da0dfd621cbf86e11ce04e4946a9a42634c2cfd21318bba090d860699e35"
    if hashlib.sha256(weights.read_bytes()).hexdigest() != expected:
        raise ValueError("Expected Keras VGG19 ImageNet no-top weights")
    modules = []
    with h5py.File(weights) as h:
        for block, count in enumerate((2, 2, 4, 4, 1), 1):
            for i in range(1, count+1):
                group = h[f"block{block}_conv{i}"]
                w, bias = [torch.tensor(v[:]) for v in group.values()]
                conv = nn.Conv2d(w.shape[2], w.shape[3], 3, padding=1)
                conv.weight.data.copy_(w.permute(3, 2, 0, 1))
                conv.bias.data.copy_(bias)
                modules.extend((conv, nn.ReLU()))
            modules.append(nn.MaxPool2d(2))
    return nn.Sequential(*modules[:29]).eval().to(device, memory_format=torch.channels_last)


def features(net, images, device, side):
    x = torch.from_numpy(images).to(device=device, dtype=torch.float32)[:, None]
    if side != x.shape[-1] or side != x.shape[-2]:
        x = nn.functional.interpolate(x, size=(side,side), mode="area")
    x = x - x.new_tensor([103.939,116.779,123.68])[None,:,None,None]
    for i, layer in enumerate(net):
        x = layer(x)
        if i in (0,5,10,19,28):
            yield x


def similarity(a,b):
    a,b = a.astype(np.float64)/255,b.astype(np.float64)/255
    filt = lambda x: gaussian_filter(x,1.5,radius=5)
    x,y = filt(a),filt(b)
    cov = filt(a*b)-x*y
    var = filt(a*a+b*b)-x*x-y*y
    ssim = ((2*x*y+.01**2)*(2*cov+.03**2))/((x*x+y*y+.01**2)*(var+.03**2))
    return np.mean((a-b)**2),ssim[5:-5,5:-5].mean()


