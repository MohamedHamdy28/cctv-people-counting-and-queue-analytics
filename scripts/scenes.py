"""Build original non-photographic shop footage and independent floor-plane references.

Requires ModernGL 5.12, glcontext 3.3, Pillow 12, NumPy 2.2.6, EGL and FFmpeg.
Run from the project root with python scripts/scenes.py door queue normal stress dim.
"""

import json
import math
import os
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

os.environ.setdefault("LP_NUM_THREADS", "2")
import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SECS = 960, 540, 10, 20
V = np.array
cos, sin, pi = math.cos, math.sin, math.pi

VERT = """#version 330
uniform mat4 transform;
in vec3 pos;
in vec3 normal;
in vec3 color;
out vec3 n, world, pigment;
void main() {
  world=pos; n=normal; pigment=color;
  gl_Position=transform*vec4(pos,1);
}"""
FRAG = """#version 330
in vec3 n,world,pigment;
out vec4 frag;
uniform float dim;
float hash(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx)*.1031);
    p3 += dot(p3,p3.yzx+33.33);
    return fract((p3.x+p3.y)*p3.z);
}
void main() {
    if (pigment.x<0.) {
        frag=vec4(.033,.052,.071,pigment.y*pow(max(0.,1.-length(n.xy)),1.7));
        return;
    }
    vec3 N=normalize(n), c=pigment;
    vec3 key=normalize(vec3(-.66,-.42,1.));
    float diff=max(0.,dot(N,key)), hemi=.5+.5*N.z;
    vec3 light=vec3(.54,.594,.637)+hemi*.23+diff*vec3(.42,.40,.34);
    float edge=pow(1.-abs(dot(N, normalize(vec3(0,-8,4.7)-world))),4.);
    vec2 uv=world.xy;
    float d=world.z;
    if (d<0.0001) {
        vec2 tile=uv*.95;
        vec2 grid=abs(fract(tile)-.5);
        float seam=smoothstep(.486,.50,max(grid.x,grid.y));
        c*=1.-.21*seam-.04*hash(floor(tile));
        c+=.007*cos(uv.x*41.+sin(uv.y*7.)+sin(uv.y*22.));
        float x=uv.x-.38*uv.y;
        c+=.066*smoothstep(.15,.45,abs(fract(x*.44)-.5))*smoothstep(-.15,2.,-uv.y);
    }
    c*=light;
    c+=.033*edge;
    c*=1.-.095*smoothstep(2.,7.,length(uv+vec2(.1,.9)));
    c+=.027*(hash(gl_FragCoord.xy)-.5);
    frag=vec4(c*dim,1.);
}"""


def unit(p):
    return p / np.linalg.norm(p)


class Camera:
    def __init__(self, distance=7.4, height=4.8, focal=842, offset=0):
        p = V([offset, -distance, height])
        z = unit(V([0, 0, 0.65]) - p)
        x = unit(np.cross(z, [0, 0, 1]))
        y = np.cross(x, z)
        m = np.eye(4)
        m[:3, :3] = [x, y, z]
        m[:3, 3] = -m[:3, :3] @ p
        self.m = (
            V(
                [
                    [2 * focal / W, 0, 0, 0],
                    [0, 2 * focal / H, 0, 0],
                    [0, 0, 1.023, -1.2],
                    [0, 0, 1, 0],
                ]
            )
            @ m
        )

    def pixel(self, xy):
        x, y, _, w = self.m @ [*xy, 0, 1]
        return [round(0.5 + x / w * 0.5, 6), round(0.5 - y / w * 0.5, 6)]


@lru_cache(None)
def rgb(c):
    return V(bytes_to_int(c)) / 255


def bytes_to_int(c):
    return list(bytes.fromhex(c))


@lru_cache(None)
def rings(n, levels):
    theta = np.arange(n) * (2 * pi / n)
    index = np.arange((levels - 1) * n)
    j = index + 1 - ((index + 1) % n == 0) * n
    triangles = np.stack([index, index + n, j, j, index + n, j + n], axis=1).ravel()
    return np.cos(theta)[None, :], np.sin(theta)[None, :], triangles


