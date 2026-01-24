"""
Infinite Dungeon (room-based) generator — minimal, readable, and deterministic.

What you get:
- An infinite world of rooms addressed by (rx, ry) coordinates
- Rooms are generated lazily ("only when needed")
- Each room is deterministic: same (world_seed, coord) => same room every time
- Doors are locally consistent between neighboring rooms (mirroring rule)
- Boss rooms appear at regular depths (easy pacing control)

You can run this file directly with:  python dungeon.py
"""

from __future__ import annotations  # lets us use class names in type hints before they're defined
from dataclasses import dataclass, field  # convenience for "struct-like" classes
from enum import Enum  # for TileType
import random  # seeded RNG
from typing import Dict, Tuple, Optional, List  # type hints only (helps readability)

# ----------------------------
# 1) Basic Types / Constants
# ----------------------------

# A coordinate in the infinite room-grid (rx, ry).
Coord = Tuple[int, int]

# Directions we'll support. We'll use these strings as dictionary keys.
DIRS = ("N", "E", "S", "W")

# If you move one room north/south/east/west, how does the coordinate change?
DIR_TO_DELTA: Dict[str, Coord] = {
    "N": (0, -1),
    "E": (1, 0),
    "S": (0, 1),
    "W": (-1, 0),
}

# Opposite direction mapping (used for door mirroring).
OPPOSITE: Dict[str, str] = {
    "N": "S",
    "S": "N",
    "E": "W",
    "W": "E",
}


# ----------------------------
# 2) Tiles
# ----------------------------

class TileType(Enum):
    """What a tile *is*."""
    WALL = 0
    FLOOR = 1
    DOOR = 2


@dataclass
class Tile:
    """One tile cell in a room."""
    t: TileType

    @property
    def blocks_vision(self) -> bool:
        """Walls block vision; floor/door do not."""
        return self.t == TileType.WALL

    @property
    def blocks_movement(self) -> bool:
        """Walls block movement; floor/door do not."""
        return self.t == TileType.WALL


# ----------------------------
# 3) Room
# ----------------------------

@dataclass
class Room:
    """
    A single room in the infinite world.

    coord: which room-grid cell this is (rx, ry)
    seed: deterministic seed used to generate content
    room_type: "normal" or "boss" (extend later)
    width/height: size of this room in tiles
    tiles: 2D grid [y][x] of Tile objects
    doors: mapping direction -> (x, y) where the door tile is located in this room
    """
    coord: Coord
    seed: int
    room_type: str = "normal"
    width: int = 10
    height: int = 10
    tiles: List[List[Tile]] = field(default_factory=list)
    doors: Dict[str, Tuple[int, int]] = field(default_factory=dict)

    def in_bounds(self, x: int, y: int) -> bool:
        """True if (x,y) is inside this room's tile grid."""
        return 0 <= x < self.width and 0 <= y < self.height


# ----------------------------
# 4) Dungeon (infinite world)
# ----------------------------

class Dungeon:
    """
    The infinite dungeon itself.

    rooms is the key idea:
      rooms[(rx, ry)] = Room instance

    Since it's a dict, we can store only the rooms we have generated.
    That makes the world "infinite" in principle.
    """
    def __init__(self, world_seed: int):
        self.world_seed = world_seed
        self.rooms: Dict[Coord, Room] = {}

    def get_room(self, coord: Coord) -> Room:
        """
        Lazy generation:
        - If room exists in dict, return it.
        - Else generate, store, return it.
        """
        if coord not in self.rooms:
            self.rooms[coord] = generate_room(coord, self.world_seed, self.rooms)
        return self.rooms[coord]


# ----------------------------
# 5) Deterministic seeding helper
# ----------------------------

