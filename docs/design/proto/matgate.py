"""Q3 prototype: per region material numbers, photo vs render; bars from two controls on the photo alone."""
import sys, numpy as np, cv2
from PIL import Image
S = sys.argv[1]
def lab(p): return cv2.cvtColor(np.asarray(Image.open(p).convert('RGB'), np.float32)/255, cv2.COLOR_RGB2LAB)
P, R = lab(S+'/exam/photo.jpg'), lab(S+'/exam/render_small.jpg')
REG = {'back_wall': (162,195,220,320), 'left_wall': (20,420,75,560), 'right_wall': (500,380,600,520),
       'floor': (200,790,420,880), 'ceiling': (200,75,360,135), 'blue_drum': (330,500,410,660),
       'pink_bin': (85,690,180,780), 'grey_bucket': (20,760,120,860), 'red_sari': (235,180,305,310),
       'shelf': (80,210,160,250), 'white_bucket': (540,690,595,755), 'tin_sheet': (190,480,300,560)}
def shrink(b, k=.15):
    w, h = b[2]-b[0], b[3]-b[1]; return (int(b[0]+k*w), int(b[1]+k*h), int(b[2]-k*w), int(b[3]-k*h))
def crop(img, b): return img[b[1]:b[3], b[0]:b[2]]
def feats(c):
    L, a, b = c[..., 0], c[..., 1], c[..., 2]
    hp = L - cv2.GaussianBlur(L, (0, 0), 3)
    return dict(ab=np.array([np.median(a), np.median(b)]), tex=float(hp.std())+0.5,
                coarse=float(cv2.GaussianBlur(L, (0, 0), 4).std())+0.5,
                hi=float((L > np.median(L)+25).mean()))
def dist(x, y):
    return dict(chroma=float(np.linalg.norm(x['ab']-y['ab'])), tex=abs(float(np.log2(y['tex']/x['tex']))),
                coarse=abs(float(np.log2(y['coarse']/x['coarse']))), hi=abs(x['hi']-y['hi']))
reg = {k: shrink(v) for k, v in REG.items()}
F = {k: feats(crop(P, v)) for k, v in reg.items()}
jit = []
for k, b in reg.items():
    for dx, dy in ((6,0),(-6,0),(0,6),(0,-6)):
        jit.append(dist(F[k], feats(crop(P, (b[0]+dx, b[1]+dy, b[2]+dx, b[3]+dy)))))
keys = ('chroma','tex','coarse','hi')
bar = {m: float(np.percentile([d[m] for d in jit], 95)) for m in keys}
def fails(d): return [m for m in keys if d[m] > bar[m]]
swap = [fails(dist(F[a], F[b])) for a in reg for b in reg if a != b]
print('bars (p95 of 6 px jitter):', {m: round(v, 2) for m, v in bar.items()})
print(f'control A, shifted self: {sum(bool(fails(d)) for d in jit)}/{len(jit)} fail (false alarms)')
print(f'control B, wrong region: {sum(bool(f) for f in swap)}/{len(swap)} fail (detections)')
print(f'{"region":13s}' + ''.join(f'{m:>8s}' for m in keys) + '  fails')
n = 0
for k, b in reg.items():
    d = dist(F[k], feats(crop(R, b))); n += bool(fails(d))
    print(f'{k:13s}' + ''.join(f'{d[m]:8.2f}' for m in keys), ' ', fails(d))
print(f'render: {n}/{len(reg)} regions fail')
score = lambda d: max(d[m]/bar[m] for m in keys)
for name, rule in (('any metric', lambda d: len(fails(d)) >= 1), ('two metrics', lambda d: len(fails(d)) >= 2),
                   ('score>1.5', lambda d: score(d) > 1.5), ('score>2', lambda d: score(d) > 2)):
    a = sum(rule(d) for d in jit); b = sum(rule(dist(F[x], F[y])) for x in reg for y in reg if x != y)
    c = [k for k, v in reg.items() if rule(dist(F[k], feats(crop(R, v))))]
    print(f'{name:12s} false alarms {a}/48  wrong-region caught {b}/132  render fails {len(c)}/12')
print('render scores', sorted(((round(score(dist(F[k], feats(crop(R, v)))), 1), k) for k, v in reg.items()), reverse=True))