class Geometry:
    """Profiles along a bone, in a local right / forward / up basis."""

    def __init__(self):
        self.parts = []
        self.shadows = []

    def add(self, p, n, c):
        out = np.empty((len(p), 9), dtype="f4")
        out[:, :3] = p
        out[:, 3:6] = n
        out[:, 6:] = rgb(c) if isinstance(c, str) else c
        (self.shadows if out[0, 6] < 0 else self.parts).append(out)

    def box(self, p, size, c):
        p, s = V(p), V(size) / 2
        out = V([[1, 1, 1], [1, 1, -1], [1, -1, -1], [1, -1, 1]])[V([0, 1, 2, 0, 2, 3])]
        for i in range(3):
            n = np.roll([1, 0, 0], i)
            r = np.roll(out, i, axis=1) * s
            for j in (-1, 1):
                self.add(p + r * j, n * j, c)

    def profile(self, p, u, v, w, ringspec, c, n=12):
        # x, y radii, height, optional fore-aft offset
        a, b, i = rings(n, len(ringspec))
        data = V(ringspec, dtype=float)
        ra, rb, h = data[:, :3].T
        off = data[:, 3, None] if data.shape[1] == 4 else 0
        basis = V([u, v, w])
        local = np.stack(
            [ra[:, None] * a, rb[:, None] * b + off, h[:, None] + a * 0], axis=2
        )
        dh = h[2:] - h[:-2]
        slope = -np.diff(np.pad((ra + rb) * 0.5, 1, mode="edge"), n=1)
        slope = (slope[:-1] + slope[1:]) / np.maximum(
            np.r_[h[1] - h[0], dh, h[-1] - h[-2]], 0.001
        )
        normals = np.stack(
            [a + 0 * ra[:, None], b + 0 * ra[:, None], slope[:, None] + 0 * a], axis=2
        )
        self.add(
            (p + local.reshape(-1, 3) @ basis)[i],
            (normals.reshape(-1, 3) @ basis)[i],
            c,
        )

    def oval(self, p, r, c, u=(1, 0, 0), v=(0, 1, 0), w=(0, 0, 1), n=12):
        x, y, z = r
        self.profile(
            p,
            u,
            v,
            w,
            [
                (x * a, y * a, z * b)
                for a, b in [
                    (0, -1),
                    (0.58, -0.82),
                    (0.91, -0.42),
                    (1, 0),
                    (0.91, 0.42),
                    (0.58, 0.82),
                    (0, 1),
                ]
            ],
            c,
            n,
        )

    def cylinder(self, p, r, h, c, r2=None):
        rr = r if r2 is None else r2
        self.profile(
            p,
            [1, 0, 0],
            [0, 1, 0],
            [0, 0, 1],
            [(0, 0, 0), (r, r, 0), (rr, rr, h), (0, 0, h)],
            c,
            16,
        )

    def shadow(self, p, a, b, alpha):
        u, v, _ = rings(24, 2)
        ring = np.stack([u[0], v[0], u[0] * 0], axis=1)
        disc = np.stack([ring, ring * 0, np.roll(ring, 1, axis=0)], axis=1).reshape(
            -1, 3
        )
        self.add(V(p) + [0, 0, 0.022] + disc * [a, b, 0], disc, [-1, alpha, 0])


