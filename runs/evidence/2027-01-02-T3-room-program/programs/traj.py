import cv2, numpy as np, glob, os
d='frames'
fs=sorted(glob.glob(os.path.join(d,'*.png')))
imgs=[cv2.imread(f,0) for f in fs]
n=len(imgs); h,w=imgs[0].shape
print(n,h,w)

def pyr_lk(prev, nxt, pts):
    p=pts.astype(np.float32).copy()
    for l in range(3,-1,-1):
        p=p/(2**l)
        p,ok,err=cv2.calcOpticalFlowPyrLK(prev,nxt,p,None,winSize=(15,15),
            maxLevel=l,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,30,0.01))
        if p is None: return None,None
        p=p*(2**l)
    return p, ok

g=cv2.GaussianBlur(imgs[0],(5,5),0)
corners=cv2.goodFeaturesToTrack(g,3000,0.005,6,blockSize=5)
cur=np.float32(corners[:,0,:])
print('seed',len(cur))
disp=np.zeros((n,2),np.float32)
for i in range(1,n):
    p,ok=pyr_lk(imgs[i-1],imgs[i],cur)
    if p is None: continue
    good=ok.ravel().astype(bool)
    if good.sum()<10: continue
    delta=p[good]-cur[good]
    med=np.median(delta,axis=0)
    mad=np.median(np.abs(delta-med),axis=0)+1e-6
    keep=np.abs(delta-med).max(1)<3*mad.max()
    disp[i]=np.median(delta[keep],axis=0) if keep.sum()>=5 else med
    cur=p[good]
    if len(cur)<50:
        g2=cv2.GaussianBlur(imgs[i],(5,5),0)
        c2=cv2.goodFeaturesToTrack(g2,1500,0.005,6,blockSize=5)
        if len(c2): cur=np.float32(c2[:,0,:])
    if i%100==0: print(i, disp[i])
np.save('work/disp.npy',disp)
print('mean step',np.abs(disp).sum(1).mean())
