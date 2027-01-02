import cv2, numpy as np, glob
fs=sorted(glob.glob('frames/*.png'))
ims=[cv2.imread(f,0) for f in fs]
n=len(ims)
def pc(a,b,scale=4):
    a=cv2.resize(a,None,fx=1/scale,fy=1/scale).astype(np.float32)
    b=cv2.resize(b,None,fx=1/scale,fy=1/scale).astype(np.float32)
    a=cv2.GaussianBlur(a,(5,5),0); b=cv2.GaussianBlur(b,(5,5),0)
    win=np.hanning(a.shape[0])[:,None]*np.hanning(a.shape[1])[None,:]
    fa=np.fft.fft2(a*win); fb=np.fft.fft2(b*win)
    r=fa*np.conj(fb); r/=np.abs(r)+1e-8
    corr=np.fft.ifft2(r).real
    py,px=np.unravel_index(np.argmax(corr),corr.shape)
    dy=py if py<=a.shape[0]//2 else py-a.shape[0]
    dx=px if px<=a.shape[1]//2 else px-a.shape[1]
    return np.array([dx*scale,dy*scale]), corr.max()
disp=np.zeros((n,2)); conf=np.zeros(n)
for i in range(1,n):
    d,c=pc(ims[i-1],ims[i]); disp[i]=d; conf[i]=c
np.save('work/pc_disp.npy',disp); np.save('work/pc_conf.npy',conf)
print('conf pct',np.percentile(conf,[1,10,50,90]))
print('step norm pct',np.percentile(np.linalg.norm(disp,axis=1),[10,50,90,99]))
c=np.cumsum(disp,axis=0)
print('cum',c.min(0),c.max(0))
