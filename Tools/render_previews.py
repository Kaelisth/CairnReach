#!/usr/bin/env python3
"""Render five eye-level DEM studies with NumPy and Pillow. Run from any directory."""
import argparse
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image, PngImagePlugin


ROOT = Path(__file__).resolve().parents[1]
EYE_HEIGHT = 1.70


@dataclass(frozen=True)
class View:
    name: str
    x: float
    y: float
    yaw: float
    pitch: float
    hfov: float
    sun_az: float
    sun_alt: float
    mist: float


# Angles in degrees. Yaw and sun azimuth increase from local east (+X) to south (+Y).
VIEWS = (
    View("cirque", 1300, 260, 201, -1, 75, 23, 16, .00059),
    View("outwash", 2400, 540, 236, -12, 75, 32, 21, .00036),
    View("gorge", 3980, -160, 164, 7, 78, 42, 24, .00067),
    View("heath", 5620, -240, 170, 2, 65, 46, 16, .00049),
    View("coast", 7580, -523, 114, -7, 73, 29, 18, .00035),
)


def unit(x):
    return np.clip(x, 0.0, 1.0)


def smooth(lo, hi, x):
    t = unit((x-lo)/(hi-lo))
    return t*t*(3-2*t)


def bilinear(a, x, y, wrap=False):
    """Coordinates are in texel centres; arrays can broadcast to the same shape."""
    h, w = a.shape
    if wrap:
        x, y = x % w, y % h
    else:
        x, y = np.clip(x, 0, w-1), np.clip(y, 0, h-1)
    i, j = x.astype(np.int32), y.astype(np.int32)
    u, v = x - i.astype(np.float32), y - j.astype(np.float32)
    ii, jj = (i+1)%w, (j+1)%h
    return (a[j,i]*(1-u) + a[j,ii]*u)*(1-v) + (a[jj,i]*(1-u) + a[jj,ii]*u)*v


class Landscape:
    def __init__(self, path):
        meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        w, h = meta["width"], meta["height"]
        if meta["bpp"] != 16 or path.stat().st_size != 2*w*h:
            raise ValueError("R16 length or sidecar bit depth does not match the sample grid")
        with path.open("rb") as stream:
            digest = hashlib.sha256()
            for block in iter(lambda: stream.read(1024*1024), b""):
                digest.update(block)
        self.digest = digest.hexdigest()
        if self.digest != meta["outputs"][path.name]["sha256"]:
            raise ValueError("R16 SHA-256 differs from its metadata; check Git LFS or regenerate")
        grid, elev = meta["local_grid_m"], meta["elevation_m"]
        self.x0, self.y0 = grid["first_vertex_xy"]
        self.dx, self.dy = grid["pixel_spacing_xy"]
        self.x1 = self.x0+(w-1)*self.dx
        self.y1 = self.y0+(h-1)*self.dy
        self.z = np.fromfile(path, "<u2").reshape(h,w).astype(np.float32)
        self.z = (self.z-32768)*elev["metres_per_code"]+elev["height_at_code_32768"]
        self.sy, self.sx = np.gradient(self.z, self.dy, self.dx)
        self.base = self.z.min(axis=0)

    def sample(self, a, x, y, stride=1):
        return bilinear(a, (x-self.x0)/(self.dx*stride), (y-self.y0)/(self.dy*stride))

    def sunlight(self, view):
        """Horizon angle of the actual upstream terrain along the sun azimuth."""
        stride = 4
        z = self.z[::stride,::stride]
        horizon = np.full(z.shape, -1.0, dtype=np.float32)
        az = math.radians(view.sun_az)
        used = set()
        for distance in np.geomspace(4, 4200, 105):
            sx = round(distance*math.cos(az)/(self.dx*stride))
            sy = round(distance*math.sin(az)/(self.dy*stride))
            if (sx,sy) in used or (sx==0 and sy==0):
                continue
            used.add((sx,sy))
            h, w = z.shape
            xa, xb = max(0,-sx), min(w,w-sx)
            ya, yb = max(0,-sy), min(h,h-sy)
            if xa >= xb or ya >= yb:
                continue
            near = z[ya:yb,xa:xb]
            far = z[ya+sy:yb+sy,xa+sx:xb+sx]
            length = math.hypot(sx*self.dx, sy*self.dy)*stride
            np.maximum(horizon[ya:yb,xa:xb], (far-near)/length, out=horizon[ya:yb,xa:xb])
        return horizon


