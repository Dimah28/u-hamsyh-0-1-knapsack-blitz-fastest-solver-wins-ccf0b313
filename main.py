"""Exact 0/1 knapsack solver for make.fun's "0/1 Knapsack Blitz".

Reads a batch of cases from /input/<id>.in (the only file in /input) and
writes one answer per case to /output/<id>.out. Standard input is closed
and standard output is not read by the grader, so this program uses files
only. Python 3.13, standard library only, deterministic: the same input
always produces byte-identical output.

Input format: first line T; per case a line with N and W, then N lines of
"weight value". Output: T lines, the maximum total value per case.

Method, chosen per case (every case meets at least one of the four bounds
in the rules, so one of these is always fast and exact):

  * all items fit (total weight <= W): the answer is the total value;
  * DP over capacities when n * W is small (slice trick with C-level
    map(max, ...) / map(int.__add__, ...) passes -- no Python-level loop
    over capacities);
  * DP over values when n * total_value is small (min-weight DP, same
    slice trick with map(min, ...));
  * meet in the middle when n <= 30 (subset sums, Pareto-pruned left
    half, bisect_right on the right half);
  * a Pareto-frontier DP as a fallback if a case met none of the bounds.

Method choice is by estimated cost (the cheaper DP first); the choice
never affects the answer, only the running time.

Items of value 0 can never raise the answer and items heavier than W can
never be taken, so both are dropped up front. When many items share a
weight and W is small, only the best floor(W / w) values of that weight
can ever be taken together, so the rest are dropped too.
"""

import os
import sys
from bisect import bisect_right

INF = 1 << 62  # larger than any achievable total weight (<= 20000 * 10**12)


def cap_dp(items, W):
    """Max value, DP over capacities. dp[c] = best value with weight <= c."""
    dp = [0] * (W + 1)
    for wt, val in items:
        # newdp[c] = max(dp[c], dp[c - wt] + val) for c >= wt.
        # Both passes are C-level: map(int.__add__) shifts, map(max) merges.
        dp[wt:] = list(map(max, dp[wt:], map(val.__add__, dp[:W + 1 - wt])))
    return dp[W]


def val_dp(items, W, total_value):
    """Max value, DP over values. dp[v] = min weight achieving value v."""
    dp = [INF] * (total_value + 1)
    dp[0] = 0
    for wt, val in items:
        dp[val:] = list(
            map(min, dp[val:], map(wt.__add__, dp[:total_value + 1 - val]))
        )
    # Largest v whose min weight fits. dp[0] = 0 always fits, so True exists.
    fits = [x <= W for x in dp]
    return total_value - fits[::-1].index(True)


def meet_in_middle(items, W):
    """Exact solver for small n: split in half, enumerate subset sums."""
    half = len(items) // 2
    left, right = items[:half], items[half:]

    def subsets(part):
        sums = [(0, 0)]
        for wt, val in part:
            sums += [(w + wt, v + val) for w, v in sums if w + wt <= W]
        return sums

    left_sums = subsets(left)
    left_sums.sort()  # by (weight, value)
    # Pareto-prune: keep only strictly increasing values as weight grows.
    lw = []
    lv = []
    best = -1
    for w, v in left_sums:
        if v > best:
            best = v
            lw.append(w)
            lv.append(v)
    ans = 0
    for w, v in subsets(right):
        i = bisect_right(lw, W - w) - 1
        if i >= 0:
            total = v + lv[i]
            if total > ans:
                ans = total
    return ans


def frontier_dp(items, W):
    """Exact Pareto-frontier DP (fallback; only used off-bounds)."""
    states = [(0, 0)]
    for wt, val in items:
        merged = sorted(
            states + [(w + wt, v + val) for w, v in states if w + wt <= W]
        )
        pruned = []
        best = -1
        for w, v in merged:
            if v > best:
                best = v
                pruned.append((w, v))
        states = pruned
    return states[-1][1] if states else 0


def solve_case(ws, vs, W):
    """ws/vs: all weights/values of one case (lists). Returns the answer."""
    total_w = sum(ws)
    if total_w <= W:
        return sum(vs)
    # Only usable items (weight <= W) with positive value can help.
    items = [(w, v) for w, v in zip(ws, vs) if w <= W and v]
    n = len(items)
    if n == 0:
        return 0
    total_w = sum(w for w, _ in items)
    total_v = sum(v for _, v in items)
    if total_w <= W:
        return total_v

    # Many items sharing a weight, small W: keep only the best
    # floor(W / w) values per weight (no optimal solution takes more).
    if W <= 500 and n >= 1000:
        by_weight = {}
        for w, v in items:
            if w in by_weight:
                by_weight[w].append(v)
            else:
                by_weight[w] = [v]
        grouped = []
        for w, vals in by_weight.items():
            vals.sort(reverse=True)
            k = W // w if w else len(vals)
            grouped.extend((w, v) for v in vals[:k])
        items = grouped
        n = len(items)
        total_w = sum(w for w, _ in items)
        total_v = sum(v for _, v in items)
        if total_w <= W:
            return total_v

    cap_cost = n * (W + 1) if W <= 2000000 else None
    val_cost = n * (total_v + 1) if total_v <= 2000000 else None
    if cap_cost is not None and (val_cost is None or cap_cost <= val_cost):
        return cap_dp(items, W)
    if val_cost is not None:
        return val_dp(items, W, total_v)
    if n <= 36:
        return meet_in_middle(items, W)
    return frontier_dp(items, W)


def main():
    in_path = None
    out_path = None
    try:
        names = sorted(
            name for name in os.listdir("/input") if name.endswith(".in")
        )
    except OSError:
        names = []
    if names:
        stem = names[0][:-3]
        in_path = "/input/" + names[0]
        out_path = "/output/" + stem + ".out"
        os.makedirs("/output", exist_ok=True)
        with open(in_path, "rb") as f:
            data = f.read()
    else:  # local fallback: stdin in, stdout out
        data = sys.stdin.buffer.read()

    nums = list(map(int, data.split()))
    if not nums:
        answers = []
    else:
        t = nums[0]
        pos = 1
        answers = []
        for _ in range(t):
            n_items = nums[pos]
            w_cap = nums[pos + 1]
            pos += 2
            end = pos + 2 * n_items
            ws = nums[pos:end:2]
            vs = nums[pos + 1:end:2]
            pos = end
            answers.append(solve_case(ws, vs, w_cap))

    out = "\n".join(map(str, answers))
    if out:
        out += "\n"
    if out_path is not None:
        with open(out_path, "w", encoding="ascii") as f:
            f.write(out)
    else:
        sys.stdout.write(out)


if __name__ == "__main__":
    main()
