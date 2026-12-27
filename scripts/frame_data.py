"""Numeric copy of each map frame: one gzipped JSON grid per layer and hour.

Written only when FRAME_DATA_DIR is set, so the Pages site does not carry it.
  grid.json            native model grid: the corners of every cell, row by row
  <layer>_<h>.json.gz  "values": row by row, width x height, null = no data
"""
import gzip
import json
import os
import re

import numpy as np

# layers whose names do not end in a unit
NO_UNIT = {"Precipitation Type": "category (1 rain, 2 freezing rain, 3 sleet/graupel, 4 snow)",
           "Updraft Helicity": "m2/s2", "Hail": "in"}


def units(name):
    for start, unit in NO_UNIT.items():
        if start in name and (start != "Updraft Helicity" or "(" not in name):
            return unit
    found = re.findall(r"\(([^()]*)\)", name)
    return found[-1] if found else "index"


def corners(centres):
    """(ny, nx) cell centres -> (ny+1, nx+1) cell corners."""
    p = np.pad(np.asarray(centres, dtype=float), 1, mode="reflect", reflect_type="odd")
    return (p[:-1, :-1] + p[:-1, 1:] + p[1:, :-1] + p[1:, 1:]) / 4


def write(layer_id, name, hour, valid, field, lat, lon, lo, hi):
    """field, lat and lon are (ny, nx) arrays on the model grid; nothing is resampled."""
    outdir = os.environ.get("FRAME_DATA_DIR")
    if not outdir:
        return
    os.makedirs(outdir, exist_ok=True)
    ny, nx = lat.shape
    grid = os.path.join(outdir, "grid.json")
    if not os.path.exists(grid):
        with open(grid, "w") as f:
            json.dump({"native": True, "width": nx, "height": ny,
                       "corner_lats": np.round(corners(lat), 4).ravel().tolist(),
                       "corner_lons": np.round(corners(lon), 4).ravel().tolist()},
                      f, separators=(",", ":"))
    span = hi - lo
    decimals = 3 if span <= 2 else 2 if span <= 20 else 1 if span <= 500 else 0
    values = np.ma.filled(np.ma.asarray(field, dtype=float), np.nan).ravel()
    values = [None if not np.isfinite(v) else (round(v, decimals) if decimals else round(v))
              for v in values.tolist()]
    body = json.dumps({"name": name, "units": units(name), "frame": hour, "valid": valid,
                       "width": nx, "height": ny, "values": values},
                      separators=(",", ":"), allow_nan=False)
    with open(os.path.join(outdir, f"{layer_id}_{hour}.json.gz"), "wb") as f:
        f.write(gzip.compress(body.encode(), 6, mtime=0))
