"""Bilingual analytical walkthroughs. Requires Pillow, FFmpeg, YaHei and Arial.

Run py -3 tools/render_walkthrough.py. The arm is a schematic spatial linkage
in mm. Playback stretches the eight-second E3 transfer for inspection.
"""

import csv
import math
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from graspx.mechanics import assess, capacities, G, FACTOR
from graspx.kinematics import approach
from graspx.planner import plan

MEDIA = ROOT / "media"
NAVY, TEAL, AMBER, STEEL = "#1B365D", "#0F766E", "#B45309", "#3B6E8C"
EDGE, LIGHT, ICE, GRAY = "#CBD5E1", "#F8FAFC", "#D6F1ED", "#64748B"
S, FPS = 2, 20
with (ROOT / "analysis/outputs/recovery.csv").open() as data:
    CYCLES = [float(row["cycle_s"]) for row in csv.DictReader(data)]
JAW_LIMIT = capacities(1)["jaw_kg"]
LONGEST = max(CYCLES)
DEMO = plan("E3")


def ease(t, a, b):
    p = min(1, max(0, (t - a) / (b - a)))
    return p * p * (3 - 2 * p)


@lru_cache(None)
def font(zh, size, bold):
    name = ("msyhbd.ttc" if bold else "msyh.ttc") if zh else ("arialbd.ttf" if bold else "arial.ttf")
    return ImageFont.truetype(name, size * S)


def xy(*args):
    return tuple(round(a * S) for a in args)


