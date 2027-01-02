import cv2,numpy as np,glob
fs=sorted(glob.glob('frames/*.png'))
ims=[cv2.imread(f,0) for f in fs]
n=len(ims)
def track(a,b,p):
    r,o,e=cv2.calcOpticalFlowPyrLK(a,b,p,None,winSize=(21,21),maxLevel=3,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,40,0.01))
    return (r,o.ravel().astype(bool)) if r is not None else (None,None)
tr=np.zeros((n,2));cf=np.zeros(n)
cur=np.float32(cv2.goodFeaturesToTrack(cv2.GaussianBlur(ims[0],(5,5),0),4000,0.002,5,blockSize=5)[:,0,:])
for i in range(1,n):
    p,o=track(ims[i-1],ims[i],cur)
    if p is None or o.sum()<20:
        tr[i]=tr[i-1];cf[i]=0;continue
    s=cur[o];d=p[o]
    M,inl=cv2.estimateAffinePartial2D(s,d,method=cv2.RANSAC,ransacReprojThreshold=3.0,maxIters=200)
    if M is None or inl is None or inl.ravel().sum()<10:
        tr[i]=tr[i-1];cf[i]=0;continue
    inl=inl.ravel().astype(bool)
    pred=s@M[:,:2].T+M[:,2]
    t=d[inl].mean()-pred[inl].mean()
    tr[i]=tr[i-1]+t;cf[i]=inl.sum()
    cur=p[o]
    if len(cur)<100:
        c2=cv2.goodFeaturesToTrack(cv2.GaussianBlur(ims[i],(5,5),0),2000,0.002,5,blockSize=5)
        if len(c2):cur=np.float32(c2[:,0,:])
    if i%100==0:print(i,tr[i],cf[i])
np.save('work/tr.npy',tr);np.save('work/cf.npy',cf)
print('conf',np.percentile(cf,[1,10,50,90]))
print('cum',tr.min(0),tr.max(0))
