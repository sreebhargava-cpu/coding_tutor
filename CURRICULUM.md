# Interview curriculum: 200 problems

Reviewed on 2026-12-02. The original 30 IDs and exercises remain; 170 original exercises extend the catalog to 200. The new material uses familiar interview patterns and original statements, examples, and scenarios.

## Basis for coverage

- [LeetCode Top Interview 150](https://leetcode.com/studyplan/top-interview-150/) is a curated interview study plan spanning classic topics.
- [HackerRank Interview Preparation Kit](https://www.hackerrank.com/interview/interview-preparation-kit) explicitly covers arrays, hashing, sorting, strings, greedy methods, search, dynamic programming, stacks/queues, graphs, trees, linked lists, and recursion/backtracking.
- [NeetCode practice collections](https://neetcode.io/practice) provide a further reference for pattern-based interview preparation.

These are topic-selection guides, not a live ranking of company question frequency. The project does not claim that a specific employer recently asked a particular exercise. Problem statements were authored for this tutor rather than copied from these services. Familiar pattern names (for example Minimum Window Substring and House Robber) appear in the learning objective and can be searched.

## Distribution

| New topic group | Added |
| --- | ---: |
| Arrays and hashing | 20 |
| Two pointers | 10 |
| Sliding window | 10 |
| Stacks and queues | 10 |
| Binary search | 10 |
| Linked lists | 10 |
| Trees and BSTs | 20 |
| Graphs and grid traversal | 20 |
| Backtracking | 10 |
| Heaps and priority queues | 10 |
| Intervals and greedy methods | 10 |
| Dynamic programming | 20 |
| Bits and math | 10 |
| **New problems** | **170** |
| Existing foundation | 30 |
| **Total** | **200** |

The final catalog has **67 Easy (Beginner), 109 Medium (Intermediate), and 24 Hard (Advanced)** exercises. It contains **994 test cases**: 144 retained and 850 new. Difficulty labels are curriculum judgments, not scraped platform ratings.

## What each new exercise includes

- A defined function signature, return rules, input constraints, two worked examples, and explicit ordering/tie behavior where outputs could otherwise vary.
- Two manually specified example answers that independently anchor the reference implementation, plus at least three additional boundary/structural cases. Boundary expected values are produced by the reference oracle.
- Three progressive offline hints, a learning objective, and three edge-case challenges. New preset exercises work without a Gemini key.
- Compilable starter code whose placeholder cannot pass the full test set.

Input/output stays JSON-compatible. Linked-list exercises include `ListNode`, `linked_from_list`, and `linked_to_list`. Tree exercises include `TreeNode`, `tree_from_level_order`, and `tree_to_level_order`. A tree uses compact breadth-first serialization, consuming child entries only for existing nodes; `[1, None, 2, 3]` means root 1, right child 2, and 2's left child 3. Helpers are scaffolding; learners implement the requested algorithm. Tests check returned behavior, not whether a particular data structure or asymptotic complexity was used.

## Navigation and upgrades

Home supports title/topic/pattern search, topic filtering, solved/unsolved filtering, and 24-card pages. Displayed totals come from the API, including the actual preset count. These are also ordinary preset problems available to the learning path, tutor, visualizer, notebook, and classroom assignments.

Restarting the backend seeds missing IDs and refreshes canonical preset content. It keeps existing attempts, accounts, custom questions, and problem IDs. Repeated seeding is idempotent. Listing problems aggregates per-user statistics once rather than issuing two queries per problem.

## Rebuilding and verification

```sh
python scripts/build_curriculum.py
python -m pytest backend/tests -q
cd frontend
npm run build
npm run test:e2e
npm run test:production
```

`backend/app/interview_curriculum.json` is the checked-in runtime data. `scripts/curriculum_catalog.py` contains authoring metadata and reference oracles; the API never imports or sends this module. `scripts/build_curriculum.py` checks all fixed example answers before regenerating the JSON. Oracles favor clarity on small inputs and are not promised optimal solutions.

Tests check all 170 starters, signatures, examples, hints, expected results, deterministic JSON regeneration, all 200 API details, and a 30-to-200 database upgrade preserving user work. Browser checks exercise filters/pagination and execute all 850 new cases with the real Pyodide interpreter. Existing learner and teacher workflows remain covered. These are correctness tests, not a proof of algorithmic optimality or a benchmark of interview readiness.
