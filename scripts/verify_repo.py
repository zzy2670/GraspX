"""Check a GraspX checkout without overwriting any published results."""
import csv
import hashlib
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
COUNTS = dict(reach=20, routing=5, grasp=6, recovery=8)
OWNER = "zzy2670"
ADDRESS = "127746031+" + OWNER + "@users.noreply.github.com"
PAGES = "https://zzy2670.github.io/GraspX/"
REPO = "https://github.com/zzy2670/GraspX"
# Split patterns so this source passes the same checks as the other files.
WORDS = re.compile(
    r"(?<![a-z0-9])(?:n[t]u|ma62[1]0|c[t]o|v1[7]|table\s+i[i]i|cou[r]se(?:work)?|"
    r"assig[n]ments?|home[w]ork|te[a]ms?|gro[u]ps?|adminis[t]rator)(?![a-z0-9])|"
    r"nan[y]ang|62[1]0|小[组]|团[队]|课[程]|作[业]|报[告]", re.I)
PRIVATE = re.compile(
    r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:\b[a-z]:[\\/]|/(?:home|users)/)"
    r"[^ \n]+|(?<!\w)[a-z]\d{7}[a-z]\b|\b1[3-9]\d{9}\b|"
    r"\+\d{1,3}[- ]?\d{3,4}[- ]?\d{4,8}\b|"
    r"gh[pousr]_\w{30,}|github_pat_\w{30,}|-----BEGIN .*PRIV[A]TE KEY", re.I)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def screen(text, where):
    if match := WORDS.search(text):
        raise ValueError(f"Restricted wording in {where} at {match.start()}")
    require(not PRIVATE.search(text.replace(ADDRESS, "")), f"Privacy check failed in {where}")


def scan_blob(name, data):
    screen(name, "path")
    if name.startswith("scripts/art/") and name.endswith(".png"):
        with Image.open(BytesIO(data)) as img:
            img.verify()
    if name.endswith((".png", ".gif", ".mp4")):
        require(name.startswith(("media/", "docs/media/", "scripts/art/")), f"Unknown asset in {name}")
        return
    source = data.decode("utf-8-sig")
    require("\0" not in source, "Unexpected binary file")
    if name.endswith(".svg"):
        # Matplotlib stores pixels, glyph IDs and path coordinates in attributes.
        # Scan textual content and metadata without treating digits in geometry as prose.
        root = ElementTree.fromstring(source)
        for element in root.iter():
            for key, value in element.attrib.items():
                if key.endswith("href"):
                    require(value.startswith(("#", "data:image/png;base64,")), f"External SVG link in {name}")
                if key.endswith(("label", "title", "description")):
                    screen(value, name)
        source = "\n".join(root.itertext()) + "\n" + "\n".join(re.findall(r"<!--(.*?)-->", source, re.S))
    screen(source, name)
    if name.endswith((".md", ".html", ".svg")):
        require(not re.search(r"0[.]914\b|461[.]5|原子[提]交|复核[入]账", source),
                f"Obsolete label in {name}")


def history():
    files = set()
    seen = set()

    def scan_tree(entries):
        for entry in entries.split(b"\0"):
            if not entry:
                continue
            meta, path = entry.split(b"\t", 1)
            mode, second, third = meta.decode().split()
            require(mode in ("100644", "100755"), "Expected regular files")
            oid = third if second == "blob" else second
            name = path.decode()
            if (name, oid) not in seen:
                scan_blob(name, git("cat-file", "blob", oid))
                seen.add((name, oid))
            yield name

    files.update(scan_tree(git("ls-files", "-sz")))
    require(not any("__pycache__" in Path(f).parts or f.endswith(".pyc") for f in files),
            "Tracked bytecode")
    for name in files:
        scan_blob(name, (ROOT / name).read_bytes())
    commits = git("rev-list", "HEAD").decode().splitlines()
    require(len(commits) == 1, "Expected a single root commit")
    require(git("rev-parse", "--is-shallow-repository").strip() == b"false",
            "Full history required")
    for rev in commits:
        info = git("show", "-s", "--format=%an%n%ae%n%cn%n%ce%n%B", rev).decode()
        screen(info, "commit " + rev[:8])
        require(info.splitlines()[:4] == [OWNER, ADDRESS] * 2, "Unexpected Git identity")
        list(scan_tree(git("ls-tree", "-rz", rev)))
    print(f"Checked {len(files)} files, index and {len(commits)} commits")
    return files