def camera_rays(view, width, height):
    half = math.tan(math.radians(view.hfov)/2)
    u = ((np.arange(width, dtype=np.float32)+.5)*2/width-1)[None,:]*half
    v = (1-(np.arange(height, dtype=np.float32)+.5)*2/height)[:,None]*half*height/width
    yaw, pitch = np.deg2rad([view.yaw, view.pitch])
    forward = np.cos(pitch)-v*np.sin(pitch)
    up = np.sin(pitch)+v*np.cos(pitch)
    plan = np.hypot(forward,u)
    angle = np.arctan2(u,forward).astype(np.float32)
    slopes = np.broadcast_to(up/plan,(height,width)).astype(np.float32)
    dx, dy = (np.cos(yaw)*forward-np.sin(yaw)*u)/plan, (np.sin(yaw)*forward+np.cos(yaw)*u)/plan
    return angle, slopes, dx.astype(np.float32), dy.astype(np.float32)


def terrain_hits(dem, view, eye, angles, slopes):
    """Find the first terrain crossing on each pinhole ray using ordered azimuth profiles."""
    h, w = slopes.shape
    a_min, a_max = float(angles.min()), float(angles.max())
    # Oversample azimuth, then solve depth continuously between adjacent terrain samples.
    count = 3*w
    da = (a_max-a_min)/(count-1)
    bins = np.rint((angles.ravel()-a_min)/da).astype(np.int32).clip(0,count-1)
    ordered = np.argsort(bins, kind="stable")
    limits = np.searchsorted(bins[ordered], np.arange(count+1))
    # Near contact samples are finer than the source grid. In the distance the spacing
    # approaches one projected screen pixel, capped to keep thin shoulders in silhouette.
    radii = [0.06]
    while radii[-1] < 8500:
        radii.append(radii[-1] + min(2.8, .45 + .00060*radii[-1]))
    t = np.array(radii, dtype=np.float32)
    result = np.full(h*w, np.inf, dtype=np.float32)
    slope_flat = slopes.ravel()
    yaw = math.radians(view.yaw)
    for first in range(0, count, 32):
        keys = np.arange(first, min(count,first+32))
        az = yaw+a_min+keys[:,None]*da
        x = (view.x+np.cos(az)*t).astype(np.float32)
        y = (view.y+np.sin(az)*t).astype(np.float32)
        z = dem.sample(dem.z, x, y)-eye
        outside = (x<dem.x0)|(x>dem.x1)|(y<dem.y0)|(y>dem.y1)
        # Every profile starts inside a convex rectangle; beyond the first exit is sky.
        profile = np.where(outside,-np.inf,z/t)
        envelope = np.maximum.accumulate(profile,axis=1)
        for i, key in enumerate(keys):
            pixels = ordered[limits[key]:limits[key+1]]
            angle = slope_flat[pixels]
            k = np.searchsorted(envelope[i], angle, side="left")
            valid = (k>0)&(k<len(t))
            k, angle = k[valid], angle[valid]
            old = k-1
            grad = (z[i,k]-z[i,old])/(t[k]-t[old])
            cross = t[old]+(z[i,old]-angle*t[old])/(angle-grad)
            result[pixels[valid]] = np.clip(cross,t[old],t[k])
    return result.reshape(h,w)


