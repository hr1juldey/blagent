"""Room junction lines scored against the photo's edges; sweep one room parameter."""
import sys, numpy as np, cv2
from PIL import Image
S = sys.argv[1]; exec(open('replay.py').read())
d, cam, R = load()
g = np.asarray(Image.open(S+'/exam/photo.jpg').convert('L'), np.float32)/255
gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)/4, cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)/4

def support(p, q, n=400, th=0.08, tol=2):
    """fraction of samples with a gradient ALONG THE NORMAL >= th within +-tol px of the projected segment"""
    ys = np.linspace(0, 1, n)[:, None]
    P = np.array(p) + ys*(np.array(q)-np.array(p))
    uv = np.array([cam.pixel(x) for x in P])
    t = uv[-1]-uv[0]; t /= np.linalg.norm(t); nx, ny = -t[1], t[0]
    hit, m = 0, 0
    for u, v in uv:
        if not (3 <= u < cam.w-3 and 3 <= v < cam.h-3): continue
        m += 1; best = 0
        for k in range(-tol, tol+1):
            a, b = int(round(u+k*nx)), int(round(v+k*ny))
            best = max(best, abs(gx[b, a]*nx + gy[b, a]*ny))
        hit += best >= th
    return (hit/m if m else 0.0), m

top, back = R['ceiling'], R['back']
def seg(x, z): return support((x, 1.2, z), (x, back, z))
for name, z, x0 in (('left floor', 0, R['left_wall']), ('left ceiling', top, R['left_wall']),
                    ('right floor', 0, R['right_wall']), ('right ceiling', top, R['right_wall'])):
    xs = x0 + np.arange(-0.30, 0.3001, 0.01)
    sc = np.array([seg(x, z)[0] for x in xs])
    i = int(sc.argmax())
    print(f'{name:14s} at room x={x0:+.3f}: support {seg(x0, z)[0]:.2f} (n={seg(x0,z)[1]}) | best x={xs[i]:+.3f} '
          f'support {sc[i]:.2f} | sweep median {np.median(sc):.2f} p90 {np.percentile(sc,90):.2f}')
