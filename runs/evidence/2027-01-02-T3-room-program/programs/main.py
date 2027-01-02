import cv2,numpy as np,glob
fs=sorted(glob.glob("frames/*.png"))
ims=[cv2.imread(f,0) for f in fs]
ims=[cv2.GaussianBlur(x,(3,3),0) for x in ims]
n=len(ims);h,w=ims[0].shape
gy,gx=np.mgrid[12:h-12:12,12:w-12:12]
grid=np.float32(np.column_stack([gx.ravel(),gy.ravel()]))
cx,cy=w/2.0,h/2.0
center=np.float32([cx,cy])
def lk(a,b,p):
    r,o,e=cv2.calcOpticalFlowPyrLK(a,b,p,None,winSize=(21,21),maxLevel=3,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,40,0.01))
    return (r,o.ravel().astype(bool)) if r is not None else (None,None)
def phase(a,b,s=4):
    a2=cv2.resize(a,None,fx=1/s,fy=1/s).astype(np.float32);b2=cv2.resize(b,None,fx=1/s,fy=1/s).astype(np.float32)
    win=np.hanning(a2.shape[0])[:,None]*np.hanning(a2.shape[1])[None,:]
    fa=np.fft.fft2(a2*win);fb=np.fft.fft2(b2*win)
    r=fa*np.conj(fb);r/=np.abs(r)+1e-8
    c=np.fft.ifft2(r).real
    py,px=np.unravel_index(np.argmax(c),c.shape)
    dy=py if py<=a2.shape[0]//2 else py-a2.shape[0]
    dx=px if px<=a2.shape[1]//2 else px-a2.shape[1]
    return np.array([dx*s,dy*s],np.float32)
steps=np.zeros((n,2),np.float32);scale=np.ones(n,np.float32);rot=np.zeros(n,np.float32);qual=np.zeros(n,np.float32)
cur=grid.copy()
for i in range(1,n):
    a,b=ims[i-1],ims[i]
    p,o=lk(a,b,cur)
    M=None
    if p is not None and o.sum()>=20:
        s=cur[o];d=p[o]
        M,inl=cv2.estimateAffinePartial2D(s,d,method=cv2.RANSAC,ransacReprojThreshold=4.0,maxIters=800,confidence=0.99)
        if M is not None:
            inl=inl.ravel().astype(bool)
            if inl.sum()>=15:
                sc=np.sqrt(M[0,0]**2+M[1,0]**2)
                ang=np.arctan2(M[1,0],M[0,0])
                R=np.array([[np.cos(ang),-np.sin(ang)],[np.sin(ang),np.cos(ang)]])*sc
                steps[i]=R@center+M[:,2]-center
                scale[i]=sc;rot[i]=np.degrees(ang);qual[i]=inl.sum()
                cur=d[inl]
    if M is None or qual[i]==0:
        steps[i]=phase(a,b);scale[i]=1.0;rot[i]=0.0;qual[i]=-1
        cur=grid.copy()
    if len(cur)<40:cur=grid.copy()
    if i%100==0:print(i,steps[i],scale[i],rot[i],qual[i])
np.save("work/steps.npy",steps);np.save("work/scale.npy",scale);np.save("work/rot.npy",rot);np.save("work/qual.npy",qual)
path=np.cumsum(steps,0)
np.save("work/path_raw.npy",path)
print("path",path.min(0),path.max(0))
print("qual",np.percentile(qual,[1,10,50,90]))
