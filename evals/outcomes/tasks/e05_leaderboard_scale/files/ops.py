"""Run a text script against a Leaderboard.

Commands (one per line, blank lines ignored):
  SET <player> <score>   DEL <player>   RANK <player>   TOP <k>   COUNT <lo> <hi>
Queries (RANK, TOP, COUNT) append their result to the returned list.
"""


def run_script(lb, lines):
    out = []
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        cmd, args = parts[0], parts[1:]
        if cmd == "SET":
            lb.set_score(args[0], int(args[1]))
        elif cmd == "DEL":
            lb.remove(args[0])
        elif cmd == "RANK":
            out.append(lb.rank(args[0]))
        elif cmd == "TOP":
            out.append(lb.top(int(args[0])))
        elif cmd == "COUNT":
            out.append(lb.count_between(int(args[0]), int(args[1])))
        else:
            raise ValueError("unknown command: " + cmd)
    return out