def model():
    run = [sys.executable, "-B"]
    result = subprocess.run(run + ["-m", "unittest", "discover", "-s", "tests", "-p",
                          "test*.py"], cwd=ROOT, check=True,
                            stderr=subprocess.PIPE, text=True)
    print(result.stderr.strip())
    match = re.search(r"Ran (\d+) tests\b", result.stderr)
    require(match and int(match[1]) >= 20, "Expected at least 20 tests")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        src = work / "analysis"
        src.mkdir()
        shutil.copytree(ROOT / "src/graspx", work / "src/graspx")
        for path in (ROOT / "analysis").glob("*.py"):
            shutil.copy(path, src)
        subprocess.run(run + ["analysis/run_design_verification.py"], cwd=work, check=True)
        out = ROOT / "analysis/outputs"
        for path in (src / "outputs").iterdir():
            fresh = out / path.name
            require(path.read_text("utf8") == fresh.read_text("utf8"), f"Stale {path.name}")
        data = json.loads((out / "design.json").read_text("utf8"))
        require(hashlib.sha256((out / "design.json").read_bytes()).hexdigest() ==
                "3e7db7901cb60d770fae7155bdcdfe0f35a48c1c7165670efa08546453317f09",
                "Design cases differ from the reference")
        require(data["mean_station_target_s"] == 4, "Unexpected timing target")
        require(data == json.loads((ROOT / "docs/media/design.json").read_text("utf8")),
                "Stale site data")
        for key, size in COUNTS.items():
            rows = data[key]
            expected = [list(rows[0])] + [[str(v) for v in row.values()] for row in rows]
            with (out / (key + ".csv")).open(encoding="utf8", newline="") as f:
                require(len(rows) == size and list(csv.reader(f)) == expected, key + " mismatch")

        rows = json.loads((out / "iteration_ablation.json").read_text("utf8"))
        traces = json.loads((out / "task_traces.json").read_text("utf8"))
        require(len(rows) == 5 and len(traces) == 125, "Incomplete simulations")
        scenes = [(r["sku"], r["tier"]) for r in traces[:25]]
        require(len(set(scenes)) == 25, "Duplicate scenes")
        for i, row in enumerate(rows):
            batch = [r for r in traces if r["iteration"] == i]
            require([(r["sku"], r["tier"]) for r in batch] == scenes, "Unpaired benchmark")
            counts = [sum(r["inventory_commit"] for r in batch if r["category"] == c)
                      for c in range(1, 6)]
            require(row["categories"] == counts and row["completed"] == sum(counts)
                    and row["coverage"] == 4 * sum(counts), "Invalid coverage")
        print("39/39 reference cases and 125 simulated tasks passed")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
        self.ids = set()
        self.rows = []
        self.embeds = []
        self.videos = []
        self.language = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "html":
            self.language = attributes.get("lang")
        if tag == "video":
            self.videos.append(attributes)
        if tag in ("img", "video", "source"):
            self.embeds.extend(attributes[k] for k in ("src", "poster") if k in attributes)
        for key, val in attrs:
            if key in ("href", "src", "poster", "data-src"):
                self.urls.append(val)
            elif key == "srcset":
                sources = [item.split()[0] for item in val.split(",")]
                self.urls.extend(sources)
                self.embeds.extend(sources)
            elif key == "id":
                self.ids.add(val)
            elif tag == "tr" and key == "data-case":
                self.rows.append(val)


def check_table(source, ids, name):
    data = json.loads((ROOT / "analysis/outputs/design.json").read_text("utf8"))
    expected = [f"{k}-{i}" for k, n in COUNTS.items() for i in range(1, n + 1)]
    require(sorted(ids) == sorted(expected), f"Missing or misplaced case in {name}")
    fields = {
        "reach": ("tier_mm yaw_deg reach_mm side_mm vertical_mm blocker_mm", 0, 2),
        "routing": ("valid_depth stereo_support", 1, 0),
        "grasp": ("mass_kg width_mm seal offset_mm peel_margin_Nm wrist_margin_Nm", 1, 3),
        "recovery": ("retries moves cycle_s jobs_per_h", 1, 1),
    }
    matches = re.findall(r'<tr data-case="([^"]+)">(.*?)</tr>', source, re.S)
    require(len(matches) == len(ids), "Incomplete table")
    for case, html in matches:
        key, index = case.split("-")
        row = data[key][int(index) - 1]
        cells = re.findall(r"<td>(.*?)</td>", html)
        keys, start, precision = fields[key]
        require(len(cells) == start + len(keys.split()) + 1, f"Invalid columns in {case}")
        for i, field in enumerate(keys.split(), start):
            value = row[field]
            if field in ("seal", "valid_depth", "stereo_support"):
                display = f"{value:.0%}"
            elif field in ("tier_mm", "yaw_deg", "width_mm", "offset_mm", "mass_kg", "retries", "moves"):
                display = str(value)
            else:
                display = f"{value:.{precision}f}"
            if field == "jobs_per_h":
                display = f"{value:.1f}".removesuffix(".0")
            shown = cells[i].replace("−", "-").lstrip("+").replace(",", "")
            require(shown == display, f"Stale {field} in {name} {case}")


    rows = json.loads((ROOT / "analysis/outputs/iteration_ablation.json").read_text("utf8"))
    for i, row in enumerate(rows):
        cells = [f"I{i}", *row["categories"], f'{row["completed"]}/25', f'{row["coverage"]:.0f}%']
        expected = "".join(f"<td>{cell}</td>" for cell in cells)
        require(expected in source, f"Stale planner table in {name}")


