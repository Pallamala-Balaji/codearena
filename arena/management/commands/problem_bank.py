"""
Problem bank for CodeArena: 15 problems, every one with 12+ test cases
(edge cases + seeded random cases + one large/performance case).

Pure Python (no Django import) so it can be tested on its own.
Input format  : one JSON object on stdin  -> {"param": value, ...}
Output format : the return value printed with json.dumps()
"""
import json
import random

HEADER = "import sys, json\nfrom typing import List\n\n"


def make_driver(func):
    return (
        HEADER
        + "{USER_CODE}\n\n"
        + "_data = json.loads(sys.stdin.read())\n"
        + f"print(json.dumps({func}(**_data)))\n"
    )


def rs(rng, n, lo, hi):
    return [rng.randint(lo, hi) for _ in range(n)]


# ---------------------------------------------------------------- 1 two-sum
TWO_SUM_SOL = '''
def two_sum(nums: List[int], target: int) -> List[int]:
    seen = {}
    for i, x in enumerate(nums):
        if target - x in seen:
            return [seen[target - x], i]
        seen[x] = i
'''


def _pairs(nums, target):
    cnt, seen = 0, {}
    for x in nums:
        cnt += seen.get(target - x, 0)
        seen[x] = seen.get(x, 0) + 1
    return cnt


def gen_two_sum(rng):
    out = []
    for n, lo, hi in [(5, -20, 20), (8, -50, 50), (10, -100, 100), (12, -30, 30), (15, -1000, 1000), (2000, -10**6, 10**6)]:
        while True:
            nums = rng.sample(range(lo, hi + 1), n)
            i, j = rng.sample(range(n), 2)
            t = nums[i] + nums[j]
            if _pairs(nums, t) == 1:
                out.append({"nums": nums, "target": t})
                break
    return out


TWO_SUM_EDGE = [
    {"nums": [2, 7, 11, 15], "target": 9},
    {"nums": [3, 2, 4], "target": 6},
    {"nums": [3, 3], "target": 6},
    {"nums": [-1, -2, -3, -4, -5], "target": -8},
    {"nums": [0, 4, 3, 0], "target": 0},
    {"nums": [1, 5, 9, 14, 20], "target": 34},
    {"nums": [-10, 20, 5, 7], "target": -3},
]

# ------------------------------------------------- 2 valid-parentheses
PAREN_SOL = '''
def is_valid(s: str) -> bool:
    pairs = {')': '(', ']': '[', '}': '{'}
    st = []
    for c in s:
        if c in pairs:
            if not st or st.pop() != pairs[c]:
                return False
        else:
            st.append(c)
    return not st
'''


def gen_paren(rng):
    out = []
    for L in [6, 10, 16, 24, 40, 10000]:
        opens, close = "([{", {"(": ")", "[": "]", "{": "}"}
        st, s = [], []
        while len(s) < L:
            remaining = L - len(s)
            if st and (len(st) >= remaining or rng.random() < 0.5):
                s.append(close[st.pop()])
            else:
                c = rng.choice(opens)
                st.append(c)
                s.append(c)
        while st:
            s.append(close[st.pop()])
        s = "".join(s)
        if rng.random() < 0.5 and L < 10000:
            k = rng.randrange(len(s))
            s = s[:k] + rng.choice("()[]{}") + s[k + 1:]
        out.append({"s": s})
    return out


PAREN_EDGE = [{"s": x} for x in ["()", "()[]{}", "(]", "([)]", "{[]}", "(", ")", "((()))", "(((", "{[()()]}", "]["]]

# ------------------------------------------------- 3 valid-palindrome
PALI_SOL = '''
def is_palindrome(s: str) -> bool:
    t = [c.lower() for c in s if c.isalnum()]
    return t == t[::-1]
'''


def gen_pali(rng):
    out = []
    letters = "abcXYZ019 ,.!:'"
    for L in [5, 8, 12, 20]:
        half = "".join(rng.choice(letters) for _ in range(L))
        s = half + rng.choice(["", "x"]) + half[::-1]
        if rng.random() < 0.5:
            k = rng.randrange(len(s))
            s = s[:k] + rng.choice("abc") + s[k + 1:]
        out.append({"s": s})
    big = "".join(rng.choice("abcdefgh") for _ in range(20000))
    out.append({"s": big + big[::-1]})
    out.append({"s": big + "z" + big[::-1][:-1] + "y"})
    return out