def stable_seed(world_seed: int, coord: Coord) -> int:
    """
    Make a deterministic integer seed from (world_seed, coord).

    IMPORTANT:
    - Python's built-in hash() is randomized between runs by default.
      So we should NOT rely on hash((world_seed, coord)) for reproducibility.

    We'll build our own simple, stable mixing function.
    """
    rx, ry = coord

    # Start from the world seed.
    s = world_seed & 0xFFFFFFFF

    # Mix in rx and ry using constants (a simple 32-bit mix).
    # This isn't cryptographic; it just spreads values out.
    s ^= (rx * 0x9E3779B1) & 0xFFFFFFFF
    s = ((s << 13) | (s >> 19)) & 0xFFFFFFFF

    s ^= (ry * 0x85EBCA77) & 0xFFFFFFFF
    s = ((s << 15) | (s >> 17)) & 0xFFFFFFFF

    return s

def edge_seed(world_seed: int, a: Coord, b: Coord) -> int:
    # canonical ordering so edge(a,b) == edge(b,a)
    if a > b:
        a, b = b, a

    ax, ay = a
    bx, by = b

    s = world_seed & 0xFFFFFFFF

    # Mix in ax, ay
    s ^= (ax * 0x9E3779B1) & 0xFFFFFFFF
    s = ((s << 13) | (s >> 19)) & 0xFFFFFFFF
    s ^= (ay * 0x85EBCA77) & 0xFFFFFFFF
    s = ((s << 15) | (s >> 17)) & 0xFFFFFFFF

    # Mix in bx, by
    s ^= (bx * 0xC2B2AE3D) & 0xFFFFFFFF
    s = ((s << 13) | (s >> 19)) & 0xFFFFFFFF
    s ^= (by * 0x27D4EB2F) & 0xFFFFFFFF
    s = ((s << 15) | (s >> 17)) & 0xFFFFFFFF

    return s



# ----------------------------
# 6) Room Type / Difficulty pacing
# ----------------------------

def room_depth(coord: Coord) -> int:
    """
    A simple 'depth' metric: Manhattan distance from origin.
    This increases as you move away from (0,0).
    """
    rx, ry = coord
    return abs(rx) + abs(ry)


def choose_room_type(depth: int) -> str:
    """
    Pacing rule for boss rooms.
    Change this to tune how often bosses appear.

    Example rule:
    - Every 10 depth levels => boss room
    """
    if depth != 0 and depth % 10 == 0:
        return "boss"
    return "normal"


# ----------------------------
# 7) Door placement math helpers
# ----------------------------

def edge_door(world_seed: int, a: Coord, b: Coord, door_chance: float = 0.55) -> float | None:
    rng = random.Random(edge_seed(world_seed, a, b))
    if rng.random() >= door_chance:
        return None
    return rng.random()

def door_pos_from_t(direction: str, width: int, height: int, t: float) -> tuple[int, int]:
    if direction in ("N", "S"):
        span = max(1, width - 2)
        x = 1 + int(t * span)
        y = 0 if direction == "N" else height - 1
        return (x, y)

    if direction in ("E", "W"):
        span = max(1, height - 2)
        y = 1 + int(t * span)
        x = width - 1 if direction == "E" else 0
        return (x, y)

    raise ValueError(direction)


# ----------------------------
# 8) Generate a room (the main function you care about)
# ----------------------------

