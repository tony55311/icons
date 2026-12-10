"""Segment amulet images into piece / yellow masks, clean features below printable size."""
import cv2, numpy as np, sys, json
TARGET_H = 50.0          # mm, overall height incl. hanging tab
MIN_FEAT = 0.45          # mm, thinnest printable yellow stroke / dark gap
out = {}
for n in sys.argv[1:]:
    im = cv2.imread(f'src{n}.webp')
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    Hh, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    white = (S < 60) & (V > 190)
    piece = (~white).astype(np.uint8)
    piece = cv2.morphologyEx(piece, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    yellow = ((Hh >= 18) & (Hh <= 38) & (S > 90) & (V > 150)).astype(np.uint8) & piece
    ys, xs = np.nonzero(piece)
    h_px = ys.max() - ys.min() + 1
    mmpx = TARGET_H / h_px
    k = max(3, int(round(MIN_FEAT / mmpx)) | 1)
    ell = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    y_clean = cv2.morphologyEx(yellow, cv2.MORPH_OPEN, ell)      # drop too-thin yellow
    # too-thin dark lines (eyes, nose, brows): WIDEN them instead of filling them in
    thin_dark = cv2.morphologyEx(yellow, cv2.MORPH_CLOSE, ell) & (1 - yellow)
    thin_dark = cv2.morphologyEx(thin_dark, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    widen = cv2.dilate(thin_dark, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k // 2 + 1, k // 2 + 1)))
    y_clean = y_clean & (1 - widen)
    y_clean = cv2.morphologyEx(y_clean, cv2.MORPH_OPEN, ell)     # re-drop any slivers this created
    y_clean &= piece
    lost_y = (yellow & (1 - y_clean)).sum(); gained = (y_clean & (1 - yellow)).sum()
    vis = im.copy(); vis[(yellow & (1 - y_clean)) > 0] = (255, 0, 255); vis[(y_clean & (1 - yellow)) > 0] = (0, 255, 0)
    cv2.imwrite(f'diff{n}.png', vis)
    cv2.imwrite(f'piece{n}.png', piece * 255); cv2.imwrite(f'yellow{n}.png', y_clean * 255)
    out[n] = dict(mmpx=mmpx, w_mm=(xs.max() - xs.min() + 1) * mmpx, h_mm=h_px * mmpx, kernel_px=k,
                  lost_px=int(lost_y), gained_px=int(gained))
    print(n, out[n])
json.dump(out, open('seg.json', 'w'))