PALI_EDGE = [{"s": x} for x in [
    "A man, a plan, a canal: Panama", "race a car", " ", "a", "0P", "ab_a", ".,",
    "Was it a car or a cat I saw?", "No 'x' in Nixon", "abba", "abca"]]

# ------------------------------------------------- 4 climbing-stairs
STAIRS_SOL = '''
def climb_stairs(n: int) -> int:
    a, b = 1, 1
    for _ in range(n - 1):
        a, b = b, a + b
    return b
'''
STAIRS_EDGE = [{"n": n} for n in [1, 2, 3, 4, 5, 7, 10, 15, 20, 30, 35, 40, 45]]

# ------------------------------------------------- 5 max-subarray
MAXSUB_SOL = '''
def max_subarray(nums: List[int]) -> int:
    best = cur = nums[0]
    for x in nums[1:]:
        cur = max(x, cur + x)
        best = max(best, cur)
    return best
'''


def gen_maxsub(rng):
    return [{"nums": rs(rng, n, lo, hi)} for n, lo, hi in
            [(6, -10, 10), (10, -20, 5), (15, -50, 50), (20, -5, 30), (50000, -100, 100)]]


MAXSUB_EDGE = [{"nums": x} for x in [
    [-2, 1, -3, 4, -1, 2, 1, -5, 4], [1], [5, 4, -1, 7, 8], [-1], [-3, -2, -1],
    [0, 0, 0], [-2, -1], [1, -1, 1, -1, 1], [8, -19, 5, -4, 20]]]

# ------------------------------------------------- 6 binary-search
BSEARCH_SOL = '''
def search(nums: List[int], target: int) -> int:
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1
'''


def gen_bsearch(rng):
    out = []
    for n, hi in [(10, 50), (20, 100), (50, 500), (1000, 10**5), (100000, 10**7)]:
        nums = sorted(rng.sample(range(-hi, hi), n))
        out.append({"nums": nums, "target": rng.choice(nums)})
    nums = sorted(rng.sample(range(-1000, 1000), 30))
    out.append({"nums": nums, "target": 1001})
    return out


_B = [-1, 0, 3, 5, 9, 12]
BSEARCH_EDGE = [
    {"nums": _B, "target": 9}, {"nums": _B, "target": 2}, {"nums": [5], "target": 5},
    {"nums": [5], "target": -5}, {"nums": [1, 2], "target": 2}, {"nums": [1, 2], "target": 1},
    {"nums": [1, 3, 5, 7, 9, 11], "target": 11}, {"nums": [1, 3, 5, 7, 9, 11], "target": 1},
    {"nums": [1, 3, 5, 7, 9, 11], "target": 6}]

# ------------------------------------------------- 7 longest-substring
LONGSUB_SOL = '''
def length_of_longest_substring(s: str) -> int:
    last, start, best = {}, 0, 0
    for i, c in enumerate(s):
        if c in last and last[c] >= start:
            start = last[c] + 1
        last[c] = i
        best = max(best, i - start + 1)
    return best
'''


def gen_longsub(rng):
    out = [{"s": "".join(rng.choice("abc") for _ in range(n))} for n in [8, 15, 30, 50]]
    out.append({"s": "".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(20000))})
    out.append({"s": "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789 !") for _ in range(100))})
    return out


LONGSUB_EDGE = [{"s": x} for x in [
    "abcabcbb", "bbbbb", "pwwkew", " ", "au", "dvdf", "abba", "tmmzuxt", "aab", "abcdefg"]]

# ------------------------------------------------- 8 merge-intervals
MERGE_SOL = '''
def merge(intervals: List[List[int]]) -> List[List[int]]:
    res = []
    for s, e in sorted(intervals):
        if res and s <= res[-1][1]:
            res[-1][1] = max(res[-1][1], e)
        else:
            res.append([s, e])
    return res
'''


