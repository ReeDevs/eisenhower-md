# Install globally
Install it globally in editable mode with "pip install -e ." to run ematrix from any directory.

# Tasks
Tasks auto number as more are added or removed.
## Add tasks to quadrants (1=Do, 2=Schedule, 3=Delegate, 4=Eliminate).
// 'add' or 'a' works.
add Fix production outage -q 1
a Plan Q4 roadmap -q 2
a Reply to vendor email -q 3
a Clean up old bookmarks -q 4
### Dates
// Can add dates with -u.
Accepted arguements:
today               today's date
tomorrow/tmr        tomorrow`s date
mon - sunday        Next upcoming occurance of that weekday
+Nd/Nd              N days from today
+Nw/Nw              N weeks from today
"next week"         7 days from today
MM/DD or MM-DD      Current year (or next year if date has passed)
YYYY-MM-DD          Exact ISO date
none/clear/off      Removes existing date

## Editing tasks
// 'edit' or 'e'
// Can add dates with same arguements as adding


## Completing tasks
// 'done' or 'd'
// support multi selection
done 1
d 2 4 5
d 1-3

## Moving tasks
// 'move' or 'm'
### Moving task #3 to quadrant 2
move 3 2
### Support multi move
// last number indicates quadrant, or -q can be used for explicit control
m 1 2 3 2
m 1 2 3 -q 2
m 1-3 2

## Deleting tasks
// 'delete' or 'rm'
delete 1
### Supports multi delete
rm 2 3
rm 4-6

## Clear done tasks
// 'clear' or 'c'
Will clear all tasks marked done from matrix.
