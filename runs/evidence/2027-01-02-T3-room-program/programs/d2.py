import cv2,numpy as np,glob
fs=sorted(glob.glob("frames/*.png"))
ims=[cv2.imread(f,0) for f in fs]
n=len(ims);h,w=ims[0].shape
gy,gx=np.mgrid[24:h-24:24,24:w-24:24]
grid=np.float32(np.column_stack([gx.ravel(),gy.ravel()]))
def flow(a,b,pts):
    p,ok,e=cv2.calcOpticalFlowPyrLK(a,b,pts,None,winSize=(25,25),maxLevel=3,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,40,0.01))
    return p,ok.ravel().astype(bool)
disp=np.zeros((n,2));q=np.zeros(n)
cur=grid.copy()
for i in range(1,n):
    p,o=flow(ims[i-1],ims[i],cur)
    if p is None or o.sum()<30:
        disp[i]=disp[i-1];q[i]=0;continue
    s=cur[o];d=p[o]
    delta=d-s
    med=np.median(delta,0)
    mad=np.median(np.abs(delta-med),0)+1e-6
    keep=np.linalg.norm(delta-med,1)<3*mad.sum()
    t=np.median(delta[keep],0) if keep.sum()>=10 else med
    disp[i]=t;q[i]=keep.sum()
    cur=d[keep] if keep.sum()>=30 else d
    if len(cur)<30:cur=grid.copy()
    if i%100==0:print(i,t,q[i])
np.save("work/disp2.npy",disp);np.save("work/q2.npy",q)
cum=np.cumsum(disp,0)
print("cum",cum.min(0),cum.max(0))
print("q pct",np.percentile(q,[1,10,50,90]))