class Renderer:
    def __init__(self, camera, geometry, brightness=1.0):
        self.ctx = c = gl.create_standalone_context(backend="egl")
        self.program = c.program(vertex_shader=VERT, fragment_shader=FRAG)
        self.program["transform"].write(camera.m.astype("f4").T.tobytes())
        self.program["dim"].value = brightness
        self.bg = c.simple_framebuffer((W, H), samples=4)
        self.frame = c.simple_framebuffer((W, H), samples=4)
        self.resolved = c.simple_framebuffer((W, H))
        self.bg.use()
        self.bg.clear(0.28, 0.3, 0.32)
        c.enable(gl.DEPTH_TEST | gl.BLEND)
        c.depth_func = "<="
        c.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA
        self.draw(geometry)
        image = Image.new("RGB", (102, 21), "#102731")
        ImageDraw.Draw(image).text(
            (9, 2), "3D  /  SYNTHETIC", font=ImageFont.load_default(11), fill="#e5f7f8"
        )
        self.badge = image

    def draw(self, geometry):
        if geometry.parts:
            self.submit(geometry.parts)
        if geometry.shadows:
            self.ctx.fbo.depth_mask = False
            self.submit(geometry.shadows)
            self.ctx.fbo.depth_mask = True

    def submit(self, parts):
        buf = self.ctx.buffer(np.concatenate(parts).tobytes())
        va = self.ctx.vertex_array(
            self.program, [(buf, "3f 3f 3f", "pos", "normal", "color")]
        )
        va.render()
        va.release()
        buf.release()

    def render(self, geometry):
        self.ctx.copy_framebuffer(self.frame, self.bg)
        self.frame.use()
        self.draw(geometry)
        self.ctx.copy_framebuffer(self.resolved, self.frame)
        img = Image.frombytes(
            "RGB", (W, H), self.resolved.read(components=3), "raw", "RGB", 0, -1
        )
        img.paste(self.badge, (12, H - 33))
        return img


STYLES = [
    # top / pants / shoes / complexion / hair / stature / cut
    ("c5763e", "25354b", "f0e7dc", "b07852", "342921", 1.04, 0),
    ("326873", "1f2736", "d4d6d6", "d9a37e", "44342d", 0.98, 1),
    ("d7d7c6", "526476", "2a3540", "704331", "251e1a", 1.06, 2),
    ("9a4144", "334d65", "ece3db", "ebb98f", "543a27", 0.96, 3),
    ("324968", "a8967d", "2d2323", "915837", "201b1b", 1.08, 1),
    ("e6bb63", "283841", "69483b", "be8063", "403437", 1.00, 3),
    ("4f6050", "222835", "e4dcd2", "daa485", "b58d61", 1.04, 2),
    ("ba655a", "ded6c3", "744c4a", "673d2c", "221819", 0.98, 0),
]