def gen_merge(rng):
    out = []
    for n, span in [(5, 30), (8, 50), (12, 60), (15, 100), (5000, 100000)]:
        iv = []
        for _ in range(n):
            a = rng.randint(0, span)
            iv.append([a, a + rng.randint(0, max(1, span // (n if n > 100 else 6)))])
        out.append({"intervals": iv})
    return out


MERGE_EDGE = [{"intervals": x} for x in [
    [[1, 3], [2, 6], [8, 10], [15, 18]], [[1, 4], [4, 5]], [[1, 4], [0, 4]], [[1, 4], [2, 3]],
    [[1, 4]], [[1, 4], [0, 0]], [[2, 3], [4, 5], [6, 7], [8, 9], [1, 10]],
    [[5, 6], [1, 2], [3, 4]], [[0, 0], [0, 0]]]]

# ------------------------------------------------- 9 lcs
LCS_SOL = '''
def longest_common_subsequence(text1: str, text2: str) -> int:
    prev = [0] * (len(text2) + 1)
    for a in text1:
        cur = [0]
        for j, b in enumerate(text2, 1):
            cur.append(prev[j - 1] + 1 if a == b else max(prev[j], cur[j - 1]))
        prev = cur
    return prev[-1]
'''


def gen_lcs(rng):
    out = []
    for n, m, al in [(6, 8, "abc"), (12, 10, "abcd"), (20, 25, "abc"), (30, 30, "abcdef")]:
        out.append({"text1": "".join(rng.choice(al) for _ in range(n)),
                    "text2": "".join(rng.choice(al) for _ in range(m))})
    out.append({"text1": "".join(rng.choice("abcdefgh") for _ in range(600)),
                "text2": "".join(rng.choice("abcdefgh") for _ in range(600))})
    return out


LCS_EDGE = [{"text1": a, "text2": b} for a, b in [
    ("abcde", "ace"), ("abc", "abc"), ("abc", "def"), ("a", "a"), ("a", "b"),
    ("bl", "yby"), ("abcba", "abcbcba"), ("AGGTAB", "GXTXAYB")]]

# ------------------------------------------------- 10 coin-change
COIN_SOL = '''
def coin_change(coins: List[int], amount: int) -> int:
    INF = float('inf')
    dp = [0] + [INF] * amount
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and dp[a - c] + 1 < dp[a]:
                dp[a] = dp[a - c] + 1
    return dp[amount] if dp[amount] != INF else -1
'''


def gen_coin(rng):
    out = []
    for _ in range(4):
        coins = rng.sample(range(1, 30), rng.randint(1, 4))
        out.append({"coins": coins, "amount": rng.randint(0, 300)})
    out.append({"coins": [1, 2, 5, 10, 20, 50, 100, 200], "amount": 10000})
    return out


COIN_EDGE = [
    {"coins": [1, 2, 5], "amount": 11}, {"coins": [2], "amount": 3}, {"coins": [1], "amount": 0},
    {"coins": [1], "amount": 2}, {"coins": [186, 419, 83, 408], "amount": 6249},
    {"coins": [2, 5, 10, 1], "amount": 27}, {"coins": [3, 7], "amount": 11},
    {"coins": [1, 5, 6, 9], "amount": 11}]

# ------------------------------------------------- 11 trapping-rain-water
TRAP_SOL = '''
def trap(height: List[int]) -> int:
    l, r = 0, len(height) - 1
    lm = rm = water = 0
    while l < r:
        if height[l] < height[r]:
            lm = max(lm, height[l])
            water += lm - height[l]
            l += 1
        else:
            rm = max(rm, height[r])
            water += rm - height[r]
            r -= 1
    return water
'''


def gen_trap(rng):
    return [{"height": rs(rng, n, 0, hi)} for n, hi in [(8, 5), (12, 8), (20, 10), (50000, 1000)]]


TRAP_EDGE = [{"height": x} for x in [
    [0, 1, 0, 2, 1, 0, 1, 3, 2, 1, 2, 1], [4, 2, 0, 3, 2, 5], [1], [2, 0, 2],
    [3, 0, 0, 2, 0, 4], [1, 2, 3, 4], [4, 3, 2, 1], [5, 4, 1, 2], [0, 0, 0]]]

# ------------------------------------------------- 12 number-of-islands
ISLAND_SOL = '''
def num_islands(grid: List[List[int]]) -> int:
    if not grid:
        return 0
    rows, cols = len(grid), len(grid[0])
    seen = [[False] * cols for _ in range(rows)]
    count = 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == 1 and not seen[r][c]:
                count += 1
                stack = [(r, c)]
                seen[r][c] = True
                while stack:
                    x, y = stack.pop()
                    for nx, ny in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
                        if 0 <= nx < rows and 0 <= ny < cols and grid[nx][ny] == 1 and not seen[nx][ny]:
                            seen[nx][ny] = True
                            stack.append((nx, ny))
    return count
'''


def gen_island(rng):
    out = []
    for r, c, p in [(4, 5, .5), (6, 6, .4), (8, 8, .5), (10, 10, .35), (15, 15, .5), (20, 20, .45)]:
        out.append({"grid": [[1 if rng.random() < p else 0 for _ in range(c)] for _ in range(r)]})
    return out


ISLAND_EDGE = [{"grid": g} for g in [
    [[1, 1, 1, 1, 0], [1, 1, 0, 1, 0], [1, 1, 0, 0, 0], [0, 0, 0, 0, 0]],
    [[1, 1, 0, 0, 0], [1, 1, 0, 0, 0], [0, 0, 1, 0, 0], [0, 0, 0, 1, 1]],
    [[0]], [[1]], [[1, 0, 1, 0, 1]], [[1], [0], [1]], [[1, 1], [1, 1]],
    [[1, 0, 1], [0, 1, 0], [1, 0, 1]]]]

# ------------------------------------------------- 13 median-two-sorted
MEDIAN_SOL = '''
def find_median_sorted_arrays(nums1: List[int], nums2: List[int]) -> float:
    merged = []
    i = j = 0
    while i < len(nums1) and j < len(nums2):
        if nums1[i] <= nums2[j]:
            merged.append(nums1[i]); i += 1
        else:
            merged.append(nums2[j]); j += 1
    merged += nums1[i:] + nums2[j:]
    n = len(merged)
    if n % 2:
        return float(merged[n // 2])
    return (merged[n // 2 - 1] + merged[n // 2]) / 2
'''


def gen_median(rng):
    out = []
    for a, b, hi in [(5, 7, 30), (10, 3, 50), (8, 8, 100), (1, 12, 40), (50000, 50000, 10**6)]:
        out.append({"nums1": sorted(rs(rng, a, -hi, hi)), "nums2": sorted(rs(rng, b, -hi, hi))})
    return out


MEDIAN_EDGE = [{"nums1": a, "nums2": b} for a, b in [
    ([1, 3], [2]), ([1, 2], [3, 4]), ([0, 0], [0, 0]), ([], [1]), ([2], []),
    ([1, 3, 5, 7], [2, 4, 6, 8]), ([1], [1]),
    ([-5, 3, 6, 12, 15], [-12, -10, -6, -3, 4, 10]), ([1, 2, 3], [4, 5, 6, 7, 8])]]

# ------------------------------------------------- 14 product-except-self
PROD_SOL = '''
def product_except_self(nums: List[int]) -> List[int]:
    n = len(nums)
    res = [1] * n
    left = 1
    for i in range(n):
        res[i] = left
        left *= nums[i]
    right = 1
    for i in range(n - 1, -1, -1):
        res[i] *= right
        right *= nums[i]
    return res
'''


def gen_prod(rng):
    out = [{"nums": rs(rng, n, -5, 5)} for n in [4, 6, 8, 10]]
    out.append({"nums": [rng.choice([-1, 1]) for _ in range(20000)]})
    return out


PROD_EDGE = [{"nums": x} for x in [
    [1, 2, 3, 4], [-1, 1, 0, -3, 3], [2, 3], [0, 0], [1, 0], [5, 0, 2],
    [-1, -1], [1, 1, 1, 1], [2, -3, 4, -5], [0, 4, 0]]]

# ------------------------------------------------- 15 LIS
LIS_SOL = '''
def length_of_lis(nums: List[int]) -> int:
    import bisect
    tails = []
    for x in nums:
        i = bisect.bisect_left(tails, x)
        if i == len(tails):
            tails.append(x)
        else:
            tails[i] = x
    return len(tails)
'''


def gen_lis(rng):
    out = [{"nums": rs(rng, n, -20, 20)} for n in [6, 10, 15, 25]]
    out.append({"nums": rs(rng, 2000, -10**4, 10**4)})
    return out


LIS_EDGE = [{"nums": x} for x in [
    [10, 9, 2, 5, 3, 7, 101, 18], [0, 1, 0, 3, 2, 3], [7, 7, 7, 7], [1], [1, 2, 3, 4, 5],
    [5, 4, 3, 2, 1], [4, 10, 4, 3, 8, 9], [3, 5, 6, 2, 5, 4, 19, 5, 6, 7, 12], [-2, -1]]]


# ================================================================ registry
def _p(slug, title, diff, cat, statement, constraints, func, params, starter_body, sol, edge, gen):
    sig = ", ".join(params)
    return dict(
        slug=slug, title=title, difficulty=diff, category=cat,
        statement=statement.strip(), constraints=constraints.strip(),
        func=func, solution=sol, edge=edge, gen=gen,
        starter={"python": f"from typing import List\n\n\ndef {func}({sig}):\n    {starter_body}\n"},
        driver={"python": make_driver(func)},
    )


PROBLEMS = [
    _p("two-sum", "Two Sum", "Easy", "Array",
       "Given a list of integers `nums` and an integer `target`, return the indices of the two numbers that add up to `target`.\n\n"
       "Exactly one pair works. You may not use the same element twice. Return the two indices in ascending order.\n\n"
       "Example: nums = [2, 7, 11, 15], target = 9  ->  [0, 1]",
       "2 <= len(nums) <= 2000\n-10^6 <= nums[i], target <= 10^9\nExactly one valid answer exists.\nTime limit: aim for O(n).",
       "two_sum", ["nums", "target"], "pass", TWO_SUM_SOL, TWO_SUM_EDGE, gen_two_sum),

    _p("valid-parentheses", "Valid Parentheses", "Easy", "Stack",
       "Given a string `s` made only of the characters ()[]{} , return True if the brackets are valid.\n\n"
       "Brackets must close in the correct order and each close bracket must match the most recent open one.\n\n"
       "Example: s = \"()[]{}\" -> True,  s = \"(]\" -> False",
       "1 <= len(s) <= 10000",
       "is_valid", ["s"], "pass", PAREN_SOL, PAREN_EDGE, gen_paren),

    _p("valid-palindrome", "Valid Palindrome", "Easy", "String",
       "Return True if `s` is a palindrome after lowercasing it and removing every non-alphanumeric character.\n\n"
       "Example: s = \"A man, a plan, a canal: Panama\" -> True",
       "1 <= len(s) <= 100000\ns contains printable ASCII characters.",
       "is_palindrome", ["s"], "pass", PALI_SOL, PALI_EDGE, gen_pali),

    _p("climbing-stairs", "Climbing Stairs", "Easy", "Dynamic Programming",
       "You are climbing a staircase with `n` steps. Each move you may climb 1 or 2 steps. "
       "Return how many distinct ways you can reach the top.\n\nExample: n = 3 -> 3  (1+1+1, 1+2, 2+1)",
       "1 <= n <= 45",
       "climb_stairs", ["n"], "pass", STAIRS_SOL, STAIRS_EDGE, lambda rng: []),

    _p("maximum-subarray", "Maximum Subarray", "Medium", "Dynamic Programming",
       "Given an integer list `nums`, find the contiguous subarray (at least one element) with the largest sum and return that sum.\n\n"
       "Example: nums = [-2,1,-3,4,-1,2,1,-5,4] -> 6  (subarray [4,-1,2,1])",
       "1 <= len(nums) <= 50000\n-10^4 <= nums[i] <= 10^4\nTime limit: aim for O(n).",
       "max_subarray", ["nums"], "pass", MAXSUB_SOL, MAXSUB_EDGE, gen_maxsub),

    _p("binary-search", "Binary Search", "Easy", "Binary Search",
       "Given a list `nums` sorted in ascending order (all values distinct) and an integer `target`, "
       "return the index of `target`, or -1 if it is not present.\n\nExample: nums = [-1,0,3,5,9,12], target = 9 -> 4",
       "1 <= len(nums) <= 100000\nValues are distinct.\nTime limit: O(log n) expected.",
       "search", ["nums", "target"], "pass", BSEARCH_SOL, BSEARCH_EDGE, gen_bsearch),

    _p("longest-substring-without-repeating", "Longest Substring Without Repeating Characters", "Medium", "Sliding Window",
       "Given a string `s`, return the length of the longest substring that contains no repeated character.\n\n"
       "Example: s = \"abcabcbb\" -> 3  (\"abc\")",
       "1 <= len(s) <= 20000\ns may contain letters, digits, symbols and spaces.",
       "length_of_longest_substring", ["s"], "pass", LONGSUB_SOL, LONGSUB_EDGE, gen_longsub),

    _p("merge-intervals", "Merge Intervals", "Medium", "Sorting",
       "Given a list of intervals `[start, end]`, merge all overlapping intervals (touching intervals like [1,4] and [4,5] overlap) "
       "and return the result sorted by start.\n\nExample: [[1,3],[2,6],[8,10],[15,18]] -> [[1,6],[8,10],[15,18]]",
       "1 <= len(intervals) <= 5000\n0 <= start <= end <= 10^6",
       "merge", ["intervals"], "pass", MERGE_SOL, MERGE_EDGE, gen_merge),

    _p("longest-common-subsequence", "Longest Common Subsequence", "Medium", "Dynamic Programming",
       "Return the length of the longest common subsequence of strings `text1` and `text2` "
       "(characters in the same order, not necessarily contiguous). Return 0 if none.\n\nExample: \"abcde\", \"ace\" -> 3",
       "1 <= len(text1), len(text2) <= 600",
       "longest_common_subsequence", ["text1", "text2"], "pass", LCS_SOL, LCS_EDGE, gen_lcs),

    _p("coin-change", "Coin Change", "Medium", "Dynamic Programming",
       "Given a list of coin denominations `coins` (unlimited supply of each) and an integer `amount`, "
       "return the fewest coins needed to make `amount`, or -1 if impossible.\n\nExample: coins = [1,2,5], amount = 11 -> 3  (5+5+1)",
       "1 <= len(coins) <= 12\n1 <= coins[i] <= 10^4\n0 <= amount <= 10000",
       "coin_change", ["coins", "amount"], "pass", COIN_SOL, COIN_EDGE, gen_coin),

    _p("trapping-rain-water", "Trapping Rain Water", "Hard", "Two Pointers",
       "Given non-negative integers `height` representing an elevation map (each bar has width 1), "
       "return how many units of water are trapped after raining.\n\nExample: [0,1,0,2,1,0,1,3,2,1,2,1] -> 6",
       "1 <= len(height) <= 50000\n0 <= height[i] <= 10^5\nTime limit: aim for O(n).",
       "trap", ["height"], "pass", TRAP_SOL, TRAP_EDGE, gen_trap),

    _p("number-of-islands", "Number of Islands", "Medium", "Graph",
       "Given a 2D grid `grid` of 1s (land) and 0s (water), return the number of islands. "
       "An island is a group of 1s connected horizontally or vertically.\n\n"
       "Example: [[1,1,0],[0,1,0],[0,0,1]] -> 2",
       "1 <= rows, cols <= 20\ngrid[r][c] is 0 or 1.",
       "num_islands", ["grid"], "pass", ISLAND_SOL, ISLAND_EDGE, gen_island),

    _p("median-of-two-sorted-arrays", "Median of Two Sorted Arrays", "Hard", "Binary Search",
       "Given two sorted lists `nums1` and `nums2`, return the median of the combined data as a float.\n\n"
       "Example: [1,3], [2] -> 2.0     [1,2], [3,4] -> 2.5",
       "0 <= len(nums1), len(nums2) <= 50000\nAt least one list is non-empty.\nBoth lists are sorted ascending.",
       "find_median_sorted_arrays", ["nums1", "nums2"], "pass", MEDIAN_SOL, MEDIAN_EDGE, gen_median),

    _p("product-of-array-except-self", "Product of Array Except Self", "Medium", "Array",
       "Return a list `answer` where answer[i] equals the product of every element of `nums` except nums[i]. "
       "Do not use division.\n\nExample: [1,2,3,4] -> [24,12,8,6]",
       "2 <= len(nums) <= 20000\nThe product of any subset fits in a normal Python int.\nTime limit: aim for O(n).",
       "product_except_self", ["nums"], "pass", PROD_SOL, PROD_EDGE, gen_prod),

    _p("longest-increasing-subsequence", "Longest Increasing Subsequence", "Medium", "Dynamic Programming",
       "Return the length of the longest strictly increasing subsequence of `nums`.\n\n"
       "Example: [10,9,2,5,3,7,101,18] -> 4  ([2,3,7,101])",
       "1 <= len(nums) <= 2000\n-10^4 <= nums[i] <= 10^4",
       "length_of_lis", ["nums"], "pass", LIS_SOL, LIS_EDGE, gen_lis),
]


def build_tests(problem):
    """Return list of (input_json, expected_json, is_sample) for a problem."""
    ns = {}
    exec("from typing import List\n" + problem["solution"], ns)
    fn = ns[problem["func"]]
    rng = random.Random("codearena-" + problem["slug"])
    cases = list(problem["edge"]) + problem["gen"](rng)
    out = []
    for i, kwargs in enumerate(cases):
        expected = fn(**json.loads(json.dumps(kwargs)))
        out.append((json.dumps(kwargs), json.dumps(expected), i < 2))
    return out
