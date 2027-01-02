import cv2,numpy as np,glob
fs=sorted(glob.glob("frames/*.png"))
ims=[cv2.imread(f,0) for f in fs]
n=len(ims);h,w=ims[0].shape
gy,gx=np.mgrid[16:h-16:16,16:w-16:16]
grid=np.float32(np.column_stack([gx.ravel(),gy.ravel()]))
print(len(grid))
for i in [1,50,100,200,300,400,500,600,700,800,871]:
    a=ims[i-1];b=ims[i]
    p,o,e=cv2.calcOpticalFlowPyrLK(a,b,grid,None,winSize=(21,21),maxLevel=3,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,40,0.01))
    m=o.ravel().astype(bool)
    s=grid[m];d=p[m]
    M,inl=cv2.estimateAffinePartial2D(s,d,method=cv2.RANSAC,ransacReprojThreshold=4.0,maxIters=500)
    if M is None:
        print(i,"fail",len(s));continue
    il=inl.ravel().astype(bool)
    sc=np.sqrt(M[0,0]**2+M[1,0]**2)
    ang=np.degrees(np.arctan2(M[1,0],M[0,0]))
    print(i,len(s),il.sum(),"t",M[:,2].round(1),"s",round(sc,4),"ang",round(ang,2))