def person(g, p, angle, phase, speed, style, elapsed):
    top, pants, shoes, skin, hair, s, cut = STYLES[style % len(STYLES)]
    forward = V([cos(angle), sin(angle), 0])
    right = V([-sin(angle), cos(angle), 0])
    up = V([0, 0, 1])
    r, f, z = right * s, forward * s, up * s
    p = V([*p, 0.0])
    stride = min(1.0, speed / 1.1)
    swing = sin(phase) * stride
    bob = 0.027 * cos(phase * 2) * stride + 0.004 * sin(elapsed * 2.8 + style)
    root = p + r * 0.022 * cos(phase) * stride + z * (0.925 + bob)
    shoulder = root + z * 0.51 + f * (0.018 + 0.032 * stride)
    g.shadow(p + [0.12, 0.06, 0.003], 0.75, 0.50, 0.45)
    g.shadow(p + [0.39, 0.23, 0.004], 0.96, 0.52, 0.24)
    g.oval(root - z * 0.01, (0.184, 0.115, 0.137), pants, r, f, z)
    for side in (-1, 1):
        hip = root + r * 0.097 * side
        lift = max(0, cos(phase) * side) * 0.105 * stride
        dx = (
            sin(phase) * side * 0.33
            if cos(phase) * side >= 0
            else math.asin(sin(phase) * side) * 0.69 / pi
        )
        foot = (
            p
            + r * 0.106 * side
            + f * (dx * stride + 0.038 * side * (1 - stride))
            + z * (0.091 + lift)
        )
        # Solve a bent two-link leg with the knee forward.
        delta = hip - foot
        d = np.linalg.norm(delta) / s
        flex = math.sqrt(max(0.0003, 0.427**2 - (d * 0.5) ** 2))
        knee = (hip + foot) * 0.5 + np.cross(right, unit(delta)) * flex * s

        def limb(a, b, rx, ry, c, wide=1):
            axis = unit(b - a)
            tangent = np.cross(axis, right)
            length = np.linalg.norm(b - a)
            g.profile(
                a,
                r,
                tangent * s,
                axis * length,
                [
                    (0, 0, -0.075),
                    (rx * 0.86, ry * 0.88, -0.03),
                    (rx, ry, 0.11),
                    (rx * 0.97 * wide, ry * 0.97 * wide, 0.44),
                    (rx * 0.86 * wide, ry * 0.86 * wide, 0.63),
                    (rx * 0.91 * wide, ry * 0.83 * wide, 0.89),
                    (rx * 0.85 * wide, ry * 0.88 * wide, 1.04),
                    (0, 0, 1.06),
                ],
                c,
            )

        limb(hip, knee, 0.091, 0.107, pants, 0.87)
        limb(knee, foot, 0.074, 0.086, pants, 0.86)
        g.shadow(foot * [1, 1, 0] + [0, 0, 0.006], 0.25, 0.17, 0.76)
        toe = foot + f * 0.057 - z * 0.031
        g.oval(toe - z * 0.021, (0.067, 0.158, 0.032), "b8b6ae", r, f, z)
        g.oval(toe, (0.067, 0.157, 0.049), shoes, r, f, z)
        g.oval(foot - z * 0.011, (0.061, 0.085, 0.055), shoes, r, f, z)
        arm = shoulder + side * 0.197 * r + f * 0.033 * side * swing
        elbow = arm + r * 0.035 * side - f * (0.053 + side * swing * 0.121) - z * 0.267
        wrist = (
            elbow
            + f * (0.093 - side * swing * 0.081)
            - z * (0.22 + 0.022 * swing * side)
        )
        g.oval(arm, (0.077, 0.093, 0.077), top, r, f, z)
        if cut in (0, 3):
            limb(arm, elbow, 0.08, 0.088, top, 0.86)
            limb(elbow, wrist, 0.064, 0.069, top, 0.91)
        else:
            limb(arm, elbow, 0.056, 0.06, skin, 0.89)
            limb(arm, 0.3 * arm + 0.7 * elbow, 0.079, 0.084, top, 0.96)
            limb(elbow, wrist, 0.051, 0.056, skin, 0.74)
        g.oval(wrist + f * 0.014 - z * 0.061, (0.038, 0.049, 0.095), skin, r, f, z)
    g.profile(
        root,
        r,
        f,
        z,
        [
            (0, 0, -0.04, 0),
            (0.197, 0.149, -0.036, 0),
            (0.189, 0.139, 0.04, 0.012),
            (0.178, 0.131, 0.08, 0),
            (0.186, 0.137, 0.22, 0.018),
            (0.212, 0.149, 0.389, 0.031),
            (0.223, 0.128, 0.513, 0.038),
            (0.176, 0.106, 0.557, 0.041),
            (0.109, 0.094, 0.576, 0.04),
            (0, 0, 0.576, 0.04),
        ],
        top,
        16,
    )
    g.oval(shoulder + z * 0.091, (0.068, 0.071, 0.122), skin, r, f, z)
    if cut == 0:
        g.oval(shoulder - f * 0.096, (0.167, 0.114, 0.098), rgb(top) * 0.81, r, f, z)
    head = shoulder + z * 0.225 + f * 0.054
    g.profile(
        head,
        r,
        f,
        z,
        [
            (0, 0, -0.127, 0.042),
            (0.069, 0.079, -0.094, 0.036),
            (0.092, 0.101, -0.03, 0.019),
            (0.095, 0.111, 0.038, 0.01),
            (0.079, 0.09, 0.102, 0),
            (0, 0, 0.12, 0),
        ],
        skin,
    )
    g.oval(head + f * 0.123 - z * 0.015, (0.019, 0.026, 0.027), skin, r, f, z)
    for side in (-1, 1):
        g.oval(head + r * 0.093 * side, (0.019, 0.027, 0.038), skin, r, f, z)
    g.oval(head + z * 0.078 - f * 0.013, (0.108, 0.13, 0.087), hair, r, f, z)
    g.oval(head - f * 0.074 + z * 0.021, (0.103, 0.076, 0.109), hair, r, f, z)
    if cut == 3:
        g.oval(head - f * 0.166 + z * 0.071, (0.063, 0.082, 0.068), hair, r, f, z)
        g.oval(head - f * 0.181 - z * 0.034, (0.053, 0.061, 0.132), hair, r, f, z)
    elif cut == 1:
        g.oval(head - f * 0.079 - z * 0.053, (0.121, 0.093, 0.187), hair, r, f, z)
    elif cut == 2:
        g.oval(head + f * 0.062 + z * 0.096, (0.109, 0.139, 0.025), "29333c", r, f, z)
        g.oval(head + z * 0.09, (0.115, 0.138, 0.084), "344355", r, f, z)