def frame(t, zh, mechanics):
    img = Image.new("RGB", (1280 * S, 696 * S), "white")
    d = ImageDraw.Draw(img)

    def tr(c, e):
        return c if zh else e

    def rect(x, y, w, h, c, edge=None, r=5):
        d.rounded_rectangle(xy(x, y, x + w, y + h), r * S, c, edge, width=2 * S)

    def dot(x, y, r, c):
        d.ellipse(xy(x - r, y - r, x + r, y + r), c)

    def line(a, b, c=EDGE, w=2):
        d.line(xy(*a, *b), c, round(w * S))

    def label(x, y, s, size=22, c=NAVY, bold=True, anchor="lm"):
        d.text(xy(x, y), s, c, font(zh, size, bold), anchor=anchor)

    def arrow(a, b, c):
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        line(a, b, c, 4)
        for delta in (-0.55, 0.55):
            line(b, (b[0] - 14 * math.cos(angle + delta), b[1] - 14 * math.sin(angle + delta)), c, 4)

    def gauge(i, title, value, p, c):
        x = 40 + i * 412
        label(x, 581, title, 20, GRAY, False)
        label(x, 620, value, 27, c)
        rect(x, 652, 370, 9, EDGE)
        rect(x, 652, max(9, min(1, p) * 370), 9, c)

    label(38, 44, "GraspX", 36)
    line((207, 26), (207, 64))
    line((40, 88), (1240, 88), NAVY)
    line((640, 110), (640, 526))
    line((40, 548), (1240, 548), NAVY)
    if mechanics:
        p = ease(t, 1, 6)
        e = 10 + 30 * p
        moment = FACTOR * 0.8 * G * e / 1000
        margin = assess("T4", 0.8, 110, 0.8, e)["peel_margin_Nm"]
        c = TEAL if margin >= 0 else AMBER
        label(236, 45, tr("偏心载荷与密封失效", "Eccentric load and seal failure"), 30)
        label(
            1240,
            45,
            (
                tr("吸附可行", "Seal holds")
                if margin >= 0
                else tr("剥离力矩超限", "Peel limit exceeded")
            ),
            25,
            c,
            True,
            "rm",
        )
        label(40, 125, tr("剥离力矩", "Peel moment"))
        label(604, 125, tr("夹爪上限", "Jaw limit") + f" {JAW_LIMIT:.3f} kg   ·   g = {G} m/s²", 18, GRAY, False, "rm")
        # Side-mounted cup. Offset is the horizontal distance to the mass centre.
        x = 205 + 7 * e
        rect(205, 229, 358, 193, LIGHT, STEEL, 14)
        rect(212, 237, 344, 24, "#E3EDF4")
        rect(225, 270, 314, 137, "#E9F4F5", EDGE)
        rect(57, 285, 83, 70, EDGE, NAVY)
        rect(66, 294, 65, 12, "white")
        rect(140, 304, 53, 30, STEEL, NAVY)
        for j in range(4):
            r = 21 + j * 10
            rect(165 + j * 10, 320 - r, 11, r * 2, TEAL, NAVY)
        line((205, 171), (205, 320), STEEL)
        line((x, 171), (x, 319), STEEL)
        line((205, 184), (x, 184), TEAL)
        label((x + 205) / 2, 161, f"e = {e:.1f} mm", 19, TEAL, True, "mm")
        dot(x, 320, 11, NAVY)
        arrow((x, 320), (x, 389), NAVY)
        label(x + 14, 364, "2mg", 18)
        radius = 48 + 50 * p
        d.arc(xy(205 - radius, 320 - radius, 205 + radius, 320 + radius), -80, -10, c, 5 * S)
        arrow((205 + 0.94 * radius, 320 - 0.34 * radius), (205 + radius, 320 - 0.12 * radius), c)
        label(50, 461, tr("载荷", "Load"), 19, GRAY)
        label(50, 502, tr("上限", "Limit"), 19, GRAY)
        for y, m, col in [(461, moment, c), (502, moment + margin, STEEL)]:
            rect(130, y - 6, m * 480, 12, col)
            label(606, y, f"{m:.3f} N·m", 21, col, True, "rm")
        label(678, 125, tr("折算吞吐量 (件/h)", "Equivalent rate (items/h)"))
        unit = tr("件/h", "items/h")

        def point(s):
            return (740 + (s - 3) * 92, 452 - (3600 / s - 400) * 0.34)

        for rate in (400, 720, 900, 1200):
            y = point(3600 / rate)[1]
            line((740, y), (1200, y), STEEL if rate == 900 else EDGE, 1)
            label(728, y, str(rate), 17, GRAY, False, "rm")
        for s in range(3, 9):
            label(point(s)[0], 477, str(s), 18, GRAY, False, "mm")
        label(970, 510, tr("周期 (s)", "Cycle time (s)"), 19, NAVY, True, "mm")
        s = (*CYCLES[:3], LONGEST)[sum(t >= transition for transition in (2, 4, 6))]
        for j in range(100):
            start = 3 + j / 20
            line(point(start), point(start + 0.05), TEAL if start < s else STEEL, 4)
        for v in (3, 5, LONGEST):
            a, b = point(v)
            dot(a, b, 6, NAVY)
            label(
                a + 18 if v <= 5 else a - 12,
                b - 26,
                f"{3600/v:g}",
                21,
                NAVY,
                True,
                "lm" if v <= 5 else "rm",
            )
        dot(*point(s), 11, TEAL)
        dot(*point(s), 5, "white")
        gauge(0, tr("剥离裕度", "Peel margin") + "  ·  0.8 kg  /  80%", f"{margin:+.3f} N·m", (0.2 + margin) / 0.6, c)
        gauge(1, tr("周期", "Cycle time"), f"{s:.1f} s", s / LONGEST, STEEL)
        gauge(2, tr("折算吞吐量", "Equivalent rate"), f"{3600/s:.1f}".removesuffix(".0") + f" {unit}", 3 / s, TEAL)
    else:
        yaw = 30 * (ease(t, 1.2, 2.6) - ease(t, 3.6, 4.6))
        state = sum(t >= v for v in (1.2, 2.6, 3.6, 4.7, 5.8, 7.4, 8.3, 9.5, 10.5, 13.5))
        labels = [
            ("正向进给受阻", "Frontal entry blocked"),
            ("校核斜向进给路径", "Check oblique approach"),
            ("工具可进给 · 带载撤出受阻", "Tool fits · loaded exit blocked"),
            ("获批移障 · 登记临时槽位", "Move bin to reserved buffer"),
            ("RGB + 双目主动红外重建", "RGB + active stereo IR"),
            ("夹爪开度不足 · 选用吸盘", "Jaw limit exceeded · use suction"),
            ("测试抬升", "Test lift"),
            ("真空掉压 · 重新成像", "Vacuum loss · re-image"),
            ("重抓并恢复密封", "Retry and reseal"),
            ("带载撤出", "Loaded withdrawal"),
            ("确认放置后更新库存", "Tray verified · inventory updated"),
        ]
        label(236, 45, tr(*labels[state]), 29, AMBER if state in (0, 2, 7) else NAVY)
        label(1240, 45, tr("透明容器  E3", "Clear container  E3"), 23, STEEL, True, "rm")
        label(40, 118, tr("俯视 · 进给扫掠区", "Plan · tool sweep"), 20)
        label(676, 118, tr("侧视 · 层高 (mm)", "Elevation (mm)"), 20)

        def top(x, y, z):
            return 93 + x * 0.57, 327 + y * 0.57

        def side(x, y, z):
            return 734 + x * 0.41, 360 - z * 0.27

        rect(378, 190, 222, 274, LIGHT, EDGE)
        for y in (190, 456):
            rect(378, y, 222, 8, STEEL)
        rect(227, 385, 126, 99, LIGHT, STEEL)
        rect(234, 392, 112, 85, "white", EDGE)
        label(290, 507, tr("出库托盘", "Outbound tray"), 18, GRAY, False, "mm")
        angle = math.radians(yaw)
        gap = approach(0, yaw)["blocker_mm"]
        shift = ease(t, 3.6, 4.6)
        col = TEAL if gap >= 0 or shift == 1 else AMBER
        line(top(500, -300 * math.tan(angle), 0), top(800, 0, 0), ICE if col == TEAL else "#FAE7D3", 40)
        arrow(top(500, -300 * math.tan(angle), 0), top(800, 0, 0), col)
        if state >= 3:
            rect(41, 149, 98, 89, LIGHT, STEEL)
            label(90, 259, tr("临时槽位", "Buffer"), 18, GRAY, False, "mm")
        bx, by = 435 - 345 * shift, 327 - 133 * shift
        dot(bx, by, 26, AMBER)
        dot(bx, by, 23, "#FFE2C3")
        label(bx, by, tr("箱", "Bin"), 16, AMBER, True, "mm")
        for x in (939, 1152):
            rect(x, 114, 7, 394, EDGE)
        for z in (-400, 0, 400, 800):
            y = side(0, 0, z)[1]
            rect(939, y + 31, 220, 6, STEEL)
            label(1236, y, f"{z:+d}", 17, GRAY, False, "rm")
            if z:
                for x in (961, 1041):
                    rect(x, y - 16, 72, 46, "#EAF0F5", EDGE)
                    rect(x + 23, y - 5, 26, 6, EDGE)
        rect(949, 507, 200, 24, NAVY)
        for x in (973, 1095):
            rect(x, 515, 29, 5, TEAL)
        rect(686, 379, 96, 149, LIGHT, STEEL)
        rect(674, 520, 120, 10, NAVY)
        rect(853, 391, 68, 12, STEEL)
        # The elbow lies above the shoulder-wrist chord in its radial plane.
        drag = ease(t, 10.5, 11.9)
        place = ease(t, 11.9, 12.9)
        dx = 340 * ease(t, 5.8, 7.3) - 60 * (ease(t, 8.5, 8.9) - ease(t, 9.5, 10))
        target_x = 460 + dx - 410 * drag - 77 * place
        x = target_x - 76 * ease(t, 12.9, 13.4)
        # The planner screens the angled path before any arm motion.
        y = 188 * place
        z = 63 * (ease(t, 7.4, 8.3) - ease(t, 8.3, 8.6) + ease(t, 10, 10.6) - place)
        wx, wy = x - 218, y
        r = math.hypot(wx, wy)
        u = math.acos(math.hypot(r, z) / 650) + math.atan2(z, r)
        elbow = (325 * math.cos(u) * wx / r, 325 * math.cos(u) * wy / r, 325 * math.sin(u))
        for project, scale in [(top, 0.57), (side, 0.41)]:
            a, b, w, h = [project(*pt) for pt in ((0, 0, 0), elbow, (wx, wy, z), (x, y, z))]
            for p, q, width in [(a, b, 52), (b, w, 39), (w, h, 21)]:
                for pad, ink in [(0, NAVY), (5, EDGE), (12, LIGHT)]:
                    line(p, q, ink, width - pad)
            for pos, radius in [(a, 35), (b, 27), (w, 21)]:
                for pad, ink in [(0, NAVY), (3, LIGHT), (8, STEEL), (12, EDGE)]:
                    dot(*pos, radius - pad, ink)
                for angle_deg in range(0, 360, 90):
                    theta = math.radians(angle_deg)
                    dot(
                        pos[0] + (radius - 5) * math.cos(theta),
                        pos[1] + (radius - 5) * math.sin(theta),
                        1.7,
                        NAVY,
                    )
            for i in range(4):
                frac = 0.84 + 0.04 * i
                dot(w[0] + frac * (h[0] - w[0]), w[1] + frac * (h[1] - w[1]), 7 + i, STEEL)
            rect(h[0] - 8, h[1] - 14, 11, 28, AMBER if state == 7 else TEAL, NAVY)
            tx, ty = project(target_x if drag else 800, y if drag else 0, z)
            size = 110 * scale
            rect(tx, ty - size / 2, size, size, ICE, TEAL)
            if state >= 4:
                for i in range(1, 7):
                    k = i * size / 7
                    line((tx + k, ty - size / 2), (tx + k, ty + size / 2), "#76BAB6", 1)
                    line((tx, ty - size / 2 + k), (tx + size, ty - size / 2 + k), "#76BAB6", 1)
            if state in (4, 7):
                sy = ty - size / 2 + (t * 1.6 % 1) * size
                line((tx - 5, sy), (tx + size + 5, sy), TEAL, 4)
            rect(tx + size / 2 - 14, ty - 11, 28, 22, ICE)
            label(tx + size / 2, ty, "E3", 17, NAVY, True, "mm")
        if state < 5 or state == 7:
            gauge(0, tr("偏航角", "Entry yaw"), f"+{yaw:.0f}°", yaw / 30, STEEL)
        if state < 3:
            gauge(1, tr("工具净距", "Tool clearance"), f"{gap:+.1f} mm", (gap + 90) / 110, col)
            loaded = approach(0, yaw, payload_radius_mm=55)["blocker_mm"]
            gauge(2, tr("带载净距", "Loaded clearance"), f"{loaded:+.1f} mm", (loaded + 120) / 120, AMBER)
        elif state == 3:
            gauge(1, tr("移障次数", "Relocations"), "1 / 1", 1, STEEL)
            gauge(2, tr("移障耗时", "Relocation time"), "+1.0 s", 1, STEEL)
        elif state in (4, 7):
            gauge(1, tr("有效深度", "Valid depth"), "95%", 0.95, STEEL)
            gauge(2, tr("双目红外匹配率", "Stereo IR support"), "80%", 0.8, TEAL)
        else:
            if state != 10:
                gauge(0, tr("夹爪载荷上限", "Jaw payload limit") + f" {JAW_LIMIT:.3f} kg", "110 mm > 85 mm", 1, AMBER)
                gauge(1, tr("密封占比", "Effective seal"), "80%", 0.8, TEAL)
                gauge(2, tr("剥离裕度", "Peel margin"), "+0.346 N·m", 0.69, TEAL)
            else:
                gauge(0, tr("重抓次数", "Retries"), f"{DEMO['retries']} / 2", 1, TEAL)
                gauge(1, tr("含移障的总周期", "Cycle with relocation"), f"{DEMO['cycle_s']:.1f} s", 1, STEEL)
                gauge(2, tr("折算吞吐量", "Equivalent rate"), f"{DEMO['jobs_per_h']:g} " + tr("件/h", "items/h"), 3 / LONGEST, STEEL)
    return img.resize((1280, 696), Image.Resampling.LANCZOS)


