#!/usr/bin/env python3
"""Build the Cairn Reach vertex grid. Requires NumPy + Pillow; GeoTIFF also uses GDAL 3 CLI."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 8129, 2033
LENGTH, SPAN = 8000.0, 2000.0
PITCH = LENGTH / (WIDTH - 1)
DEFAULT_DIR = Path(__file__).resolve().parents[1] / "ContentSource" / "dem"
ZONES = ("Cirque conifer basin", "Braided meltwater valley", "Shaded basalt gorge",
         "Windswept heath meadow", "Coastal cliffs")


def ease(start, end, value):
    t = np.clip((value - start) / (end - start), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def belt(start, end, fade, value):
    return ease(start - fade, start + fade, value) * (1.0 - ease(end - fade, end + fade, value))


def gaussian(value):
    return np.exp(-np.square(value))


def material_noise(x, y, spacing, salt, table):
    """A smooth, repeatable scalar field. The authored landforms set all primary relief."""
    u = x / spacing + 223.78 + salt * 28.93
    v = y / spacing + 517.94 - salt * 36.12
    iu = np.floor(u).astype(np.int32)
    iv = np.floor(v).astype(np.int32)
    u, v = u - iu.astype(np.float32), v - iv.astype(np.float32)
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    # The 1024-cell tile is longer than the project at the rock-weathering scale.
    a, b = table[iv % 1024, iu % 1024], table[iv % 1024, (iu + 1) % 1024]
    c, d = table[(iv + 1) % 1024, iu % 1024], table[(iv + 1) % 1024, (iu + 1) % 1024]
    return (a + (b-a)*u)*(1-v) + (c + (d-c)*u)*v


def drainage_lines(rng):
    """Tributary trees vary by catchment, incision stage, wall aspect and lava contacts."""
    lines = []
    for side in (-1, 1):
        station = float(rng.uniform(-350, 30))
        while station < LENGTH + 450:
            large = rng.random() < .45
            width = rng.uniform(72, 167) if large else rng.uniform(20, 70)
            depth = rng.uniform(27, 78) if large else rng.uniform(8, 28)
            run = rng.normal(130, 185)
            # Different valley mouths and head positions preserve intervening spurs.
            lines.append((station, side, run, rng.uniform(-175, 175), depth, width,
                          rng.uniform(0, 2*math.pi), rng.uniform(-60, 215),
                          rng.uniform(570, 1560), rng.uniform(0.20, .62),
                          rng.choice((-1, 1))*rng.uniform(230, 620)))
            station += rng.uniform(200, 620) if large else rng.uniform(90, 330)
    return lines


def cut_tributaries(x, y, axis, half_floor, warp, lines):
    """Cut convergent drainage trees in wider hanging valleys; leave low fans at the mouths."""
    erosion = np.zeros((y.size, x.size), dtype=np.float32)
    for station, side, run, curve, depth, width, phase, toe, length, fork, divergence in lines:
        reach_x = abs(run)*1.6 + abs(curve) + abs(divergence) + 4*width + 210
        left, right = np.searchsorted(x[0], (station - reach_x, station + reach_x))
        section = slice(left, right)
        offset = (y - axis[:, section]) * side - half_floor[:, section] - toe
        t = np.clip(offset / 920, 0.0, 1.55)
        course = station - run*t + curve*np.sin(3.3*t) + 34*np.sin(8.0*t+phase)*t
        along = x[:, section] - course + (0.15+0.6*t)*warp[:, section]
        reach = ease(-25, 120, offset) * (1 - ease(length-210, length+240, offset))
        w = width*(0.46 + .8*ease(15, 630, offset))
        incision = depth * reach * np.exp(-np.abs(along/w)**1.55)
        # A narrower feeder meets its parent near a lithological break; some branch twice.
        spread = np.maximum(0, t-fork)
        branch = along - divergence*spread*(1+.25*np.sin(4*t+phase))
        arm = np.exp(-np.abs(branch/(.6*w+8))**1.65)
        incision = np.maximum(incision, .72*depth*reach*ease(0, .19, spread)*arm)
        if width > 90:
            upper = np.maximum(0, t-fork-.21)
            branch2 = along + 1.32*divergence*upper
            arm2 = np.exp(-np.abs(branch2/(.43*w+5))**1.55)
            incision = np.maximum(incision, .48*depth*reach*ease(0, .17, upper)*arm2)
        fan = .11*depth*gaussian((along-19)/(.9*width+26))*gaussian((offset-12)/75)
        erosion[:, section] += fan-incision
    return erosion


def sculpt(seed):
    """A glacial trough returning to sea, cut by a main river and hanging tributaries."""
    rng = np.random.default_rng(seed)
    table = rng.uniform(-1, 1, (1024, 1024)).astype(np.float32)
    lines = drainage_lines(rng)
    terrain = np.empty((HEIGHT, WIDTH), dtype=np.float32)
    x = np.linspace(0, LENGTH, WIDTH, dtype=np.float32)[None, :]
    ys = np.linspace(-SPAN/2, SPAN/2, HEIGHT, dtype=np.float32)
    braid = belt(1480, 3170, 290, x)
    gorge = belt(3210, 4750, 280, x)
    heath = belt(4730, 6500, 290, x)
    axis = (-21 + 108*np.sin(x/770 - .89) + 68*np.sin(x/382 + 1.4)
            + (16 + 30*braid)*np.sin(x/153) + 14*gorge*np.sin(x/83))
    half_floor = 102 + 104*braid - 56*gorge + 76*heath + 22*np.sin(x/314-.8)
    # A continuously falling grade, with two more resistant lava sills in the canyon.
    bed = (0.0058*np.maximum(0, 7430-x) + 74*(1-ease(50, 5320, x))
           + 10*(1-ease(3460, 3535, x)) + 4*(1-ease(4260, 4295, x)))
    # Low tongues and high hanging shoulders set the envelope; no identical cross-section
    # is swept along the route. Tributaries follow the older, less sinuous ice-valley axis.
    ice_axis = 28 + 86*np.sin(x/850-.91) + 45*np.sin(x/470+1.2)
    branches = ((1240, 1890, -82, 13), (1420, 2240, 107, 17), (1820, 2690, -138, 19),
                (2160, 3020, 121, 13), (2530, 3250, -75, 14), (5220, 5900, 44, 10))
    for row in range(0, HEIGHT, 96):
        block = slice(row, row + 96)
        y = ys[block, None]
        broad = material_noise(x, y, 330, 0, table)
        middle = material_noise(x + 69*broad, y, 126, 2, table)
        weathering = material_noise(x + 31*middle, y + 43*broad, 43, 3, table)
        fine = material_noise(x + 12*middle, y + 13*weathering, 11, 4, table)
        warp = 48*broad + 17*middle
        lateral = y-axis
        ice_distance = np.abs(y - ice_axis + warp)
        highland = ease(200, 775, ice_distance)
        distance = np.abs(lateral + warp*ease(32, 125, np.abs(lateral)))
        side = np.tanh(lateral/130)
        # Floor-to-wall profile: a wide, nearly flat trough grading into concave sidewalls.
        wall_distance = np.maximum(0, ice_distance - 0.57*half_floor + 48*middle)
        shoulder = (430 + 58*np.cos(x/483+.8)*side + 28*np.sin(x/274)
                    + 78*heath + 40*braid)
        rim_height = (248 + 64*np.sin(x/840-1)*side + 29*np.cos(x/372+.6)
                      - 84*heath - 29*ease(5830, 7000, x) + 61*broad)
        u_wall = rim_height * (1 - np.exp(-(wall_distance/shoulder)**2.16))
        # An amphitheatre closes the inland end and merges into both lateral aretes.
        bowl_radius = np.sqrt(((x-719+26*middle)/613)**2 + ((y+28+warp)/532)**2)
        cirque = 151 * ease(.62, 1.17, bowl_radius) * (1-ease(190, 970, x))
        # Laterally persistent basalt flows crop out at unequal heights and retreat rates.
        block_face = 16*np.sin(x/218+.9*side) + 18*middle
        basalt_toe = distance - half_floor - 14 - block_face
        retreat = 0.35 + 0.65*ease(-.44, .42, broad + .32*side)
        lower = (15 + 6*side + 7*middle) * ease(0, 34+8*weathering, basalt_toe)
        second = 59 + 31*np.sin(x/305 + 1.7*side) + 26*middle
        middle_flow = (14 + 15*retreat)*ease(second, second+24+17*retreat, basalt_toe)
        cap = 116 + 41*np.cos(x/184 + .7*side) + 36*broad
        cap_flow = (11 + 10*side + 5*middle)*ease(cap, cap+42, basalt_toe)
        ledge = lower + middle_flow*retreat + cap_flow
        # Asymmetric lateral moraines; elongated ridges lean along the old ice flow.
        till_belt = belt(570, 2640, 220, x)
        moraine = till_belt * ((12+6*side) * gaussian((distance-half_floor-68)/36)
                               + 7*gaussian((distance-half_floor-162)/56))
        flank = ease(50, 400, distance)
        rock = u_wall + cirque + gorge*ledge + moraine
        texture = (highland*(27*middle + 8*weathering + 1.8*fine)
                   + flank*(12*middle + 4*weathering + 1.4*fine))
        rock += texture*(1-np.exp(-rock/55))
        tributary = cut_tributaries(x, y, ice_axis, half_floor, warp, lines)
        # Converging cuts share one depth budget above the main valley floor.
        # Smoothly reduce incision as bedrock approaches the river's local base level.
        budget = 0.86*np.maximum(rock, 0)
        relief = (rock + np.maximum(0, tributary)
                  - budget*(1-np.exp(np.minimum(0, tributary)/np.maximum(1, budget))))
        floodplain = (5.2 + 2.8*gorge + .005*np.minimum(distance, 440)
                      + (1.1 + 1.0*heath)*middle + 0.58*weathering + 0.18*fine)
        levee = (1.7+1.4*weathering)*gaussian((distance-52-12*middle)/19)
        outwash = braid*(levee + 0.55*fine + .8*middle)
        # The common thalweg never terminates at a zone blend. Side channels split and
        # rejoin the trunk; dry, tapered bars stand above them rather than random pits.
        river_width = 15 + 9*braid + 3.5*np.sin(x/263) + 12*ease(6250, 7420, x)
        channel = np.exp(-np.abs((lateral - (4+5*braid)*middle)/river_width)**2.35)
        for start, end, reach, branch_width in branches:
            active = (x[0] >= start) & (x[0] <= end)
            t = (x[:, active] - start)/(end-start)
            excursion = np.maximum(0, np.sin(np.pi*t))**1.33
            branch_axis = axis[:, active] + reach*excursion * (1 + .24*np.sin(3*np.pi*t))
            cross = (y-branch_axis)/(branch_width*(.96+.17*np.cos(4*np.pi*t)))
            channel[:, active] = np.maximum(channel[:, active], .96*np.exp(-np.abs(cross)**2.5))
        channel *= ease(410, 780, x)
        height = bed + (relief + floodplain + outwash)*(1-channel)
        # Beach-face, storm berm, cliff foot, angular buttresses and an incised estuary.
        shore = (7390 + 71*np.sin(y/115 + 1.2) + 94*np.sin(y/330)
                 + 51*np.sin(y/62)*ease(130, 400, np.abs(y)) + 16*middle
                 + 655*gaussian((y+680)/252) - 365*gaussian((y+20)/260))
        # A walkable, seaward-dipping lava cap continues along the northern headland.
        neck = ease(6600, 7540, x) * gaussian((y+680)/405)
        headland = 50 + .055*(7950-x) + 9*middle + 2.3*weathering + .55*fine
        clifftop = height + neck*(np.minimum(height, headland)-height)
        inland = shore-x
        beach = (0.049*np.clip(inland+12, -67, 80)
                 - .028*np.maximum(-inland-56, 0)
                 + .85*gaussian((inland-33-4*weathering)/10)
                 + .22*weathering + .08*fine)
        cliff = ease(34 + 4*middle, 114 + 11*broad, inland)
        coast = beach + np.maximum(clifftop - 3.9, 0)*cliff
        estuary = gaussian(lateral/(32 + 51*ease(6850, 7420, x)))
        coast -= estuary * ease(6520, 7290, x) * np.minimum(np.maximum(coast + 2, 0), 5)
        for cx, cy, peak, sx, sy in ((7552, 467, 31, 40, 83), (7728, 564, 14, 24, 44),
                                      (7370, -504, 20, 32, 78)):
            r = np.sqrt(((x-cx + .31*(y-cy))/sx)**2 + ((y-cy)/sy)**2)
            coast += peak * (1-ease(.38 + .12*middle, 1.25 + .15*weathering, r))
        coastal_blend = ease(6610, 6950, x)
        terrain[block] = height*(1-coastal_blend) + coast*coastal_blend
    return terrain


def gdal_command(name, args, stdin=None):
    executable = shutil.which(name)
    if executable is None:
        raise ValueError(f"GeoTIFF mode needs the GDAL CLI on PATH (missing {name}).")
    process = subprocess.run([executable, *map(str, args)], input=stdin,
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
    if process.returncode:
        raise ValueError(f"{name} failed: {process.stderr.strip()}")
    return process.stdout


def dem_unit(source_unit, override):
    unit = (override or source_unit or "m").lower().strip()
    if unit in {"m", "metre", "meter", "metres", "meters"}:
        return unit, 1.0
    if unit in {"ft", "foot", "feet", "international foot"}:
        return unit, 0.3048
    if unit in {"us-ft", "us survey foot", "foot_us", "ftus"}:
        return unit, 1200 / 3937
    raise ValueError(f"Unrecognized DEM vertical unit {unit!r}; specify --dem-unit.")


def read_geotiff(path, center, vertical_unit, scratch):
    """Reproject a metric 8 x 2 km footprint onto the full, pixel-centred UE vertex grid."""
    info = json.loads(gdal_command("gdalinfo", ["-json", path]))
    if info["driverShortName"] != "GTiff" or not info.get("coordinateSystem", {}).get("wkt"):
        raise ValueError("Input must be a GeoTIFF with a declared horizontal CRS.")
    if not info.get("geoTransform") or len(info["bands"]) != 1:
        raise ValueError("Supply a georeferenced, single-band elevation GeoTIFF.")
    band = info["bands"][0]
    unit, unit_factor = dem_unit(band.get("unit"), vertical_unit)
    if center is None:
        width, height = info["size"]
        lonlat = gdal_command("gdaltransform", ["-t_srs", "OGC:CRS84", path],
                              f"{width / 2} {height / 2}\n").strip().split()
        center = tuple(map(float, lonlat[:2]))
    if len(center) != 2 or not (-180 <= center[0] <= 180 and -90 < center[1] < 90):
        raise ValueError("Provide a finite WGS84 --center longitude latitude away from the poles.")
    lon, lat = center
    projection = f"+proj=aeqd +lat_0={lat:.15g} +lon_0={lon:.15g} +datum=WGS84 +units=m +no_defs"
    output = scratch / "resampled.bin"
    # Half a cell outside the footprint puts pixel *centres* on all four Landscape edges.
    east, north = LENGTH / 2 + PITCH / 2, SPAN / 2 + PITCH / 2
    gdal_command("gdalwarp", ["-q", "-of", "ENVI", "-ot", "Float32", "-r", "bilinear",
                              "-et", 0, "-novshift", "-t_srs", projection, "-te",
                              -east, -north, east, north, "-ts", WIDTH, HEIGHT,
                              "-dstnodata", "nan", path, output])
    header = (scratch / "resampled.hdr").read_text(encoding="utf-8", errors="replace")
    fields = {key.strip().lower(): value.strip() for line in header.splitlines() if "=" in line
              for key, value in [line.split("=", 1)]}
    dtype = {"0": "<f4", "1": ">f4"}[fields["byte order"]]
    data = np.fromfile(output, dtype=dtype, offset=int(fields["header offset"])).reshape(HEIGHT, WIDTH)
    data = data.astype(np.float32, copy=False)
    data = (data*float(band.get("scale", 1)) + float(band.get("offset", 0))) * unit_factor
    missing = int(data.size - np.isfinite(data).sum())
    if missing:
        raise ValueError(f"Requested footprint contains {missing:,} invalid or uncovered vertices. "
                         "Choose a covered --center or mosaic / repair the source DEM first.")
    return data, {"mode": "geotiff", "filename": path.name, "center_wgs84_lon_lat": [lon, lat],
                  "target_crs": projection, "source_crs_wkt": info["coordinateSystem"]["wkt"],
                  "resampling": "bilinear", "source_sha256": sha256_file(path),
                  "source_band_scale": band.get("scale", 1),
                  "source_band_offset": band.get("offset", 0), "source_elevation_unit": unit,
                  "unit_interpretation": "override" if vertical_unit else
                  ("band metadata" if band.get("unit") else "assumed metres"),
                  "vertical_datum": "source datum preserved; no vertical datum transformation"}


def encode(height, is_dem):
    lo, hi = float(np.min(height)), float(np.max(height))
    if not math.isfinite(lo) or not math.isfinite(hi):
        raise ValueError("Non-finite elevation samples.")
    z_scale, origin_m = 256, 0.0
    if lo < -655.36 or hi > 655.34:
        if is_dem:
            origin_m = float(round((lo + hi) / 2, 2))
        z_scale = max(256, math.ceil(12800 * max((origin_m-lo)/32768, (hi-origin_m)/32767)))
    metres_per_code = z_scale / 12800
    values = np.rint((height.astype(np.float64) - origin_m) / metres_per_code) + 32768
    if values.min() < 0 or values.max() > 65535:
        raise ValueError("Height exceeds the selected UE vertical range.")
    return values.astype("<u2"), z_scale, origin_m


def write_preview(path, height, *, geotiff=False):
    """Draw a true-plan-aspect relief map, reference square and measured cross-section."""
    def font(size, serif=False):
        candidates = ("DejaVuSerif.ttf", "Georgia.ttf", "Times New Roman.ttf") if serif else (
            "DejaVuSans.ttf", "Arial.ttf", "LiberationSans-Regular.ttf"
        )
        for candidate in candidates:
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue
        # Pillow 10.1+ includes a scalable Latin fallback.
        try:
            return ImageFont.load_default(size=size)
        except TypeError:
            return ImageFont.load_default()

    def lettering(point, value, size, color, anchor="la", serif=False):
        key = (size, serif)
        if key not in fonts:
            fonts[key] = font(size, serif)
        draw.text(point, value, font=fonts[key], fill=color, anchor=anchor)

    def nice_step(value):
        magnitude = 10 ** math.floor(math.log10(max(1e-5, value)))
        return next(n * magnitude for n in (1, 2, 2.5, 5, 10) if n * magnitude >= value)

    def fmt(value):
        return f"{value:.2f}".rstrip("0").rstrip(".") if abs(value) < 10 else f"{value:.0f}"

    def terrain_image(surface, size, extents):
        # The same elevation ramp, light vector and contour datum are used for both maps.
        sampled = np.asarray(Image.fromarray(np.asarray(surface, dtype=np.float32)).resize(
            size, Image.Resampling.LANCZOS), dtype=np.float32)
        dx, dy = extents[0] / (size[0] - 1), extents[1] / (size[1] - 1)
        hy, hx = np.gradient(sampled, dy, dx)
        illumination = (0.58 + 0.62 * hx + 0.53 * hy) / np.sqrt(1 + hx * hx + hy * hy)
        light = np.clip(1 + 0.76 * (illumination - 0.58), 0.47, 1.26)
        # Thin index contours fade on cliffs where many isolines fall within one pixel.
        width = np.hypot(hx * dx, hy * dy)
        dist = np.abs((sampled + interval / 2) % interval - interval / 2)
        line = np.clip(1.0 - dist / np.maximum(1e-6, 0.75 * width), 0, 1)
        line *= np.clip(1.0 - width / (interval * 0.7), 0, 1) * np.minimum(1, width / 0.03)
        light *= 1 - 0.22 * line
        index = np.clip((sampled - zmin) / max(zmax - zmin, 0.001) * 1023, 0, 1023).astype(np.intp)
        result = np.empty((*sampled.shape, 3), dtype=np.uint8)
        for channel in range(3):
            result[:, :, channel] = np.clip(lut[index, channel] * light, 0, 255)
        return Image.fromarray(result)

    def scale_bar(x, y, length, label):
        draw.rectangle((x, y, x + length, y + 7), outline=ink, width=1)
        draw.rectangle((x, y, x + length // 2, y + 7), fill=ink)
        lettering((x, y - 9), "0", 18, muted, "lb")
        lettering((x + length, y - 9), label, 18, muted, "rb")

    paper = (247, 246, 239)
    ink = (35, 51, 46)
    muted = (75, 91, 81)
    grid = (180, 189, 174)
    fonts = {}
    canvas = Image.new("RGB", (3200, 1760), paper)
    draw = ImageDraw.Draw(canvas)
    left, right, map_y, map_w, map_h = 128, 3088, 201, 2960, 740
    map_end = map_y + map_h
    zmin, zmax = float(np.min(height)), float(np.max(height))
    interval = nice_step(max(1, (zmax - zmin) / 24))
    stops = np.array([[86, 127, 126], [129, 153, 132], [166, 173, 137],
                      [193, 181, 149], [191, 175, 155], [219, 217, 204]], dtype=float)
    fractions = [0, 0.11, 0.30, 0.51, 0.74, 1]
    lut = np.stack([np.interp(np.linspace(0, 1, 1024), fractions, channel)
                    for channel in stops.T], axis=1)
    lettering((left, 40), "Cairn Reach", 86, ink, serif=True)
    lettering((right, 54), "FJORD  /  TERRAIN RELIEF", 37, ink, "ra")
    source_label = "Resampled GeoTIFF" if geotiff else "Sculpted reference terrain"
    lettering((right, 110), f"{source_label}    /    8,129 × 2,033 samples", 24, muted, "ra")

    canvas.paste(terrain_image(height, (map_w, map_h), (8000, 2000)), (left, map_y))
    for km in range(9):
        x = left + round(map_w * km / 8)
        draw.line((x, map_y - 10, x, map_y - 1), fill=muted, width=2)
        lettering((x, map_y - 15), f"{km} km", 20, muted, "mb")
    for idx, value in enumerate(("-1 km", "0", "+1 km")):
        y = map_y + (map_h - 1) * idx // 2
        draw.line((left - 9, y, left - 1, y), fill=muted, width=2)
        lettering((left - 17, y), value, 20, muted, "rm")
    draw.rectangle((left, map_y, right - 1, map_end - 1), outline=muted, width=2)

    # Mark the 1 km square with corner brackets. The measured section traverses all 2 km.
    mid_x, mid_y = left + map_w // 2, map_y + map_h // 2
    half = round(map_w / 16)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = mid_x + sx * half, mid_y + sy * half
            points = [(x - sx * 35, y), (x, y), (x, y - sy * 35)]
            draw.line(points, fill=ink, width=9)
            draw.line(points, fill=paper, width=4)
    for y in range(map_y + 5, map_end - 4, 21):
        draw.line((mid_x, y, mid_x, min(y + 9, map_end - 3)), fill=ink, width=4)
        draw.line((mid_x, y, mid_x, min(y + 9, map_end - 3)), fill=paper, width=2)

    names = ("Cirque conifers", "Braided outwash", "Basalt moss canyon",
             "Windswept meadow", "Coastal cliffs")
    colors = ((63, 94, 81), (108, 141, 144), (84, 101, 74),
              (158, 143, 94), (119, 131, 141))
    for i, (name, color) in enumerate(zip(names, colors)):
        x = left + map_w * i // 5
        w = map_w // 5
        draw.rectangle((x, map_end + 10, x + w - 6, map_end + 24), fill=color)
        lettering((x, map_end + 40), name, 33, ink, serif=True)
        lettering((x, map_end + 92), f"{i * 1.6:.1f}–{(i + 1) * 1.6:.1f} km", 21, muted)
    draw.line((left, 1084, right, 1084), fill=grid, width=2)
    lettering((left, 1111), "Canyon benchmark", 48, ink, serif=True)
    graph_l, graph_r = 1520, right
    lettering((graph_l, 1111), "Cross-valley section", 48, ink, serif=True)
    lettering((graph_r, 1131), "AT  X = 4.0 KM", 22, muted, "ra")

    ix = np.rint(np.array([3500, 4500]) / 8000 * (height.shape[1] - 1)).astype(int)
    iy = np.rint(np.array([500, 1500]) / 2000 * (height.shape[0] - 1)).astype(int)
    bench = height[iy[0]:iy[1] + 1, ix[0]:ix[1] + 1]
    bx, by, side = left, 1198, 454
    canvas.paste(terrain_image(bench, (side, side), (1000, 1000)), (bx, by))
    draw.rectangle((bx, by, bx + side - 1, by + side - 1), outline=muted, width=2)
    detail_x = 638
    lettering((detail_x, by + 2), "REFERENCE FOOTPRINT", 21, muted)
    lettering((detail_x, by + 48), "1,000 × 1,000 m", 38, ink, serif=True)
    lettering((detail_x, by + 108), "X   3.5 to 4.5 km", 24, ink)
    lettering((detail_x, by + 145), "Y   −0.5 to +0.5 km", 24, ink)
    lettering((detail_x, by + 224), "ELEVATION  /  METRES", 21, muted)
    key_w = 480
    gradient = np.tile(lut[None, :, :].astype(np.uint8), (20, 1, 1))
    canvas.paste(Image.fromarray(gradient).resize((key_w, 24)), (detail_x, by + 267))
    for position, value in ((0, zmin), (0.5, (zmin + zmax) / 2), (1, zmax)):
        lettering((detail_x + key_w * position, by + 307), fmt(value), 21, ink,
                  {0: "la", 0.5: "ma", 1: "ra"}[position])
    scale_bar(detail_x, by + 430, round(side / 4), "250 m")
    lettering((detail_x + 156, by + 413), f"Contours every {fmt(interval)} m", 23, muted)

    profile = height[:, (height.shape[1] - 1) // 2]
    floor, roof = float(profile.min()), float(profile.max())
    step = nice_step(max(1, (roof - floor) / 4))
    floor = math.floor(floor / step) * step
    roof = max(floor + step, math.ceil(roof / step) * step)
    top, bottom = by + 34, by + 384
    gx0 = graph_l + 100
    gy = lambda v: round(bottom - (v - floor) / (roof - floor) * (bottom - top))
    lettering((graph_l, top - 12), "m", 21, muted, "lb")
    for value in np.arange(floor, roof + step / 2, step):
        py = gy(value)
        draw.line((gx0, py, graph_r, py), fill=grid, width=1)
        lettering((gx0 - 20, py), fmt(value), 21, muted, "rm")
    pts = [(round(gx0 + i / (len(profile) - 1) * (graph_r - gx0)), gy(float(v)))
           for i, v in enumerate(profile)]
    draw.polygon([(gx0, bottom), *pts, (graph_r, bottom)], fill=(200, 208, 190))
    draw.line(pts, fill=ink, width=4)
    draw.line((gx0, bottom, graph_r, bottom), fill=muted, width=2)
    for index, label in enumerate(("−1.0", "−0.5", "0", "+0.5", "+1.0 km")):
        px = round(gx0 + index * (graph_r - gx0) / 4)
        draw.line((px, bottom, px, bottom + 7), fill=muted, width=2)
        lettering((px, bottom + 18), label, 21, muted, "ra" if index == 4 else "ma")
    axis_note = "Local +X points to the right." if geotiff else "Local X increases downstream."
    lettering((left, 1711), f"{axis_note} Local +Y points toward the lower map edge.", 22, muted, "lm")
    lettering((right, 1711), "Bands show planned reaches. Brackets enclose the benchmark.", 22, muted, "rm")
    canvas.save(path, format="PNG", compress_level=6)


def sha256_file(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()


@contextmanager
def publish_lock(destination):
    """An OS-released local lock serializes writers publishing to the same directory."""
    normalized = os.path.normcase(str(destination.resolve())).encode("utf-8")
    key = hashlib.sha256(normalized).hexdigest()
    lockfile = Path(tempfile.gettempdir()) / ("cairn-height-" + key + ".lock")
    # Keep the inode stable across runs; an empty byte range on Windows is lockable.
    with lockfile.open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)


def build(args):
    args.out_dir.mkdir(parents=True, exist_ok=True)
    # Stage all products in the destination filesystem. Invalid DEMs and interrupted
    # renders leave the current export intact; publish the checksum manifest last.
    with tempfile.TemporaryDirectory(dir=args.out_dir, prefix=".cairn-") as temporary:
        stage = Path(temporary)
        if args.geotiff:
            elevations, source = read_geotiff(args.geotiff.resolve(), args.center, args.dem_unit, stage)
        else:
            elevations = sculpt(args.seed)
            source = {"mode": "structured_sculpture", "seed": args.seed,
                      "vertical_datum": "design sea level", "generator_revision": 1}
        codes, zscale, origin = encode(elevations, args.geotiff is not None)
        height = (codes.astype(np.float32) - 32768) * (zscale/12800) + origin
        r16 = stage / "cairn_reach.r16"
        preview = stage / "cairn_reach_preview.png"
        metadata = stage / "cairn_reach.json"
        codes.tofile(r16)
        write_preview(preview, height, geotiff=args.geotiff is not None)
        manifest = {
            "width": WIDTH, "height": HEIGHT, "bpp": 16,
            "encoding": "uint16 little-endian, headerless, C row-major, no Y flip",
            "source": source,
            "local_grid_m": {"first_vertex_xy": [0, -1000], "last_vertex_xy": [8000, 1000],
                             "pixel_spacing_xy": [PITCH, PITCH],
                             "columns": "+X (local east)", "rows": "+Y (local south)"},
            "elevation_m": {"minimum": (int(codes.min())-32768)*zscale/12800 + origin,
                            "maximum": (int(codes.max())-32768)*zscale/12800 + origin,
                            "metres_per_code": zscale/12800, "height_at_code_32768": origin,
                            "quantization_max_error_m": zscale/25600,
                            "decoded_value": "(uint16 - 32768) * metres_per_code + height_at_code_32768"},
            "ue_import": {"section_size_quads": 127, "subsections_per_axis": 2,
                          "components_xy": [32, 8], "scale_xyz": [PITCH*100, PITCH*100, zscale],
                          "new_landscape_location_center_cm": [400000, 0, origin*100],
                          "actor_origin_cm": [0, -100000, origin*100],
                          "first_vertex_world_cm": [0, -100000, (int(codes[0, 0])-32768)*zscale/128 + origin*100],
                          "edit_layers": True, "flip_y": False},
            "design_reaches_m": [{"name": name, "start_x": i*1600, "end_x": (i+1)*1600}
                                for i, name in enumerate(ZONES)],
            "benchmark_m": {"x": [3500, 4500], "y": [-500, 500]},
            "outputs": {p.name: {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
                        for p in (r16, preview)}
        }
        metadata.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                            encoding="utf-8")
        with publish_lock(args.out_dir):
            for output in (r16, preview, metadata):
                os.replace(output, args.out_dir / output.name)
        print(f"{WIDTH} x {HEIGHT} | {r16.name}: {codes.nbytes:,} bytes | "
              f"{height.min():.2f} .. {height.max():.2f} m | UE Z scale {zscale}")
        print(args.out_dir.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_DIR, help="destination for the three products")
    parser.add_argument("--seed", type=int, default=5501, help="surface weathering and tributary seed")
    parser.add_argument("--geotiff", type=Path, help="single-band georeferenced DEM with full footprint coverage")
    parser.add_argument("--center", nargs=2, type=float, metavar=("LON", "LAT"),
                        help="WGS84 coordinates for the DEM crop centre; default: source centre")
    parser.add_argument("--dem-unit", choices=("m", "ft", "us-ft"),
                        help="override source elevation units; unlabelled DEMs default to metres")
    args = parser.parse_args()
    if not args.geotiff and (args.center or args.dem_unit):
        parser.error("--center and --dem-unit require --geotiff")
    if args.seed < 0:
        parser.error("--seed must be nonnegative")
    try:
        build(args)
    except (ValueError, OSError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
