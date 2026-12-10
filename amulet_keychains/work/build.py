"""Build 2-colour flat keychain from seg masks: build.py N name dark_rgb"""
import cv2, numpy as np, trimesh, sys, json
from shapely.geometry import Polygon
from shapely.ops import unary_union
T_TOTAL, T_TOP = 3.0, 1.2      # top colour layer 1.2 mm so yellow is not tinted by the dark base
n, name = sys.argv[1], sys.argv[2]
mmpx = json.load(open('seg.json'))[n]['mmpx']
def polys(mask):
    cnts, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if hier is None: return Polygon()
    hier = hier[0]; H = mask.shape[0]; out = []
    P = lambda c: [(x * mmpx, (H - y) * mmpx) for x, y in c[:, 0, :]]
    for i, c in enumerate(cnts):
        if hier[i][3] != -1 or len(c) < 3 or cv2.contourArea(c) < 20: continue
        holes, j = [], hier[i][2]
        while j != -1:
            if len(cnts[j]) >= 3 and cv2.contourArea(cnts[j]) > 20: holes.append(P(cnts[j]))
            j = hier[j][0]
        out.append(Polygon(P(c), holes).buffer(0).simplify(0.015))
    return unary_union(out)
piece = polys((cv2.imread(f'piece{n}.png', 0) > 127).astype(np.uint8))
yellow = polys((cv2.imread(f'yellow{n}.png', 0) > 127).astype(np.uint8)).intersection(piece)
yellow = yellow.buffer(-0.01).buffer(0.01)
dark_top = piece.difference(yellow)
b = piece.bounds
def ext(g, h, z):
    gs = [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 1e-3]
    m = trimesh.util.concatenate([trimesh.creation.extrude_polygon(p, h) for p in gs])
    m.apply_translation([-b[0], -b[1], z]); return m
zb = T_TOTAL - T_TOP
dark = trimesh.boolean.union([ext(piece, zb, 0), ext(dark_top, T_TOP, zb)], engine='manifold', check_volume=False)
yel = ext(yellow, T_TOP, zb)
print(name, 'size %.1f x %.1f x %.1f mm' % (b[2] - b[0], b[3] - b[1], T_TOTAL),
      'watertight', dark.is_watertight, yel.is_watertight, 'holes in piece', sum(len(p.interiors) for p in getattr(piece, 'geoms', [piece])))
dark.export(f'../{name}_base.stl'); yel.export(f'../{name}_yellow.stl')
