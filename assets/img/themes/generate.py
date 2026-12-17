"""Generate uniform illustration SVGs for the 'What we work on' cards."""
import math, random, os, sys

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

W, H = 800, 400
G = "#5ef0a0"   # primary green
C = "#6cc8ff"   # secondary cyan
A = "#ffc857"   # constraints / amber
BG0, BG1, BG2 = "#0c2340", "#13406b", "#0f5f4a"


def frame(body, glow=(400, 200)):
    gx, gy = glow
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{BG0}"/><stop offset=".6" stop-color="{BG1}"/><stop offset="1" stop-color="{BG2}"/>
  </linearGradient>
  <radialGradient id="glow" cx="{gx/W}" cy="{gy/H}" r=".55">
    <stop offset="0" stop-color="{G}" stop-opacity=".16"/><stop offset="1" stop-color="{G}" stop-opacity="0"/>
  </radialGradient>
  <pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse">
    <circle cx="2" cy="2" r="1.2" fill="#fff" fill-opacity=".07"/>
  </pattern>
  <pattern id="hatch" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
    <line x1="0" y1="0" x2="0" y2="10" stroke="{A}" stroke-opacity=".35" stroke-width="3"/>
  </pattern>
  <filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6"/></filter>
  <marker id="arrG" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{G}"/></marker>
  <marker id="arrC" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{C}"/></marker>
  <marker id="arrW" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#fff" fill-opacity=".6"/></marker>