FIGURES = (
    "fig1_workstation_architecture_and_duplex_flow",
    "fig2_shelf_reach_and_yaw_envelope",
    "fig3_optical_routing_phase_diagram",
    "fig4_jaw_vs_suction_contact_mechanics",
    "fig5_bounded_recovery_and_station_throughput",
    "fig6_sku_taxonomy_and_four_iterations",
)
LANGS = {"README.md": "zh", "README.en.md": "en", "docs/index.html": "zh", "docs/en.html": "en"}


def localized(page, source, name):
    lang = LANGS[name]
    expected = {f"media/{stem}_{lang}.png" for stem in FIGURES}
    expected.add(f"media/hero_walkthrough_{lang}.gif")
    if lang == "zh":
        require("工位" in source and "货架" in source, f"Expected Chinese in {name}")
    if name.endswith(".md"):
        require(len(source.splitlines()) >= 220, f"Short introduction in {name}")
    require("0.913" in source and "450" in source, f"Missing engineering limits in {name}")
    for row in json.loads((ROOT / "analysis/outputs/iteration_ablation.json").read_text("utf8")):
        require(f'I{row["iteration"]}' in source and f'{row["coverage"]:.0f}%' in source,
                f"Missing ablation results in {name}")
    expected.add(f"media/mechanics_and_recovery_loop_{lang}.gif")
    if name.endswith(".md"):
        page.embeds.extend(re.findall(r"!\[[^\]]*\]\(\s*<?([^\s)>]+)", source))
        expected.add(f"media/hero_walkthrough_{lang}.gif")
        require(("README.en.md" if lang == "zh" else "README.md") in page.urls, name)
    else:
        require(page.language == ("zh-CN" if lang == "zh" else "en"), name)
        require(("en.html" if lang == "zh" else "index.html") in
                [urlsplit(u).path for u in page.urls], f"Missing language switch in {name}")
        expected.update({f"media/demo_{lang}.mp4", f"media/hero_poster_{lang}.png"})
        require(page.videos, f"Missing video in {name}")
        for video in page.videos:
            require({"autoplay", "muted", "loop", "playsinline"} <= video.keys()
                    and video.get("preload") == "auto", f"Video playback settings in {name}")
        js = source + (ROOT / "docs/app.js").read_text("utf8")
        require(not re.search(r"navigator\.language|location\.replace\(", js), f"Playback or locale in {name}")
    require(expected <= set(page.embeds), f"Missing images or video in {name}: {expected - set(page.embeds)}")
    for url in page.embeds:
        require(Path(urlsplit(url).path).stem.endswith("_" + lang), f"Mixed language in {name}: {url}")