def white_canvas(path):
    """Restore canvas white after video conversion, preserving GIF frame deltas."""
    with path.open("r+b") as stream:
        header = stream.read(13)
        if header[10] & 128:
            for _ in range(2 << (header[10] & 7)):
                if min(stream.read(3)) >= 252:
                    stream.seek(-3, 1)
                    stream.write(bytes([255] * 3))


def render(lang, mechanics):
    ff = ["ffmpeg", "-loglevel", "error", "-y"]
    stem = "mechanics_and_recovery_loop" if mechanics else "hero_walkthrough"
    gif = MEDIA / f"{stem}_{lang}.gif"
    with TemporaryDirectory() as scratch:
        video = (Path(scratch) if mechanics else MEDIA) / f"demo_{lang}.mp4"
        with subprocess.Popen(
            ff
            + [
                "-f",
                "rawvideo",
                "-s",
                "1280x696",
                "-pix_fmt",
                "rgb24",
                "-r",
                str(FPS),
                "-i",
                "-",
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "14",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                video,
            ],
            stdin=subprocess.PIPE,
        ) as proc:
            for i in range(FPS * (8 if mechanics else 15)):
                img = frame(i / FPS, lang == "zh", mechanics)
                if not mechanics and i == 5 * FPS:
                    img.save(MEDIA / f"hero_poster_{lang}.png")
                proc.stdin.write(img.tobytes())
        if proc.returncode:
            raise RuntimeError("Video encode failed")
        vf = "fps=10,scale=960:-2:flags=lanczos"
        subprocess.run(
            ff
            + [
                "-i",
                video,
                "-filter_complex",
                f"{vf},split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=none",
                "-loop",
                "0",
                gif,
            ],
            check=True,
        )
        white_canvas(gif)
        assets = [gif]
        if not mechanics:
            assets.extend([video, MEDIA / f"hero_poster_{lang}.png"])
            if lang == "zh":
                assets.append(Path(shutil.copyfile(video, MEDIA / "demo.mp4")))
        for path in assets:
            shutil.copyfile(path, ROOT / "docs/media" / path.name)


if __name__ == "__main__":
    for language in ("zh", "en"):
        for secondary in (False, True):
            render(language, secondary)