def scan_mips(path):
    """Luminance detail from the project's CC0 3 m mossy-rock sample."""
    maps = []
    with Image.open(path) as img:
        im = img.convert("L").resize((1024,1024), Image.Resampling.LANCZOS)
    while im.width >= 4:
        luminance = np.array(im, dtype=np.float32)/255
        maps.append(luminance/luminance.mean()-1)
        im = im.resize((im.width//2,im.height//2),Image.Resampling.BOX)
    return maps


def lattice_sample(tex, u, v):
    """Blend three hashed translations of the scan on a triangular 3 m lattice."""
    # Simplex coordinates identify the three neighbouring lattice vertices.
    gx, gy = u-v/math.sqrt(3), 2*v/math.sqrt(3)
    ix, iy = np.floor(gx).astype(np.int32), np.floor(gy).astype(np.int32)
    a, b = gx-ix, gy-iy
    upper = a+b>1
    weights = (np.abs(1-a-b),np.where(upper,1-b,a),np.where(upper,1-a,b))
    corners = ((ix+upper,iy+upper),(ix+1,iy),(ix,iy+1))
    result = np.zeros(u.shape,dtype=np.float32)
    for weight,(cx,cy) in zip(weights,corners):
        # uint32 wrapping is intentional and repeatable for negative world coordinates.
        h = cx.astype(np.uint32)*np.uint32(1597334677) ^ cy.astype(np.uint32)*np.uint32(3812015801)
        h ^= h >> 16
        h *= np.uint32(2246822519)
        h ^= h >> 13
        du, dv = (h&65535)/65536, (h>>16)/65536
        result += weight*bilinear(tex,(u+du)*len(tex),(v+dv)*len(tex),wrap=True)
    return result


def detail_from_scan(maps, x, y, z, fx, fy, footprint):
    """Prefiltered world triplanar detail from the measured 3 m CC0 specimen."""
    wx, wy = np.abs(fx)**3, np.abs(fy)**3
    denominator = 1+wx+wy
    planes = ((x, y, 1/denominator),(y,-z,wx/denominator),(x,z,wy/denominator))
    lod = np.clip(np.log2(np.maximum(1,footprint*len(maps[0])/3)),0,len(maps)-1)
    result = np.zeros(x.shape,np.float32)
    for level,tex in enumerate(maps):
        blend = unit(1-np.abs(lod-level))
        for plane_u,plane_v,weight in planes:
            mask = (blend>0)&(weight>.015)
            if np.any(mask):
                detail = lattice_sample(tex,plane_u[mask]/3,plane_v[mask]/3)
                result[mask] += blend[mask]*weight[mask]*detail
    return result


def sky_color(sun_dot, elevation):
    t = 1-np.exp(-4.0*np.maximum(0,elevation))
    horizon = np.array([.89,.94,.99],dtype=np.float32)
    zenith = np.array([.12,.29,.55],dtype=np.float32)
    clear = horizon + t[...,None]*(zenith-horizon)
    aureole = np.maximum(0,sun_dot)**18
    clear += aureole[...,None]*np.array([.44,.30,.15],dtype=np.float32)
    solar_disc = smooth(math.cos(math.radians(.31)),math.cos(math.radians(.23)),sun_dot)
    return clear + solar_disc[...,None]*np.array([9,7.8,5.5],dtype=np.float32)


def display(linear):
    # ACES fitted tone curve followed by the IEC sRGB transfer function.
    x = np.maximum(0,linear)
    x = unit((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14))
    return np.uint8(np.rint(255*np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)))


def shade(dem, view, eye, t, dx, dy, slopes, horizon, scan, width):
    """Evaluate slope/elevation materials, DEM-cast sunlight and integrated valley mist."""
    h, w = t.shape
    out = np.empty((h,w,3), dtype=np.uint8)
    sun_az, alt = np.deg2rad([view.sun_az,view.sun_alt])
    sun = np.array([np.cos(alt)*np.cos(sun_az),np.cos(alt)*np.sin(sun_az),np.sin(alt)])
    lowland = np.array({
        "cirque":[.085,.100,.050], "outwash":[.135,.131,.117],
        "gorge":[.070,.082,.047], "heath":[.145,.134,.071], "coast":[.108,.107,.096]
    }[view.name], np.float32)
    stone = np.array([.088,.098,.104],np.float32)
    base_eye = float(np.interp(view.x, [dem.x0,dem.x1], [0,dem.z.shape[1]-1]))
    base_eye = float(np.interp(base_eye,np.arange(dem.base.size),dem.base))
    for row in range(0,h,96):
        s = slice(row,row+96)
        tx, ty, slope, distance = dx[s],dy[s],slopes[s],t[s].copy()
        inv = 1/np.sqrt(1+slope*slope)
        ux, uy, uz = tx*inv, ty*inv, slope*inv
        sun_dot = np.clip(ux*sun[0]+uy*sun[1]+uz*sun[2],-1,1)
        sky = sky_color(sun_dot,uz)
        water = np.zeros(distance.shape,dtype=bool)
        if view.name=="coast":
            sea_dist = np.divide(-eye,slope,out=np.full_like(slope,np.inf),where=slope<-.00001)
            sea_x = view.x+tx*np.minimum(sea_dist,1e6)
            water = (sea_dist<distance)&(sea_x>6780)
            distance = np.where(water,sea_dist,distance)
        hit = np.isfinite(distance)
        d = np.minimum(distance,8500)
        x, y, z = view.x+tx*d,view.y+ty*d,eye+slope*d
        fx, fy = dem.sample(dem.sx,x,y),dem.sample(dem.sy,x,y)
        mag = np.hypot(fx,fy)
        normal = 1/np.sqrt(1+mag*mag)
        diffuse = np.maximum(0,(-fx*sun[0]-fy*sun[1]+sun[2])*normal)
        occ = dem.sample(horizon,x,y,stride=4)
        vis = smooth(-.020,.018,math.tan(alt)-occ)
        grid_x = np.clip((x-dem.x0)/dem.dx,0,dem.z.shape[1]-1)
        floor = np.interp(grid_x,np.arange(dem.base.size),dem.base).astype(np.float32)
        relative = z-floor
        wet = (1-smooth(.45,3.7,relative))*(1-smooth(.045,.26,mag))*smooth(460,760,x)
        dry = smooth(0,18,relative)
        exposure = smooth(.33,.99,mag)
        stone_ratio = unit(.08+.75*exposure+.32*smooth(140,410,z)+.17*(1-dry))
        # Lithological cast and wetness are diagnostic proxies. No vegetation/mesh
        # placement is inferred from the heightfield.
        albedo = lowland+(stone-lowland)*stone_ratio[...,None]
        deposits = np.sin(x*.016 + y*.021 + np.sin(x*.0071))*.5 + np.sin(y*.027-.8*np.cos(x*.013))*.5
        # Topographic position distinguishes exposed shoulders from accumulating
        # hollows; scale and wavelength are ground metres, independent of the camera.
        neighbors = (dem.sample(dem.z,x+19,y) + dem.sample(dem.z,x-19,y)
                     + dem.sample(dem.z,x,y+19) + dem.sample(dem.z,x,y-19))*.25
        hollow = np.clip((neighbors-z)*.32,-1,1)
        cover = smooth(-.65,.72,deposits-.47*hollow-.55*exposure)
        if view.name in ("cirque","heath","gorge"):
            albedo *= (1+.30*cover[...,None]*np.array([.90,.53,-.18]))
        damp = np.array([.039,.054,.057],dtype=np.float32)
        albedo += wet[...,None]*(damp-albedo)*.94
        face_on = np.maximum(.015,np.abs((fx*ux+fy*uy-uz)*normal))
        footprint = (2*math.tan(math.radians(view.hfov)/2)/width)*d/(inv*face_on)
        micro = detail_from_scan(scan,x,y,z,fx,fy,footprint)
        # Re-use a low-pass scan at outcrop scale for subtle lithological mottling.
        # Only the 3 m projection above represents the measured specimen size.
        broad_tex = scan[4]
        n = len(broad_tex)
        macro = bilinear(broad_tex,(.39*x+.92*y)*n/63,(-.92*x+.39*y+z*.34)*n/63,wrap=True)
        albedo *= (1+.13*deposits-.13*hollow
                   +.30*macro+.93*micro)[...,None]
        albedo *= (.77+.23*dry)[...,None]
        albedo = np.clip(albedo,.02,.90)
        # Direct normal illuminance and diffuse skylight integrated over a hemisphere.
        key = (62000/20000)*diffuse*vis
        ambient = (.43+.16*normal)*(.84+.16*vis)
        terrain = albedo*(key[...,None]*np.array([1.02,.91,.75])
                          +ambient[...,None]*np.array([.80,.97,1.16]))
        if np.any(water):
            # The design sea datum clips only the lower offshore surface. The Fresnel
            # term varies with view angle; this plane is not a simulated UE WaterBody.
            fresnel = .021+.979*(1-np.abs(uz))**5
            reflection = sky_color(np.clip(ux*sun[0]+uy*sun[1]-uz*sun[2],-1,1),-uz)
            sea = np.array([.040,.090,.097])*(1-fresnel[...,None]) + .76*reflection*fresnel[...,None]
            terrain = np.where(water[...,None],sea,terrain)
        # Analytic integral of exponential height fog along the eye-to-surface segment.
        # A separate aerial term still attenuates high ridges above the low mist.
        k = np.clip((z-eye)/58,-9,9)
        ratio = np.ones(k.shape, dtype=np.float32)
        np.divide(-np.expm1(-k),k,out=ratio,where=np.abs(k)>1e-5)
        rho_eye = view.mist*math.exp(-max(0,eye-base_eye)/58)
        optical = d/inv*(.00012+np.minimum(.004,rho_eye*ratio))
        transmission = np.exp(-optical)
        air = np.array([.65,.73,.83],np.float32)+.15*sky_color(sun_dot,np.maximum(.08,uz))
        terrain = terrain*transmission[...,None]+air*(1-transmission[...,None])
        out[s] = display(np.where(hit[...,None],terrain,sky))
    return out


def render(dem, view, maps, out, width, height):
    eye = float(dem.sample(dem.z, np.float32(view.x), np.float32(view.y))) + EYE_HEIGHT
    angles, slopes, dx, dy = camera_rays(view,width,height)
    depth = terrain_hits(dem,view,eye,angles,slopes)
    pixels = shade(dem,view,eye,depth,dx,dy,slopes,dem.sunlight(view),maps,width)
    params = {**view.__dict__, "camera_z_m":round(eye,5),"eye_above_dem_m":EYE_HEIGHT,
              "source_r16_sha256":dem.digest, "method":"DEM perspective terrain study"}
    notes = PngImagePlugin.PngInfo()
    notes.add_text("CairnReach",json.dumps(params,sort_keys=True))
    target = out/f"{view.name}.png"
    with tempfile.NamedTemporaryFile(dir=out,suffix=".png",delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        Image.fromarray(pixels).save(temp,"PNG",pnginfo=notes,compress_level=7)
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    print(f"{target} | eye ({view.x:.2f}, {view.y:.2f}, {eye:.2f}) m",flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dem",type=Path,default=ROOT/"ContentSource/dem/cairn_reach.r16")
    ap.add_argument("--out-dir",type=Path,default=ROOT/"Docs/previews")
    ap.add_argument("--view",choices=[v.name for v in VIEWS],help="render one camera; default renders all five")
    args=ap.parse_args()
    maps=scan_mips(ROOT/"ContentSource/CC0/PolyHaven/mossy_rock/4k/T_mossy_rock_BC.png")
    dem=Landscape(args.dem)
    args.out_dir.mkdir(parents=True,exist_ok=True)
    for view in VIEWS:
        if args.view is None or view.name==args.view:
            render(dem,view,maps,args.out_dir,1920,1080)


if __name__=="__main__":
    main()
