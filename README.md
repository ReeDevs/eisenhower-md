# Add tasks to quadrants (1=Do, 2=Schedule, 3=Delegate, 4=Eliminate)
python3 -m eisenhower_md add "Fix production outage" -q 1
python3 -m eisenhower_md add "Plan Q4 roadmap" -q 2
python3 -m eisenhower_md add "Reply to vendor email" -q 3
python3 -m eisenhower_md add "Clean up old bookmarks" -q 4

# View the 2x2 matrix in your terminal
python3 -m eisenhower_md

# Mark task #1 complete
python3 -m eisenhower_md done 1

# Move task #3 to Quadrant 2
python3 -m eisenhower_md move 3 2

# Use a separate Markdown file for a different project
python3 -m eisenhower_md -f tasks/work.md add "Prepare slide deck" -q 1

(Optional) Install it globally in editable mode with "python3 -m pip install -e ." to run ematrix from any directory.

Replaces "python -m eisenhower_md" with ematrix

Mac Steps error: externally-managed-environment:
# 1. Create a virtual environment in your project folder
python3 -m venv .venv

# 2. Install your package into it (note the space and dot at the end)
.venv/bin/pip install -e .

# 3. Link ematrix to /opt/homebrew/bin so you can run it from anywhere
ln -sf "$(pwd)/.venv/bin/ematrix" /opt/homebrew/bin/ematrix

If you run ematrix from different directories, tasks/matrix.md will be created relative to whichever folder you are currently in. To always point to one central Markdown file regardless of your current directory, update the default path in eisenhower_md/cli.py:
