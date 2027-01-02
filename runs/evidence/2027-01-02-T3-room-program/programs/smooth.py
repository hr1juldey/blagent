import numpy as np
s=np.load("work/steps.npy").astype(np.float64)
q=np.load("work/qual.npy")
n=len(s)
cum=np.cumsum(s,0)
def medfilt(x,k):
    out=np.copy(x);h=k//2
    for i in range(len(x)):
        lo=max(0,i-h);hi=min(len(x),i+h+1)
        out[i]=np.median(x[lo:hi],0)
    return out
def savgol(x,w,p):
    out=np.copy(x);h=w//2
    t=np.arange(-h,h+1)
    for i in range(len(x)):
        lo=max(0,i-h);hi=min(len(x),i+h+1)
        seg=x[lo:hi];tt=t[lo-i:hi-i]
        if len(seg)<p+1:
            out[i]=x[i];continue
        c=np.polyfit(tt,seg,p)
        out[i]=np.polyval(c,0)
    return out
m=medfilt(cum,21)
sm=savgol(m,61,3)
sm[0]=0.0
np.save("work/path_smooth.npy",sm)
print("raw",cum.min(0),cum.max(0))
print("smooth",sm.min(0),sm.max(0))
print("resid",np.sqrt(((cum-sm)**2).sum(1).mean()))
for i in range(0,n,40): print(i,sm[i].round(1))
