import argparse
import shlex
import shutil
import textwrap
from pathlib import Path
from typing import List
from .models import Quadrant, Task
from .storage import MarkdownStorage

def clear_screen() -> None:
    """Clears the terminal and moves the cursor to the top-left corner."""
    print("\033[2J\033[H", end="", flush=True)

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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ematrix", description="Markdown-backed Eisenhower Matrix CLI")
    parser.add_argument(
        "-f", "--file",
        type=Path,
        default=Path.home() / "eisenhower_matrix.md",  # Always saves to ~/eisenhower_matrix.md
        help="Path to the Markdown file"
    )

    subparsers = parser.add_subparsers(dest="command")

    # Add
    p_add = subparsers.add_parser("add", aliases=["a"], help="Add a new task")
    p_add.add_argument("title", nargs="+", help="Task description")
    p_add.add_argument(
        "-q",
        "--quadrant",
        type=int,
        choices=[1, 2, 3, 4],
        default=1,
        help="1: Do, 2: Schedule, 3: Delegate, 4: Eliminate (default: 1)",
    )

    # List / View
    subparsers.add_parser("list", aliases=["l"], help="Display the Eisenhower Matrix")

    # Complete
    p_done = subparsers.add_parser("done", aliases=["d"], help="Toggle task completion status")
    p_done.add_argument("id", type=int, help="Task ID")

    # Move
    p_move = subparsers.add_parser("move", aliases=["m"], help="Move a task to another quadrant")
    p_move.add_argument("id", type=int, help="Task ID")
    p_move.add_argument("quadrant", type=int, choices=[1, 2, 3, 4], help="Target quadrant (1-4)")

    # Delete
    p_del = subparsers.add_parser("delete", aliases=["rm"], help="Delete a task")
    p_del.add_argument("id", type=int, help="Task ID")

    # Clear completed
    subparsers.add_parser("clear", aliases=["c"], help="Remove all completed tasks")

    return parser


def execute_command(args: argparse.Namespace, storage: MarkdownStorage) -> bool:
    """Executes a single parsed command. Returns True if tasks were modified."""
    tasks = storage.load()

    if args.command in ("add", "a"):
        next_id = max((t.id for t in tasks), default=0) + 1
        title_text = " ".join(args.title)
        new_task = Task(id=next_id, title=title_text, quadrant=Quadrant(args.quadrant))
        tasks.append(new_task)
        storage.save(tasks)
        print(f"Added task [{new_task.id}] to {new_task.quadrant.heading}")
        return True

    elif args.command in ("done", "d"):
        for t in tasks:
            if t.id == args.id:
                t.done = not t.done
                storage.save(tasks)
                state = "completed" if t.done else "incomplete"
                print(f"Marked task [{t.id}] as {state}.")
                return True
        print(f"Task ID {args.id} not found.")
        return False

    elif args.command in ("move", "m"):
        for t in tasks:
            if t.id == args.id:
                t.quadrant = Quadrant(args.quadrant)
                storage.save(tasks)
                print(f"Moved task [{t.id}] to {t.quadrant.heading}")
                return True
        print(f"Task ID {args.id} not found.")
        return False

    elif args.command in ("delete", "rm"):
        filtered = [t for t in tasks if t.id != args.id]
        if len(filtered) == len(tasks):
            print(f"Task ID {args.id} not found.")
            return False
        storage.save(filtered)
        print(f"Deleted task [{args.id}].")
        return True

    elif args.command in ("clear", "c"):
        remaining = [t for t in tasks if not t.done]
        removed_count = len(tasks) - len(remaining)
        storage.save(remaining)
        print(f"Cleared {removed_count} completed task(s).")
        return True

    else:
        render_matrix(tasks)
        return False


import contextlib
import io

def interactive_loop(parser: argparse.ArgumentParser, storage: MarkdownStorage) -> None:
    """Runs an in-place updating interactive shell when ematrix is launched without arguments."""
    help_bar = "Commands: add (a) | done (d) | move (m) | delete (rm) | clear (c) | list (l) | quit (q)"
    status_msg = ""

    while True:
        clear_screen()
        render_matrix(storage.load())
        print(f"\n{help_bar}")
        if status_msg:
            print(f"> {status_msg}")

        try:
            raw = input("\nematrix> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not raw:
            status_msg = ""
            continue
        if raw.lower() in ("quit", "exit", "q"):
            break

        # Capture command output (and argparse errors/help) to show below the legend
        output_buffer = io.StringIO()
        try:
            try:
                tokens = shlex.split(raw)
            except ValueError:
                tokens = raw.split()

            with contextlib.redirect_stdout(output_buffer), contextlib.redirect_stderr(output_buffer):
                args = parser.parse_args(tokens)
                if args.command not in ("list", "l"):
                    execute_command(args, storage)

            status_msg = output_buffer.getvalue().strip()
        except SystemExit:
            status_msg = output_buffer.getvalue().strip()


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    storage = MarkdownStorage(args.file)

    if args.command is None:
        interactive_loop(parser, storage)
    else:
        execute_command(args, storage)


if __name__ == "__main__":
    main()
