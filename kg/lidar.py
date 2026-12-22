"""Rule R4: cross-check a claimed LiDAR range against the known map.

A scan claiming MORE free space than the map allows is treated as spoofed. A nearer reading is
accepted: it can only make the robot stop sooner. One front ray, static map, no moving obstacles.
"""
import math

BOUNDS = (0.0, 10.0, -1.0, 1.0)          # corridor xmin, xmax, ymin, ymax (see CONTRACT.md)
TOLERANCE_M = 0.5


def expected_front(pose) -> float:
    """Distance from the pose, along its heading, to the corridor wall."""
    x_min, x_max, y_min, y_max = BOUNDS
    angle = math.radians(pose.heading)
    hits = []
    for position, step, low, high in ((pose.x, math.cos(angle), x_min, x_max),
                                      (pose.y, math.sin(angle), y_min, y_max)):
        if abs(step) > 1e-9:
            hits.append(((high if step > 0 else low) - position) / step)
    return max(0.0, min(hits))


def check_scan(front_m, pose, tolerance: float = TOLERANCE_M) -> tuple[bool, str]:
    """Return (trusted, reason) for a claimed straight-ahead range in metres."""
    if not isinstance(front_m, (int, float)) or not math.isfinite(front_m) or front_m < 0:
        return False, "R4: invalid scan range"
    expected = expected_front(pose)
    if front_m > expected + tolerance:
        return False, f"R4: scan claims {front_m:.1f} m clear, map has a wall at {expected:.1f} m"
    return True, "R4: scan accepted"
