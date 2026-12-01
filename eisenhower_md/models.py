from dataclasses import dataclass
from enum import IntEnum


class Quadrant(IntEnum):
    DO = 1          # Urgent & Important
    SCHEDULE = 2    # Not Urgent & Important
    DELEGATE = 3    # Urgent & Not Important
    ELIMINATE = 4   # Not Urgent & Not Important

    @property
    def heading(self) -> str:
        titles = {
            Quadrant.DO: "Q1: Do First (Urgent & Important)",
            Quadrant.SCHEDULE: "Q2: Schedule (Not Urgent & Important)",
            Quadrant.DELEGATE: "Q3: Delegate (Urgent & Not Important)",
            Quadrant.ELIMINATE: "Q4: Eliminate (Not Urgent & Not Important)",
        }
        return titles[self]


@dataclass
class Task:
    id: int
    title: str
    quadrant: Quadrant
    done: bool = False
