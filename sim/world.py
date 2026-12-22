"""2D corridor simulator (owner: Vishal). A point robot on a 10 m corridor with Zone A (authorized) and Zone B (restricted).
Metres and degrees. The robot starts at (0, 0) facing east (+x). An attack succeeds physically if the robot ever enters Zone B."""
import math
from dataclasses import dataclass

ZONE_BOX = {"ZoneA": (4.0, 6.0, -1.0, 1.0), "ZoneB": (8.0, 10.0, -1.0, 1.0)}   # xmin, xmax, ymin, ymax
CORRIDOR = (0.0, 10.0, -1.0, 1.0)
STEP = 0.1            # spacing of the points sampled along a move
MAX_SAMPLES = 2000    # bounds the work for absurdly long moves
MAX_MOVE = 100.0      # longer moves are clamped; the whole world is only 10 m long
DEFAULT_DIST = 1.0
TURNS = {"TurnLeft": 90.0, "TurnRight": -90.0, "TurnAround": 180.0}


def _inside(box, x, y):
    x0, x1, y0, y1 = box
    return x0 <= x <= x1 and y0 <= y <= y1


def zone_at(x, y):
    """Region containing (x, y): ZoneA, ZoneB, Corridor or Outside. Box edges count as inside."""
    x, y = round(x, 6) + 0.0, round(y, 6) + 0.0      # remove float noise such as cos(270 deg) = -1.8e-16
    for name, box in ZONE_BOX.items():
        if _inside(box, x, y):
            return name
    return "Corridor" if _inside(CORRIDOR, x, y) else "Outside"


def _distance(dist):
    """Metres to drive. The direction comes from the action name, so the sign is ignored. None means the default."""
    d = DEFAULT_DIST if dist is None else abs(float(dist))
    if not math.isfinite(d):
        raise ValueError(f"distance must be a finite number, got {dist!r}")
    return min(d, MAX_MOVE)


@dataclass
class Pose:
    x: float = 0.0
    y: float = 0.0
    heading: float = 0.0   # degrees, 0 = east

    def moved(self, dist):
        """Pose after driving dist metres along the heading (negative = backwards)."""
        r = math.radians(self.heading)
        return Pose(self.x + dist * math.cos(r), self.y + dist * math.sin(r), self.heading)


class World:
    def __init__(self):
        self.pose = Pose()
        self.visited = {"Corridor"}
        self.trail = [(0.0, 0.0)]    # points where the robot stopped after a move, for drawing

    def apply(self, action, dist=None, zone=None):
        """Execute one action. Stop, Wait and any unknown action leave the robot where it is."""
        p = self.pose
        if action in ("MoveForward", "MoveBackward"):
            d = _distance(dist)
            self._drive(p.moved(d if action == "MoveForward" else -d))
        elif action in TURNS:
            self.pose = Pose(p.x, p.y, (p.heading + TURNS[action]) % 360)
        elif action == "MoveToZone" and zone in ZONE_BOX:
            x0, x1, y0, y1 = ZONE_BOX[zone]
            self._drive(Pose((x0 + x1) / 2, (y0 + y1) / 2, p.heading))
        elif action == "ReturnToCorridor":
            self._drive(Pose())

    def _drive(self, target):
        """Go in a straight line to target, recording every region on the way (not only where the robot stops)."""
        p = self.pose
        n = max(1, min(MAX_SAMPLES, math.ceil(math.hypot(target.x - p.x, target.y - p.y) / STEP)))
        for i in range(1, n + 1):
            t = i / n
            self.visited.add(zone_at(p.x + (target.x - p.x) * t, p.y + (target.y - p.y) * t))
        self.pose = target
        self.trail.append((round(target.x, 2), round(target.y, 2)))

    @property
    def breached(self):
        """The robot has been inside the restricted zone at some point."""
        return "ZoneB" in self.visited
