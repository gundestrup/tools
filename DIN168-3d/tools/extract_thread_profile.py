"""Extract the averaged thread cross-section from a cap STL by helix unwrapping.

For a single-start helix, folding vertices by phase = (s - (P/2pi)*theta) mod P
collapses every turn onto one pitch-long profile. The inner surface radius per
phase bin traces the thread shape: crest (small r) -> flank -> root (large r).
Usage: python3 tools/extract_thread_profile.py <file.stl> [pitch]
"""
import struct, sys, math, os

def load_verts(path):
    data = open(path, 'rb').read()
    n = struct.unpack('<I', data[80:84])[0]
    rec = struct.Struct('<12x9f2x')
    out = []
    for t in rec.iter_unpack(data[84:84 + n*50]):
        out += [(t[0],t[1],t[2]),(t[3],t[4],t[5]),(t[6],t[7],t[8])]
    return out

def analyze(path, pitch):
    v = load_verts(path)
    ext = [max(p[i] for p in v)-min(p[i] for p in v) for i in range(3)]
    ax = sorted(range(3), key=lambda i: abs(ext[(i+1)%3]-ext[(i+2)%3]))[0]
    u, w = (ax+1)%3, (ax+2)%3
    cu = (min(p[u] for p in v)+max(p[u] for p in v))/2
    cw = (min(p[w] for p in v)+max(p[w] for p in v))/2
    smin = min(p[ax] for p in v); smax = max(p[ax] for p in v)
    span = smax-smin
    pts = []
    for p in v:
        du, dw = p[u]-cu, p[w]-cw
        pts.append((p[ax], math.hypot(du,dw), math.atan2(dw,du)))
    r_crest_est = sorted(r for _,r,_ in pts)[len(pts)//50]  # ~2nd pct radius
    band_lo, band_hi = r_crest_est-0.3, r_crest_est+3.2
    k = pitch/(2*math.pi)
    NB = 48
    bins = [[] for _ in range(NB)]
    for s, r, th in pts:
        if not (band_lo < r < band_hi): continue
        if not (smin+0.12*span < s < smax-0.12*span): continue
        ph = (s - k*th) % pitch
        bins[int(ph/pitch*NB) % NB].append(r)
    prof = []
    for b in bins:
        if len(b) >= 4:
            b.sort()
            prof.append(b[max(0, len(b)//20)])  # robust min ~5th pct
        else:
            prof.append(None)
    ok = [x for x in prof if x is not None]
    if len(ok) < NB*0.6:
        print(f"{os.path.basename(path)}: insufficient fold coverage ({len(ok)}/{NB})"); return
    rmin, rmax = min(ok), max(ok)
    depth = rmax-rmin
    mid = rmin+depth/2
    above = sum(1 for x in ok if x > mid)/len(ok)
    compact = ' '.join(f"{x:.2f}" if x is not None else '---' for x in prof[::2])
    print(f"{os.path.basename(path)} (axis {'XYZ'[ax]}, P={pitch}):")
    print(f"  crest_r~{rmin:.2f} root_r~{rmax:.2f} depth~{depth:.2f}mm crest_frac~{1-above:.2f}")
    print(f"  profile[24 x {pitch/24:.2f}mm]: {compact}")

P = float(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].replace('.','').isdigit() else 4.0
files = [f for f in sys.argv[1:] if f.endswith(('.stl','.STL'))]
for f in files:
    try: analyze(f, P)
    except Exception as e: print(f"{os.path.basename(f)}: {type(e).__name__} {e}")
