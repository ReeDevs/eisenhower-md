import argparse
import shutil
import textwrap
from pathlib import Path
from typing import List
from .models import Quadrant, Task
from .storage import MarkdownStorage


def render_matrix(tasks: List[Task]) -> None:
    term_width = shutil.get_terminal_size((100, 24)).columns
    col_width = max(30, (term_width - 7) // 2)

    def format_quadrant(q: Quadrant) -> List[str]:
        q_tasks = [t for t in tasks if t.quadrant == q]
        lines = []
        if not q_tasks:
            lines.append("(empty)")
        for t in q_tasks:
            status = "✓" if t.done else " "
            prefix = f"[{t.id}] [{status}] "
            wrapped = textwrap.wrap(t.title, width=col_width - len(prefix)) or [""]
            lines.append(f"{prefix}{wrapped[0]}")
            for extra in wrapped[1:]:
                lines.append(" " * len(prefix) + extra)
        return lines

    def print_row(q_left: Quadrant, q_right: Quadrant) -> None:
        left_lines = format_quadrant(q_left)
        right_lines = format_quadrant(q_right)
        height = max(len(left_lines), len(right_lines))
        left_lines += [""] * (height - len(left_lines))
        right_lines += [""] * (height - len(right_lines))

        border = f"+-{'-' * col_width}-+-{'-' * col_width}-+"
        print(border)
        print(f"| {q_left.heading:<{col_width}} | {q_right.heading:<{col_width}} |")
        print(border)
        for l_text, r_text in zip(left_lines, right_lines):
            print(f"| {l_text:<{col_width}} | {r_text:<{col_width}} |")
        print(border)

    print_row(Quadrant.DO, Quadrant.SCHEDULE)
    print_row(Quadrant.DELEGATE, Quadrant.ELIMINATE)


def main() -> None:
    parser = argparse.ArgumentParser(prog="ematrix", description="Markdown-backed Eisenhower Matrix CLI")
    parser.add_argument(
        "-f", "--file", type=Path, default=Path("tasks/matrix.md"), help="Path to the Markdown file"
    )
    subparsers = parser.add_subparsers(dest="command")

    # Add
    p_add = subparsers.add_parser("add", help="Add a new task")
    p_add.add_argument("title", help="Task description")
    p_add.add_argument(
        "-q",
        "--quadrant",
        type=int,
        choices=[1, 2, 3, 4],
        default=1,
        help="1: Do, 2: Schedule, 3: Delegate, 4: Eliminate (default: 1)",
    )

    # List / View
    subparsers.add_parser("list", help="Display the Eisenhower Matrix")

    # Complete
    p_done = subparsers.add_parser("done", help="Toggle task completion status")
    p_done.add_argument("id", type=int, help="Task ID")

    # Move
    p_move = subparsers.add_parser("move", help="Move a task to another quadrant")
    p_move.add_argument("id", type=int, help="Task ID")
    p_move.add_argument("quadrant", type=int, choices=[1, 2, 3, 4], help="Target quadrant (1-4)")

    # Delete
    p_del = subparsers.add_parser("delete", help="Delete a task")
    p_del.add_argument("id", type=int, help="Task ID")

    # Clear completed
    subparsers.add_parser("clear", help="Remove all completed tasks")

    args = parser.parse_args()
    storage = MarkdownStorage(args.file)
    tasks = storage.load()

    if args.command == "add":
        next_id = max((t.id for t in tasks), default=0) + 1
        new_task = Task(id=next_id, title=args.title, quadrant=Quadrant(args.quadrant))
        tasks.append(new_task)
        storage.save(tasks)
        print(f"Added task [{new_task.id}] to {new_task.quadrant.heading}")

    elif args.command == "done":
        for t in tasks:
            if t.id == args.id:
                t.done = not t.done
                storage.save(tasks)
                state = "completed" if t.done else "incomplete"
                print(f"Marked task [{t.id}] as {state}.")
                return
        print(f"Task ID {args.id} not found.")

    elif args.command == "move":
        for t in tasks:
            if t.id == args.id:
                t.quadrant = Quadrant(args.quadrant)
                storage.save(tasks)
                print(f"Moved task [{t.id}] to {t.quadrant.heading}")
                return
        print(f"Task ID {args.id} not found.")

    elif args.command == "delete":
        filtered = [t for t in tasks if t.id != args.id]
        if len(filtered) == len(tasks):
            print(f"Task ID {args.id} not found.")
        else:
            storage.save(filtered)
            print(f"Deleted task [{args.id}].")

    elif args.command == "clear":
        remaining = [t for t in tasks if not t.done]
        removed_count = len(tasks) - len(remaining)
        storage.save(remaining)
        print(f"Cleared {removed_count} completed task(s).")

    else:
        render_matrix(tasks)


if __name__ == "__main__":
    main()