</defs>
<rect width="{W}" height="{H}" fill="url(#bg)"/>
<rect width="{W}" height="{H}" fill="url(#dots)"/>
<rect width="{W}" height="{H}" fill="url(#glow)"/>
{body}
</svg>
'''


def pts(p):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in p)


def node(x, y, r=9, stroke=G, fill=BG0, sw=2.5):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def network(x0, y0, layers, dx, dy, stroke=G, edge_op=.22, r=9):
    out, pos = [], []
    for i, n in enumerate(layers):
        col = [(x0 + i * dx, y0 + (j - (n - 1) / 2) * dy) for j in range(n)]
        pos.append(col)
    for a, b in zip(pos, pos[1:]):
        for (x1, y1) in a:
            for (x2, y2) in b:
                out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#fff" stroke-opacity="{edge_op}" stroke-width="1.4"/>')
    for col in pos:
        for (x, y) in col:
            out.append(node(x, y, r, stroke))
    return "\n".join(out), pos


# ---------------------------------------------------------------- 1. Deep MPC
def deep_mpc():
    b = []
    # constraint bands
    b.append(f'<rect x="300" y="40" width="460" height="48" fill="url(#hatch)"/>')
    b.append(f'<line x1="300" y1="88" x2="760" y2="88" stroke="{A}" stroke-width="2.5" stroke-dasharray="10 7"/>')
    b.append(f'<rect x="300" y="312" width="460" height="48" fill="url(#hatch)"/>')
    b.append(f'<line x1="300" y1="312" x2="760" y2="312" stroke="{A}" stroke-width="2.5" stroke-dasharray="10 7"/>')
    # nominal trajectory and tube
    nom = lambda t: (335 + 380 * t, 235 - 90 * math.sin(math.pi * 1.2 * t) - 10 * t)
    P = [nom(i / 80) for i in range(81)]
    path = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in P)
    b.append(f'<path d="{path}" fill="none" stroke="{G}" stroke-opacity=".10" stroke-width="78" stroke-linecap="round" stroke-linejoin="round"/>')
    b.append(f'<path d="{path}" fill="none" stroke="{G}" stroke-opacity=".16" stroke-width="54" stroke-linecap="round" stroke-linejoin="round"/>')
    b.append(f'<path d="{path}" fill="none" stroke="{G}" stroke-width="2.5" stroke-dasharray="7 7" stroke-opacity=".9"/>')
    # actual (perturbed) trajectory staying inside the tube
    random.seed(4)
    act, d = [], 0.0
    for i, (x, y) in enumerate(P):
        d = 0.85 * d + random.gauss(0, 3.2)
        d = max(-17, min(17, d))
        act.append((x, y + d * min(1, i / 6)))
    b.append(f'<polyline points="{pts(act)}" fill="none" stroke="{C}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    # prediction-horizon markers
    for i in range(0, 81, 10):
        x, y = P[i]
        b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{G}"/>')
    x, y = P[0]
    b.append(f'<circle cx="{x}" cy="{y}" r="16" fill="{C}" opacity=".5" filter="url(#soft)"/>')
    b.append(f'<circle cx="{x}" cy="{y}" r="8" fill="#fff"/>')
    # neural network on the left
    net, pos = network(70, 200, [3, 4, 4, 2], 58, 46)
    b.insert(0, f'<rect x="40" y="96" width="232" height="208" rx="18" fill="#fff" fill-opacity=".04" stroke="#fff" stroke-opacity=".14"/>')
    b.append(net)
    # link from network to tube
    ox, oy = pos[-1][0]
    b.append(f'<path d="M{ox+14} {oy} C 290 {oy}, 280 {P[0][1]-30}, {P[0][0]-22} {P[0][1]-8}" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="2" stroke-dasharray="4 5" marker-end="url(#arrW)"/>')
    return frame("\n".join(b), glow=(520, 200))


# ---------------------------------------------------------- 2. Stochastic MPC
def stochastic_mpc():
    b = []
    b.append(f'<rect x="60" y="36" width="700" height="46" fill="url(#hatch)"/>')
    b.append(f'<line x1="60" y1="82" x2="760" y2="82" stroke="{A}" stroke-width="2.5" stroke-dasharray="10 7"/>')
    x0, y0, x1 = 100, 230, 640
    N = 70
    mean = lambda t: y0 - 70 * t + 25 * math.sin(math.pi * t)
    sig = lambda t: 8 + 52 * math.sqrt(t) * (1 - .35 * t)
    # 2-sigma envelope
    up = [(x0 + (x1 - x0) * i / N, mean(i / N) - 2 * sig(i / N)) for i in range(N + 1)]
    lo = [(x0 + (x1 - x0) * i / N, mean(i / N) + 2 * sig(i / N)) for i in range(N + 1)]
    b.append(f'<polygon points="{pts(up + lo[::-1])}" fill="{C}" fill-opacity=".10"/>')
    up1 = [(x, mean(i / N) - sig(i / N)) for i, (x, _) in enumerate(up)]
    lo1 = [(x, mean(i / N) + sig(i / N)) for i, (x, _) in enumerate(up)]
    b.append(f'<polygon points="{pts(up1 + lo1[::-1])}" fill="{C}" fill-opacity=".12"/>')
    # sample paths
    random.seed(11)
    for k in range(16):
        z, v, path = random.gauss(0, .15), 0.0, []
        for i in range(N + 1):
            t = i / N
            v = .8 * v + random.gauss(0, .06) if i else 0.0
            z = .985 * z + v
            path.append((x0 + (x1 - x0) * t, mean(t) + sig(t) * max(-1.9, min(1.9, z))))
        b.append(f'<polyline points="{pts(path)}" fill="none" stroke="{C}" stroke-opacity=".45" stroke-width="1.6"/>')
    mp = [(x0 + (x1 - x0) * i / N, mean(i / N)) for i in range(N + 1)]
    b.append(f'<polyline points="{pts(mp)}" fill="none" stroke="{G}" stroke-width="3.5" stroke-linecap="round"/>')
    b.append(f'<circle cx="{x0}" cy="{y0}" r="16" fill="{G}" opacity=".5" filter="url(#soft)"/>')
    b.append(f'<circle cx="{x0}" cy="{y0}" r="8" fill="#fff"/>')
    # terminal density (vertical bell curve)
    m, s = mean(1), sig(1)
    xb = x1 + 18
    bell = [(xb + 95 * math.exp(-((y - m) / s) ** 2 / 2), y) for y in range(int(m - 3.2 * s), int(m + 3.2 * s) + 1, 2)]
    b.append(f'<line x1="{xb}" y1="{m-3.3*s:.1f}" x2="{xb}" y2="{m+3.3*s:.1f}" stroke="#fff" stroke-opacity=".35" stroke-width="1.5"/>')
    safe = [(x, y) for x, y in bell if y >= 82]
    tail = [(x, y) for x, y in bell if y <= 82]
    b.append(f'<polygon points="{pts([(xb, safe[0][1])] + safe + [(xb, safe[-1][1])])}" fill="{G}" fill-opacity=".35" stroke="{G}" stroke-width="2.5"/>')
    if tail:
        b.append(f'<polygon points="{pts([(xb, tail[0][1])] + tail + [(xb, tail[-1][1])])}" fill="{A}" fill-opacity=".55" stroke="{A}" stroke-width="2"/>')
    # packets over a lossy channel
    py = 322
    b.append(f'<line x1="120" y1="{py}" x2="470" y2="{py}" stroke="#fff" stroke-opacity=".3" stroke-width="2" stroke-dasharray="3 6"/>')
    for i, px in enumerate(range(140, 470, 56)):
        if i == 3:
            b.append(f'<rect x="{px-11}" y="{py-11}" width="22" height="22" rx="4" fill="none" stroke="{A}" stroke-width="2.5" stroke-dasharray="4 3"/>')
            b.append(f'<path d="M{px-6} {py-6} L{px+6} {py+6} M{px+6} {py-6} L{px-6} {py+6}" stroke="{A}" stroke-width="2.5" stroke-linecap="round"/>')
        else:
            b.append(f'<rect x="{px-11}" y="{py-11}" width="22" height="22" rx="4" fill="{G}" fill-opacity=".85"/>')
    return frame("\n".join(b), glow=(420, 190))


# ------------------------------------------------ 3. Uncertainty & scientific ML
def uncertainty():
    b = []
    base = 300
    # input Gaussian
    g = [(x, base - 150 * math.exp(-((x - 140) / 32) ** 2 / 2)) for x in range(50, 231, 3)]
    b.append(f'<line x1="45" y1="{base}" x2="240" y2="{base}" stroke="#fff" stroke-opacity=".35" stroke-width="1.5"/>')
    b.append(f'<polygon points="{pts([(50, base)] + g + [(230, base)])}" fill="{C}" fill-opacity=".28" stroke="{C}" stroke-width="3"/>')
    # model block: field on a grid (PDE / neural operator)
    bx, by, bs, n = 300, 100, 200, 10
    b.append(f'<clipPath id="blk"><rect x="{bx}" y="{by}" width="{bs}" height="{bs}" rx="18"/></clipPath>')
    cells = []
    c0, c1, c2 = (19, 64, 107), (108, 200, 255), (94, 240, 160)
    for i in range(n):
        for j in range(n):
            u, v = (i + .5) / n, (j + .5) / n
            f = .5 + .5 * math.sin(2.4 * math.pi * u + 1.0) * math.cos(1.8 * math.pi * v - .4) * math.exp(-.6 * u)
            if f < .5:
                t = f / .5; col = tuple(int(c0[k] + (c1[k] - c0[k]) * t) for k in range(3))
            else:
                t = (f - .5) / .5; col = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))
            cells.append(f'<rect x="{bx+i*bs/n:.1f}" y="{by+j*bs/n:.1f}" width="{bs/n-2:.1f}" height="{bs/n-2:.1f}" rx="3" fill="rgb{col}" fill-opacity=".85"/>')
    b.append(f'<g clip-path="url(#blk)">{"".join(cells)}</g>')
    b.append(f'<rect x="{bx}" y="{by}" width="{bs}" height="{bs}" rx="18" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="2"/>')
    # polynomial basis curves overlay
    for k, (col, op) in enumerate([(BG0, .75), ("#fff", .8)]):
        pass
    herm = [lambda x: x, lambda x: x * x - 1, lambda x: x ** 3 - 3 * x]
    for h, col in zip(herm, ["#fff", BG0, "#fff"]):
        p = [(bx + 15 + (bs - 30) * (x + 2.2) / 4.4, by + bs / 2 - 14 * h(x)) for x in [i / 20 for i in range(-44, 45)]]
        p = [(x, y) for x, y in p if by + 12 < y < by + bs - 12]
        b.append(f'<polyline points="{pts(p)}" fill="none" stroke="{col}" stroke-opacity=".7" stroke-width="2.2"/>')
    # arrows with sample particles
    random.seed(3)
    for (xa, xb_) in [(240, 290), (510, 560)]:
        b.append(f'<line x1="{xa}" y1="200" x2="{xb_}" y2="200" stroke="{G}" stroke-width="3" marker-end="url(#arrG)"/>')
    for _ in range(9):
        b.append(f'<circle cx="{random.uniform(245, 280):.1f}" cy="{200 + random.gauss(0, 14):.1f}" r="2.6" fill="{C}"/>')
        b.append(f'<circle cx="{random.uniform(515, 550):.1f}" cy="{200 + random.gauss(0, 14):.1f}" r="2.6" fill="{G}"/>')
    # output: skewed bimodal density
    def dens(x):
        return .65 * math.exp(-((x - 615) / 20) ** 2 / 2) + .9 * math.exp(-((x - 680) / 27) ** 2 / 2)
    o = [(x, base - 155 * dens(x)) for x in range(570, 760, 3)]
    b.append(f'<line x1="565" y1="{base}" x2="762" y2="{base}" stroke="#fff" stroke-opacity=".35" stroke-width="1.5"/>')
    b.append(f'<polygon points="{pts([(570, base)] + o + [(757, base)])}" fill="{G}" fill-opacity=".28" stroke="{G}" stroke-width="3"/>')
    for xm in (622, 657, 692):
        b.append(f'<line x1="{xm}" y1="{base}" x2="{xm}" y2="{base+14}" stroke="#fff" stroke-opacity=".6" stroke-width="2"/>')
    b.append(f'<circle cx="657" cy="{base+22}" r="4" fill="{A}"/>')
    return frame("\n".join(b), glow=(400, 200))


# ------------------------------------------------------- 4. Robots and drones
def robots():
    b = []
    # flight path and drone
    fp = [(80 + i * 6.8, 150 - 55 * math.sin(i / 100 * math.pi * 1.1) + .2 * i) for i in range(91)]
    b.append(f'<polyline points="{pts(fp)}" fill="none" stroke="{C}" stroke-width="2.2" stroke-dasharray="6 7" stroke-opacity=".75"/>')
    dx, dy = 640, 140
    def drone(ang, op, dash=""):
        s = []
        for a in ang:
            ex, ey = dx + 62 * math.cos(math.radians(a)), dy + 26 * math.sin(math.radians(a))
            s.append(f'<line x1="{dx}" y1="{dy}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#fff" stroke-opacity="{op}" stroke-width="5" stroke-linecap="round" {dash}/>')
            s.append(f'<ellipse cx="{ex:.1f}" cy="{ey-8:.1f}" rx="30" ry="6" fill="{C}" fill-opacity="{.35*op:.2f}" stroke="{C}" stroke-opacity="{op}" stroke-width="2" {dash}/>')
            s.append(f'<line x1="{ex:.1f}" y1="{ey:.1f}" x2="{ex:.1f}" y2="{ey-8:.1f}" stroke="#fff" stroke-opacity="{op}" stroke-width="3"/>')
        return s
    b += drone([200, 160, 20, -20], .35, 'stroke-dasharray="5 5"')   # morphed configuration (ghost)
    b += drone([215, 145, 35, -35], 1)
    b.append(f'<circle cx="{dx}" cy="{dy}" r="22" fill="{G}" opacity=".45" filter="url(#soft)"/>')
    b.append(f'<rect x="{dx-20}" y="{dy-10}" width="40" height="20" rx="8" fill="#fff"/>')
    b.append(f'<circle cx="{dx}" cy="{dy}" r="4" fill="{G}"/>')
    # terrain
    random.seed(7)
    ter, y = [], 318
    for x in range(0, W + 1, 20):
        y = max(300, min(338, y + random.gauss(0, 7)))
        ter.append((x, y))
    b.append(f'<polygon points="{pts([(0, H)] + ter + [(W, H)])}" fill="#081a30" fill-opacity=".75"/>')
    b.append(f'<polyline points="{pts(ter)}" fill="none" stroke="{G}" stroke-opacity=".6" stroke-width="2.5" stroke-linejoin="round"/>')
    for rx, rw in [(470, 26), (520, 16), (110, 20)]:
        ty = min(yy for xx, yy in ter if abs(xx - rx) <= 20)
        b.append(f'<path d="M{rx-rw} {ty+4} Q{rx-rw*.4} {ty-rw*.9} {rx+rw*.3} {ty-rw*.6} T{rx+rw} {ty+4}z" fill="#13406b" stroke="#fff" stroke-opacity=".25" stroke-width="1.5"/>')
    def ground(x):
        for (xa, ya), (xb_, yb) in zip(ter, ter[1:]):
            if xa <= x <= xb_:
                return ya + (yb - ya) * (x - xa) / (xb_ - xa)
        return ter[-1][1]
    # footstep plan
    for fx in range(400, 600, 34):
        b.append(f'<ellipse cx="{fx}" cy="{ground(fx)-2:.1f}" rx="8" ry="3.5" fill="{G}" fill-opacity=".85"/>')
    # quadruped
    qx, qy = 250, 222
    body = f'<rect x="{qx-80}" y="{qy-22}" width="160" height="44" rx="16" fill="#e8f1f8"/>'
    head = f'<rect x="{qx+62}" y="{qy-34}" width="54" height="34" rx="10" fill="#e8f1f8"/>'
    b.append(body); b.append(head)
    LEG = "#e8f1f8"
    # (hip x, foot offset, knee direction, near/far)
    spec = [(qx - 46, 4, 1, False), (qx + 52, -6, -1, False), (qx - 62, -10, 1, True), (qx + 66, 12, -1, True)]
    for hx, foff, kd, near in spec:
        hy = qy + 6
        fx = hx + foff
        fy = ground(fx) - 5
        kx, ky = (hx + fx) / 2 + 20 * kd, (hy + fy) / 2 - 4
        op = 1 if near else .45
        b.insert(len(b) - 2 if not near else len(b), f'<polyline points="{hx},{hy} {kx:.1f},{ky:.1f} {fx:.1f},{fy:.1f}" fill="none" stroke="{LEG}" stroke-opacity="{op}" stroke-width="{12 if near else 10}" stroke-linecap="round" stroke-linejoin="round"/>')
        if near:
            b.append(f'<circle cx="{hx}" cy="{hy}" r="7" fill="{G}"/>')
            b.append(f'<circle cx="{kx:.1f}" cy="{ky:.1f}" r="5.5" fill="{G}"/>')
            b.append(f'<ellipse cx="{fx:.1f}" cy="{fy+3:.1f}" rx="9" ry="4" fill="{BG0}"/>')
    b.append(f'<rect x="{qx-56}" y="{qy-10}" width="112" height="6" rx="3" fill="{G}" fill-opacity=".8"/>')
    b.append(f'<circle cx="{qx+104}" cy="{qy-18}" r="6" fill="{BG0}"/><circle cx="{qx+104}" cy="{qy-18}" r="3" fill="{C}"/>')
    # sensing arcs
    for r_, op in [(30, .8), (52, .55), (74, .3)]:
        a1, a2 = math.radians(-25), math.radians(25)
        sx, sy = qx + 110, qy - 18
        b.append(f'<path d="M{sx+r_*math.cos(a1):.1f} {sy+r_*math.sin(a1):.1f} A{r_} {r_} 0 0 1 {sx+r_*math.cos(a2):.1f} {sy+r_*math.sin(a2):.1f}" fill="none" stroke="{C}" stroke-opacity="{op}" stroke-width="2.5" stroke-linecap="round"/>')
    return frame("\n".join(b), glow=(320, 220))


# --------------------------------------------------------------- 5. RL + GenAI
def rl():
    b = []
    # agent: policy network in a ring
    ax, ay = 165, 200
    b.append(f'<circle cx="{ax}" cy="{ay}" r="92" fill="{G}" opacity=".18" filter="url(#soft)"/>')
    b.append(f'<circle cx="{ax}" cy="{ay}" r="84" fill="{BG0}" fill-opacity=".6" stroke="{G}" stroke-width="3"/>')
    net, _ = network(ax - 48, ay, [3, 4, 3], 48, 34, r=8)
    b.append(net)
    # environment 1: grid world with an optimal path
    gx, gy, cs, n = 360, 92, 44, 5
    for i in range(n):
        for j in range(n):
            fill, op = "#fff", .06
            if (i, j) in [(2, 1), (2, 2), (1, 3), (4, 2)]:
                fill, op = A, .45
            b.append(f'<rect x="{gx+i*cs+2}" y="{gy+j*cs+2}" width="{cs-4}" height="{cs-4}" rx="6" fill="{fill}" fill-opacity="{op}" stroke="#fff" stroke-opacity=".18"/>')
    route = [(0, 4), (0, 3), (0, 2), (1, 2), (1, 1), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2), (3, 3), (4, 3), (4, 4)]
    rp = [(gx + i * cs + cs / 2, gy + j * cs + cs / 2) for i, j in route]
    b.append(f'<polyline points="{pts(rp)}" fill="none" stroke="{G}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1 9"/>')
    b.append(f'<polyline points="{pts(rp)}" fill="none" stroke="{G}" stroke-width="2" stroke-opacity=".5" stroke-linejoin="round"/>')
    sx, sy = rp[0]
    b.append(f'<circle cx="{sx}" cy="{sy}" r="9" fill="#fff"/>')
    tx, ty = rp[-1]
    star = []
    for k in range(10):
        r_ = 14 if k % 2 == 0 else 6
        a = math.radians(-90 + 36 * k)
        star.append((tx + r_ * math.cos(a), ty + r_ * math.sin(a)))
    b.append(f'<polygon points="{pts(star)}" fill="{A}"/>')
    # environment 2: a chat reply being rewarded
    cx, cy = 600, 150
    b.append(f'<path d="M{cx} {cy} h130 a14 14 0 0 1 14 14 v76 a14 14 0 0 1 -14 14 h-96 l-20 18 v-18 h-14 a14 14 0 0 1 -14 -14 v-76 a14 14 0 0 1 14 -14z" fill="#fff" fill-opacity=".1" stroke="{C}" stroke-width="2.5"/>')
    for k, (w, col) in enumerate([(112, C), (86, C), (100, C), (60, G)]):
        b.append(f'<rect x="{cx+2}" y="{cy+16+k*18}" width="{w}" height="8" rx="4" fill="{col}" fill-opacity="{.85 if col==G else .55}"/>')
    # thumbs-up / reward badge
    b.append(f'<circle cx="{cx+136}" cy="{cy+92}" r="22" fill="{G}"/>')
    b.append(f'<path d="M{cx+126} {cy+91} l8 8 l14 -16" fill="none" stroke="{BG0}" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>')
    # loop arrows: action out (top), reward back (bottom)
    b.append(f'<path d="M{ax+40} {ay-78} C 220 40, 330 40, 352 70" fill="none" stroke="{G}" stroke-width="3" marker-end="url(#arrG)"/>')
    b.append(f'<path d="M640 300 C 560 372, 300 372, {ax+52} {ay+70}" fill="none" stroke="{C}" stroke-width="3" marker-end="url(#arrC)"/>')
    return frame("\n".join(b), glow=(170, 200))


for name, fn in [("deep_mpc", deep_mpc), ("stochastic_mpc", stochastic_mpc),
                 ("uncertainty_sciml", uncertainty), ("robots", robots), ("rl_genai", rl)]:
    with open(os.path.join(OUT, name + ".svg"), "w") as f:
        f.write(fn())
print("ok")


# ------------------------------------------------------------- Home page banner
def banner():
    BW, BH = 1920, 1000
    b = []
    # receding-horizon motif: a long tube trajectory across the whole banner
    nom = lambda x: 640 - 120 * math.sin(x / BW * math.pi * 1.6 + .3) + .04 * x
    P = [(x, nom(x)) for x in range(-20, BW + 21, 12)]
    path = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in P)
    b.append(f'<path d="{path}" fill="none" stroke="{G}" stroke-opacity=".06" stroke-width="150" stroke-linecap="round"/>')
    b.append(f'<path d="{path}" fill="none" stroke="{G}" stroke-opacity=".08" stroke-width="90" stroke-linecap="round"/>')
    b.append(f'<path d="{path}" fill="none" stroke="{G}" stroke-opacity=".35" stroke-width="2.5" stroke-dasharray="9 10"/>')
    random.seed(21)
    act, d = [], 0.0
    for x, y in P:
        d = max(-26, min(26, .85 * d + random.gauss(0, 4)))
        act.append((x, y + d))
    b.append(f'<polyline points="{pts(act)}" fill="none" stroke="{C}" stroke-opacity=".45" stroke-width="2.5"/>')
    # prediction horizon: highlighted window with markers
    hx0, hx1 = 1180, 1420
    for x in range(hx0, hx1 + 1, 40):
        b.append(f'<circle cx="{x}" cy="{nom(x):.1f}" r="6" fill="{G}" fill-opacity=".8"/>')
    b.append(f'<circle cx="{hx0}" cy="{nom(hx0):.1f}" r="22" fill="{C}" opacity=".5" filter="url(#soft)"/><circle cx="{hx0}" cy="{nom(hx0):.1f}" r="9" fill="#fff"/>')

    # left: neural network
    net, _ = network(150, 360, [4, 5, 5, 3], 95, 62, r=11)
    b.append(f'<g opacity=".7">{net}</g>')

    # right top: constraint band, sample fan and terminal density
    b.append(f'<rect x="1380" y="160" width="560" height="56" fill="url(#hatch)" opacity=".8"/>')
    b.append(f'<line x1="1380" y1="216" x2="1920" y2="216" stroke="{A}" stroke-opacity=".8" stroke-width="2.5" stroke-dasharray="10 7"/>')
    x0, y0, x1, N = 1440, 410, 1760, 60
    mean = lambda t: y0 - 60 * t
    sig = lambda t: 6 + 48 * math.sqrt(t)
    random.seed(5)
    for k in range(14):
        z, v, p = random.gauss(0, .15), 0.0, []
        for i in range(N + 1):
            t = i / N
            v = .8 * v + random.gauss(0, .06) if i else 0.0
            z = .985 * z + v
            p.append((x0 + (x1 - x0) * t, mean(t) + sig(t) * max(-1.9, min(1.9, z))))
        b.append(f'<polyline points="{pts(p)}" fill="none" stroke="{C}" stroke-opacity=".4" stroke-width="1.8"/>')
    b.append(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{mean(1)}" stroke="{G}" stroke-width="3.5" stroke-linecap="round"/>')
    m, s = mean(1), sig(1)
    xb = x1 + 16
    bell = [(xb + 90 * math.exp(-((y - m) / s) ** 2 / 2), y) for y in range(int(m - 3 * s), int(m + 3 * s) + 1, 2)]
    b.append(f'<polygon points="{pts([(xb, bell[0][1])] + bell + [(xb, bell[-1][1])])}" fill="{G}" fill-opacity=".3" stroke="{G}" stroke-width="2.5"/>')

    # terrain along the bottom
    random.seed(9)
    ter, y = [], 905
    for x in range(0, BW + 1, 24):
        y = max(880, min(935, y + random.gauss(0, 8)))
        ter.append((x, y))
    b.append(f'<polygon points="{pts([(0, BH)] + ter + [(BW, BH)])}" fill="#081a30" fill-opacity=".8"/>')
    b.append(f'<polyline points="{pts(ter)}" fill="none" stroke="{G}" stroke-opacity=".55" stroke-width="2.5"/>')

    def ground(x):
        for (xa, ya), (xb_, yb) in zip(ter, ter[1:]):
            if xa <= x <= xb_:
                return ya + (yb - ya) * (x - xa) / (xb_ - xa)
        return ter[-1][1]

    # left bottom: quadruped
    qx, qy, LEG = 330, 790, "#e8f1f8"
    for hx, foff, kd in [(qx - 46, 4, 1), (qx + 52, -6, -1)]:
        fx = hx + foff; fy = ground(fx) - 5
        kx, ky = (hx + fx) / 2 + 20 * kd, (qy + 6 + fy) / 2 - 4
        b.append(f'<polyline points="{hx},{qy+6} {kx:.1f},{ky:.1f} {fx:.1f},{fy:.1f}" fill="none" stroke="{LEG}" stroke-opacity=".45" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>')
    b.append(f'<rect x="{qx-80}" y="{qy-22}" width="160" height="44" rx="16" fill="{LEG}"/>')
    b.append(f'<rect x="{qx+62}" y="{qy-34}" width="54" height="34" rx="10" fill="{LEG}"/>')
    for hx, foff, kd in [(qx - 62, -10, 1), (qx + 66, 12, -1)]:
        fx = hx + foff; fy = ground(fx) - 5
        kx, ky = (hx + fx) / 2 + 20 * kd, (qy + 6 + fy) / 2 - 4
        b.append(f'<polyline points="{hx},{qy+6} {kx:.1f},{ky:.1f} {fx:.1f},{fy:.1f}" fill="none" stroke="{LEG}" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>')
        b.append(f'<circle cx="{hx}" cy="{qy+6}" r="7" fill="{G}"/><circle cx="{kx:.1f}" cy="{ky:.1f}" r="5.5" fill="{G}"/>')
    b.append(f'<rect x="{qx-56}" y="{qy-10}" width="112" height="6" rx="3" fill="{G}" fill-opacity=".8"/>')
    b.append(f'<circle cx="{qx+104}" cy="{qy-18}" r="6" fill="{BG0}"/><circle cx="{qx+104}" cy="{qy-18}" r="3" fill="{C}"/>')
    for r_, op in [(30, .8), (52, .55), (74, .3)]:
        a1, a2 = math.radians(-25), math.radians(25)
        sx, sy = qx + 110, qy - 18
        b.append(f'<path d="M{sx+r_*math.cos(a1):.1f} {sy+r_*math.sin(a1):.1f} A{r_} {r_} 0 0 1 {sx+r_*math.cos(a2):.1f} {sy+r_*math.sin(a2):.1f}" fill="none" stroke="{C}" stroke-opacity="{op}" stroke-width="2.5" stroke-linecap="round"/>')
    for fx in range(520, 700, 36):
        b.append(f'<ellipse cx="{fx}" cy="{ground(fx)-2:.1f}" rx="8" ry="3.5" fill="{G}" fill-opacity=".7"/>')

    # right bottom: drone with flight path
    dx, dy = 1640, 690
    b.append(f'<path d="M1330 {dy+90} C 1420 {dy-60}, 1520 {dy-50}, {dx-30} {dy+4}" fill="none" stroke="{C}" stroke-opacity=".6" stroke-width="2.2" stroke-dasharray="6 7"/>')
    for ang, op, dash in [([200, 160, 20, -20], .35, 'stroke-dasharray="5 5"'), ([215, 145, 35, -35], 1, "")]:
        for a in ang:
            ex, ey = dx + 62 * math.cos(math.radians(a)), dy + 26 * math.sin(math.radians(a))
            b.append(f'<line x1="{dx}" y1="{dy}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#fff" stroke-opacity="{op}" stroke-width="5" stroke-linecap="round" {dash}/>')
            b.append(f'<ellipse cx="{ex:.1f}" cy="{ey-8:.1f}" rx="30" ry="6" fill="{C}" fill-opacity="{.35*op:.2f}" stroke="{C}" stroke-opacity="{op}" stroke-width="2" {dash}/>')
    b.append(f'<circle cx="{dx}" cy="{dy}" r="22" fill="{G}" opacity=".45" filter="url(#soft)"/><rect x="{dx-20}" y="{dy-10}" width="40" height="20" rx="8" fill="#fff"/><circle cx="{dx}" cy="{dy}" r="4" fill="{G}"/>')

    svg = frame("\n".join(b), glow=(960, 520))
    svg = svg.replace(f'viewBox="0 0 {W} {H}" width="{W}" height="{H}"', f'viewBox="0 0 {BW} {BH}" width="{BW}" height="{BH}"')
    svg = svg.replace(f'<rect width="{W}" height="{H}"', f'<rect width="{BW}" height="{BH}"')
    svg = svg.replace('r=".55">', 'r=".6">', 1)
    return svg


with open(os.path.join(OUT, "banner.svg"), "w") as f:
    f.write(banner())
print("banner ok")