def generate_room(coord: Coord, world_seed: int, existing_rooms: Dict[Coord, Room]) -> Room:
    """
    Create a new Room at coord, deterministically.

    existing_rooms is passed in so we can "mirror" doors if neighbor rooms
    are already generated. That ensures local consistency.

    Note:
    - This makes doors consistent with already-generated neighbors.
    - If a neighbor isn't generated yet, we decide randomly (but deterministically)
      whether to add a door. Later, when that neighbor is generated, it will mirror us.
    """
    # Compute deterministic seed for this room.
    seed = stable_seed(world_seed, coord)

    # Make a room-local RNG (never use global random for deterministic worlds).
    rng = random.Random(seed)

    # Compute depth and choose room type (boss pacing).
    depth = room_depth(coord)
    rtype = choose_room_type(depth)

    # Choose room dimensions (you can fix this if you want uniform rooms).
    width = rng.choice([8, 10, 12])
    height = rng.choice([8, 10, 12])

    # Create the Room object.
    room = Room(coord=coord, seed=seed, room_type=rtype, width=width, height=height)

    # -----------------------------------------
    # (A) Initialize all tiles as WALL
    # -----------------------------------------
    room.tiles = []
    for y in range(room.height):
        row: List[Tile] = []
        for x in range(room.width):
            row.append(Tile(TileType.WALL))
        room.tiles.append(row)

    # -----------------------------------------
    # (B) Carve a basic interior as FLOOR
    # -----------------------------------------
    # We'll carve a rectangular open space leaving a 1-tile wall border.
    # (Later you can add pillars, rooms within rooms, etc.)
    for y in range(1, room.height - 1):
        for x in range(1, room.width - 1):
            room.tiles[y][x] = Tile(TileType.FLOOR)

    # -----------------------------------------
    # (C) Decide doors with neighbor mirroring
    # -----------------------------------------
    # We'll build room.doors dict.
    room.doors = {}

    rx, ry = coord

    for d in DIRS:
        dx, dy = DIR_TO_DELTA[d]
        ncoord = (rx + dx, ry + dy)

        t = edge_door(world_seed, coord, ncoord, door_chance=0.55)
        if t is None:
            continue

        room.doors[d] = door_pos_from_t(d, room.width, room.height, t)


    # -----------------------------------------
    # (D) Paint doors into the tile grid
    # -----------------------------------------
    for d, (x, y) in room.doors.items():
        if room.in_bounds(x, y):
            room.tiles[y][x] = Tile(TileType.DOOR)

            # Ensure tiles just inside the door are FLOOR so you can actually walk through.
            # Example: door at top wall (y=0) => inside tile is (x,1)
            if d == "N" and room.in_bounds(x, 1):
                room.tiles[1][x] = Tile(TileType.FLOOR)
            elif d == "S" and room.in_bounds(x, room.height - 2):
                room.tiles[room.height - 2][x] = Tile(TileType.FLOOR)
            elif d == "W" and room.in_bounds(1, y):
                room.tiles[y][1] = Tile(TileType.FLOOR)
            elif d == "E" and room.in_bounds(room.width - 2, y):
                room.tiles[y][room.width - 2] = Tile(TileType.FLOOR)

    # -----------------------------------------
    # (E) Add simple "boss room" flavor (optional)
    # -----------------------------------------
    if room.room_type == "boss":
        # Example boss flavor: put a 3x3 pillar block in center (walls),
        # leaving the rest walkable. This makes the room feel distinct.
        cx = room.width // 2
        cy = room.height // 2
        for yy in range(cy - 1, cy + 2):
            for xx in range(cx - 1, cx + 2):
                if room.in_bounds(xx, yy):
                    room.tiles[yy][xx] = Tile(TileType.WALL)

    # Return the fully built room.
    return room


# ----------------------------
# 9) Pretty-print for testing in terminal
# ----------------------------

def room_to_ascii(room: Room) -> str:
    """
    Convert a room to ASCII art for quick debugging.
    WALL='#', FLOOR='.', DOOR='+'
    """
    chars = {
        TileType.WALL: "#",
        TileType.FLOOR: ".",
        TileType.DOOR: "+",
    }

    lines = []
    header = f"Room {room.coord} type={room.room_type} size={room.width}x{room.height} doors={list(room.doors.keys())}"
    lines.append(header)

    for y in range(room.height):
        line = []
        for x in range(room.width):
            line.append(chars[room.tiles[y][x].t])
        lines.append("".join(line))

    return "\n".join(lines)


# ----------------------------
# 10) Demo / smoke test
# ----------------------------

if __name__ == "__main__":
    # Create a dungeon with a fixed seed so results are reproducible.
    d = Dungeon(world_seed=123456)

    # Generate a few rooms around the origin to see door mirroring.
    coords_to_show = [(0, 0), (1, 0), (0, 1), (-1, 0), (0, -1), (2, 0), (0, 10)]
    for c in coords_to_show:
        room = d.get_room(c)
        print(room_to_ascii(room))
        print()
