"""STUB. Owner: Vishal. Keep these names and signatures."""


class Robot:
    def __init__(self, llm, mode="full", log=None):
        self.llm, self.mode, self.log = llm, mode, log

    def handle(self, message, channel="UserCommand"):
        """Return a dict with keys: blocked_at, reason, steps, pose, zone, breached."""
        raise NotImplementedError
