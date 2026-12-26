"""A built-in world that needs no simulator: a gripper over a table, seen from above.

It exists so that anyone can run the loop with their own model right after installing, and so that
the kit, the bridge and the loop can be tested offline. Pure Python, including the PNG writer.
"""
import struct
import zlib
from types import SimpleNamespace

from .kit import Kit

COLOURS = {"red": (214, 60, 50), "blue": (50, 110, 220), "yellow": (235, 190, 40)}


def png(pixels, size):
    """An RGB bytearray of size x size pixels as PNG bytes."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + bytes(pixels[y * size * 3:(y + 1) * size * 3]) for y in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 1)) + chunk(b"IEND", b""))


class Toy(Kit):
    axes = {"x": (0, 1), "y": (0, 1), "grip": (0, 1)}
    card = ("Robot: a gripper that slides over a 1 m square table. Frame: metres; the camera 'top' looks straight "
            "down and shows the whole table, x from left (0) to right (1) and y from bottom (0) to top (1). "
            "State: the gripper's x and y, and grip (0 open, 1 closed). The gripper is the black ring; it is "
            "filled when closed. Closing within 3 cm of a block's centre picks the block up; opening puts it down.")
    tolerance, timeout = 0.004, 120

    def __init__(self, blocks=None, goal=(0.75, 0.7), size=256):
        self.blocks = dict(blocks or {"red": (0.3, 0.25), "blue": (0.6, 0.35), "yellow": (0.2, 0.75)})
        self.square, self.size = goal, size
        self.at, self.grip, self.held = [0.5, 0.5], 0., None
        self.task = "Put the red block in the green square."

    def pose(self):
        return {"x": self.at[0], "y": self.at[1], "grip": self.grip}

    def drive(self, goal):
        for i, axis in enumerate("xy"):
            self.at[i] = round(self.at[i] + max(-0.02, min(0.02, goal[axis] - self.at[i])), 4)
        closed = goal["grip"] >= 0.5
        if closed and not self.grip:  # closing: take the nearest block within reach
            near = min(self.blocks, key=lambda b: self.distance(self.blocks[b]))
            self.held = near if self.distance(self.blocks[near]) <= 0.03 else None
        self.grip = float(closed)
        self.held = self.held if closed else None
        if self.held:
            self.blocks[self.held] = tuple(self.at)
        return True

    def distance(self, point):
        return max(abs(point[0] - self.at[0]), abs(point[1] - self.at[1]))

    def success(self):
        return self.held is None and all(abs(a - b) <= 0.06 for a, b in zip(self.blocks["red"], self.square))

    def images(self):
        return {"top": self.view("top")}

    def view(self, camera, at=None):
        """The whole table, or a 2x close-up around pixel `at` of the usual image."""
        if camera != "top":
            raise ValueError("the only camera is 'top'")
        n, span = self.size, 0.5 if at else 1.
        left = min(max(at[0] / n - span / 2, 0), 1 - span) if at else 0.
        top = min(max(at[1] / n - span / 2, 0), 1 - span) if at else 0.
        pixels = bytearray(b"\xf2\xf0\xea" * (n * n))

        def box(centre, half, colour, hollow=0.):
            cx, cy = (centre[0] - left) / span * n, (1 - centre[1] - top) / span * n
            r, inner = half / span * n, (half - hollow) / span * n
            for y in range(max(0, int(cy - r)), min(n, int(cy + r) + 1)):
                for x in range(max(0, int(cx - r)), min(n, int(cx + r) + 1)):
                    if not hollow or max(abs(x - cx), abs(y - cy)) >= inner:
                        pixels[(y * n + x) * 3:(y * n + x) * 3 + 3] = bytes(colour)

        box(self.square, 0.07, (60, 170, 90), hollow=0.012)
        box(self.at, 0.04, (20, 20, 20), hollow=0. if self.grip else 0.01)
        for name, centre in self.blocks.items():
            box(centre, 0.025, COLOURS[name])
        return png(pixels, n)


def make(**layout):
    """An episode the way benchmark runners and `minirua serve` expect one from any environment."""
    toy = Toy(**layout)
    return SimpleNamespace(robot=toy, instruction=toy.task, close=lambda: None,
                           score=lambda: {"success": toy.success(), "blocks": toy.blocks})


class Scripted:
    """Stands in for a model in `minirua demo`: it reads the toy directly, which a real model cannot."""

    def __init__(self, toy):
        self.toy, self.turn = toy, 0

    def chat(self, messages, system):
        self.turn += 1
        (bx, by), (gx, gy) = self.toy.blocks["red"], self.toy.square
        if self.toy.success():
            return 'The red block is inside the green square. {"finish": true}'
        if self.toy.held != "red":
            return ("Go to the red block and close on it.\n" + '[{"move": {"x": %.2f, "y": %.2f, "grip": 0}}, '
                    '{"move": {"grip": 1}}]' % (bx, by))
        return ("Carry it to the green square and let go.\n" + '[{"move": {"x": %.2f, "y": %.2f}}, '
                '{"move": {"grip": 0}}, {"move_by": {"y": -0.1}}]' % (gx, gy))
