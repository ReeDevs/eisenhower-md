import argparse
import contextlib
import io
import shlex
import shutil
import textwrap
import re
from datetime import date, timedelta
from pathlib import Path
from typing import List, Optional
from .models import Quadrant, Task
from .storage import MarkdownStorage


class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"


QUADRANT_COLORS = {
    Quadrant.DO: Color.RED,          # Q1: Urgent & Important
    Quadrant.SCHEDULE: Color.BLUE,   # Q2: Not Urgent & Important
    Quadrant.DELEGATE: Color.YELLOW, # Q3: Urgent & Not Important
    Quadrant.ELIMINATE: Color.DIM,   # Q4: Not Urgent & Not Important
}


WEEKDAYS = {
    "mon": 0, "monday": 0,
    "tue": 1, "tues": 1, "tuesday": 1,
    "wed": 2, "wednesday": 2,
    "thu": 3, "thur": 3, "thurs": 3, "thursday": 3,
    "fri": 4, "friday": 4,
    "sat": 5, "saturday": 5,
    "sun": 6, "sunday": 6,
}


def parse_due_date(raw_date: str) -> Optional[str]:
    """Parses ISO dates, natural keywords, weekdays, and relative offsets into YYYY-MM-DD."""
    cleaned = raw_date.strip().lower()
    today = date.today()

    if cleaned in ("none", "clear", "off"):
        return None
    if cleaned == "today":
        return today.isoformat()
    if cleaned in ("tomorrow", "tmr", "tom"):
        return (today + timedelta(days=1)).isoformat()
    if cleaned == "next week":
        return (today + timedelta(weeks=1)).isoformat()

    # Weekday names (always resolves to the next upcoming occurrence, 1-7 days ahead)
    if cleaned in WEEKDAYS:
        target_wd = WEEKDAYS[cleaned]
        days_ahead = (target_wd - today.weekday()) % 7 or 7
        return (today + timedelta(days=days_ahead)).isoformat()

    # Relative offsets like +3d, 3d, +2w, 2w
    offset_match = re.fullmatch(r"\+?(\d+)([dw])", cleaned)
    if offset_match:
        amount = int(offset_match.group(1))
        unit = offset_match.group(2)
        delta = timedelta(days=amount) if unit == "d" else timedelta(weeks=amount)
        return (today + delta).isoformat()

    # Short MM/DD or MM-DD format (assumes current year, or next year if already passed)
    md_match = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})", cleaned)
    if md_match:
        month, day = int(md_match.group(1)), int(md_match.group(2))
        try:
            candidate = date(today.year, month, day)
            if candidate < today:
                candidate = date(today.year + 1, month, day)
            return candidate.isoformat()
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"Invalid calendar date '{raw_date}'.") from exc

    # Standard YYYY-MM-DD format
    try:
        return date.fromisoformat(cleaned).isoformat()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid date '{raw_date}'. Try YYYY-MM-DD, MM/DD, today, tomorrow, friday, +3d, +2w, or none."
        ) from exc

def parse_id_tokens(token: str) -> List[int]:
    """Parses a single ID ('3') or an inclusive range ('1-4') into a list of integers."""
    cleaned = token.strip()
    if cleaned.isdigit():
        return [int(cleaned)]

    range_match = re.fullmatch(r"(\d+)-(\d+)", cleaned)
    if range_match:
        start, end = int(range_match.group(1)), int(range_match.group(2))
        step = 1 if start <= end else -1
        return list(range(start, end + step, step))

    raise argparse.ArgumentTypeError(f"Invalid ID or range '{token}'. Use e.g. '2' or '1-4'.")

def clear_screen() -> None:
    """Clears the terminal and moves the cursor to the top-left corner."""
    print("\033[2J\033[H", end="", flush=True)


