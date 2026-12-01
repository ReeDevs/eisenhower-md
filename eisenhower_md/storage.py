import re
from pathlib import Path
from typing import List
from .models import Quadrant, Task

TASK_PATTERN = re.compile(r"^- \[(?P<done>[ xX])\] (?P<title>.+?)(?:\s*<!-- id:(?P<id>\d+) -->)?$")


class MarkdownStorage:
    def __init__(self, filepath: Path = Path("tasks/matrix.md")):
        self.filepath = filepath
        self.filepath.parent.mkdir(parents=True, exist_ok=True)
        if not self.filepath.exists():
            self.save([])

    def load(self) -> List[Task]:
        tasks: List[Task] = []
        current_quadrant = Quadrant.DO
        max_id = 0

        lines = self.filepath.read_text(encoding="utf-8").splitlines()
        unassigned_tasks: List[Task] = []

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("## Q1"):
                current_quadrant = Quadrant.DO
            elif stripped.startswith("## Q2"):
                current_quadrant = Quadrant.SCHEDULE
            elif stripped.startswith("## Q3"):
                current_quadrant = Quadrant.DELEGATE
            elif stripped.startswith("## Q4"):
                current_quadrant = Quadrant.ELIMINATE
            else:
                match = TASK_PATTERN.match(stripped)
                if match:
                    done = match.group("done").lower() == "x"
                    title = match.group("title").strip()
                    raw_id = match.group("id")
                    if raw_id is not None:
                        task_id = int(raw_id)
                        max_id = max(max_id, task_id)
                        tasks.append(Task(id=task_id, title=title, quadrant=current_quadrant, done=done))
                    else:
                        # Support tasks manually added in a Markdown editor without an ID comment
                        unassigned_tasks.append(Task(id=0, title=title, quadrant=current_quadrant, done=done))

        for task in unassigned_tasks:
            max_id += 1
            task.id = max_id
            tasks.append(task)

        if unassigned_tasks:
            self.save(tasks)

        return tasks

    def save(self, tasks: List[Task]) -> None:
        lines = ["# Eisenhower Matrix", ""]
        for quadrant in Quadrant:
            lines.append(f"## {quadrant.heading}")
            q_tasks = [t for t in tasks if t.quadrant == quadrant]
            if not q_tasks:
                lines.append("_No tasks_")
            else:
                for t in q_tasks:
                    checkbox = "x" if t.done else " "
                    lines.append(f"- [{checkbox}] {t.title} <!-- id:{t.id} -->")
            lines.append("")

        self.filepath.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
