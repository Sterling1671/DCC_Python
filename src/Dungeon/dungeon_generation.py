import numpy as np


class room:
    def __init__(self, size: tuple, type: str,):
        self.size = size
        self.type = type
        self.content = {}

def generate_edge(
    child_seed: np.random.SeedSequence,
    room_a: room,
    room_a_coord: tuple,
    room_b_coord: tuple,
) -> room:
    """
    Returns room_a with a correct deterministic edge between it and room_b.

    Args:
        child_seed: a SeedSequence for use in generating rooms
        room_a: the room class that will be updated with the new edge
        room_a_coord: the position of room_a in the overall dungeon
        room_b_coord: the position of room_b in the overall dungeon

    Returns: 
        room_a but given the new edge  
    """

    # Sorts the coordinates, then creates a rng Generator object to be used
    sorted_a, sorted_b = sorted([room_a_coord, room_b_coord])
    entropy_list = [child_seed, sorted_a[0], sorted_a[1], sorted_b[0], sorted_b[1]]
    ss = np.random.SeedSequence(entropy_list)
    rng = np.random.default_rng(ss)
    # TODO, write door depending on room type