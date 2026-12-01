from dataclasses import dataclass
from datetime import date
from enum import IntEnum
from typing import Optional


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
    due: Optional[str] = None  # YYYY-MM-DD format

    @property
    def sort_key(self) -> tuple[bool, str, int]:
        """Sorts incomplete first, then earliest due date, then task ID."""
        return (self.done, self.due or "9999-12-31", self.id)

    @property
    def is_overdue(self) -> bool:
        if not self.due or self.done:
            return False
        try:
            return date.fromisoformat(self.due) < date.today()
        except ValueError:
            return False

    @property
    def is_due_today(self) -> bool:
        if not self.due or self.done:
            return False
        try:
            return date.fromisoformat(self.due) == date.today()
        except ValueError:
            return False