def render_matrix(tasks: List[Task]) -> None:
    term_width = shutil.get_terminal_size((100, 24)).columns
    col_width = max(30, (term_width - 7) // 2)

    def format_quadrant(q: Quadrant) -> List[tuple[str, str]]:
        """Returns list of (plain_text, ansi_style) tuples so column padding stays exact."""
        q_tasks = sorted((t for t in tasks if t.quadrant == q), key=lambda t: t.sort_key)
        lines: List[tuple[str, str]] = []
        if not q_tasks:
            lines.append(("(empty)", Color.DIM))
        for t in q_tasks:
            status = "✓" if t.done else " "
            prefix = f"[{t.id}] [{status}] "

            due_badge = ""
            if t.due:
                due_badge = f" (due {t.due}!)" if t.is_overdue else f" (due {t.due})"

            full_text = f"{t.title}{due_badge}"
            wrapped = textwrap.wrap(full_text, width=col_width - len(prefix)) or [""]

            if t.done:
                style = f"{Color.DIM}{Color.GREEN}"
            elif t.is_overdue:
                style = Color.RED
            elif t.is_due_today:
                style = Color.YELLOW
            else:
                style = ""

            lines.append((f"{prefix}{wrapped[0]}", style))
            for extra in wrapped[1:]:
                lines.append((" " * len(prefix) + extra, style))
        return lines

    def print_row(q_left: Quadrant, q_right: Quadrant) -> None:
        left_lines = format_quadrant(q_left)
        right_lines = format_quadrant(q_right)
        height = max(len(left_lines), len(right_lines))
        left_lines += [("", "")] * (height - len(left_lines))
        right_lines += [("", "")] * (height - len(right_lines))

        border = f"{Color.DIM}+-{'-' * col_width}-+-{'-' * col_width}-+{Color.RESET}"
        left_color = QUADRANT_COLORS[q_left]
        right_color = QUADRANT_COLORS[q_right]

        print(border)
        print(
            f"{Color.DIM}|{Color.RESET} {Color.BOLD}{left_color}{q_left.heading:<{col_width}}{Color.RESET} "
            f"{Color.DIM}|{Color.RESET} {Color.BOLD}{right_color}{q_right.heading:<{col_width}}{Color.RESET} "
            f"{Color.DIM}|{Color.RESET}"
        )
        print(border)

        for (l_text, l_style), (r_text, r_style) in zip(left_lines, right_lines):
            l_padded = f"{l_style}{l_text:<{col_width}}{Color.RESET}" if l_style else f"{l_text:<{col_width}}"
            r_padded = f"{r_style}{r_text:<{col_width}}{Color.RESET}" if r_style else f"{r_text:<{col_width}}"
            print(f"{Color.DIM}|{Color.RESET} {l_padded} {Color.DIM}|{Color.RESET} {r_padded} {Color.DIM}|{Color.RESET}")
        print(border)

    print_row(Quadrant.DO, Quadrant.SCHEDULE)
    print_row(Quadrant.DELEGATE, Quadrant.ELIMINATE)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ematrix", description="Markdown-backed Eisenhower Matrix CLI")
    parser.add_argument(
        "-f", "--file", type=Path, default=Path("tasks/matrix.md"), help="Path to the Markdown file"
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
    p_add.add_argument(
        "-u",
        "--due",
        type=parse_due_date,
        default=None,
        help="Optional due date (YYYY-MM-DD, 'today', or 'tomorrow')",
    )

    # Edit
    p_edit = subparsers.add_parser("edit", aliases=["e"], help="Edit a task's description and/or due date")
    p_edit.add_argument("id", type=int, help="Task ID")
    p_edit.add_argument("title", nargs="*", help="New task description (optional if only updating --due)")
    p_edit.add_argument(
        "-u",
        "--due",
        type=parse_due_date,
        default="KEEP",
        help="Set due date (YYYY-MM-DD, 'today', 'tomorrow') or 'none' to remove",
    )

    # List / View
    subparsers.add_parser("list", aliases=["l"], help="Display the Eisenhower Matrix")

    # Complete (supports: d 1, d 1 3 5, d 1-4)
    p_done = subparsers.add_parser("done", aliases=["d"], help="Toggle completion status for task ID(s) or ranges")
    p_done.add_argument("ids", type=parse_id_tokens, nargs="+", help="Task ID(s) or range (e.g., 1 3-5)")

    # Move (supports: m 1-3 -q 2  OR  m 1-3 2)
    p_move = subparsers.add_parser("move", aliases=["m"], help="Move task ID(s) or ranges to another quadrant")
    p_move.add_argument("ids", type=parse_id_tokens, nargs="+", help="Task ID(s)/ranges (and optional target quadrant 1-4)")
    p_move.add_argument("-q", "--quadrant", type=int, choices=[1, 2, 3, 4], default=None, help="Target quadrant (1-4)")

    # Delete (supports: rm 1, rm 2 4, rm 1-4)
    p_del = subparsers.add_parser("delete", aliases=["rm"], help="Delete task ID(s) or ranges")
    p_del.add_argument("ids", type=parse_id_tokens, nargs="+", help="Task ID(s) or range (e.g., 1 3-5)")

    # Clear completed
    subparsers.add_parser("clear", aliases=["c"], help="Remove all completed tasks")

    return parser


def execute_command(args: argparse.Namespace, storage: MarkdownStorage) -> bool:
    """Executes a single parsed command. Returns True if tasks were modified."""
    tasks = storage.load()

    # Flatten nested ID lists when ranges (e.g., 1-4) are passed
    flat_ids: List[int] = [tid for group in getattr(args, "ids", []) for tid in group]

    if args.command in ("add", "a"):
        next_id = max((t.id for t in tasks), default=0) + 1
        title_text = " ".join(args.title)
        new_task = Task(id=next_id, title=title_text, quadrant=Quadrant(args.quadrant), due=args.due)
        tasks.append(new_task)
        storage.save(tasks)
        q_color = QUADRANT_COLORS[new_task.quadrant]
        due_note = f" (due {new_task.due})" if new_task.due else ""
        print(f"{Color.GREEN}Added task [{new_task.id}]{due_note} to {q_color}{new_task.quadrant.heading}{Color.RESET}")
        return True

    elif args.command in ("edit", "e"):
        if not args.title and args.due == "KEEP":
            print(f"{Color.RED}Provide a new title and/or --due (-u) date.{Color.RESET}")
            return False

        for t in tasks:
            if t.id == args.id:
                if args.title:
                    t.title = " ".join(args.title)
                if args.due != "KEEP":
                    t.due = args.due
                storage.save(tasks)
                due_note = f" (due {t.due})" if t.due else ""
                print(f"{Color.GREEN}Updated task [{t.id}]: {t.title}{due_note}{Color.RESET}")
                return True
        print(f"{Color.RED}Task ID {args.id} not found.{Color.RESET}")
        return False

    elif args.command in ("done", "d"):
        target_ids = set(args.ids)
        task_map = {t.id: t for t in tasks}
        found = [tid for tid in flat_ids if tid in task_map]
        missing = [tid for tid in flat_ids if tid not in task_map]

        if found:
            for tid in set(found):
                task_map[tid].done = not task_map[tid].done
            storage.save(tasks)
            id_list = ", ".join(f"[{tid}]" for tid in dict.fromkeys(found))
            print(f"{Color.GREEN}Toggled completion for task(s): {id_list}.{Color.RESET}")
        if missing:
            miss_list = ", ".join(str(tid) for tid in dict.fromkeys(missing))
            print(f"{Color.RED}Task ID(s) not found: {miss_list}.{Color.RESET}")
        return bool(found)

    elif args.command in ("move", "m"):
        # Support both `move 1 2 3 -q 2` and positional `move 1 2 3 2`
        if args.quadrant is not None:
            target_q_num = args.quadrant
            raw_ids = flat_ids
        else:
            if len(flat_ids) < 2 or flat_ids[-1] not in (1, 2, 3, 4):
                print(f"{Color.RED}Specify target quadrant (1-4) at the end or via -q (e.g., move 1 2 -q 3).{Color.RESET}")
                return False
            target_q_num = flat_ids[-1]
            raw_ids = flat_ids[:-1]

        task_map = {t.id: t for t in tasks}
        found = [tid for tid in raw_ids if tid in task_map]
        missing = [tid for tid in raw_ids if tid not in task_map]

        if found:
            target_quadrant = Quadrant(target_q_num)
            for tid in set(found):
                task_map[tid].quadrant = target_quadrant
            storage.save(tasks)
            q_color = QUADRANT_COLORS[target_quadrant]
            id_list = ", ".join(f"[{tid}]" for tid in dict.fromkeys(found))
            print(f"{Color.GREEN}Moved task(s) {id_list} to {q_color}{target_quadrant.heading}{Color.RESET}")
        if missing:
            miss_list = ", ".join(str(tid) for tid in dict.fromkeys(missing))
            print(f"{Color.RED}Task ID(s) not found: {miss_list}.{Color.RESET}")
        return bool(found)

    elif args.command in ("delete", "rm"):
        target_ids = set(flat_ids)
        existing_ids = {t.id for t in tasks}
        found = [tid for tid in dict.fromkeys(flat_ids) if tid in existing_ids]
        missing = [tid for tid in dict.fromkeys(flat_ids) if tid not in existing_ids]

        if found:
            remaining = [t for t in tasks if t.id not in target_ids]
            storage.save(remaining)
            id_list = ", ".join(f"[{tid}]" for tid in found)
            print(f"{Color.YELLOW}Deleted task(s): {id_list}.{Color.RESET}")
        if missing:
            miss_list = ", ".join(str(tid) for tid in missing)
            print(f"{Color.RED}Task ID(s) not found: {miss_list}.{Color.RESET}")
        return bool(found)

    elif args.command in ("clear", "c"):
        remaining = [t for t in tasks if not t.done]
        removed_count = len(tasks) - len(remaining)
        storage.save(remaining)
        print(f"{Color.YELLOW}Cleared {removed_count} completed task(s).{Color.RESET}")
        return True

    else:
        render_matrix(tasks)
        return False


def interactive_loop(parser: argparse.ArgumentParser, storage: MarkdownStorage) -> None:
    """Runs an in-place updating interactive shell when ematrix is launched without arguments."""
    help_bar = (
        f"{Color.CYAN}Commands:{Color.RESET} "
        "add (a) [-q 1-4] [-u YYYY-MM-DD] | edit (e) | done (d) | move (m) | delete (rm) | clear (c) | quit (q)"
    )
    status_msg = ""

    while True:
        clear_screen()
        render_matrix(storage.load())
        print(f"\n{help_bar}")
        if status_msg:
            print(f"{Color.CYAN}>{Color.RESET} {status_msg}")

        try:
            raw = input(f"\n{Color.BOLD}{Color.CYAN}ematrix>{Color.RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not raw:
            status_msg = ""
            continue
        if raw.lower() in ("quit", "exit", "q"):
            break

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
            err_text = output_buffer.getvalue().strip()
            status_msg = f"{Color.RED}{err_text}{Color.RESET}" if err_text else ""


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
