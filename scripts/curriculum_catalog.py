"""Original interview-pattern exercises and small-input reference oracles.

This module is build/test tooling. It is never imported by the running API.
The checked-in JSON is the runtime curriculum; references are not sent to learners.
"""

from collections import Counter, defaultdict, deque
from itertools import combinations, permutations, product
from functools import lru_cache
from bisect import bisect_left, bisect_right
from math import gcd, isqrt, comb
import heapq

CATALOG = []
E, M, H = "Beginner", "Intermediate", "Advanced"


def P(
    slug, title, category, difficulty, args, prompt, focus, oracle, checks, boundaries
):
    number = 31 + len(CATALOG)
    assert len(checks) >= 2 and len(boundaries) >= 3, slug
    CATALOG.append(
        dict(
            id=f"p{number}_{slug}",
            order_index=number,
            title=title,
            category=category,
            difficulty=difficulty,
            args=args,
            prompt=prompt,
            focus=focus,
            oracle=oracle,
            checks=checks,
            boundaries=boundaries,
        )
    )


def windows(a, k):
    return [a[i : i + k] for i in range(len(a) - k + 1)] if 0 < k <= len(a) else []


def substrings(s):
    return [s[i:j] for i in range(len(s)) for j in range(i + 1, len(s) + 1)]


def subsets(a):
    return [list(c) for n in range(len(a) + 1) for c in combinations(a, n)]


def merge_intervals(intervals):
    result = []
    for a, b in sorted(intervals):
        if result and a <= result[-1][1]:
            result[-1][1] = max(b, result[-1][1])
        else:
            result.append([a, b])
    return result


def daily_warmer(a):
    return [
        next((j - i for j in range(i + 1, len(a)) if a[j] > v), 0)
        for i, v in enumerate(a)
    ]


def decode(s):
    stack = []
    text = ""
    count = 0
    for c in s:
        if c.isdigit():
            count = count * 10 + int(c)
        elif c == "[":
            stack.append((text, count))
            text = ""
            count = 0
        elif c == "]":
            prefix, n = stack.pop()
            text = prefix + text * n
        else:
            text += c
    return text


def collisions(a):
    stack = []
    for x in a:
        while stack and x < 0 < stack[-1]:
            if stack[-1] < -x:
                stack.pop()
                continue
            if stack[-1] == -x:
                stack.pop()
            break
        else:
            stack.append(x)
    return stack


def rpn(tokens):
    stack = []
    for t in tokens:
        if t not in ["+", "-", "*", "/"]:
            stack.append(int(t))
            continue
        b, a = stack.pop(), stack.pop()
        stack.append(
            a + b
            if t == "+"
            else a - b if t == "-" else a * b if t == "*" else int(a / b)
        )
    return stack[0]


def tree(level):
    if not level or level[0] is None:
        return None
    root = [level[0], None, None]
    q = deque([root])
    i = 1
    while q and i < len(level):
        node = q.popleft()
        for slot in (1, 2):
            if i < len(level) and level[i] is not None:
                node[slot] = [level[i], None, None]
                q.append(node[slot])
            i += 1
    return root


def traversal(level, order):
    result = []

    def visit(n):
        if not n:
            return
        if order == "pre":
            result.append(n[0])
        visit(n[1])
        if order == "in":
            result.append(n[0])
        visit(n[2])
        if order == "post":
            result.append(n[0])

    visit(tree(level))
    return result


def levels(level):
    root = tree(level)
    if not root:
        return []
    q = [root]
    result = []
    while q:
        result.append([n[0] for n in q])
        q = [c for n in q for c in n[1:] if c]
    return result


def tree_metric(level, metric):
    root = tree(level)

    def height(n):
        return 0 if not n else 1 + max(height(n[1]), height(n[2]))

    def minimum(n):
        if not n:
            return 0
        children = [c for c in n[1:] if c]
        return 1 + min(map(minimum, children)) if children else 1

    def balanced(n):
        return (
            not n
            or abs(height(n[1]) - height(n[2])) <= 1
            and balanced(n[1])
            and balanced(n[2])
        )

    def diameter(n):
        return (
            0
            if not n
            else max(height(n[1]) + height(n[2]), diameter(n[1]), diameter(n[2]))
        )

    def leaves(n):
        return (
            0
            if not n
            else n[0] if not n[1] and not n[2] else leaves(n[1]) + leaves(n[2])
        )

    def good(n, maximum):
        return (
            0
            if not n
            else int(n[0] >= maximum)
            + good(n[1], max(maximum, n[0]))
            + good(n[2], max(maximum, n[0]))
        )

    return {
        "height": height,
        "min_depth": minimum,
        "balanced": balanced,
        "diameter": diameter,
        "leaf_sum": leaves,
        "good": lambda n: good(n, float("-inf")),
    }[metric](root)


def serialize(root):
    if not root:
        return []
    q = deque([root])
    result = []
    while q:
        n = q.popleft()
        result.append(n[0] if n else None)
        if n:
            q.extend(n[1:])
    while result and result[-1] is None:
        result.pop()
    return result


def invert(level):
    def flip(n):
        return [n[0], flip(n[2]), flip(n[1])] if n else None

    return serialize(flip(tree(level)))


def path_sum(level, target):
    def solve(n, total):
        if not n:
            return False
        total += n[0]
        return (
            total == target
            if not n[1] and not n[2]
            else solve(n[1], total) or solve(n[2], total)
        )

    return solve(tree(level), 0)


def root_paths(level):
    result = []

    def walk(n, path):
        if not n:
            return
        path = path + [n[0]]
        if not n[1] and not n[2]:
            result.append(path)
        walk(n[1], path)
        walk(n[2], path)

    walk(tree(level), [])
    return result


def bst_lca(level, a, b):
    node = tree(level)
    while node:
        if max(a, b) < node[0]:
            node = node[1]
        elif min(a, b) > node[0]:
            node = node[2]
        else:
            return node[0]
    return None


def graph(n, edges, directed=False):
    adj = [[] for _ in range(n)]
    for a, b in edges:
        adj[a].append(b)
        if not directed:
            adj[b].append(a)
    return adj


def bfs(n, edges, start, directed=False):
    if not n:
        return []
    adj = graph(n, edges, directed)
    dist = [-1] * n
    dist[start] = 0
    q = deque([start])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if dist[v] < 0:
                dist[v] = dist[u] + 1
                q.append(v)
    return dist


def components(n, edges):
    adj = graph(n, edges)
    seen = set()
    groups = []
    for v in range(n):
        if v in seen:
            continue
        stack = [v]
        seen.add(v)
        group = []
        while stack:
            u = stack.pop()
            group.append(u)
            for w in adj[u]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        groups.append(sorted(group))
    return groups


def acyclic(n, edges):
    adj = graph(n, edges, True)
    degree = [0] * n
    for a, b in edges:
        degree[b] += 1
    q = deque(i for i, d in enumerate(degree) if d == 0)
    count = 0
    while q:
        u = q.popleft()
        count += 1
        for v in adj[u]:
            degree[v] -= 1
            if degree[v] == 0:
                q.append(v)
    return count == n


def bipartite(n, edges):
    adj = graph(n, edges)
    color = {}
    for i in range(n):
        if i in color:
            continue
        color[i] = 0
        q = deque([i])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v in color:
                    if color[v] == color[u]:
                        return False
                else:
                    color[v] = 1 - color[u]
                    q.append(v)
    return True


def grid_groups(grid):
    if not grid:
        return []
    seen = set()
    groups = []
    r = len(grid)
    c = len(grid[0])
    for i in range(r):
        for j in range(c):
            if not grid[i][j] or (i, j) in seen:
                continue
            stack = [(i, j)]
            seen.add((i, j))
            group = []
            while stack:
                x, y = stack.pop()
                group.append((x, y))
                for u, v in [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]:
                    if 0 <= u < r and 0 <= v < c and grid[u][v] and (u, v) not in seen:
                        seen.add((u, v))
                        stack.append((u, v))
            groups.append(group)
    return groups


def oranges(grid):
    if not grid:
        return 0
    a = [r[:] for r in grid]
    fresh = sum(v == 1 for r in a for v in r)
    q = deque((i, j, 0) for i, r in enumerate(a) for j, v in enumerate(r) if v == 2)
    minutes = 0
    while q:
        x, y, t = q.popleft()
        minutes = max(minutes, t)
        for u, v in [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]:
            if 0 <= u < len(a) and 0 <= v < len(a[0]) and a[u][v] == 1:
                a[u][v] = 2
                fresh -= 1
                q.append((u, v, t + 1))
    return -1 if fresh else minutes


def dijkstra(n, edges, start):
    adj = [[] for _ in range(n)]
    for a, b, w in edges:
        adj[a].append((b, w))
    dist = [float("inf")] * n
    dist[start] = 0
    heap = [(0, start)]
    while heap:
        d, u = heapq.heappop(heap)
        if d != dist[u]:
            continue
        for v, w in adj[u]:
            if d + w < dist[v]:
                dist[v] = d + w
                heapq.heappush(heap, (d + w, v))
    return [-1 if d == float("inf") else d for d in dist]


def mst(n, edges):
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    cost = 0
    count = 0
    for a, b, w in sorted(edges, key=lambda e: e[2]):
        x, y = find(a), find(b)
        if x != y:
            parent[x] = y
            cost += w
            count += 1
    return cost if count == max(0, n - 1) else -1


def edit_distance(a, b):
    dp = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nxt = [i] + [0] * len(b)
        for j, y in enumerate(b, 1):
            nxt[j] = dp[j - 1] if x == y else 1 + min(dp[j], nxt[j - 1], dp[j - 1])
        dp = nxt
    return dp[-1]


def lcs(a, b):
    dp = [0] * (len(b) + 1)
    for x in a:
        nxt = [0] * (len(b) + 1)
        for j, y in enumerate(b, 1):
            nxt[j] = dp[j - 1] + 1 if x == y else max(dp[j], nxt[j - 1])
        dp = nxt
    return dp[-1]


def rob(a):
    prev = best = 0
    for x in a:
        prev, best = best, max(best, prev + x)
    return best


def min_coins(coins, amount):
    dp = [0] + [amount + 1] * amount
    for t in range(1, amount + 1):
        dp[t] = min([dp[t - c] + 1 for c in coins if c <= t] + [amount + 1])
    return dp[amount] if dp[amount] <= amount else -1


def partitions(s):
    if not s:
        return [[]]
    return [
        [s[:i]] + rest
        for i in range(1, len(s) + 1)
        if s[:i] == s[:i][::-1]
        for rest in partitions(s[i:])
    ]


def parenthesis(n):
    result = []

    def visit(s, left, right):
        if len(s) == 2 * n:
            result.append(s)
            return
        if left < n:
            visit(s + "(", left + 1, right)
        if right < left:
            visit(s + ")", left, right + 1)

    visit("", 0, 0)
    return result


def queen_count(n):
    def visit(row, cols, down, up):
        if row == n:
            return 1
        return sum(
            visit(row + 1, cols | {c}, down | {row - c}, up | {row + c})
            for c in range(n)
            if c not in cols and row - c not in down and row + c not in up
        )

    return visit(0, set(), set(), set())


def schedule_courses(n, edges):
    adj = graph(n, edges, True)
    degree = [0] * n
    for a, b in edges:
        degree[b] += 1
    ready = [i for i in range(n) if not degree[i]]
    heapq.heapify(ready)
    out = []
    while ready:
        u = heapq.heappop(ready)
        out.append(u)
        for v in adj[u]:
            degree[v] -= 1
            if degree[v] == 0:
                heapq.heappush(ready, v)
    return out if len(out) == n else []


