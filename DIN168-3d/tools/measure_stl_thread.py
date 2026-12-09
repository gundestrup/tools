"""Extract internal-thread groove profiles from cap/adapter STL meshes.

Slice-envelope method: detect the rotation axis (the odd-one-out bbox
dimension), take a thin angular wedge containing the axis, and trace the
minimum-radius envelope along it. Thread ridges appear as periodic
oscillations. Usage: python3 tools/measure_stl_thread.py <file.stl> [...]
"""
import struct, sys, math, os

def load_verts(path):
    data = open(path, 'rb').read()
    n = struct.unpack('<I', data[80:84])[0]
    rec = struct.Struct('<12x9f2x')
    out = []
    for t in rec.iter_unpack(data[84:84 + n * 50]):
        out += [(t[0],t[1],t[2]),(t[3],t[4],t[5]),(t[6],t[7],t[8])]
    return out

def analyze(path):
    v = load_verts(path)
    ext = [max(p[i] for p in v)-min(p[i] for p in v) for i in range(3)]
    # axis = dimension whose extent differs most from the other two
    ax = max(range(3), key=lambda i: min(abs(ext[i]-ext[(i+1)%3]), abs(ext[i]-ext[(i+2)%3])))
    ax = sorted(range(3), key=lambda i: abs(ext[(i+1)%3]-ext[(i+2)%3]))[0]
    u, w = (ax+1)%3, (ax+2)%3  # the two perpendicular axes
    cu = (min(p[u] for p in v)+max(p[u] for p in v))/2
    cw = (min(p[w] for p in v)+max(p[w] for p in v))/2
    pts = []
    for p in v:
        du, dw = p[u]-cu, p[w]-cw
        r = math.hypot(du, dw)
        a = math.degrees(math.atan2(dw, du))
        pts.append((p[ax], r, a))
    wedge = sorted((s, r) for s, r, a in pts if abs(a) < 4)
    bins = {}
    for s, r in wedge:
        b = round(s/0.1)
        bins[b] = min(bins.get(b, 1e9), r)
    zl = sorted(bins)
    env = [(b*0.1, bins[b]) for b in zl]
    print(f"{os.path.basename(path)}: axis={'XYZ'[ax]} ext={ext[0]:.1f}/{ext[1]:.1f}/{ext[2]:.1f}")
    # report envelope compactly: subsample to ~30 rows
    if len(env) < 20: print('  sparse envelope'); return
    step = max(1, len(env)//30)
    rmin = min(r for _, r in env); rmax = max(r for _, r in env)
    rows = []
    for i in range(0, len(env), step):
        s, r = env[i]
        rows.append((s, r))
    # find oscillation: detrended zero-crossings within thread-like region
    vals = [r for _, r in rows]
    # simple pitch estimate: count local minima spacing in rows
    mins_idx = [i for i in range(2, len(vals)-2) if vals[i] < vals[i-1] and vals[i] < vals[i+1] and vals[i] <= vals[i-2] and vals[i] <= vals[i+2]]
    sp = [ (rows[mins_idx[j+1]][0]-rows[mins_idx[j]][0]) for j in range(len(mins_idx)-1)]
    line = ' '.join(f"{r:.1f}" for _, r in rows)
    print(f"  s-range [{rows[0][0]:.1f}..{rows[-1][0]:.1f}] rmin={rmin:.2f} rmax={rmax:.2f}")
    print(f"  minR envelope ({len(rows)} rows, step {step*0.1:.2f}mm): {line}")
    if sp:
        sp.sort()
        print(f"  ridge spacing median~{sp[len(sp)//2]:.2f}mm all={[round(x,1) for x in sp]}")

for f in sys.argv[1:]:
    try: analyze(f)
    except Exception as e: print(f"{os.path.basename(f)}: {type(e).__name__} {e}")
