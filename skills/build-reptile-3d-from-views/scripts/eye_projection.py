"""Compute skin projection weights in the source view, before any UV warp."""
import math

import numpy as np


def eye_weights(shape, ellipses):
    """White permits projection. Black removes only the measured eye interiors."""
    height, width = shape
    if not isinstance(ellipses, list):
        raise ValueError("exclude_eyes must be a list of ellipses for this view")
    weights = np.full(shape, 255, dtype=np.uint8)
    for row in ellipses:
        if (not isinstance(row, list) or len(row) != 6 or
                not all(type(v) in (float, int) and math.isfinite(v) for v in row)):
            raise ValueError("Expected [cx, cy, rx, ry, clockwise_degrees, feather_ratio]")
        cx, cy, rx, ry, degrees, feather = row
        if not (0 <= cx < width and 0 <= cy < height and min(rx, ry, feather) > 0):
            raise ValueError("Use a center inside the source view and positive radii and feather")
        # Work locally so a pair of eyes does not require full-size float grids.
        span = math.ceil(max(rx, ry) * (1 + feather)) + 1
        ys = slice(max(0, int(cy) - span), min(height, int(cy) + span + 1))
        xs = slice(max(0, int(cx) - span), min(width, int(cx) + span + 1))
        y, x = np.ogrid[ys, xs]
        x, y = x - cx, y - cy
        angle = math.radians(degrees)
        c, s = math.cos(angle), math.sin(angle)
        r = np.hypot((c*x + s*y) / rx, (c*y - s*x) / ry)
        # Feather only outside the iris. An overlapping ellipse cannot re-enable it.
        t = np.clip((r - 1) / feather, 0, 1)
        ramp = (255 * t*t * (3 - 2*t) + 0.5).astype(np.uint8)
        region = weights[ys, xs]
        np.minimum(region, ramp, out=region)
    return weights
