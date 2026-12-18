Implement a small task scheduler in `scheduler.py` with these functions.

`tasks` is a dict mapping a task name (str) to a dict with `"duration"` (positive int), optional `"deps"` (list of task names, default empty) and optional `"priority"` (int, default 0).

`schedule(tasks, workers)` simulates `workers` identical workers numbered 0..workers-1 and returns a dict mapping each name to `(start, end, worker)`. Time starts at 0. At each decision time t (0, then each time some running task finishes), every worker whose task has ended (end <= t) is idle; the ready tasks are those not yet started whose dependencies have all ended by t. Ready tasks are taken in order of priority (higher first), then name (ascending), and each is given the lowest-numbered idle worker, until no idle worker or no ready task remains. The next decision time is the earliest end time among running tasks.

`makespan(result)` returns the largest end time in a schedule result (0 for an empty one).

`critical_path(tasks)` returns `(length, path)`: the maximum total duration along any dependency chain (as if workers were unlimited) and that chain as a list of names from first to last; among equally long chains choose the lexicographically smallest list of names.

All three functions must raise `ValueError` when `workers` is less than 1, a dependency names an unknown task, a task depends on itself, the dependencies contain a cycle, or a duration is not a positive int. An empty `tasks` gives `{}` from `schedule` and `(0, [])` from `critical_path`. The input must not be modified.
