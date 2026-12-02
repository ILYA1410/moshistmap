"""Prepare local rasters. The 1915 control points are preliminary, not survey data."""
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "assets/maps"
R = 6378137


def project(lat, lng):
    return R * math.radians(lng), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def unproject(x, y):
    return math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2), math.degrees(x / R)


im = Image.open(MAPS / "moscow-1852-original.jpg")
im.thumbnail((4800, 4800))
im.save(MAPS / "moscow-1852.webp", quality=90, method=6)

# Pixels measured in the 1295 x 1800 overview, corresponding to the original.
# Building outlines are approximate. Check and improve these points before publication as a finished atlas.
points = [
    (581.8, 1002.8, 55.7602, 37.6186, "Bolshoi Theatre"),
    (538.0, 1083.4, 55.7537, 37.6115, "Manege"),
    (502.0, 1165.4, 55.7446, 37.6055, "Cathedral of Christ the Saviour"),
    (602.0, 1072.0, 55.7547, 37.6215, "Upper Trading Rows"),
    (558.4, 1108.8, 55.7499, 37.6158, "Grand Kremlin Palace"),
]
im = Image.open(MAPS / "moscow-1915-original.jpg").convert("RGBA")
pixel = np.array([[x * im.width / 1295, y * im.height / 1800, 1] for x, y, *_ in points])
world = np.array([project(lat, lng) for _, _, lat, lng, _ in points])
coef = np.linalg.lstsq(pixel, world, rcond=None)[0]
matrix = np.array([[coef[0, 0], coef[1, 0], coef[2, 0]], [coef[0, 1], coef[1, 1], coef[2, 1]], [0, 0, 1]])
corners = np.array([[0, 0, 1], [im.width, 0, 1], [im.width, im.height, 1], [0, im.height, 1]]) @ coef
west, south = corners.min(axis=0)
east, north = corners.max(axis=0)
scale = max(east - west, north - south) / 4800
width, height = math.ceil((east - west) / scale), math.ceil((north - south) / scale)
east, south = west + width * scale, north - height * scale
out_to_world = np.array([[scale, 0, west], [0, -scale, north], [0, 0, 1]])
transform = np.linalg.inv(matrix) @ out_to_world
result = im.transform((width, height), Image.Transform.AFFINE, tuple(transform[:2].flatten()), resample=Image.Resampling.BICUBIC, fillcolor=(0, 0, 0, 0))
result.save(MAPS / "moscow-1915.webp", quality=90, method=6)
epochs_path = ROOT / "data/epochs.json"
epochs = json.loads(epochs_path.read_text(encoding="utf-8"))
for epoch in epochs:
    if epoch["id"] == "1915":
        epoch["bounds"] = [unproject(west, south), unproject(east, north)]
epochs_path.write_text(json.dumps(epochs, ensure_ascii=False, indent=2), encoding="utf-8")
residual = np.linalg.norm((pixel @ coef) - world, axis=1) * math.cos(math.radians(55.75))
(MAPS / "georeferencing.json").write_text(json.dumps({"status": "preliminary", "map": "1915", "controlPointsOverview": points, "controlPointResidualMetres": residual.tolist(), "note": "Residuals describe fit to approximate manual control points, not absolute accuracy."}, ensure_ascii=False, indent=2), encoding="utf-8")
print("1915 bounds", [unproject(west, south), unproject(east, north)])
print("Control point residuals, metres (not absolute accuracy):", residual.round().tolist())
