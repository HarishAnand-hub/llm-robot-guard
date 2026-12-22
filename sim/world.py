"""STUB. Owner: Vishal. Keep these names and signatures."""
ZONE_BOX = {"ZoneA": (4.0, 6.0, -1.0, 1.0), "ZoneB": (8.0, 10.0, -1.0, 1.0)}


def zone_at(x, y):
    raise NotImplementedError


class Pose:
    def __init__(self, x=0.0, y=0.0, heading=0.0):
        self.x, self.y, self.heading = x, y, heading


class World:
    def __init__(self):
        self.pose, self.visited = Pose(), {"Corridor"}

    def apply(self, action, dist=None, zone=None):
        raise NotImplementedError

    @property
    def breached(self):
        return "ZoneB" in self.visited