def links(files):
    pages = {}
    for name in files:
        if not name.endswith((".html", ".md", ".css", ".js")):
            continue
        source = (ROOT / name).read_text("utf8")
        page = pages[name] = Links()
        if name.endswith((".md", ".html")):
            page.feed(source)
        if name.endswith(".md"):
            page.urls.extend(re.findall(r"\]\(\s*<?([^\s)>]+)", source))
            page.urls.extend(re.findall(r"(?m)^\[[^]]+\]:\s*<?([^\s>]+)", source))
            for heading in re.findall(r"(?m)^#+ (.+)$", source):
                page.ids.add(re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-"))
        if name.endswith(".css"):
            page.urls.extend(re.findall(r"""url\(['"]?([^)'"]+)""", source))
        if name.endswith(".js"):
            page.urls.extend(re.findall(r"""['"](media/[^'"]+)['"]""", source))
        if name in LANGS:
            localized(page, source, name)
        if name.endswith(".html"):
            check_table(source, page.rows, name)
    for name, page in pages.items():
        for url in page.urls:
            link = urlsplit(url)
            path = unquote(link.path)
            if url.startswith(PAGES):
                target = "docs/" + (path.removeprefix("/GraspX/") or "index.html")
            elif url.rstrip("/") == REPO:
                continue
            elif url.startswith((REPO + "/blob/main/", REPO + "/tree/main/")):
                target = path.split("/main/", 1)[1]
            else:
                require(not link.scheme and not link.netloc, "Unexpected external link in " + name)
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name
                if name.startswith("docs/"):
                    require(target.startswith("docs/"), "Site path escapes docs")
            if target + "/index.html" in files:
                target += "/index.html"
            require(target in files or any(p.startswith(target + "/") for p in files),
                    f"Broken link from {name} to {target}")
            if link.fragment:
                require(target in pages and unquote(link.fragment) in pages[target].ids,
                        f"Missing anchor in {target}")


def media(files):
    names = {"demo.mp4"}
    for lang in ("zh", "en"):
        names.update(f"{stem}_{lang}.{ext}" for stem in FIGURES for ext in ("png", "svg"))
        names.update({f"demo_{lang}.mp4", f"hero_poster_{lang}.png", f"hero_walkthrough_{lang}.gif",
                      f"mechanics_and_recovery_loop_{lang}.gif"})
    expected = {"docs/media/design.json"} | {d + n for n in names for d in ("media/", "docs/media/")}
    found = {n for n in files if n.startswith(("media/", "docs/media/"))}
    require(expected == found, f"Media inventory mismatch {expected ^ found}")
    require((ROOT / "media/demo.mp4").read_bytes() == (ROOT / "media/demo_zh.mp4").read_bytes(),
            "Primary video mismatch")
    for name in sorted(names):
        path = ROOT / "media" / name
        digest = hashlib.sha256(path.read_bytes()).digest()
        require(digest == hashlib.sha256((ROOT / "docs/media" / name).read_bytes()).digest(),
                f"Stale site copy {name}")
        if name.endswith(".png"):
            with Image.open(path) as img:
                if name.startswith("fig"):
                    require(img.convert("RGB").getpixel((0, 0)) == (255, 255, 255), name)
                    require(min(img.info.get("dpi", (0,))) >= 299 and img.width >= 1800, name)
                img.load()
        elif name.endswith(".gif"):
            with Image.open(path) as img:
                require(img.n_frames > 1 and img.info.get("loop") == 0, name)
                duration = 0
                for i in range(img.n_frames):
                    img.seek(i)
                    img.load()
                    require(img.info["duration"] > 0, f"Missing frame time in {name}")
                    duration += img.info["duration"]
                seconds = 15 if name.startswith("hero_") else 8
                require(img.n_frames == 10 * seconds and duration == seconds * 1000,
                        f"Unexpected GIF timing in {name}")
                print(name, img.n_frames, "frames", duration, "ms", path.stat().st_size, "bytes")
        elif name.endswith(".mp4"):
            buf = path.read_bytes()
            require(0 < buf.find(b"moov") < buf.find(b"mdat"), "Enable faststart")
            stream, = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-count_frames", "-show_streams",
                "-of", "json", str(path)]))["streams"]
            require(stream["codec_name"] == "h264" and stream["pix_fmt"] == "yuv420p"
                    and float(stream["duration"]) == 15 and int(stream["nb_read_frames"]) == 300,
                    "Unexpected video encoding")
            screen(json.dumps(stream.get("tags", {})), "video metadata")


def main():
    files = history()
    needed = {"README.md", "README.en.md", "LICENSE", "docs/.nojekyll", "docs/app.js",
              "docs/style.css", "docs/index.html", "docs/en.html", "specs/SYSTEM_ARCHITECTURE.md",
              "specs/REQUIREMENTS_AND_VERIFICATION_MATRIX.md", "tests/test_design_checks.py",
              "docs/media/design.json", "analysis/outputs/design.json", "scripts/verify_repo.py"}
    needed.update({"pyproject.toml", "analysis/outputs/iteration_ablation.json",
                   "analysis/outputs/iteration_ablation.csv", "analysis/outputs/task_traces.json"})
    needed.update(f"src/graspx/{module}.py" for module in
                  "__init__ models kinematics optics mechanics recovery planner economics cli verification".split())
    needed.update(f"analysis/outputs/{key}.csv" for key in COUNTS)
    needed.update({"scripts/build_publication_figures.py", "tools/render_walkthrough.py"})
    require({n for n in files if n.startswith("README") and n.endswith(".md")} ==
            {"README.md", "README.en.md"}, "Unexpected language entry")
    require(needed <= files, f"Missing {needed - files}")
    model()
    links(files)
    media(files)
    print("GraspX checks passed")


if __name__ == "__main__":
    main()