# 31-50: arrays and hashing. Explicit examples anchor each reference independently.
C = "Arrays & Hashing"
P(
    "duplicate_scan",
    "Repeated Reading Detector",
    C,
    E,
    "values",
    "Return whether an integer list contains any repeated value. Empty input returns False.",
    "a set of previously seen values",
    lambda a: len(set(a)) < len(a),
    [([[4, 1, 4]], True), ([[1, 2, 3]], False)],
    [[[]], [[0]], [[2, 2, 2]]],
)
P(
    "anagram_counts",
    "Letter Inventory Match",
    C,
    E,
    "left, right",
    "Return whether two lowercase ASCII strings use exactly the same letters with the same counts.",
    "character frequencies",
    lambda a, b: Counter(a) == Counter(b),
    [(["listen", "silent"], True), (["aab", "abb"], False)],
    [["", ""], ["a", ""], ["abc", "cba"]],
)
P(
    "majority_vote",
    "Majority Sensor Reading",
    C,
    E,
    "values",
    "Return the value appearing more than half the time, or None when no strict majority exists.",
    "candidate counts and verification",
    lambda a: next((v for v, n in Counter(a).items() if n > len(a) // 2), None),
    [([[2, 1, 2]], 2), ([[1, 2]], None)],
    [[[]], [[0]], [[3, 3, 1, 2]]],
)
P(
    "missing_id",
    "Missing Badge Number",
    C,
    E,
    "values",
    "The list contains distinct integers from 0 through n with one missing, where n is its length. Return the missing integer.",
    "the expected range total",
    lambda a: next(v for v in range(len(a) + 1) if v not in a),
    [([[3, 0, 1]], 2), ([[]], 0)],
    [[[0]], [[1]], [[0, 1, 2, 3]]],
)
P(
    "stable_zeros",
    "Park Zeros at the End",
    C,
    E,
    "values",
    "Return a list with all zeros moved to the end and other integers kept in their original order.",
    "a write position for nonzero values",
    lambda a: [v for v in a if v != 0] + [0] * a.count(0),
    [([[0, 4, 0, 2]], [4, 2, 0, 0]), ([[1, 2]], [1, 2])],
    [[[]], [[0, 0]], [[0, -1, 0]]],
)
P(
    "prefix_totals",
    "Running Ledger Totals",
    C,
    E,
    "values",
    "Return the running sum after each integer in the input list.",
    "a cumulative total",
    lambda a: [sum(a[: i + 1]) for i in range(len(a))],
    [([[2, -1, 4]], [2, 1, 5]), ([[]], [])],
    [[[0]], [[1, 1]], [[5, -5, 3]]],
)
P(
    "product_others",
    "Product of Other Readings",
    C,
    M,
    "values",
    "For each position return the product of all other integers without division. The empty product is 1.",
    "prefix and suffix products",
    lambda a: [__import__("math").prod(a[:i] + a[i + 1 :]) for i in range(len(a))],
    [([[2, 3, 4]], [12, 8, 6]), ([[0, 2, 0]], [0, 0, 0])],
    [[[]], [[5]], [[0, 3, -2]]],
)
P(
    "sum_ranges",
    "Count Target-Sum Segments",
    C,
    M,
    "values, target",
    "Return the number of nonempty contiguous subarrays whose sum equals target. Negative values are allowed.",
    "frequencies of earlier prefix sums",
    lambda a, t: sum(sum(x) == t for x in substrings(a)),
    [([[1, 1, 1], 2], 2), ([[1, -1, 0], 0], 3)],
    [[[], 0], [[0], 0], [[2, 3], 9]],
)
P(
    "consecutive_run",
    "Longest Consecutive Badge Run",
    C,
    M,
    "values",
    "Return the longest run of consecutive distinct integers, regardless of input order. Duplicates do not extend a run.",
    "set membership and starts of runs",
    lambda a: max(
        [
            sum(
                1
                for _ in __import__("itertools").takewhile(
                    lambda k: k in set(a), __import__("itertools").count(v)
                )
            )
            for v in set(a)
            if v - 1 not in set(a)
        ]
        + [0]
    ),
    [([[8, 2, 4, 3, 1]], 4), ([[5, 5]], 1)],
    [[[]], [[0]], [[3, 1, 2, 2, 4]]],
)
P(
    "frequent_values",
    "Most Frequent Event Codes",
    C,
    M,
    "values, k",
    "Return up to k distinct integers ordered by descending frequency; break ties by ascending value. k is nonnegative.",
    "frequency counts and a deterministic tie-break",
    lambda a, k: sorted(Counter(a), key=lambda v: (-Counter(a)[v], v))[:k],
    [([[3, 3, 2, 2, 1], 2], [2, 3]), ([[4, 4], 5], [4])],
    [[[], 2], [[1, 2], 0], [[-1, -1, 2], 1]],
)
P(
    "positive_gap",
    "First Unused Positive ID",
    C,
    H,
    "values",
    "Return the smallest positive integer absent from the list. Aim for linear time and constant auxiliary space.",
    "the relationship between a value and its target index",
    lambda a: next(v for v in range(1, len(a) + 2) if v not in a),
    [([[3, 4, -1, 1]], 2), ([[1, 2, 0]], 3)],
    [[[]], [[1]], [[2, 2, 2]]],
)
P(
    "common_values",
    "Shared Unique Readings",
    C,
    E,
    "left, right",
    "Return the distinct integers present in both lists, sorted in ascending order.",
    "set intersection",
    lambda a, b: sorted(set(a) & set(b)),
    [([[2, 1, 2], [2, 3]], [2]), ([[1], [4]], [])],
    [[[], []], [[0], [0]], [[3, 2, 1], [1, 2, 3]]],
)
P(
    "first_unique",
    "First Unrepeated Letter Index",
    C,
    E,
    "text",
    "Return the index of the first character occurring exactly once, or -1 if there is none.",
    "a frequency pass followed by an order-preserving pass",
    lambda s: next((i for i, c in enumerate(s) if s.count(c) == 1), -1),
    [(["swiss"], 1), (["aabb"], -1)],
    [[""], ["z"], ["aabc"]],
)
P(
    "ransom_inventory",
    "Build a Message from Tiles",
    C,
    E,
    "message, tiles",
    "Return whether the lowercase message can be assembled using each character tile at most once.",
    "remaining character inventory",
    lambda m, t: not (Counter(m) - Counter(t)),
    [(["aab", "baa"], True), (["aaa", "ab"], False)],
    [["", ""], ["a", ""], ["abc", "cabd"]],
)
P(
    "isomorphic_maps",
    "Consistent Symbol Renaming",
    C,
    E,
    "left, right",
    "Return whether equal-length strings admit a bijection mapping each left character to the corresponding right character. Different lengths return False.",
    "forward and reverse mappings",
    lambda a, b: len(a) == len(b) and len(set(zip(a, b))) == len(set(a)) == len(set(b)),
    [(["egg", "add"], True), (["ab", "aa"], False)],
    [["", ""], ["ab", "x"], ["paper", "title"]],
)
P(
    "common_prefix",
    "Shared Folder Prefix",
    C,
    E,
    "names",
    "Return the longest prefix shared by all strings. An empty list returns the empty string.",
    "comparing the shortest candidate prefix",
    lambda a: __import__("os").path.commonprefix(a),
    [([["flower", "flow", "flight"]], "fl"), ([["dog", "cat"]], "")],
    [[[]], [["same"]], [["", "abc"]]],
)
P(
    "matrix_spiral",
    "Spiral Sensor Scan",
    C,
    M,
    "matrix",
    "Return a rectangular integer matrix in clockwise spiral order, starting at the top-left. Empty matrix returns [].",
    "four shrinking boundaries",
    lambda a: spiral(a),
    [([[[1, 2], [3, 4]]], [1, 2, 4, 3]), ([[[1, 2, 3]]], [1, 2, 3])],
    [[[]], [[[1]]], [[[1], [2], [3]]]],
)
P(
    "zero_matrix",
    "Reset Faulty Rows and Columns",
    C,
    M,
    "matrix",
    "Return a new rectangular matrix where every original zero makes its entire row and column zero.",
    "remembering which rows and columns originally contained zeros",
    lambda a: [
        [
            0 if any(v == 0 for v in a[i]) or any(r[j] == 0 for r in a) else x
            for j, x in enumerate(row)
        ]
        for i, row in enumerate(a)
    ],
    [([[[1, 0], [3, 4]]], [[0, 0], [3, 0]]), ([[[1, 2]]], [[1, 2]])],
    [[[]], [[[0]]], [[[0, 1], [2, 3]]]],
)
P(
    "diagonal_difference",
    "Diagonal Balance",
    C,
    E,
    "matrix",
    "For a square integer matrix return the absolute difference between its main and anti-diagonal sums. Empty input returns 0.",
    "paired diagonal indices",
    lambda a: abs(sum(a[i][i] - a[i][-1 - i] for i in range(len(a)))),
    [([[[1, 2], [3, 5]]], 1), ([[[9]]], 0)],
    [[[]], [[[1, 0, 0], [0, 2, 0], [0, 0, 3]]], [[[-1, 2], [4, -3]]]],
)
P(
    "pascal_row",
    "Combination Triangle Row",
    C,
    E,
    "index",
    "Return zero-indexed row index of Pascal triangle. index is an integer from 0 through 20.",
    "neighbor sums or binomial coefficients",
    lambda n: [comb(n, k) for k in range(n + 1)],
    [([3], [1, 3, 3, 1]), ([0], [1])],
    [[1], [2], [8]],
)


def spiral(a):
    a = [r[:] for r in a]
    out = []
    while a and a[0]:
        out += a.pop(0)
        a = [list(r) for r in zip(*a)][::-1]
    return out


# 51-60: two pointers.
C = "Two Pointers"
P(
    "sorted_pair",
    "Pair Sum in Sorted Readings",
    C,
    E,
    "values, target",
    "Given a sorted integer list, return the lexicographically smallest pair of zero-based indices i<j summing to target, or [-1,-1].",
    "two pointers and duplicate-aware tie-breaking",
    lambda a, t: next(
        (
            [i, j]
            for i in range(len(a))
            for j in range(i + 1, len(a))
            if a[i] + a[j] == t
        ),
        [-1, -1],
    ),
    [([[1, 3, 5, 7], 8], [0, 3]), ([[1, 2], 9], [-1, -1])],
    [[[], 0], [[2, 2, 2], 4], [[-3, 0, 3], 0]],
)
P(
    "zero_triplets",
    "Balanced Three-Reading Groups",
    C,
    M,
    "values",
    "Return all unique value triplets summing to zero. Sort values within each triplet and sort the result lexicographically.",
    "a sorted pivot plus inward-moving pointers",
    lambda a: sorted(
        [list(t) for t in {tuple(sorted(c)) for c in combinations(a, 3) if sum(c) == 0}]
    ),
    [
        ([[-1, 0, 1, 2, -1, -4]], [[-1, -1, 2], [-1, 0, 1]]),
        ([[0, 0, 0, 0]], [[0, 0, 0]]),
    ],
    [[[]], [[1, 2]], [[-2, 0, 2, 2]]],
)
P(
    "container_area",
    "Widest Supported Reservoir",
    C,
    M,
    "heights",
    "Choose two positions to maximize distance times the shorter nonnegative height. Return 0 with fewer than two heights.",
    "discarding the shorter limiting wall",
    lambda a: max(
        [(j - i) * min(a[i], a[j]) for i in range(len(a)) for j in range(i + 1, len(a))]
        + [0]
    ),
    [([[1, 8, 6, 2, 5, 4, 8, 3, 7]], 49), ([[1, 1]], 1)],
    [[[]], [[9]], [[0, 2, 0, 3]]],
)
P(
    "rain_storage",
    "Rain Between Roof Sections",
    C,
    H,
    "heights",
    "Return total trapped rainwater above nonnegative unit-width bars. Empty input returns 0.",
    "left and right maximum boundaries",
    lambda a: sum(
        max(0, min(max(a[: i + 1]), max(a[i:])) - v) for i, v in enumerate(a)
    ),
    [([[0, 1, 0, 2, 1, 0, 1, 3]], 5), ([[3, 0, 3]], 3)],
    [[[]], [[1]], [[1, 2, 3]]],
)
P(
    "merge_sorted",
    "Merge Two Sorted Feeds",
    C,
    E,
    "left, right",
    "Return the sorted merge of two sorted integer lists, preserving duplicates.",
    "one read pointer per feed",
    lambda a, b: sorted(a + b),
    [([[1, 4], [2, 3]], [1, 2, 3, 4]), ([[1, 1], [1]], [1, 1, 1])],
    [[[], []], [[2], []], [[-3, 0], [-2, 5]]],
)
P(
    "deduplicate_sorted",
    "Compact Sorted Readings",
    C,
    E,
    "values",
    "Return a sorted list containing each distinct input integer once. Input is already sorted.",
    "a read pointer and the last written value",
    lambda a: sorted(set(a)),
    [([[1, 1, 2, 3, 3]], [1, 2, 3]), ([[]], [])],
    [[[0]], [[4, 4, 4]], [[-2, -2, 0, 5]]],
)
P(
    "near_palindrome",
    "One-Deletion Mirror Check",
    C,
    E,
    "text",
    "Return whether a string can become a palindrome by deleting at most one character. Empty text is valid.",
    "branching only at the first mismatched pair",
    lambda s: s == s[::-1]
    or any(s[:i] + s[i + 1 :] == (s[:i] + s[i + 1 :])[::-1] for i in range(len(s))),
    [(["abca"], True), (["abc"], False)],
    [[""], ["a"], ["racecar"]],
)
P(
    "subsequence_check",
    "Ordered Signal Match",
    C,
    E,
    "pattern, text",
    "Return whether pattern is a subsequence of text; matched characters need not be adjacent.",
    "advancing the pattern pointer on a match",
    lambda p, s: subsequence(p, s),
    [(["ace", "abcde"], True), (["aec", "abcde"], False)],
    [["", "abc"], ["a", ""], ["aaa", "aaaa"]],
)
P(
    "sorted_squares",
    "Sorted Squared Readings",
    C,
    E,
    "values",
    "Return the squares of a sorted integer list in ascending order. Aim for linear time.",
    "comparing absolute values at the two ends",
    lambda a: sorted(x * x for x in a),
    [([[-4, -1, 0, 3]], [0, 1, 9, 16]), ([[-2]], [4])],
    [[[]], [[0, 0]], [[1, 2, 3]]],
)
P(
    "reverse_vowels",
    "Reverse Only Vowel Positions",
    C,
    E,
    "text",
    "Reverse the vowels aeiou (including uppercase) while leaving every non-vowel in place and preserving vowel case.",
    "two pointers that skip consonants",
    lambda s: reverse_vowels(s),
    [(["hello"], "holle"), (["aE"], "Ea")],
    [[""], ["rhythm"], ["Interview"]],
)


def subsequence(p, s):
    it = iter(s)
    return all(any(x == c for x in it) for c in p)


def reverse_vowels(s):
    vowels = [c for c in s if c.lower() in "aeiou"]
    return "".join(vowels.pop() if c.lower() in "aeiou" else c for c in s)


# 61-70: sliding window.
C = "Sliding Window"
P(
    "unique_window",
    "Longest Nonrepeating Signal",
    C,
    M,
    "text",
    "Return the maximum length of a substring containing no repeated characters.",
    "the last position of each character",
    lambda s: max([len(x) for x in substrings(s) if len(set(x)) == len(x)] + [0]),
    [(["abcabcbb"], 3), (["bbbbb"], 1)],
    [[""], ["a"], ["abba"]],
)
P(
    "fixed_window_sum",
    "Best Fixed-Length Segment",
    C,
    E,
    "values, k",
    "Return the largest sum of any contiguous segment of length k, or None if k<=0 or k exceeds the list length.",
    "subtracting the outgoing value and adding the incoming value",
    lambda a, k: max(map(sum, windows(a, k)), default=None),
    [([[2, 1, 5, 1, 3], 3], 9), ([[-5, -2, -3], 2], -5)],
    [[[], 1], [[4], 1], [[1, 2], 0]],
)
P(
    "positive_target_window",
    "Shortest Sufficient Shipment",
    C,
    M,
    "values, target",
    "For positive integers and a positive target, return the shortest nonempty subarray length with sum at least target, or 0 if impossible.",
    "shrinking a sufficient window",
    lambda a, t: (
        min([len(x) for x in substrings(a) if sum(x) >= t] + [len(a) + 1])
        if any(sum(x) >= t for x in substrings(a))
        else 0
    ),
    [([[2, 3, 1, 2, 4, 3], 7], 2), ([[1, 1], 5], 0)],
    [[[], 1], [[8], 5], [[1, 2, 3], 6]],
)
P(
    "k_distinct_window",
    "Longest Limited-Alphabet Segment",
    C,
    M,
    "text, k",
    "Return the longest substring length containing at most k distinct characters. k is nonnegative.",
    "character counts and the number of active distinct characters",
    lambda s, k: max([len(x) for x in substrings(s) if len(set(x)) <= k] + [0]),
    [(["eceba", 2], 3), (["aa", 1], 2)],
    [["", 2], ["abc", 0], ["abaccc", 2]],
)
P(
    "uniform_replacements",
    "Longest Uniform Run after Edits",
    C,
    M,
    "text, k",
    "Return the longest substring that can become one repeated character after at most k character replacements. k is nonnegative.",
    "window length minus its most frequent character count",
    lambda s, k: max(
        [len(x) for x in substrings(s) if len(x) - max(Counter(x).values()) <= k] + [0]
    ),
    [(["AABABBA", 1], 4), (["ABAB", 2], 4)],
    [["", 0], ["ABC", 0], ["AAAA", 1]],
)
P(
    "permutation_window",
    "Contains a Scrambled Token",
    C,
    M,
    "pattern, text",
    "Return whether any substring of text is a permutation of pattern. Empty pattern returns True.",
    "matching two frequency inventories",
    lambda p, s: not p or any(Counter(w) == Counter(p) for w in windows(s, len(p))),
    [(["ab", "eidbaooo"], True), (["ab", "eidboaoo"], False)],
    [["", "x"], ["abc", "ab"], ["aa", "baac"]],
)
P(
    "anagram_positions",
    "Find Scrambled Token Starts",
    C,
    M,
    "text, pattern",
    "Return ascending start indices of substrings that are anagrams of pattern. Empty pattern returns [].",
    "updating a fixed-length frequency window",
    lambda s, p: [
        i for i, w in enumerate(windows(s, len(p))) if Counter(w) == Counter(p)
    ],
    [(["cbaebabacd", "abc"], [0, 6]), (["abab", "ab"], [0, 1, 2])],
    [["", "a"], ["abc", ""], ["aaaa", "aa"]],
)
P(
    "vowel_window",
    "Most Vowels in a Text Window",
    C,
    E,
    "text, k",
    "Return the largest number of lowercase vowels in any length-k substring. Return 0 for invalid k. Text is lowercase ASCII.",
    "a rolling vowel count",
    lambda s, k: max([sum(c in "aeiou" for c in w) for w in windows(s, k)] + [0]),
    [(["abciiidef", 3], 3), (["rhythm", 2], 0)],
    [["", 1], ["ae", 3], ["a", 1]],
)
P(
    "minimum_cover",
    "Smallest Covering Text Window",
    C,
    H,
    "text, required",
    "Return the shortest substring containing every character of required with multiplicity. Break ties by earliest start. Return empty string if required is empty or no cover exists.",
    "required counts and the number of satisfied character types",
    lambda s, t: (
        min(
            [w for w in substrings(s) if not (Counter(t) - Counter(w))],
            key=len,
            default="",
        )
        if t
        else ""
    ),
    [(["ADOBECODEBANC", "ABC"], "BANC"), (["a", "aa"], "")],
    [["", "a"], ["aa", "aa"], ["abc", ""]],
)
P(
    "flip_zeros",
    "Longest Binary Run with Repairs",
    C,
    M,
    "values, k",
    "For a list of zeros and ones, return the longest contiguous run made all ones by flipping at most k zeros. k is nonnegative.",
    "the number of zeros inside the current window",
    lambda a, k: max([len(w) for w in substrings(a) if w.count(0) <= k] + [0]),
    [([[1, 1, 0, 0, 1, 1, 1], 1], 4), ([[0, 0, 0], 2], 2)],
    [[[], 0], [[1, 1], 0], [[0, 1, 0], 5]],
)

# 71-80: stacks and queues.
C = "Stacks & Queues"
P(
    "postfix_math",
    "Evaluate a Postfix Calculator",
    C,
    M,
    "tokens",
    "Evaluate valid reverse-Polish integer tokens using + - * /. Division truncates toward zero; divisors are nonzero. At least one token is supplied.",
    "popping the right operand before the left operand",
    rpn,
    [([["2", "3", "+", "4", "*"]], 20), ([["7", "-3", "/"]], -2)],
    [[["5"]], [["1", "2", "-"]], [["3", "4", "+", "2", "/"]]],
)
P(
    "warmer_days",
    "Wait for a Warmer Reading",
    C,
    M,
    "temperatures",
    "For each reading return the number of later positions until a strictly warmer reading, or 0 if none.",
    "a decreasing stack of unresolved indices",
    daily_warmer,
    [([[30, 40, 35, 50]], [1, 2, 1, 0]), ([[5, 5]], [0, 0])],
    [[[]], [[1]], [[5, 4, 3]]],
)
P(
    "circular_greater",
    "Next Larger Circular Reading",
    C,
    M,
    "values",
    "For every position return the next strictly larger value when moving right circularly at most n-1 steps, or -1.",
    "scanning a circular sequence twice with a monotonic stack",
    lambda a: [
        next(
            (a[(i + j) % len(a)] for j in range(1, len(a)) if a[(i + j) % len(a)] > v),
            -1,
        )
        for i, v in enumerate(a)
    ],
    [([[1, 2, 1]], [2, -1, 2]), ([[3, 3]], [-1, -1])],
    [[[]], [[7]], [[3, 2, 1]]],
)
P(
    "histogram_area",
    "Largest Warehouse Rectangle",
    C,
    H,
    "heights",
    "Return the largest rectangle area under nonnegative unit-width histogram bars. Empty input returns 0.",
    "increasing heights and each bar's first smaller neighbors",
    lambda a: max(
        [min(a[i:j]) * (j - i) for i in range(len(a)) for j in range(i + 1, len(a) + 1)]
        + [0]
    ),
    [([[2, 1, 5, 6, 2, 3]], 10), ([[2, 4]], 4)],
    [[[]], [[0]], [[3, 3, 3]]],
)
P(
    "minimum_stack",
    "Stack with Minimum Queries",
    C,
    M,
    "operations",
    'Operations are ["push", value], ["pop"], ["top"], or ["min"]. Return one result per operation: None for push, popped value for pop, and None for empty queries.',
    "a parallel stack of prefix minima",
    lambda ops: stack_ops(ops),
    [
        (
            [[["push", 3], ["push", 1], ["min"], ["pop"], ["min"]]],
            [None, None, 1, 1, 3],
        ),
        ([[["top"], ["pop"]]], [None, None]),
    ],
    [[[]], [[["push", -2], ["top"]]], [[["push", 2], ["push", 2], ["pop"], ["min"]]]],
)
P(
    "queue_operations",
    "FIFO Queue from Stack Operations",
    C,
    E,
    "operations",
    'Process ["enqueue", value], ["dequeue"], and ["peek"]. Return None for enqueue and for empty dequeue/peek; otherwise return the requested integer. Implement using two stacks.',
    "transferring elements only when the output stack is empty",
    lambda ops: queue_ops(ops),
    [
        ([[["enqueue", 4], ["enqueue", 7], ["dequeue"], ["peek"]]], [None, None, 4, 7]),
        ([[["dequeue"]]], [None]),
    ],
    [
        [[]],
        [[["enqueue", 0], ["dequeue"], ["peek"]]],
        [[["enqueue", 2], ["enqueue", 3], ["dequeue"], ["dequeue"]]],
    ],
)
P(
    "decode_nested",
    "Expand Nested Repetition Tokens",
    C,
    M,
    "encoded",
    "Decode strings using positive counts followed by bracketed text, such as 2[ab]. Brackets are balanced, letters are ASCII, and expanded output has at most 1000 characters.",
    "saving the previous text and repetition count at each opening bracket",
    decode,
    [(["2[a3[b]]"], "abbbabbb"), (["3[xy]z"], "xyxyxyz")],
    [[""], ["abc"], ["10[a]"]],
)
P(
    "moving_asteroids",
    "Resolve Directional Collisions",
    C,
    M,
    "values",
    "Nonzero integers describe objects moving right (positive) or left (negative). Smaller absolute size disappears in a head-on collision; equal sizes both disappear. Return survivors in original order.",
    "only a positive stack top and a negative incoming object can collide",
    collisions,
    [([[5, 10, -5]], [5, 10]), ([[8, -8]], [])],
    [[[]], [[-2, -1, 1, 2]], [[10, 2, -5]]],
)
P(
    "canonical_path",
    "Normalize an Absolute Folder Path",
    C,
    M,
    "path",
    "Normalize an absolute Unix path: ignore empty segments and dot; double-dot moves to the parent without going above root. Other names are literal.",
    "a stack of surviving directory names",
    lambda s: canonical(s),
    [(["/a/./b/../../c/"], "/c"), (["/../"], "/")],
    [["/"], ["/home//user/"], ["/.../a/.."]],
)
P(
    "remove_digits",
    "Smallest Number after Digit Removal",
    C,
    M,
    "digits, k",
    'Remove exactly k digits from a nonempty decimal string to minimize the numeric value. k is between 0 and the string length. Strip leading zeros; return "0" for no digits.',
    "a monotonic digit stack and a remaining removal budget",
    lambda s, k: min(
        (int("".join(t) or "0") for t in combinations(s, len(s) - k)), default=0
    ).__str__(),
    [(["1432219", 3], "1219"), (["10200", 1], "200")],
    [["10", 2], ["0", 0], ["111", 1]],
)


def stack_ops(ops):
    a = []
    out = []
    for op in ops:
        if op[0] == "push":
            a.append(op[1])
            out.append(None)
        elif op[0] == "pop":
            out.append(a.pop() if a else None)
        elif op[0] == "top":
            out.append(a[-1] if a else None)
        else:
            out.append(min(a) if a else None)
    return out


def queue_ops(ops):
    q = deque()
    out = []
    for op in ops:
        if op[0] == "enqueue":
            q.append(op[1])
            out.append(None)
        elif op[0] == "dequeue":
            out.append(q.popleft() if q else None)
        else:
            out.append(q[0] if q else None)
    return out


def canonical(s):
    stack = []
    for p in s.split("/"):
        if p == "..":
            if stack:
                stack.pop()
        elif p and p != ".":
            stack.append(p)
    return "/" + "/".join(stack)


# 81-90: binary search.
C = "Binary Search"
P(
    "insert_position",
    "Locate a Sorted Insertion Point",
    C,
    E,
    "values, target",
    "Return the first position at which target could be inserted in a sorted integer list while preserving order.",
    "a half-open search interval and lower-bound condition",
    bisect_left,
    [([[1, 3, 5], 4], 2), ([[1, 1, 3], 1], 0)],
    [[[], 2], [[4], 8], [[2, 4], 0]],
)
P(
    "equal_range",
    "Find the Full Matching Range",
    C,
    M,
    "values, target",
    "Return [first,last] indices of target in a sorted list, or [-1,-1] if absent. Aim for logarithmic time.",
    "separate lower and upper bounds",
    lambda a, t: [bisect_left(a, t), bisect_right(a, t) - 1] if t in a else [-1, -1],
    [([[1, 2, 2, 2, 4], 2], [1, 3]), ([[1, 3], 2], [-1, -1])],
    [[[], 0], [[2], 2], [[2, 2], 2]],
)
P(
    "rotated_lookup",
    "Search a Rotated Sorted Feed",
    C,
    M,
    "values, target",
    "The distinct ascending values were rotated any number of places. Return target's index or -1.",
    "identifying the sorted half at each step",
    lambda a, t: a.index(t) if t in a else -1,
    [([[4, 5, 6, 1, 2], 1], 3), ([[2, 3, 1], 9], -1)],
    [[[], 1], [[1], 1], [[1, 2, 3], 3]],
)
P(
    "rotated_minimum",
    "Smallest Value in a Rotated Feed",
    C,
    M,
    "values",
    "Return the minimum in a rotated strictly increasing integer list, or None for an empty list. Aim for logarithmic time.",
    "comparing the middle element to the right boundary",
    lambda a: min(a, default=None),
    [([[4, 5, 1, 2, 3]], 1), ([[1, 2, 3]], 1)],
    [[[]], [[8]], [[2, 1]]],
)
P(
    "integer_square_root",
    "Integer Square Root without Floats",
    C,
    E,
    "number",
    "For a nonnegative integer up to 10**12, return floor(sqrt(number)) without floating-point arithmetic.",
    "comparing a midpoint square with the target",
    isqrt,
    [([8], 2), ([16], 4)],
    [[0], [1], [10**12]],
)
P(
    "processing_rate",
    "Minimum Batch Processing Speed",
    C,
    M,
    "piles, hours",
    "Each hour processes up to speed items from one pile. Return the smallest positive speed to finish positive piles within hours, or -1 if hours is less than the number of piles. Empty piles require speed 0.",
    "binary search over a monotone feasibility condition",
    lambda a, h: (
        next(
            (
                k
                for k in range(1, max(a, default=0) + 1)
                if sum((v + k - 1) // k for v in a) <= h
            ),
            -1,
        )
        if a
        else 0
    ),
    [([[3, 6, 7, 11], 8], 4), ([[4, 5], 1], -1)],
    [[[], 0], [[5], 5], [[2, 2], 2]],
)
P(
    "shipping_capacity",
    "Smallest Ordered Shipping Capacity",
    C,
    M,
    "weights, days",
    "Ship positive weights in their given order using at most days positive days. Return the smallest capacity. Empty weights return 0.",
    "a greedy feasibility scan inside a capacity search",
    lambda a, d: next(
        (c for c in range(max(a, default=0), sum(a) + 1) if shipping_days(a, c) <= d), 0
    ),
    [([[1, 2, 3, 4, 5], 2], 9), ([[3, 2, 2, 4, 1, 4], 3], 6)],
    [[[], 1], [[7], 1], [[1, 1, 1], 3]],
)
P(
    "matrix_lookup",
    "Search a Row-Major Sorted Matrix",
    C,
    E,
    "matrix, target",
    "Rows are sorted, and every row starts above the previous row's last value. Return whether target occurs. Matrix is rectangular and may be empty.",
    "mapping a flat binary-search index to row and column",
    lambda a, t: any(t in r for r in a),
    [([[[1, 3], [5, 8]], 5], True), ([[[1, 3], [5, 8]], 4], False)],
    [[[], 0], [[[1]], 1], [[[]], 2]],
)
P(
    "median_sorted_feeds",
    "Median of Two Sorted Feeds",
    C,
    H,
    "left, right",
    "Return the numeric median of two sorted integer lists, or None if both are empty. Aim for logarithmic time in the shorter list length.",
    "partitioning both feeds around the median rank",
    lambda a, b: __import__("statistics").median(a + b) if a or b else None,
    [([[1, 3], [2]], 2), ([[1, 2], [3, 4]], 2.5)],
    [[[], []], [[], [4]], [[-2, 0], [2, 4]]],
)
P(
    "first_failure",
    "Locate the First Failed Build",
    C,
    E,
    "failed",
    "A boolean list contains zero or more False values followed by zero or more True values. Return the first True index or -1.",
    "the first true predicate boundary",
    lambda a: next((i for i, v in enumerate(a) if v), -1),
    [([[False, False, True, True]], 2), ([[False]], -1)],
    [[[]], [[True]], [[False, False]]],
)


def shipping_days(a, c):
    if not a:
        return 0
    days = 1
    load = 0
    for w in a:
        if load + w > c:
            days += 1
            load = 0
        load += w
    return days


# 91-100: linked-list patterns, serialized as integer arrays at the API boundary.
C = "Linked Lists"
P(
    "reverse_chain",
    "Reverse a Linked Chain",
    C,
    E,
    "values",
    "Return the reversed linked-list values. Input/output lists serialize a singly linked chain; use the supplied node helpers to practice pointer reversal.",
    "previous, current, and saved next links",
    lambda a: a[::-1],
    [([[1, 2, 3]], [3, 2, 1]), ([[]], [])],
    [[[7]], [[1, 1]], [[0, -1, 2]]],
)
P(
    "middle_chain",
    "Find the Middle Chain Value",
    C,
    E,
    "values",
    "Return the middle value of a singly linked chain; for even length choose the second middle. Empty input returns None.",
    "slow and fast pointers",
    lambda a: a[len(a) // 2] if a else None,
    [([[1, 2, 3, 4]], 3), ([[1, 2, 3]], 2)],
    [[[]], [[9]], [[4, 5]]],
)
P(
    "remove_from_end",
    "Remove a Chain Node from the End",
    C,
    M,
    "values, n",
    "Remove the nth node from the end of a serialized chain and return its remaining values. n is positive; if n exceeds length, return the chain unchanged.",
    "a gap of n nodes between two pointers",
    lambda a, n: a[: len(a) - n] + a[len(a) - n + 1 :] if 1 <= n <= len(a) else a[:],
    [([[1, 2, 3, 4], 2], [1, 2, 4]), ([[1], 1], [])],
    [[[], 1], [[1, 2], 3], [[1, 2], 2]],
)
P(
    "swap_chain_pairs",
    "Swap Adjacent Chain Nodes",
    C,
    M,
    "values",
    "Swap every adjacent pair of nodes in a serialized linked list. Leave an unpaired final node unchanged.",
    "rewiring a pair through a dummy predecessor",
    lambda a: sum([a[i : i + 2][::-1] for i in range(0, len(a), 2)], []),
    [([[1, 2, 3, 4]], [2, 1, 4, 3]), ([[1, 2, 3]], [2, 1, 3])],
    [[[]], [[8]], [[0, 0, 1, 1]]],
)
P(
    "fold_chain",
    "Fold the Ends of a Linked Chain",
    C,
    M,
    "values",
    "Reorder a serialized chain as first, last, second, second-last, and so on. Return its values.",
    "splitting the chain, reversing its second half, then weaving",
    lambda a: fold(a),
    [([[1, 2, 3, 4, 5]], [1, 5, 2, 4, 3]), ([[1, 2, 3, 4]], [1, 4, 2, 3])],
    [[[]], [[9]], [[1, 2]]],
)
P(
    "reverse_chain_groups",
    "Reverse Complete Chain Groups",
    C,
    H,
    "values, k",
    "Reverse each complete group of k nodes in a serialized chain. Leave an incomplete last group unchanged. k is positive.",
    "checking a complete group before rewiring it",
    lambda a, k: sum(
        [
            a[i : i + k][::-1] if i + k <= len(a) else a[i : i + k]
            for i in range(0, len(a), k)
        ],
        [],
    ),
    [([[1, 2, 3, 4, 5], 2], [2, 1, 4, 3, 5]), ([[1, 2, 3], 4], [1, 2, 3])],
    [[[], 2], [[1], 1], [[1, 2, 3, 4, 5, 6], 3]],
)
P(
    "add_digit_chains",
    "Add Reverse-Order Digit Chains",
    C,
    M,
    "left, right",
    "Each list stores nonnegative integer digits least-significant first; [] means zero. Return their sum in the same format, with no redundant most-significant zeros. Zero is [0].",
    "carrying one digit at a time through both chains",
    lambda a, b: digit_chain(
        sum(v * 10**i for i, v in enumerate(a))
        + sum(v * 10**i for i, v in enumerate(b))
    ),
    [([[2, 4, 3], [5, 6, 4]], [7, 0, 8]), ([[9, 9], [1]], [0, 0, 1])],
    [[[], []], [[0], [0]], [[1], []]],
)
P(
    "unique_chain_nodes",
    "Keep Only Unrepeated Chain Values",
    C,
    M,
    "values",
    "A linked chain is sorted. Remove every value that occurs more than once, leaving only values that originally occurred exactly once.",
    "detecting a duplicate run before linking it to the output",
    lambda a: [v for v in a if a.count(v) == 1],
    [([[1, 2, 2, 3, 4, 4]], [1, 3]), ([[1, 1]], [])],
    [[[]], [[2]], [[-1, -1, 0, 2]]],
)
P(
    "partition_chain",
    "Stable Chain Partition",
    C,
    M,
    "values, pivot",
    "Return values less than pivot followed by values greater than or equal to pivot. Preserve the original order inside both groups.",
    "two chains joined after a stable scan",
    lambda a, p: [v for v in a if v < p] + [v for v in a if v >= p],
    [([[1, 4, 3, 2, 5, 2], 3], [1, 2, 2, 4, 3, 5]), ([[3, 1], 2], [1, 3])],
    [[[], 0], [[4], 4], [[-1, 0, -2], 0]],
)
P(
    "palindrome_chain",
    "Check a Mirrored Linked Chain",
    C,
    E,
    "values",
    "Return whether the values in a singly linked chain read the same forward and backward. Empty input is a palindrome. Aim for constant auxiliary space.",
    "finding the midpoint and reversing only one half",
    lambda a: a == a[::-1],
    [([[1, 2, 2, 1]], True), ([[1, 2]], False)],
    [[[]], [[5]], [[1, 2, 1]]],
)


def fold(a):
    out = []
    i = 0
    j = len(a) - 1
    while i <= j:
        out.append(a[i])
        if i != j:
            out.append(a[j])
        i += 1
        j -= 1
    return out


def digit_chain(n):
    return list(map(int, str(n)[::-1]))


# 101-120: binary trees and BSTs. Level order uses compact BFS with null gaps.
C = "Trees & BSTs"
P(
    "tree_height",
    "Height of a Binary Tree",
    C,
    E,
    "level",
    "Return maximum root-to-leaf depth in nodes. [] is an empty tree with depth 0. Input uses compact breadth-first serialization with None for missing children.",
    "combining the heights of both children",
    lambda a: tree_metric(a, "height"),
    [([[3, 9, 20, None, None, 15, 7]], 3), ([[]], 0)],
    [[[1]], [[1, None, 2, None, 3]], [[1, 2, 3]]],
)
P(
    "tree_min_depth",
    "Nearest Leaf Depth",
    C,
    E,
    "level",
    "Return the minimum root-to-leaf depth in nodes. Only actual leaves count; empty input returns 0.",
    "distinguishing a missing child from a leaf",
    lambda a: tree_metric(a, "min_depth"),
    [([[1, None, 2]], 2), ([[1, 2, 3, 4]], 2)],
    [[[]], [[8]], [[1, 2, None, 3]]],
)
P(
    "tree_inorder",
    "Inorder Tree Visit",
    C,
    E,
    "level",
    "Return node values in left-root-right order for a compact level-order binary tree.",
    "an explicit traversal stack or a recursive left-root-right visit",
    lambda a: traversal(a, "in"),
    [([[1, None, 2, 3]], [1, 3, 2]), ([[2, 1, 3]], [1, 2, 3])],
    [[[]], [[7]], [[1, 2, None, 3]]],
)
P(
    "tree_preorder",
    "Preorder Tree Visit",
    C,
    E,
    "level",
    "Return node values in root-left-right order for a compact level-order binary tree.",
    "processing a parent before either child",
    lambda a: traversal(a, "pre"),
    [([[1, None, 2, 3]], [1, 2, 3]), ([[2, 1, 3]], [2, 1, 3])],
    [[[]], [[7]], [[1, 2, None, 3]]],
)
P(
    "tree_postorder",
    "Postorder Tree Visit",
    C,
    E,
    "level",
    "Return node values in left-right-root order for a compact level-order binary tree.",
    "deferring each parent until its subtrees are processed",
    lambda a: traversal(a, "post"),
    [([[1, None, 2, 3]], [3, 2, 1]), ([[2, 1, 3]], [1, 3, 2])],
    [[[]], [[7]], [[1, 2, None, 3]]],
)
P(
    "tree_layers",
    "Group Tree Values by Depth",
    C,
    M,
    "level",
    "Return one list of node values per depth, visiting each level from left to right. Empty tree returns [].",
    "a queue with a boundary for the current layer",
    levels,
    [([[3, 9, 20, None, None, 15, 7]], [[3], [9, 20], [15, 7]]), ([[1]], [[1]])],
    [[[]], [[1, None, 2]], [[1, 2, 3, 4, 5]]],
)
P(
    "zigzag_layers",
    "Alternate Tree Layer Direction",
    C,
    M,
    "level",
    "Return level-order values but reverse every odd-numbered level; the root is level zero.",
    "the parity of the current tree level",
    lambda a: [r[::-1] if i % 2 else r for i, r in enumerate(levels(a))],
    [([[1, 2, 3, 4, 5]], [[1], [3, 2], [4, 5]]), ([[]], [])],
    [[[8]], [[1, None, 2, None, 3]], [[1, 2, 3]]],
)
P(
    "right_tree_view",
    "Tree Silhouette from the Right",
    C,
    M,
    "level",
    "Return the rightmost existing node value at each tree depth.",
    "the last node visited in each breadth-first layer",
    lambda a: [r[-1] for r in levels(a)],
    [([[1, 2, 3, None, 5, None, 4]], [1, 3, 4]), ([[1, 2]], [1, 2])],
    [[[]], [[9]], [[1, None, 2, 3]]],
)
P(
    "tree_diameter",
    "Longest Path through a Tree",
    C,
    M,
    "level",
    "Return the maximum number of edges in a path between any two tree nodes. The path need not pass through the root. Empty tree returns 0.",
    "child heights and a best path seen anywhere",
    lambda a: tree_metric(a, "diameter"),
    [([[1, 2, 3, 4, 5]], 3), ([[1]], 0)],
    [[[]], [[1, None, 2, None, 3]], [[1, 2, 3]]],
)
P(
    "height_balance",
    "Detect Height Imbalance",
    C,
    E,
    "level",
    "Return whether the two subtree heights differ by at most one at every node. Empty tree is balanced.",
    "returning a height together with an imbalance signal",
    lambda a: bool(tree_metric(a, "balanced")),
    [([[3, 9, 20, None, None, 15, 7]], True), ([[1, 2, None, 3]], False)],
    [[[]], [[4]], [[1, 2, 3]]],
)
P(
    "mirror_tree",
    "Mirror a Binary Tree",
    C,
    E,
    "level",
    "Swap every node's left and right subtrees and return compact level-order values with trailing None entries removed.",
    "swapping child references at every node",
    invert,
    [([[4, 2, 7, 1, 3, 6, 9]], [4, 7, 2, 9, 6, 3, 1]), ([[1, 2]], [1, None, 2])],
    [[[]], [[8]], [[1, None, 2, 3]]],
)
P(
    "tree_symmetry",
    "Check Tree Mirror Symmetry",
    C,
    E,
    "level",
    "Return whether the left and right subtrees mirror each other in both structure and values. Empty tree is symmetric.",
    "comparing opposite child pairs",
    lambda a: symmetric(tree(a)),
    [([[1, 2, 2, 3, 4, 4, 3]], True), ([[1, 2, 2, None, 3, None, 3]], False)],
    [[[]], [[1]], [[1, 2, 3]]],
)
P(
    "validate_search_tree",
    "Validate Strict BST Ordering",
    C,
    M,
    "level",
    "Return whether every left descendant is strictly smaller and every right descendant strictly larger than its ancestor. Duplicate keys are invalid.",
    "propagating lower and upper bounds",
    lambda a: all(x < y for x, y in zip(traversal(a, "in"), traversal(a, "in")[1:])),
    [([[2, 1, 3]], True), ([[5, 1, 4, None, None, 3, 6]], False)],
    [[[]], [[1, 1]], [[0, -1, 1]]],
)
P(
    "bst_rank",
    "Find a BST Key by Rank",
    C,
    M,
    "level, k",
    "For a valid BST with distinct keys, return its kth smallest key (one-based), or None for an out-of-range k.",
    "inorder traversal counts",
    lambda a, k: (
        traversal(a, "in")[k - 1] if 1 <= k <= len(traversal(a, "in")) else None
    ),
    [([[3, 1, 4, None, 2], 1], 1), ([[2, 1, 3], 3], 3)],
    [[[], 1], [[5], 2], [[5], 0]],
)
P(
    "bst_common_ancestor",
    "Shared Ancestor in a Search Tree",
    C,
    M,
    "level, first, second",
    "For a valid BST with distinct keys, return the lowest common ancestor value of two keys known to be present. A key is its own ancestor.",
    "finding where the two key searches diverge",
    bst_lca,
    [
        ([[6, 2, 8, 0, 4, 7, 9, None, None, 3, 5], 2, 8], 6),
        ([[6, 2, 8, 0, 4], 2, 4], 2),
    ],
    [[[1], 1, 1], [[2, 1, 3], 1, 3], [[3, 2, None, 1], 1, 2]],
)
P(
    "root_leaf_target",
    "Root-to-Leaf Target Sum",
    C,
    E,
    "level, target",
    "Return whether any full root-to-leaf path has the requested sum. Empty tree has no path. Negative node values are allowed.",
    "passing the remaining required sum to each child",
    path_sum,
    [([[1, 2, 3], 3], True), ([[1, 2], 1], False)],
    [[[], 0], [[0], 0], [[1, -2, -3], -2]],
)
P(
    "left_leaf_total",
    "Sum Only Left Leaves",
    C,
    E,
    "level",
    "Return the sum of values of leaf nodes that are left children. The root alone is not a left leaf.",
    "carrying whether the current node is a left child",
    lambda a: left_leaves(tree(a)),
    [([[3, 9, 20, None, None, 15, 7]], 24), ([[1]], 0)],
    [[[]], [[1, 2, 3]], [[1, None, 2, 3]]],
)
P(
    "visible_good_nodes",
    "Count Unblocked Tree Nodes",
    C,
    M,
    "level",
    "Count nodes whose value is at least every value on the path from the root to that node. Include the root of a nonempty tree.",
    "the maximum value on the current root path",
    lambda a: tree_metric(a, "good"),
    [([[3, 1, 4, 3, None, 1, 5]], 4), ([[1, 1, 1]], 3)],
    [[[]], [[-2]], [[5, 4, 3]]],
)
P(
    "root_leaf_routes",
    "Enumerate Root-to-Leaf Routes",
    C,
    M,
    "level",
    "Return all root-to-leaf paths as lists of values, in left-subtree-before-right-subtree order. Empty tree returns [].",
    "backtracking a path buffer at child boundaries",
    root_paths,
    [([[1, 2, 3, None, 5]], [[1, 2, 5], [1, 3]]), ([[7]], [[7]])],
    [[[]], [[1, None, 2]], [[1, 2, 3, 4]]],
)
P(
    "maximum_tree_path",
    "Maximum Weighted Tree Path",
    C,
    H,
    "level",
    "Return the largest sum of a nonempty simple path in the tree, possibly starting and ending anywhere. Empty tree returns 0.",
    "separating the best downward gain from a path joining two children",
    lambda a: max_tree_path(tree(a)),
    [([[-10, 9, 20, None, None, 15, 7]], 42), ([[-3]], -3)],
    [[[]], [[1, 2, 3]], [[-2, -1]]],
)


def symmetric(root):
    def same(a, b):
        return (
            a == b
            if not a or not b
            else a[0] == b[0] and same(a[1], b[2]) and same(a[2], b[1])
        )

    return not root or same(root[1], root[2])


def left_leaves(n, left=False):
    if not n:
        return 0
    if not n[1] and not n[2]:
        return n[0] if left else 0
    return left_leaves(n[1], True) + left_leaves(n[2], False)


def max_tree_path(root):
    if not root:
        return 0
    best = float("-inf")

    def visit(n):
        nonlocal best
        if not n:
            return 0
        a = max(0, visit(n[1]))
        b = max(0, visit(n[2]))
        best = max(best, n[0] + a + b)
        return n[0] + max(a, b)

    visit(root)
    return best


# 121-140: graphs and grid traversal.
C = "Graphs"
P(
    "network_components",
    "Count Disconnected Network Groups",
    C,
    M,
    "n, edges",
    "Vertices are 0..n-1. Undirected edges are distinct endpoint pairs without self-loops. Return the number of connected components, including isolated vertices.",
    "a visited set and one traversal per unvisited vertex",
    lambda n, e: len(components(n, e)),
    [([5, [[0, 1], [1, 2], [3, 4]]], 2), ([3, []], 3)],
    [[0, []], [1, []], [3, [[0, 1], [1, 2], [0, 2]]]],
)
P(
    "network_reachable",
    "Can a Signal Reach Its Destination",
    C,
    E,
    "n, edges, start, end",
    "Return whether end is reachable from start in an undirected graph on 0..n-1. For n=0 return False; otherwise endpoints are valid.",
    "frontier expansion and visited vertices",
    lambda n, e, s, t: bool(n) and bfs(n, e, s)[t] >= 0,
    [([4, [[0, 1], [1, 2]], 0, 2], True), ([4, [[0, 1]], 0, 3], False)],
    [[0, [], 0, 0], [1, [], 0, 0], [3, [[1, 2]], 0, 2]],
)
P(
    "unweighted_distances",
    "Shortest Unweighted Signal Routes",
    C,
    M,
    "n, edges, start",
    "Return distances in edges from start to every vertex of an undirected graph, using -1 for unreachable vertices. n=0 returns [].",
    "a breadth-first queue and distances assigned on first discovery",
    lambda n, e, s: bfs(n, e, s),
    [([4, [[0, 1], [1, 2]], 0], [0, 1, 2, -1]), ([1, [], 0], [0])],
    [[0, [], 0], [3, [], 1], [3, [[0, 1], [0, 2], [1, 2]], 0]],
)
P(
    "two_team_graph",
    "Split a Network into Two Teams",
    C,
    M,
    "n, edges",
    "Return whether an undirected graph can be colored with two colors so every edge connects different colors. Self-loops make the answer False.",
    "alternating colors across every component",
    bipartite,
    [([3, [[0, 1], [1, 2], [2, 0]]], False), ([4, [[0, 1], [2, 3]]], True)],
    [[0, []], [1, [[0, 0]]], [3, []]],
)
P(
    "network_tree",
    "Validate a Network Tree",
    C,
    M,
    "n, edges",
    "Return whether a simple undirected graph is one connected tree. Edges have no duplicate pairs or self-loops. n=0 is not a tree.",
    "connectivity together with the required edge count",
    lambda n, e: n > 0 and len(e) == n - 1 and len(components(n, e)) == 1,
    [([4, [[0, 1], [1, 2], [1, 3]]], True), ([3, [[0, 1], [1, 2], [2, 0]]], False)],
    [[0, []], [1, []], [4, [[0, 1], [2, 3]]]],
)
P(
    "course_feasibility",
    "Can All Training Steps Finish",
    C,
    M,
    "n, edges",
    "Directed edge [a,b] means step a must finish before step b. Return whether all n steps can be completed.",
    "indegree counts and cycle detection",
    acyclic,
    [([3, [[0, 1], [1, 2]]], True), ([2, [[0, 1], [1, 0]]], False)],
    [[0, []], [1, [[0, 0]]], [4, [[0, 2], [1, 2]]]],
)
P(
    "course_order",
    "Smallest Valid Training Order",
    C,
    M,
    "n, edges",
    "Return the lexicographically smallest topological order of vertices 0..n-1 for directed prerequisite edges [a,b]. Return [] if a cycle exists.",
    "a minimum-priority queue of zero-indegree vertices",
    schedule_courses,
    [([4, [[0, 2], [1, 2], [2, 3]]], [0, 1, 2, 3]), ([2, [[0, 1], [1, 0]]], [])],
    [[0, []], [3, []], [3, [[2, 0], [2, 1]]]],
)
P(
    "network_delay",
    "Time for All Devices to Receive a Signal",
    C,
    M,
    "n, edges, start",
    "Directed weighted edges are [from,to,nonnegative_time]. Return the largest shortest distance from start, or -1 if any device is unreachable. n=0 returns 0.",
    "Dijkstra distances and the slowest reachable device",
    lambda n, e, s: delay(n, e, s),
    [([3, [[0, 1, 2], [1, 2, 3], [0, 2, 9]], 0], 5), ([2, [], 0], -1)],
    [[0, [], 0], [1, [], 0], [2, [[0, 1, 0]], 0]],
)
P(
    "weighted_routes",
    "Shortest Weighted Delivery Routes",
    C,
    M,
    "n, edges, start",
    "Return shortest distances from start in a directed graph with nonnegative weighted edges [from,to,cost]. Use -1 for unreachable vertices; n=0 returns [].",
    "relaxing edges from the cheapest unprocessed distance",
    lambda n, e, s: dijkstra(n, e, s) if n else [],
    [([3, [[0, 1, 4], [0, 2, 1], [2, 1, 2]], 0], [0, 3, 1]), ([2, [], 1], [-1, 0])],
    [[0, [], 0], [1, [], 0], [3, [[0, 1, 0], [1, 2, 2]], 0]],
)
P(
    "bounded_flights",
    "Cheapest Route with a Stop Budget",
    C,
    M,
    "n, edges, start, end, stops",
    "For directed nonnegative-cost edges [from,to,cost], return minimum start-to-end cost using at most stops intermediate vertices, or -1. n>=1 and stops>=0.",
    "a fresh distance layer for each permitted edge count",
    lambda n, e, s, t, k: flights(n, e, s, t, k),
    [
        ([3, [[0, 1, 5], [1, 2, 5], [0, 2, 20]], 0, 2, 1], 10),
        ([3, [[0, 1, 5], [1, 2, 5], [0, 2, 20]], 0, 2, 0], 20),
    ],
    [[1, [], 0, 0, 0], [2, [], 0, 1, 2], [3, [[0, 1, 0], [1, 2, 3]], 0, 2, 1]],
)
P(
    "province_groups",
    "Count Regions from a Connection Matrix",
    C,
    M,
    "matrix",
    "A square symmetric 0/1 adjacency matrix represents undirected connections. Return the number of connected vertex groups. Diagonal values do not affect grouping.",
    "traversal over matrix neighbors",
    lambda a: len(
        components(
            len(a),
            [[i, j] for i in range(len(a)) for j in range(i + 1, len(a)) if a[i][j]],
        )
    ),
    [([[[1, 1, 0], [1, 1, 0], [0, 0, 1]]], 2), ([[[1]]], 1)],
    [[[]], [[[1, 0], [0, 1]]], [[[1, 1], [1, 1]]]],
)
P(
    "largest_land_patch",
    "Largest Connected Land Patch",
    C,
    M,
    "grid",
    "Return the largest area of horizontally/vertically connected 1 cells in a rectangular binary grid. Empty or all-water input returns 0.",
    "flood-fill area accumulated once per land cell",
    lambda a: max(map(len, grid_groups(a)), default=0),
    [([[[1, 1, 0], [0, 1, 1]]], 4), ([[[0, 0]]], 0)],
    [[[]], [[[1]]], [[[1, 0], [0, 1]]]],
)
P(
    "land_perimeter",
    "Total Exposed Land Boundary",
    C,
    E,
    "grid",
    "Return the total boundary length of all 1 cells in a rectangular binary grid, counting boundaries beside water or outside the grid.",
    "subtracting shared edges between neighboring land cells",
    lambda a: sum(
        4
        - 2
        * (
            int(i + 1 < len(a) and a[i + 1][j] == 1)
            + int(j + 1 < len(r) and r[j + 1] == 1)
        )
        for i, r in enumerate(a)
        for j, v in enumerate(r)
        if v == 1
    ),
    [([[[1, 1], [1, 1]]], 8), ([[[1, 0, 1]]], 8)],
    [[[]], [[[0]]], [[[1]]]],
)
P(
    "infection_minutes",
    "Minutes to Spread through a Grid",
    C,
    M,
    "grid",
    "Cells are 0 empty, 1 fresh, or 2 infected. Each minute infection spreads in four directions. Return minutes until no fresh cell remains, or -1 if impossible.",
    "multi-source BFS initialized with all infected cells",
    oranges,
    [([[[2, 1, 1], [1, 1, 0], [0, 1, 1]]], 4), ([[[1]]], -1)],
    [[[]], [[[0, 2]]], [[[2, 1, 0, 1]]]],
)
P(
    "flood_fill",
    "Recolor One Connected Region",
    C,
    E,
    "grid, row, column, color",
    "Return a new integer grid with the four-directionally connected region containing (row,column) recolored. Nonempty rectangular grid and a valid start are supplied.",
    "the original color plus a visited frontier",
    lambda a, r, c, v: fill(a, r, c, v),
    [
        ([[[1, 1, 0], [1, 0, 0]], 0, 0, 3], [[3, 3, 0], [3, 0, 0]]),
        ([[[2]], 0, 0, 2], [[2]]),
    ],
    [[[[1]], 0, 0, 7], [[[1, 2], [2, 1]], 1, 1, 9], [[[0, 0]], 0, 1, 1]],
)
P(
    "nearest_zero",
    "Distance to the Nearest Zero Cell",
    C,
    M,
    "grid",
    "For every binary grid cell return the shortest four-directional distance to a zero. If the grid has no zeros, use -1 for every cell.",
    "a BFS starting simultaneously from every zero",
    lambda a: zero_distances(a),
    [([[[0, 1, 1], [1, 1, 0]]], [[0, 1, 1], [1, 1, 0]]), ([[[1, 1]]], [[-1, -1]])],
    [[[]], [[[0]]], [[[1, 1, 0]]]],
)
P(
    "grid_route",
    "Shortest Open Grid Route",
    C,
    M,
    "grid",
    "Move in four directions from top-left to bottom-right through 0 cells; 1 cells block movement. Return the minimum number of edges, or -1 if no route or grid is empty.",
    "BFS distances over walkable coordinates",
    lambda a: grid_route(a),
    [([[[0, 0], [1, 0]]], 2), ([[[1]]], -1)],
    [[[]], [[[0]]], [[[0, 1], [1, 0]]]],
)
P(
    "grid_word",
    "Trace a Word without Reusing Cells",
    C,
    M,
    "board, word",
    "Return whether word can be formed by a four-directional path of characters without reusing a cell. Empty word returns True, even on an empty board.",
    "path-local visited cells restored during backtracking",
    lambda a, w: word_path(a, w),
    [([[["a", "b"], ["c", "d"]], "abd"], True), ([[["a", "b"]], "aba"], False)],
    [[[], ""], [[], "a"], [[["a"]], "a"]],
)
P(
    "enclosed_regions",
    "Capture Enclosed Open Regions",
    C,
    M,
    "board",
    'A rectangular board contains "O" and "X". Return a new board replacing O regions with X unless connected in four directions to a boundary O.',
    "marking boundary-connected open cells before flipping the rest",
    lambda a: capture(a),
    [
        (
            [[["X", "X", "X"], ["X", "O", "X"], ["X", "X", "X"]]],
            [["X", "X", "X"], ["X", "X", "X"], ["X", "X", "X"]],
        ),
        ([[["O"]]], [["O"]]),
    ],
    [[[]], [[["X"]]], [[["O", "X"], ["O", "O"]]]],
)
P(
    "minimum_network",
    "Cheapest Spanning Network",
    C,
    H,
    "n, edges",
    "Undirected edges [a,b,cost] have nonnegative cost. Return the minimum cost connecting all n vertices, or -1 if disconnected. n=0 or 1 costs 0.",
    "sorting edges and joining distinct components with union-find",
    mst,
    [([3, [[0, 1, 4], [1, 2, 2], [0, 2, 3]]], 5), ([3, [[0, 1, 1]]], -1)],
    [[0, []], [1, []], [2, [[0, 1, 0]]]],
)


def delay(n, e, s):
    if not n:
        return 0
    d = dijkstra(n, e, s)
    return -1 if -1 in d else max(d)


def flights(n, e, s, t, k):
    d = [float("inf")] * n
    d[s] = 0
    for _ in range(k + 1):
        nxt = d[:]
        for a, b, w in e:
            nxt[b] = min(nxt[b], d[a] + w)
        d = nxt
    return -1 if d[t] == float("inf") else d[t]


def fill(a, r, c, color):
    b = [row[:] for row in a]
    old = b[r][c]
    if old == color:
        return b
    q = [(r, c)]
    b[r][c] = color
    while q:
        x, y = q.pop()
        for u, v in [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]:
            if 0 <= u < len(b) and 0 <= v < len(b[0]) and b[u][v] == old:
                b[u][v] = color
                q.append((u, v))
    return b


def zero_distances(a):
    zeros = [(i, j) for i, r in enumerate(a) for j, v in enumerate(r) if v == 0]
    return [
        [
            min((abs(i - x) + abs(j - y) for x, y in zeros), default=-1)
            for j in range(len(r))
        ]
        for i, r in enumerate(a)
    ]


def grid_route(a):
    if not a or not a[0] or a[0][0] or a[-1][-1]:
        return -1
    q = deque([(0, 0, 0)])
    seen = {(0, 0)}
    while q:
        x, y, d = q.popleft()
        if (x, y) == (len(a) - 1, len(a[0]) - 1):
            return d
        for u, v in [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]:
            if (
                0 <= u < len(a)
                and 0 <= v < len(a[0])
                and not a[u][v]
                and (u, v) not in seen
            ):
                seen.add((u, v))
                q.append((u, v, d + 1))
    return -1


def word_path(a, w):
    if not w:
        return True

    def visit(i, j, k, seen):
        if k == len(w):
            return True
        if (
            not (0 <= i < len(a) and 0 <= j < len(a[0]))
            or (i, j) in seen
            or a[i][j] != w[k]
        ):
            return False
        return any(
            visit(x, y, k + 1, seen | {(i, j)})
            for x, y in [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
        )

    return any(visit(i, j, 0, set()) for i, r in enumerate(a) for j in range(len(r)))


def capture(a):
    if not a:
        return []
    r = len(a)
    c = len(a[0])
    safe = set()
    q = []
    for i in range(r):
        for j in range(c):
            if (i in (0, r - 1) or j in (0, c - 1)) and a[i][j] == "O":
                safe.add((i, j))
                q.append((i, j))
    while q:
        i, j = q.pop()
        for x, y in [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]:
            if 0 <= x < r and 0 <= y < c and a[x][y] == "O" and (x, y) not in safe:
                safe.add((x, y))
                q.append((x, y))
    return [["O" if (i, j) in safe else "X" for j in range(c)] for i in range(r)]


# 141-150: recursion and backtracking. Ordering is explicit to avoid ambiguous grading.
C = "Backtracking"
P(
    "distinct_subsets",
    "All Selection Subsets",
    C,
    M,
    "values",
    "Input contains distinct integers. Return every subset with values sorted within each subset and the outer list sorted lexicographically. Include the empty subset.",
    "choosing or skipping each candidate",
    lambda a: sorted(subsets(sorted(a))),
    [([[2, 1]], [[], [1], [1, 2], [2]]), ([[]], [[]])],
    [[[0]], [[3, 1, 2]], [[-1, 1]]],
)
P(
    "duplicate_subsets",
    "Selections with Repeated Values",
    C,
    M,
    "values",
    "Return each distinct subset once even when input contains duplicates. Sort values inside each subset and sort the outer list lexicographically.",
    "skipping equal candidates at the same recursion depth",
    lambda a: sorted([list(t) for t in {tuple(sorted(x)) for x in subsets(a)}]),
    [
        ([[1, 2, 2]], [[], [1], [1, 2], [1, 2, 2], [2], [2, 2]]),
        ([[0, 0]], [[], [0], [0, 0]]),
    ],
    [[[]], [[1]], [[2, 1, 2]]],
)
P(
    "unique_permutations",
    "Distinct Ordering Arrangements",
    C,
    M,
    "values",
    "Return all unique permutations of an integer list in lexicographic order. Empty input returns [[]].",
    "a frequency inventory or duplicate-aware used flags",
    lambda a: [list(t) for t in sorted(set(permutations(a)))],
    [([[1, 1, 2]], [[1, 1, 2], [1, 2, 1], [2, 1, 1]]), ([[]], [[]])],
    [[[0]], [[2, 1]], [[1, 1, 1]]],
)
P(
    "choose_k",
    "Choose a Fixed-Size Team",
    C,
    M,
    "n, k",
    "Return all increasing k-element selections from integers 1..n in lexicographic order. n and k are nonnegative; k>n returns [].",
    "the next candidate and the number of unfilled positions",
    lambda n, k: [list(t) for t in combinations(range(1, n + 1), k)],
    [([4, 2], [[1, 2], [1, 3], [1, 4], [2, 3], [2, 4], [3, 4]]), ([2, 3], [])],
    [[0, 0], [3, 0], [3, 3]],
)
P(
    "reusable_sum",
    "Reusable Bundle Totals",
    C,
    M,
    "candidates, target",
    "Candidates are distinct positive integers. Return all nondecreasing combinations summing to nonnegative target, reusing candidates freely. Sort the outer result lexicographically; target zero returns [[]].",
    "recursing from the current candidate index with a remaining sum",
    lambda a, t: bundle_sum(a, t, True),
    [([[2, 3, 6, 7], 7], [[2, 2, 3], [7]]), ([[2], 3], [])],
    [[[], 0], [[1, 2], 4], [[3, 5], 0]],
)
P(
    "single_use_sum",
    "Single-Use Bundle Totals",
    C,
    M,
    "candidates, target",
    "Each positive integer candidate may be used at most once by position. Return unique nondecreasing combinations summing to nonnegative target, sorted lexicographically.",
    "advancing the candidate index and skipping equal choices at a depth",
    lambda a, t: bundle_sum(a, t, False),
    [([[1, 1, 2, 5], 3], [[1, 2]]), ([[2, 2, 2], 4], [[2, 2]])],
    [[[], 0], [[1, 3], 2], [[1, 2, 3], 3]],
)
P(
    "keypad_expansion",
    "Expand a Phone Keypad Token",
    C,
    M,
    "digits",
    "Digits are 2..9. Return all letter strings using the standard phone mapping 2=abc through 9=wxyz in lexicographic order. Empty input returns [].",
    "one recursion level per digit",
    lambda s: phone_words(s),
    [
        (["23"], ["ad", "ae", "af", "bd", "be", "bf", "cd", "ce", "cf"]),
        (["2"], ["a", "b", "c"]),
    ],
    [[""], ["7"], ["29"]],
)
P(
    "balanced_generation",
    "Generate Balanced Bracket Strings",
    C,
    M,
    "pairs",
    "Return all balanced strings containing pairs opening and pairs closing parentheses in lexicographic order. pairs is 0..7.",
    "tracking unmatched openings and remaining openings",
    parenthesis,
    [([2], ["(())", "()()"]), ([0], [""])],
    [[1], [3], [4]],
)
P(
    "palindrome_partitions",
    "Split Text into Mirror Pieces",
    C,
    M,
    "text",
    "Return all partitions of text into nonempty palindromic substrings. Sort the list of partitions lexicographically; empty input returns [[]].",
    "trying every palindromic prefix before recursing",
    lambda s: sorted(partitions(s)),
    [(["aab"], [["a", "a", "b"], ["aa", "b"]]), ([""], [[]])],
    [["a"], ["abba"], ["abc"]],
)
P(
    "queen_placements",
    "Count Nonattacking Queen Boards",
    C,
    H,
    "size",
    "Return the number of ways to place size queens on a size-by-size board with no shared row, column, or diagonal. size is 0..8; size zero has one empty arrangement.",
    "occupied columns and both diagonal identities",
    queen_count,
    [([4], 2), ([1], 1)],
    [[0], [2], [5]],
)


def bundle_sum(a, target, reuse):
    a = sorted(a)
    out = set()

    def visit(i, total, path):
        if total == 0:
            out.add(tuple(path))
            return
        for j in range(i, len(a)):
            if a[j] <= total:
                visit(j if reuse else j + 1, total - a[j], path + [a[j]])

    visit(0, target, [])
    return [list(t) for t in sorted(out)]


def phone_words(s):
    keys = {
        "2": "abc",
        "3": "def",
        "4": "ghi",
        "5": "jkl",
        "6": "mno",
        "7": "pqrs",
        "8": "tuv",
        "9": "wxyz",
    }
    return ["".join(t) for t in product(*(keys[c] for c in s))] if s else []


# 151-160: heaps and priority queues.
C = "Heaps & Priority Queues"
P(
    "kth_largest",
    "Find a Reading by Descending Rank",
    C,
    M,
    "values, k",
    "Return the kth largest integer, counting duplicate positions, or None for k outside 1..len(values).",
    "a min-heap retaining the k largest readings",
    lambda a, k: sorted(a, reverse=True)[k - 1] if 1 <= k <= len(a) else None,
    [([[3, 2, 1, 5, 6, 4], 2], 5), ([[2, 2, 1], 2], 2)],
    [[[], 1], [[4], 0], [[4], 1]],
)
P(
    "merge_sorted_streams",
    "Merge Many Sorted Streams",
    C,
    H,
    "streams",
    "Return the sorted merge of any number of sorted integer lists. Preserve all duplicate occurrences.",
    "a heap holding the next available item from each stream",
    lambda a: sorted(v for row in a for v in row),
    [([[[1, 4], [2, 3], []]], [1, 2, 3, 4]), ([[]], [])],
    [[[[]]], [[[1], [1]]], [[[-2, 0], [-1, 5]]]],
)
P(
    "closest_points",
    "Nearest Delivery Stops to Origin",
    C,
    M,
    "points, k",
    "Return up to k points [x,y] nearest to (0,0), ordered by squared distance then x then y. Preserve duplicate points; k is nonnegative.",
    "squared-distance heap keys with deterministic ties",
    lambda a, k: sorted(a, key=lambda p: (p[0] ** 2 + p[1] ** 2, p[0], p[1]))[:k],
    [([[[1, 1], [0, 2], [-1, -1]], 2], [[-1, -1], [1, 1]]), ([[[3, 4]], 0], [])],
    [[[], 2], [[[0, 0]], 3], [[[1, 0], [0, 1]], 2]],
)
P(
    "stream_medians",
    "Median after Each Arriving Reading",
    C,
    H,
    "values",
    "Return the median of every nonempty prefix of the stream. Use the average of middle values for even prefix sizes.",
    "a max-heap for the lower half and min-heap for the upper half",
    lambda a: [__import__("statistics").median(a[:i]) for i in range(1, len(a) + 1)],
    [([[5, 1, 3]], [5, 3.0, 3]), ([[]], [])],
    [[[0]], [[1, 1]], [[-2, 4, 0, 8]]],
)
P(
    "stone_smashes",
    "Repeated Largest-Stone Collision",
    C,
    E,
    "weights",
    "Repeatedly remove the two largest positive weights. If unequal, reinsert their positive difference. Return the last weight or 0 if none.",
    "a max-priority queue",
    lambda a: stones(a),
    [([[2, 7, 4, 1, 8, 1]], 1), ([[4, 4]], 0)],
    [[[]], [[9]], [[1, 2]]],
)
P(
    "connect_ropes",
    "Minimum Rope Joining Cost",
    C,
    M,
    "lengths",
    "Join two nonnegative rope lengths at a time, paying their sum and inserting the combined rope. Return the minimum total cost to join all ropes. Fewer than two ropes cost 0.",
    "always combining the two shortest ropes first",
    lambda a: rope_cost(a),
    [([[4, 3, 2, 6]], 29), ([[1, 2, 3]], 9)],
    [[[]], [[5]], [[0, 0, 2]]],
)
P(
    "smallest_pairs",
    "Smallest Pair Sums across Feeds",
    C,
    M,
    "left, right, k",
    "From two sorted integer lists form all index-based pairs [a,b]. Return up to k pairs sorted by (a+b,a,b), preserving duplicate pairs. k is nonnegative.",
    "a heap of next pair candidates from sorted rows",
    lambda a, b, k: sorted(
        [[x, y] for x in a for y in b], key=lambda p: (sum(p), p[0], p[1])
    )[:k],
    [
        ([[1, 7], [2, 4], 3], [[1, 2], [1, 4], [7, 2]]),
        ([[1, 1], [2], 3], [[1, 2], [1, 2]]),
    ],
    [[[], [1], 2], [[1], [1], 0], [[-1, 2], [0, 3], 3]],
)
P(
    "cpu_task_order",
    "Single-Worker Task Dispatch Order",
    C,
    M,
    "tasks",
    "Task i is [arrival_time,positive_duration]. At idle time choose an arrived unfinished task with shortest duration, breaking ties by index. Jump to the next arrival when none is ready. Return task indices in execution order.",
    "an arrival pointer, current time, and ready-task min-heap",
    lambda a: cpu_order(a),
    [
        ([[[1, 2], [2, 4], [3, 2], [4, 1]]], [0, 2, 3, 1]),
        ([[[0, 3], [0, 1], [0, 1]]], [1, 2, 0]),
    ],
    [[[]], [[[5, 2]]], [[[0, 1], [10, 1]]]],
)
P(
    "running_rank",
    "Maintain the Kth-Largest Stream Value",
    C,
    M,
    "values, k",
    "For each prefix return its kth-largest value, counting duplicates, or None until at least k values have arrived. k is positive.",
    "a min-heap capped at k elements",
    lambda a, k: [
        sorted(a[:i], reverse=True)[k - 1] if i >= k else None
        for i in range(1, len(a) + 1)
    ],
    [([[4, 1, 5, 2], 2], [None, 1, 4, 4]), ([[3, 3], 1], [3, 3])],
    [[[], 1], [[0], 2], [[-1, -2, 0], 2]],
)
P(
    "project_capital",
    "Choose Affordable Growth Projects",
    C,
    H,
    "capital, profits, requirements, k",
    "Choose at most k distinct projects. Each requires current capital >= its requirement and adds its nonnegative profit. Return the greatest achievable capital. requirements and profits have equal length; all inputs are nonnegative.",
    "unlocking affordable projects and taking the highest available profit",
    lambda c, p, r, k: grow_capital(c, p, r, k),
    [([0, [1, 2, 3], [0, 1, 1], 2], 4), ([1, [2], [3], 2], 1)],
    [[0, [], [], 5], [2, [0, 3], [0, 2], 0], [1, [2, 3], [1, 3], 5]],
)


def stones(a):
    a = a[:]
    while len(a) > 1:
        a.sort()
        x = a.pop()
        y = a.pop()
        if x != y:
            a.append(x - y)
    return a[0] if a else 0


def rope_cost(a):
    q = a[:]
    heapq.heapify(q)
    cost = 0
    while len(q) > 1:
        n = heapq.heappop(q) + heapq.heappop(q)
        cost += n
        heapq.heappush(q, n)
    return cost


def cpu_order(tasks):
    todo = sorted((a, b, i) for i, (a, b) in enumerate(tasks))
    q = []
    i = 0
    time = 0
    out = []
    while i < len(todo) or q:
        if not q:
            time = max(time, todo[i][0])
        while i < len(todo) and todo[i][0] <= time:
            heapq.heappush(q, (todo[i][1], todo[i][2]))
            i += 1
        duration, index = heapq.heappop(q)
        time += duration
        out.append(index)
    return out


def grow_capital(c, p, r, k):
    projects = sorted(zip(r, p))
    i = 0
    q = []
    for _ in range(min(k, len(p))):
        while i < len(projects) and projects[i][0] <= c:
            heapq.heappush(q, -projects[i][1])
            i += 1
        if not q:
            break
        c -= heapq.heappop(q)
    return c


# 161-170: intervals and greedy reasoning.
C = "Intervals & Greedy"
P(
    "merge_ranges",
    "Merge Overlapping Reservation Ranges",
    C,
    M,
    "intervals",
    "Return sorted merged closed intervals [start,end]. Input may be unsorted and start<=end. Touching intervals merge.",
    "a sorted sweep and the end of the current merged range",
    merge_intervals,
    [([[[1, 3], [2, 6], [8, 10]]], [[1, 6], [8, 10]]), ([[[1, 2], [2, 3]]], [[1, 3]])],
    [[[]], [[[3, 3]]], [[[5, 6], [1, 2]]]],
)
P(
    "insert_range",
    "Insert a Reservation Range",
    C,
    M,
    "intervals, new_interval",
    "Insert one closed interval into sorted nonoverlapping closed intervals and return the merged sorted result. Touching intervals merge.",
    "three regions: before, overlapping, and after the new range",
    lambda a, b: merge_intervals(a + [b]),
    [([[[1, 3], [6, 9]], [2, 5]], [[1, 5], [6, 9]]), ([[], [2, 4]], [[2, 4]])],
    [[[[1, 2]], [3, 4]], [[[1, 5]], [2, 3]], [[[1, 2], [5, 6]], [2, 5]]],
)
P(
    "erase_overlaps",
    "Fewest Conflicting Meetings to Remove",
    C,
    M,
    "intervals",
    "Intervals are half-open [start,end), start<end. Return the fewest to remove so the rest do not overlap. Touching endpoints are compatible.",
    "keeping the compatible meeting with earliest finish",
    lambda a: len(a) - compatible_count(a),
    [([[[1, 2], [2, 3], [1, 3]]], 1), ([[[1, 2], [2, 3]]], 0)],
    [[[]], [[[1, 4]]], [[[1, 3], [1, 3], [1, 3]]]],
)
P(
    "meeting_rooms",
    "Rooms Needed for All Meetings",
    C,
    M,
    "intervals",
    "For half-open meetings [start,end), start<end, return the minimum simultaneous rooms. A room can be reused exactly when a meeting ends.",
    "ordered start and finish events",
    lambda a: max([sum(s <= t < e for s, e in a) for t in {s for s, e in a}] + [0]),
    [([[[0, 30], [5, 10], [15, 20]]], 2), ([[[1, 2], [2, 3]]], 1)],
    [[[]], [[[3, 4]]], [[[1, 5], [2, 6], [3, 7]]]],
)
P(
    "jump_reachability",
    "Reach the Last Platform",
    C,
    M,
    "jumps",
    "Each nonnegative integer is the maximum forward jump from that index. Return whether the last index is reachable from index 0. Empty input returns False.",
    "the farthest reachable index seen so far",
    lambda a: can_jump(a),
    [([[2, 3, 1, 1, 4]], True), ([[3, 2, 1, 0, 4]], False)],
    [[[]], [[0]], [[0, 1]]],
)
P(
    "minimum_jumps",
    "Fewest Platform Jumps",
    C,
    M,
    "jumps",
    "Return the minimum jumps from first to last index, or -1 if impossible or input is empty. Each nonnegative value gives the maximum jump length. A single position needs 0 jumps.",
    "expanding the next reachable frontier one jump at a time",
    lambda a: min_jumps(a),
    [([[2, 3, 1, 1, 4]], 2), ([[0, 1]], -1)],
    [[[]], [[0]], [[1, 1, 1]]],
)
P(
    "one_stock_trade",
    "Best Single Trade Profit",
    C,
    E,
    "prices",
    "Return the maximum profit from buying before selling once, or 0 if no positive profit exists. Prices are nonnegative.",
    "the smallest price preceding the current day",
    lambda a: max(
        [a[j] - a[i] for i in range(len(a)) for j in range(i + 1, len(a))] + [0]
    ),
    [([[7, 1, 5, 3, 6, 4]], 5), ([[7, 6, 4]], 0)],
    [[[]], [[4]], [[1, 2, 3]]],
)
P(
    "many_stock_trades",
    "Best Profit with Repeated Trades",
    C,
    M,
    "prices",
    "You may trade repeatedly but hold at most one share and must sell before buying again. Return maximum total profit; no fees or cooldown.",
    "collecting each positive consecutive price increase",
    lambda a: sum(max(0, b - a) for a, b in zip(a, a[1:])),
    [([[7, 1, 5, 3, 6, 4]], 7), ([[1, 2, 3, 4]], 3)],
    [[[]], [[3]], [[4, 3, 2]]],
)
P(
    "fuel_circuit",
    "Earliest Feasible Fuel Circuit Start",
    C,
    M,
    "gas, cost",
    "Equal-length nonnegative lists give fuel gained at each circular station and fuel cost to the next. Return the smallest feasible starting index, or -1 if none or lists are empty. Start with an empty tank.",
    "prefix fuel deficits and a candidate starting station",
    lambda a, b: gas_start(a, b),
    [([[1, 2, 3, 4, 5], [3, 4, 5, 1, 2]], 3), ([[2, 3, 4], [3, 4, 3]], -1)],
    [[[], []], [[2], [2]], [[1, 1], [1, 1]]],
)
P(
    "assign_cookies",
    "Maximize Satisfied Recipients",
    C,
    E,
    "needs, sizes",
    "Each recipient needs at least needs[i]; each cookie can be given once. Return the maximum recipients satisfied by nonnegative cookie sizes.",
    "matching the smallest remaining need with the smallest adequate resource",
    lambda a, b: cookies(a, b),
    [([[1, 2, 3], [1, 1]], 1), ([[1, 2], [1, 2, 3]], 2)],
    [[[], [1]], [[1], []], [[0, 0], [0]]],
)


def compatible_count(a):
    end = float("-inf")
    count = 0
    for s, e in sorted(a, key=lambda x: x[1]):
        if s >= end:
            count += 1
            end = e
    return count


def can_jump(a):
    reach = 0
    for i, v in enumerate(a):
        if i > reach:
            return False
        reach = max(reach, i + v)
    return bool(a)


def min_jumps(a):
    if not a:
        return -1
    distance = [float("inf")] * len(a)
    distance[0] = 0
    for i, v in enumerate(a):
        for j in range(i + 1, min(len(a), i + v + 1)):
            distance[j] = min(distance[j], distance[i] + 1)
    return -1 if distance[-1] == float("inf") else distance[-1]


def gas_start(a, b):
    for start in range(len(a)):
        tank = 0
        for k in range(len(a)):
            i = (start + k) % len(a)
            tank += a[i] - b[i]
            if tank < 0:
                break
        else:
            return start
    return -1


def cookies(a, b):
    a = sorted(a)
    i = 0
    for size in sorted(b):
        if i < len(a) and size >= a[i]:
            i += 1
    return i


# 171-190: dynamic programming.
C = "Dynamic Programming"
P(
    "stair_routes",
    "Count One-or-Two-Step Routes",
    C,
    E,
    "steps",
    "Return the number of ordered ways to climb steps using jumps of 1 or 2. steps is 0..40; zero steps has one empty route.",
    "the two previous subproblem counts",
    lambda n: stairs(n),
    [([3], 3), ([0], 1)],
    [[1], [2], [8]],
)
P(
    "stair_cost",
    "Cheapest Paid Staircase",
    C,
    E,
    "costs",
    "You may start at step 0 or 1. Pay a step's nonnegative cost when leaving it, then move 1 or 2 steps. Return the minimum cost to reach index len(costs). Empty or one-step input costs 0.",
    "the cheapest cost of reaching each successive step",
    lambda a: stair_cost(a),
    [([[10, 15, 20]], 15), ([[1, 100, 1, 1, 1, 100, 1, 1, 100, 1]], 6)],
    [[[]], [[7]], [[3, 4]]],
)
P(
    "nonadjacent_rewards",
    "Maximum Nonadjacent Reward",
    C,
    M,
    "rewards",
    "Return the greatest sum of nonnegative rewards chosen from a line without choosing adjacent positions. Choosing none is allowed.",
    "choosing between taking the current reward and skipping it",
    rob,
    [([[2, 7, 9, 3, 1]], 12), ([[1, 2, 3, 1]], 4)],
    [[[]], [[5]], [[0, 0, 0]]],
)
P(
    "circular_rewards",
    "Nonadjacent Rewards on a Ring",
    C,
    M,
    "rewards",
    "Choose nonadjacent positions on a circular nonnegative reward list. First and last are adjacent when length>1. Return the greatest total, allowing no choices.",
    "splitting into cases that exclude one of the two endpoints",
    lambda a: max(rob(a[:-1]), rob(a[1:])) if len(a) > 1 else sum(a),
    [([[2, 3, 2]], 3), ([[1, 2, 3, 1]], 4)],
    [[[]], [[8]], [[2, 2]]],
)
P(
    "common_subsequence",
    "Longest Shared Ordered Subsequence",
    C,
    M,
    "left, right",
    "Return the longest common subsequence length of two strings. Matches must preserve order but need not be contiguous.",
    "whether the two current characters match",
    lcs,
    [(["abcde", "ace"], 3), (["abc", "def"], 0)],
    [["", ""], ["abc", ""], ["aaaa", "aa"]],
)
P(
    "text_edit_distance",
    "Minimum Single-Character Edits",
    C,
    H,
    "left, right",
    "Return the minimum insertions, deletions, and substitutions needed to transform left into right, with cost 1 per operation.",
    "the cheapest edit at the boundary of two prefixes",
    edit_distance,
    [(["horse", "ros"], 3), (["kitten", "sitting"], 3)],
    [["", ""], ["", "abc"], ["same", "same"]],
)
P(
    "subset_target",
    "Can Selected Values Reach a Target",
    C,
    M,
    "values, target",
    "Return whether a subset of nonnegative integer positions sums to the nonnegative target. Each position may be used once; empty subset is allowed.",
    "reachable totals after each candidate",
    lambda a, t: any(sum(x) == t for x in subsets(a)),
    [([[2, 3, 7], 5], True), ([[2, 4], 5], False)],
    [[[], 0], [[], 3], [[0, 0, 2], 2]],
)
P(
    "equal_partition",
    "Split Rewards into Equal Totals",
    C,
    M,
    "values",
    "Return whether a nonnegative integer list can be partitioned into two groups of equal sum. Groups may be empty.",
    "a subset target equal to half the total",
    lambda a: sum(a) % 2 == 0 and any(sum(x) == sum(a) // 2 for x in subsets(a)),
    [([[1, 5, 11, 5]], True), ([[1, 2, 3, 5]], False)],
    [[[]], [[0, 0]], [[2]]],
)
P(
    "coin_combinations",
    "Count Unordered Coin Bundles",
    C,
    M,
    "coins, amount",
    "Coin denominations are distinct positive integers and may be reused. Return the number of unordered combinations totaling nonnegative amount. Zero amount has one empty combination.",
    "processing one coin type at a time",
    lambda a, t: coin_ways(a, t),
    [([[1, 2, 5], 5], 4), ([[2], 3], 0)],
    [[[], 0], [[], 2], [[3], 6]],
)
P(
    "ordered_total_ways",
    "Count Ordered Number Sequences",
    C,
    M,
    "values, target",
    "Distinct positive values can be reused. Count ordered sequences summing to nonnegative target. Order matters; target zero has one empty sequence.",
    "counting by the final value of a sequence",
    lambda a, t: ordered_ways(a, t),
    [([[1, 2], 3], 3), ([[2], 3], 0)],
    [[[], 0], [[], 2], [[1, 3], 4]],
)
P(
    "grid_path_count",
    "Count Right-and-Down Grid Routes",
    C,
    M,
    "rows, columns",
    "Count paths from top-left to bottom-right moving only right or down in a rows-by-columns grid. Dimensions are 0..15; a zero dimension has zero routes.",
    "the sum of routes arriving from above and from the left",
    lambda r, c: comb(r + c - 2, r - 1) if r and c else 0,
    [([3, 7], 28), ([1, 1], 1)],
    [[0, 4], [4, 0], [2, 3]],
)
P(
    "blocked_grid_paths",
    "Count Routes around Blocked Cells",
    C,
    M,
    "grid",
    "A rectangular grid has 0 open and 1 blocked cells. Count top-left to bottom-right paths moving only right or down through open cells. Empty grid returns 0.",
    "zeroing the path count at each obstacle",
    lambda a: obstacle_paths(a),
    [([[[0, 0, 0], [0, 1, 0], [0, 0, 0]]], 2), ([[[1]]], 0)],
    [[[]], [[[0]]], [[[0, 1], [0, 0]]]],
)
P(
    "maximum_segment",
    "Largest Contiguous Segment Sum",
    C,
    M,
    "values",
    "Return the largest sum of a nonempty contiguous subarray, or None for empty input. Negative integers are allowed.",
    "whether to extend the previous segment or restart here",
    lambda a: max(map(sum, substrings(a)), default=None),
    [([[-2, 1, -3, 4, -1, 2, 1, -5, 4]], 6), ([[-3, -1, -2]], -1)],
    [[[]], [[0]], [[1, 2, 3]]],
)
P(
    "maximum_product_segment",
    "Largest Contiguous Segment Product",
    C,
    M,
    "values",
    "Return the largest product of a nonempty contiguous subarray, or None for empty input. Values may be negative or zero.",
    "tracking both the minimum and maximum product ending here",
    lambda a: max((__import__("math").prod(x) for x in substrings(a)), default=None),
    [([[2, 3, -2, 4]], 6), ([[-2, 0, -1]], 0)],
    [[[]], [[-2]], [[-2, 3, -4]]],
)
P(
    "longest_mirror_piece",
    "Longest Palindromic Text Piece",
    C,
    M,
    "text",
    "Return the longest palindromic substring. Break equal-length ties by earliest start index; empty input returns the empty string.",
    "expanding around centers or storing smaller palindrome results",
    lambda s: max([x for x in substrings(s) if x == x[::-1]], key=len, default=""),
    [(["babad"], "bab"), (["cbbd"], "bb")],
    [[""], ["a"], ["aaaa"]],
)
P(
    "count_mirror_pieces",
    "Count Palindromic Text Occurrences",
    C,
    M,
    "text",
    "Count all nonempty palindromic substring occurrences. Equal text at different positions counts separately.",
    "every odd and even palindrome center",
    lambda s: sum(x == x[::-1] for x in substrings(s)),
    [(["aaa"], 6), (["abc"], 3)],
    [[""], ["a"], ["abba"]],
)
P(
    "dictionary_split",
    "Segment Text into Dictionary Words",
    C,
    M,
    "text, words",
    "Return whether text can be split into dictionary words, reusing words. Ignore empty dictionary entries; the empty text can always be segmented.",
    "which prefix endpoints are reachable",
    lambda s, w: word_break(s, w),
    [
        (["applepenapple", ["apple", "pen"]], True),
        (["catsandog", ["cats", "dog", "sand", "and", "cat"]], False),
    ],
    [["", []], ["a", []], ["aaaa", ["", "aa"]]],
)
P(
    "distinct_subsequences",
    "Count Ways to Extract a Target",
    C,
    H,
    "source, target",
    "Count index-distinct subsequences of source equal to target. Empty target has one extraction, even from empty source.",
    "matching or skipping the current source character",
    lambda s, t: distinct_subseq(s, t),
    [(["rabbbit", "rabbit"], 3), (["babgbag", "bag"], 5)],
    [["", ""], ["", "a"], ["aaa", "aa"]],
)
P(
    "signed_target",
    "Count Signed Target Expressions",
    C,
    M,
    "values, target",
    "Assign + or - to every nonnegative integer position. Return the number of assignments yielding target. Distinct signs on zero count as different assignments.",
    "the frequency of each reachable signed total",
    lambda a, t: sum(
        sum(v * sign for v, sign in zip(a, signs)) == t
        for signs in product((-1, 1), repeat=len(a))
    ),
    [([[1, 1, 1, 1, 1], 3], 5), ([[0, 0], 0], 4)],
    [[[], 0], [[], 1], [[2, 3], 1]],
)
P(
    "bounded_knapsack",
    "Choose Cargo under a Weight Limit",
    C,
    M,
    "weights, values, capacity",
    "Items have positive integer weights and nonnegative values; the lists have equal length. Choose each item at most once to maximize total value within nonnegative capacity. Return the best value.",
    "processing capacities backward to avoid reusing an item",
    lambda w, v, c: max(
        [
            sum(v[i] for i in choice)
            for choice in subsets(list(range(len(w))))
            if sum(w[i] for i in choice) <= c
        ]
        + [0]
    ),
    [([[2, 3, 4], [4, 5, 7], 5], 9), ([[5], [9], 3], 0)],
    [[[], [], 0], [[1, 2], [0, 4], 2], [[2, 2], [3, 4], 4]],
)


def stairs(n):
    a = b = 1
    for _ in range(n):
        a, b = b, a + b
    return a


def stair_cost(a):
    dp = [0] * (len(a) + 1)
    for i in range(2, len(a) + 1):
        dp[i] = min(dp[i - 1] + a[i - 1], dp[i - 2] + a[i - 2])
    return dp[-1]


def coin_ways(a, t):
    dp = [1] + [0] * t
    for c in a:
        for i in range(c, t + 1):
            dp[i] += dp[i - c]
    return dp[t]


def ordered_ways(a, t):
    dp = [1] + [0] * t
    for i in range(1, t + 1):
        dp[i] = sum(dp[i - v] for v in a if v <= i)
    return dp[t]


def obstacle_paths(a):
    if not a or not a[0]:
        return 0
    dp = [0] * len(a[0])
    dp[0] = 1
    for row in a:
        for j, v in enumerate(row):
            dp[j] = 0 if v else dp[j] + (dp[j - 1] if j else 0)
    return dp[-1]


def word_break(s, words):
    words = {w for w in words if w}
    reachable = {0}
    for i in range(1, len(s) + 1):
        if any(i - len(w) in reachable and s[:i].endswith(w) for w in words):
            reachable.add(i)
    return len(s) in reachable


def distinct_subseq(s, t):
    dp = [1] + [0] * len(t)
    for c in s:
        for j in range(len(t), 0, -1):
            if c == t[j - 1]:
                dp[j] += dp[j - 1]
    return dp[-1]


# 191-200: bit manipulation and integer reasoning.
C = "Bits & Math"
P(
    "single_unpaired",
    "Find the Unpaired Signal Value",
    C,
    E,
    "values",
    "Exactly one integer occurs once and every other integer occurs twice. Return the single value. Input is nonempty.",
    "XOR cancellation of equal values",
    lambda a: __import__("functools").reduce(lambda x, y: x ^ y, a, 0),
    [([[4, 1, 2, 1, 2]], 4), ([[-1, 3, 3]], -1)],
    [[[0]], [[2, 2, 7]], [[5, 6, 5]]],
)
P(
    "set_bit_count",
    "Count Active Bits",
    C,
    E,
    "number",
    "Return the number of 1 bits in a nonnegative integer. number is at most 2**32-1.",
    "removing the lowest set bit at each step",
    lambda n: n.bit_count(),
    [([11], 3), ([0], 0)],
    [[1], [2**32 - 1], [128]],
)
P(
    "reverse_bits",
    "Reverse an Unsigned 32-Bit Signal",
    C,
    E,
    "number",
    "Reverse exactly 32 binary bits of an unsigned integer in 0..2**32-1, retaining leading zero positions. Return the resulting unsigned integer.",
    "shifting the result while consuming input bits",
    lambda n: int(f"{n:032b}"[::-1], 2),
    [([1], 2147483648), ([0], 0)],
    [[2], [2**32 - 1], [43261596]],
)
P(
    "bit_count_table",
    "Active-Bit Counts from Zero to N",
    C,
    E,
    "limit",
    "Return a list of bit counts for every integer 0..limit inclusive. limit is 0..1024. Aim for linear time.",
    "reusing the count of a smaller bit pattern",
    lambda n: [i.bit_count() for i in range(n + 1)],
    [([5], [0, 1, 1, 2, 1, 2]), ([0], [0])],
    [[1], [2], [16]],
)
P(
    "power_of_two",
    "Detect an Exact Power of Two",
    C,
    E,
    "number",
    "Return whether the integer is a positive power of two, including 1=2**0. Zero and negatives return False.",
    "the one-set-bit property",
    lambda n: n > 0 and n & (n - 1) == 0,
    [([16], True), ([18], False)],
    [[0], [-2], [1]],
)
P(
    "happy_digits",
    "Detect a Happy Digit Process",
    C,
    E,
    "number",
    "Repeatedly replace a positive integer by the sum of squares of its decimal digits. Return whether it eventually reaches 1. Nonpositive integers return False.",
    "detecting a repeated state or a slow-fast cycle",
    lambda n: happy(n),
    [([19], True), ([2], False)],
    [[0], [1], [7]],
)
P(
    "fast_power",
    "Exponentiation by Repeated Squaring",
    C,
    M,
    "base, exponent",
    "Return base raised to integer exponent, including negative exponents. base is finite and is nonzero for negative exponents. Inputs and outputs are finite; 0**0 is 1. Aim for logarithmic multiplications.",
    "halving the exponent and squaring the base",
    lambda a, n: a**n,
    [([2.0, 10], 1024.0), ([2.0, -2], 0.25)],
    [[0.0, 0], [-2.0, 3], [1.5, 4]],
)
P(
    "factorial_zeroes",
    "Trailing Zeros of a Factorial",
    C,
    E,
    "number",
    "Return how many decimal zeros end number factorial without constructing the factorial. number is 0..10**9.",
    "counting factors of five and their higher powers",
    lambda n: sum(n // (5**k) for k in range(1, 15)),
    [([25], 6), ([5], 1)],
    [[0], [4], [100]],
)
P(
    "euclidean_gcd",
    "Greatest Shared Divisor",
    C,
    E,
    "left, right",
    "Return the nonnegative greatest common divisor of two integers. gcd(0,0) is 0. Aim for logarithmic time using remainders.",
    "the remainder invariant in the Euclidean algorithm",
    gcd,
    [([54, 24], 6), ([-12, 18], 6)],
    [[0, 0], [0, 9], [17, 13]],
)
P(
    "increment_digits",
    "Increment a Decimal Digit Array",
    C,
    E,
    "digits",
    "A nonempty list stores a nonnegative integer most-significant digit first, without leading zeros except [0]. Return its digits after adding one.",
    "propagating a carry from the final digit",
    lambda a: list(map(int, str(int("".join(map(str, a))) + 1))),
    [([[1, 2, 9]], [1, 3, 0]), ([[9, 9]], [1, 0, 0])],
    [[[0]], [[7]], [[9, 0, 9]]],
)


def happy(n):
    seen = set()
    while n > 0 and n not in seen:
        if n == 1:
            return True
        seen.add(n)
        n = sum(int(c) ** 2 for c in str(n))
    return False


# Familiar pattern names are searchable aliases; statements and scenarios are original.
PATTERNS = {
    "duplicate_scan": "Contains Duplicate",
    "anagram_counts": "Valid Anagram",
    "majority_vote": "Majority Element",
    "missing_id": "Missing Number",
    "stable_zeros": "Move Zeroes",
    "prefix_totals": "Running Sum",
    "product_others": "Product of Array Except Self",
    "sum_ranges": "Subarray Sum Equals K",
    "consecutive_run": "Longest Consecutive Sequence",
    "frequent_values": "Top K Frequent Elements",
    "positive_gap": "First Missing Positive",
    "common_values": "Intersection of Two Arrays",
    "first_unique": "First Unique Character",
    "ransom_inventory": "Ransom Note",
    "isomorphic_maps": "Isomorphic Strings",
    "common_prefix": "Longest Common Prefix",
    "matrix_spiral": "Spiral Matrix",
    "zero_matrix": "Set Matrix Zeroes",
    "sorted_pair": "Two Sum II Sorted Input",
    "zero_triplets": "3Sum Three Sum",
    "container_area": "Container With Most Water",
    "rain_storage": "Trapping Rain Water",
    "near_palindrome": "Valid Palindrome II",
    "subsequence_check": "Is Subsequence",
    "sorted_squares": "Squares of a Sorted Array",
    "unique_window": "Longest Substring Without Repeating Characters",
    "positive_target_window": "Minimum Size Subarray Sum",
    "uniform_replacements": "Longest Repeating Character Replacement",
    "permutation_window": "Permutation in String",
    "anagram_positions": "Find All Anagrams in a String",
    "minimum_cover": "Minimum Window Substring",
    "flip_zeros": "Max Consecutive Ones III",
    "postfix_math": "Evaluate Reverse Polish Notation",
    "warmer_days": "Daily Temperatures",
    "circular_greater": "Next Greater Element II",
    "histogram_area": "Largest Rectangle in Histogram",
    "minimum_stack": "Min Stack",
    "decode_nested": "Decode String",
    "moving_asteroids": "Asteroid Collision",
    "canonical_path": "Simplify Path",
    "remove_digits": "Remove K Digits",
    "equal_range": "First and Last Position of Element",
    "rotated_lookup": "Search in Rotated Sorted Array",
    "processing_rate": "Koko Eating Bananas Binary Search on Answer",
    "shipping_capacity": "Capacity to Ship Packages Within D Days",
    "median_sorted_feeds": "Median of Two Sorted Arrays",
    "reverse_chain": "Reverse Linked List",
    "remove_from_end": "Remove Nth Node From End of List",
    "fold_chain": "Reorder List",
    "reverse_chain_groups": "Reverse Nodes in K Group",
    "add_digit_chains": "Add Two Numbers",
    "tree_diameter": "Diameter of Binary Tree",
    "validate_search_tree": "Validate Binary Search Tree",
    "maximum_tree_path": "Binary Tree Maximum Path Sum",
    "course_feasibility": "Course Schedule",
    "course_order": "Course Schedule II Topological Sort",
    "network_delay": "Network Delay Time Dijkstra",
    "bounded_flights": "Cheapest Flights Within K Stops",
    "infection_minutes": "Rotting Oranges",
    "nearest_zero": "01 Matrix Multi Source BFS",
    "grid_word": "Word Search",
    "enclosed_regions": "Surrounded Regions",
    "minimum_network": "Minimum Spanning Tree Kruskal Union Find",
    "reusable_sum": "Combination Sum",
    "single_use_sum": "Combination Sum II",
    "balanced_generation": "Generate Parentheses",
    "queen_placements": "N Queens II",
    "stream_medians": "Find Median From Data Stream",
    "project_capital": "IPO Two Heaps",
    "erase_overlaps": "Non Overlapping Intervals",
    "jump_reachability": "Jump Game",
    "minimum_jumps": "Jump Game II",
    "fuel_circuit": "Gas Station",
    "nonadjacent_rewards": "House Robber",
    "circular_rewards": "House Robber II",
    "common_subsequence": "Longest Common Subsequence",
    "text_edit_distance": "Edit Distance",
    "equal_partition": "Partition Equal Subset Sum",
    "coin_combinations": "Coin Change II",
    "ordered_total_ways": "Combination Sum IV",
    "maximum_segment": "Maximum Subarray Kadane",
    "maximum_product_segment": "Maximum Product Subarray",
    "dictionary_split": "Word Break",
    "signed_target": "Target Sum",
    "bounded_knapsack": "0 1 Knapsack",
    "single_unpaired": "Single Number XOR",
    "reverse_bits": "Reverse Bits",
    "bit_count_table": "Counting Bits",
    "happy_digits": "Happy Number",
    "fast_power": "Pow X N Binary Exponentiation",
    "factorial_zeroes": "Factorial Trailing Zeroes",
}