def shop(g, name):
    rng = np.random.default_rng(451)
    box = g.box
    floor = "beb8ab" if name in ("normal", "queue") else "b1b7b2"
    wood = "af7852"
    box([0, 0, -0.012], [32, 36, 0.024], floor)
    box([0, 5.6, 2], [24, 0.5, 4], "d9cbb1")
    box([0, 5.3, 0.14], [24, 0.2, 0.28], "38413e")
    box([0, 7, 3.8], [32, 0.5, 8], "becabd")

    def plant(x, y, r):
        g.shadow([x + 0.06, y, 0.007], 1.05 * r, 0.85 * r, 0.77)
        p = V([x, y, 0])
        g.cylinder(p, 0.21 * r, 0.48 * r, "ac6541", 0.302 * r)
        g.cylinder(p + [0, 0, 0.48 * r], 0.31 * r, 0.052 * r, "c07d59")
        g.cylinder(p + [0, 0, 0.532 * r], 0.28 * r, 0.005, "594133")
        for i in range(32):
            a = 2 * pi * i / 17
            change = rng.uniform(0.2, 0.89)
            axis = V([cos(a), sin(a), 0.0])
            tip = axis * change + [0, 0, 1 - change]
            center = p + (tip * 0.45 + [0, 0, 0.58]) * r
            g.oval(
                center,
                (0.064 * r, 0.016 * r, 0.34 * r),
                rng.choice(["516240", "314e3b", "658250", "3d623d"]),
                [sin(a), -cos(a), 0.0],
                axis,
                unit(tip),
                n=6,
            )

    def shelves(x, y, span):
        box([x, y, 0.99], [span, 0.5, 1.98], "363835")
        for dx in np.linspace(-span / 2 + 0.3, span / 2 - 0.3, 8):
            g.shadow([x + dx, y - 0.18, 0.004], 1.3, 0.84, 0.55)
        for i in range(5):
            h = 0.17 + 0.416 * i
            box([x, y - 0.29, h], [span, 0.46, 0.068], wood)
            box([x, y - 0.542, h + 0.01], [span, 0.016, 0.015], "edd5b8")
            palette = rng.choice(
                [
                    "b55c3a",
                    "e4ac40",
                    "f1dab8",
                    "cbad76",
                    "347166",
                    "355364",
                    "8b4334",
                    "897848",
                ],
                size=10,
            )
            for j, dx in enumerate(np.arange(0.13, span - 0.11, 0.167)):
                c = palette[int(j / 4) % len(palette)]
                size = 0.28 + 0.02 * (j // 4 % 3)
                point = V([x - span / 2 + dx, y - 0.394, h + 0.034])
                if (j // 4 + i) % 2:
                    box(point + [0, 0, size / 2], [0.154, 0.19, size], c)
                    box(
                        point + [0, -0.095, size * 0.69],
                        [0.114, 0.013, 0.052],
                        "eee7d3",
                    )
                else:
                    g.cylinder(point, 0.068, 0.197, c)
                    g.cylinder(point + [0, 0, 0.19], 0.068, 0.042, c, 0.041)
                    g.cylinder(point + [0, 0, 0.23], 0.041, 0.037, "e8d2ac")
                    g.cylinder(point + [0, 0, 0.05], 0.069, 0.074, "e3d7be")

    def register(x, y):
        p = V([x, y, 1.13])
        box(p + [0, 0, 0.024], [0.37, 0.25, 0.048], "2b3535")
        box(p + [0, 0, 0.16], [0.083, 0.083, 0.32], "283637")
        box(p + [0, 0, 0.33], [0.49, 0.073, 0.31], "182329")
        box(p + [0, -0.04, 0.33], [0.446, 0.01, 0.269], "447779")
        for j in range(3):
            box(p + [-0.05, -0.053, 0.39 - j * 0.066], [0.27, 0.008, 0.023], "99b4ab")
        box(p + [0.31, -0.19, 0.04], [0.19, 0.27, 0.085], "344445")
        box(p + [0.31, -0.19, 0.086], [0.16, 0.23, 0.01], "101d1e")

    def counter(x, y, span, depth):
        p = V([x, y, 0])
        box(p + [0, 0, 0.51], [span, depth, 1.02], "354346")
        box(p + [0, 0, 0.58], [span + 0.01, depth + 0.01, 0.91], wood)
        for i in np.arange(-span / 2, span / 2, 0.102):
            box(p + [i, -depth / 2, 0.59], [0.021, 0.02, 0.90], "694d39")
        for i in np.arange(-depth / 2, depth / 2, 0.102):
            box(p + [span / 2, i, 0.59], [0.02, 0.021, 0.90], "724e37")
        box(p + [0, 0, 1.077], [span + 0.1, depth + 0.1, 0.105], "e0ceb7")
        box(p + [0, 0, 1.015], [span + 0.025, depth + 0.025, 0.042], "393e36")
        for dx in np.linspace(-span / 2, span / 2, 9):
            for dy in [-depth / 2, depth / 2]:
                g.shadow(p + [dx, dy, 0.007], 1.08, 0.65, 0.51)
        for dy in np.linspace(-depth / 2, depth / 2, 9):
            g.shadow(p + [span / 2, dy, 0.006], 0.68, 0.77, 0.49)

    if name == "queue":
        shelves(-3.0, 4.76, 5.5)
        shelves(3.0, 4.76, 5.5)
        counter(-3.56, 0.85, 1.47, 3.61)
        register(-3.38, -0.31)
        plant(-4.31, -1.81, 1.2)
        plant(5.32, 3.47, 1.38)
        plant(0.1, 3.67, 1.34)
        for x in [-2.33, 0.23, 2.69]:
            p = V([x, 1.92, 0])
            g.shadow(p + [0.12, 0, 0.006], 0.54, 0.4, 0.76)
            g.cylinder(p, 0.187, 0.04, "454e53")
            g.cylinder(p, 0.037, 0.924, "828d8d")
            g.cylinder(p + [0, 0, 0.85], 0.072, 0.134, "364143")
        box([0.18, 1.92, 0.89], [5.04, 0.024, 0.083], "39575b")
    else:
        # Outside on the left. A recessed mat and far jamb mark the threshold.
        box([-5.04, 0.01, 0.002], [10, 36, 0.003], "8c9da4")
        for x in [-0.81, 0.82]:
            box([x, 0, 0.009], [1.59, 4.53, 0.009], "4d5b5c")
            for y in np.arange(-2.20, 2.19, 0.054):
                box([x, y, 0.016], [1.57, 0.018, 0.004], "596665")
        box([0, 0, 0.022], [0.061, 4.7, 0.009], "999e98")
        for y in [2.38]:
            box([0, y, 1.44], [0.176, 0.183, 2.88], "39484b")
            box([-0.007, y - 0.084, 1.44], [0.1, 0.04, 2.88], "718480")
            box([0, y, 0.14], [0.232, 0.231, 0.28], "222a2b")
            box([0, y + 1.63, 1.12], [0.111, 3.31, 2.24], "617b83")
        shelves(3.61, 4.59, 5.64)
        counter(4.7, 2.77, 2.91, 1.06)
        register(4.35, 2.72)
        plant(2.55, 2.87, 1.37)
        plant(-0.77, 2.82, 1.51)
        plant(-4.42, 2.76, 1.6)
        for x in [-3.71, -2.74, -1.77]:
            box([x, 4.74, 1.05], [0.942, 0.67, 2.1], "879da1")
            box([x, 4.384, 0.245], [0.947, 0.095, 0.49], "637677")
            box([x + 0.38, 4.37, 1.05], [0.091, 0.077, 2.11], "435154")
        for x in [-5.85, -0.41]:
            plant(x, 4.72, 1.44)
        if name == "stress":
            plant(1.48, -2.98, 1.38)
        if name == "normal":
            plant(4.32, -2.12, 1.29)
    for x in [-6.52, -5.56, 6.7]:
        plant(x, 4.65, 1.52)


def paths(name):
    def straight(style, t, y, speed):
        return style, [
            (t - 6 / abs(speed), -6 * np.sign(speed), y),
            (t + 6 / abs(speed), 6 * np.sign(speed), y),
        ]

    if name == "door":
        # Near-lane passer obscures a crossing after a pause.
        return [
            straight(1, 3.42, -1.48, 1.68),
            (
                0,
                [
                    (1.25, -5.8, 0.18),
                    (5.1, -0.235, 0.18),
                    (6.55, -0.235, 0.18),
                    (11, 6, 0.18),
                ],
            ),
            straight(4, 6.72, -0.52, -1.35),
            straight(3, 10.8, -1.5, 1.46),
            (
                5,
                [
                    (8.27, -6, 0.44),
                    (11.97, -0.63, 0.44),
                    (12.43, -0.63, 0.44),
                    (16.31, -6, 0.44),
                ],
            ),
            straight(2, 14.51, -0.4, -1.3),
            straight(6, 16.15, -1.45, 1.56),
        ]
    if name == "queue":
        # The first customer is served, then each advances a position.
        res = []
        for i, style in enumerate([1, 3, 2, 0, 4]):
            x = -2.23 + i * 1.06
            y = -0.37 + 0.12 * (i % 2) + 0.10 * i
            start = 2.02 * i
            pause = start + (5.56 - x) / 1.57
            points = [(start, 5.56, y), (pause, x, y), (12.5 + i * 0.22, x, y)]
            if i:
                points.append((13.2 + i * 0.22, x - 1.06, y))
            points.append((12.81 + i * 0.97, -2.32, y - 0.1))
            points.append((15.55 + i * 0.97, -2.33, -4.55))
            res.append((style, points))
        return res
    if name == "normal":
        return [
            straight(i, t, y, v)
            for i, (t, y, v) in enumerate(
                [
                    (2.7, 0.44, 1.33),
                    (5.23, -1.54, -1.45),
                    (7.2, -0.54, 1.57),
                    (9.5, 0.56, -1.24),
                    (11.58, -1.56, -1.38),
                    (13.71, 0.73, 1.60),
                    (15.77, -1.38, 1.32),
                    (17.81, 0.18, -1.48),
                ]
            )
        ]
    if name == "dim":
        return [
            straight(i + 3, t, y, v)
            for i, (t, y, v) in enumerate(
                [
                    (2.8, -1.24, -1.56),
                    (4.70, 0.57, 1.31),
                    (6.83, -0.57, 1.55),
                    (8.28, -1.54, 1.62),
                    (10.47, 0.06, -1.28),
                    (13.33, 0.4, 1.38),
                    (15.72, -1.2, -1.53),
                    (17.64, 0.84, 1.24),
                ]
            )
        ]
    if name == "stress":
        return [
            straight(2, 3.6, -1.3, -1.22),
            straight(3, 3.73, -0.62, 1.25),
            straight(4, 6.99, 0.72, -1.48),
            (
                7,
                [
                    (3.0, -5.7, -1.02),
                    (7.25, 0.1, -1.02),
                    (8.35, 0.1, -1.02),
                    (12, 5.7, -1.02),
                ],
            ),
            straight(5, 10.42, 0.48, 1.68),
            straight(0, 10.54, -0.28, -1.59),
            straight(3, 10.65, -1.52, 1.51),
            straight(1, 13.12, 0.21, 1.63),
            straight(4, 15.13, -1.24, -1.31),
            straight(6, 15.32, -0.48, 1.38),
        ]
    raise ValueError(name)


def frame_at(path, t, geometry):
    style, points = path
    t0, x, y = points[0]
    if t < t0 or t > points[-1][0]:
        return None
    total = 0
    angle = pi
    for t1, x1, y1 in points[1:]:
        distance = math.hypot(x1 - x, y1 - y)
        if distance:
            angle = math.atan2(y1 - y, x1 - x)
        if t <= t1:
            r = (t - t0) / (t1 - t0)
            p = [x + (x1 - x) * r, y + (y1 - y) * r]
            phase = (total + distance * r) * pi / 0.69 + style * 1.13
            if geometry is not None:
                person(geometry, p, angle, phase, distance / (t1 - t0), style, t)
            return p
        t0, x, y = t1, x1, y1
        total += distance


def annotations(name, cam, actors):
    """Labels use only the continuous root paths. No detections enter this code."""
    zone = (-2.68, 2.60, -1.19, 0.89) if name == "queue" else (0.65, 3.27, -1.95, 1.4)
    xmin, xmax, ymin, ymax = zone
    label = dict(
        line=[cam.pixel((0, -2.27)), cam.pixel((0, 1.99))],
        zone=[
            cam.pixel(xy)
            for xy in [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax)]
        ],
        crossings=[],
        queue=[],
    )
    for _, points in actors:
        for (t0, x0, y0), (t1, x1, y1) in zip(points, points[1:]):
            if x1 * x0 < 0:
                k = -x0 / (x1 - x0)
                t = t0 + k * (t1 - t0)
                if -2.27 <= y0 + (y1 - y0) * k <= 1.99 and 0 <= t < SECS:
                    label["crossings"].append(
                        dict(t=round(float(t), 3), kind="entry" if x1 > x0 else "exit")
                    )
    label["crossings"].sort(key=lambda c: c["t"])
    for i in range(SECS * FPS):
        t = i / FPS
        people = [frame_at(a, t, None) for a in actors]
        count = sum(
            1 for p in people if p and xmin <= p[0] <= xmax and ymin <= p[1] <= ymax
        )
        label["queue"].append(dict(t=t, count=count))
    return label


def generate(name, preview=False):
    cam = Camera(
        *{
            "normal": (8.5, 4.2, 855, 1.5),
            "dim": (7.34, 4.52, 814, -1.03),
            "stress": (7.5, 4.42, 813, 0.56),
            "queue": (7.1, 4.85, 865, 0.35),
        }.get(name, ())
    )
    bg = Geometry()
    actors = paths(name)
    shop(bg, name)
    renderer = Renderer(cam, bg, 0.32 if name == "dim" else 1.0)
    dev = name in ("queue", "door")
    target = Path("web/sample" if dev else "fixtures") / (name + ".mp4")
    labels = annotations(name, cam, actors)
    print(name, labels["line"], labels["zone"], labels["crossings"], flush=True)
    if not preview:
        Path("fixtures", name + ".json").write_text(json.dumps(labels, indent=2) + "\n")
        proc = subprocess.Popen(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-s",
                f"{W}x{H}",
                "-r",
                str(FPS),
                "-pix_fmt",
                "rgb24",
                "-i",
                "-",
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-g",
                "10",
                "-crf",
                "17",
                "-threads",
                "2",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-map_metadata",
                "-1",
                str(target),
            ],
            stdin=subprocess.PIPE,
        )
    for i in [51, 67, 115] if preview else range(SECS * FPS):
        g = Geometry()
        for a in actors:
            frame_at(a, i / FPS, g)
        image = renderer.render(g)
        if preview:
            image.save(f"{name}-{i}.png")
        else:
            proc.stdin.write(image.tobytes())
    if not preview:
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg failed")
    renderer.ctx.release()


if __name__ == "__main__":
    for scene in sys.argv[1:]:
        if scene != "--preview":
            generate(scene, "--preview" in sys.argv)
