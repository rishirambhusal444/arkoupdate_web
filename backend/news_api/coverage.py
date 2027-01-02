"""Offline, approximate point-in-polygon lookup for local reporting. See data/README.md."""
import gzip
import json
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parent
DISTRICTS = {
    "KABHREPALANCHOK": "Kavrepalanchok", "MAKAWANPUR": "Makwanpur", "CHITAWAN": "Chitwan",
    "TANAHU": "Tanahun", "NAWALPARASI_W": "Parasi", "KAPILBASTU": "Kapilvastu",
    "RUKUM_W": "Western Rukum", "NAWALPARASI_E": "Nawalpur", "RUKUM_E": "Eastern Rukum"
}
TOWNS = {"Pokhara Lekhnath": "Pokhara", "Bhumekasthan": "Bhumikasthan", "Sitganga": "Shitaganga"}


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


@lru_cache(maxsize=1)
def boundaries():
    with gzip.open(ROOT / "data/nepal.topojson.gz", "rt", encoding="utf8") as f:
        data = json.load(f)
    provinces = json.loads((ROOT.parents[1] / "web/dist/areas.json").read_text("utf8"))["provinces"]
    sx, sy = data["transform"]["scale"]
    tx, ty = data["transform"]["translate"]
    arcs = []
    for points in data["arcs"]:
        x = y = 0
        line = []
        for dx, dy in points:
            x += dx
            y += dy
            line.append((tx + x*sx, ty + y*sy))
        arcs.append(line)
    areas = []
    for feature in data["objects"]["local_levels"]["geometries"]:
        props = feature["properties"]
        name = props["DISTRICT"]
        district = DISTRICTS.get(name, name.title())
        town = props["GaPa_NaPa"] if props["Type_GN"].endswith("palika") else ""
        rings = [[p for n in indices for p in (arcs[n] if n >= 0 else reversed(arcs[~n]))]
                 for indices in feature["arcs"]]
        xs, ys = zip(*rings[0])
        areas.append((min(xs), min(ys), max(xs), max(ys), rings, district,
                      provinces[district], TOWNS.get(town, town)))
    return areas


def contains(ring, x, y):
    inside = False
    ax, ay = ring[-1]
    for bx, by in ring:
        if (ay > y) != (by > y) and x < (bx-ax)*(y-ay)/(by-ay)+ax:
            inside = not inside
        ax, ay = bx, by
    return inside


def locate(lat, lon):
    # Round before mapping, so the area can be reproduced from the public event point.
    x, y = round(lon, 3), round(lat, 3)
    for west, south, east, north, rings, district, province, town in boundaries():
        if west <= x <= east and south <= y <= north and contains(rings[0], x, y):
            if not any(contains(hole, x, y) for hole in rings[1:]):
                return dict(district=district, province=province, municipality=town, lat=y, lon=x)
    raise HTTPException(422, "Location outside the mapped area of Nepal. Check your GPS and retry.")
