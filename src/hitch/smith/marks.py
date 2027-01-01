"""Numbered candidate points, so a small model CHOOSES a point instead of estimating its coordinates."""
import cv2
import numpy as np


def candidates(image, box, n=60, spacing=14):
    x0, y0, x1, y1 = box
    grey = cv2.cvtColor(image[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    smooth = cv2.bilateralFilter(grey, 9, 40, 9)           # path-tracer noise would win every corner otherwise
    got = cv2.goodFeaturesToTrack(smooth, n, 0.02, spacing, blockSize=7)
    return [] if got is None else [(float(u + x0), float(v + y0)) for u, v in got.reshape(-1, 2)]


def card(image, box, points, width=1200):
    """the crop with each candidate numbered"""
    x0, y0, x1, y1 = box
    k = width / (x1 - x0)
    out = cv2.resize(image[y0:y1, x0:x1], None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
    for i, (u, v) in enumerate(points):
        p = (int((u - x0) * k), int((v - y0) * k))
        cv2.circle(out, p, 4, (0, 255, 255), -1)
        cv2.putText(out, str(i), (p[0] + 5, p[1] - 4), 0, 0.5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(out, str(i), (p[0] + 5, p[1] - 4), 0, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
    return out


def resolve(claim, points):
    """replace {"mark": 7} or ["m", 7] pointers in a claim by the candidate's pixel"""
    out = {}
    for k, v in claim.items():
        if isinstance(v, dict) and 'mark' in v:
            if not (isinstance(v['mark'], int) and 0 <= v['mark'] < len(points)):
                raise ValueError(f'"{k}": there is no mark {v["mark"]!r}')
            v = list(points[v['mark']])
        out[k] = v
    return out
