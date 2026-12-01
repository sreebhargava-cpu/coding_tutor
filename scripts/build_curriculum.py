"""Rebuild the checked-in 170-problem extension; no network or AI is required."""

from copy import deepcopy
from pathlib import Path
import json
from curriculum_catalog import CATALOG, PATTERNS

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "backend" / "app" / "interview_curriculum.json"

LINKED_HELPERS = """class ListNode:
    def __init__(self, value=0, next=None):
        self.val = value
        self.next = next


def linked_from_list(values):
    dummy = ListNode()
    tail = dummy
    for value in values:
        tail.next = ListNode(value)
        tail = tail.next
    return dummy.next


def linked_to_list(head):
    values = []
    while head is not None:
        values.append(head.val)
        head = head.next
    return values


"""
TREE_HELPERS = """from collections import deque


class TreeNode:
    def __init__(self, value=0, left=None, right=None):
        self.val = value
        self.left = left
        self.right = right


def tree_from_level_order(level):
    if not level or level[0] is None:
        return None
    root = TreeNode(level[0])
    queue = deque([root])
    index = 1
    while queue and index < len(level):
        node = queue.popleft()
        for side in ('left', 'right'):
            if index < len(level) and level[index] is not None:
                child = TreeNode(level[index])
                setattr(node, side, child)
                queue.append(child)
            index += 1
    return root


def tree_to_level_order(root):
    if root is None:
        return []
    queue = deque([root])
    result = []
    while queue:
        node = queue.popleft()
        result.append(node.val if node else None)
        if node:
            queue.extend((node.left, node.right))
    while result and result[-1] is None:
        result.pop()
    return result


"""


def render_catalog():
    output = []
    for spec in CATALOG:
        function = spec["id"].split("_", 1)[1]
        pattern = PATTERNS.get(function, spec["title"])
        examples = []
        tests = []
        for args, expected in spec["checks"]:
            actual = spec["oracle"](*deepcopy(args))
            assert (
                actual == expected
            ), f"{spec['id']}: example {args}: {actual!r} != {expected!r}"
            examples.append(
                f"{function}({', '.join(repr(a) for a in args)})  # Returns {expected!r}"
            )
            tests.append(
                {
                    "input": args,
                    "expected": expected,
                    "is_hidden": False,
                    "explanation": "Worked example from the problem statement.",
                }
            )
        for args in spec["boundaries"]:
            expected = spec["oracle"](*deepcopy(args))
            tests.append(
                {
                    "input": args,
                    "expected": expected,
                    "is_hidden": True,
                    "explanation": "Checks the input/output contract on an additional boundary or structural case.",
                }
            )
        helpers = ""
        representation = ""
        if spec["category"] == "Linked Lists":
            helpers = LINKED_HELPERS
            representation = "\n\n### Representation\n\nThe function receives and returns JSON-compatible values. `linked_from_list` and `linked_to_list` are supplied so you can practice real node-link operations. Node values use `.val` and links use `.next`."
        if spec["category"] == "Trees & BSTs":
            helpers = TREE_HELPERS
            representation = "\n\n### Representation\n\nThe `level` argument uses compact breadth-first order: each existing node consumes up to two child entries. `None` means a missing child. For example `[1, None, 2, 3]` gives root 1 with right child 2, whose left child is 3. Use `tree_from_level_order` and `tree_to_level_order` with the supplied `TreeNode` helpers. Return the requested serialized value, not a node object."
        bounds = "Inputs satisfy the stated contract. Unless another bound is given, flat lists and strings have at most 200 items, grids are at most 20 by 20, and graph vertex counts are at most 50. Enumeration exercises use at most 8 candidates/characters; their targets are at most 20. These are practice correctness tests, not performance benchmarks."
        output.append(
            {
                "id": spec["id"],
                "order_index": spec["order_index"],
                "title": spec["title"],
                "difficulty": spec["difficulty"],
                "category": spec["category"],
                "description": f"### Problem Statement\n\n{spec['prompt']}\n\n### Function\n\n`{function}({spec['args']})`\n\n### Examples\n\n```python\n"
                + "\n".join(examples)
                + f"\n```{representation}\n\n### Constraints\n\n{bounds}",
                "learning_objective": f"{pattern}: practice {spec['category'].lower()} by reasoning about {spec['focus']}.",
                "function_name": function,
                "starter_code": helpers
                + f"def {function}({spec['args']}):\n    # Return the value described in the problem statement.\n    pass\n",
                "test_cases": tests,
                "solution_approach": f"Reason about {spec['focus']}; preserve the stated ordering and empty-input rules.",
                "hints": [
                    f"What does a small hand-worked example of {spec['title'].lower()} tell you about the state you need?",
                    f"How could you track {spec['focus']} while processing the input?",
                    f"Trace {spec['focus']} on both supplied examples. Which update or stopping condition preserves the contract?",
                ],
                "edge_cases": [
                    {
                        "name": f"Additional case {i+1}",
                        "input_example": repr(args),
                        "why_important": f"Checks {spec['title'].lower()} beyond the two worked examples.",
                        "what_could_go_wrong": "Incorrect initialization, boundary handling, or output ordering.",
                    }
                    for i, args in enumerate(spec["boundaries"])
                ],
            }
        )
    assert len(output) == 170
    assert len({p["id"] for p in output}) == 170
    json.dumps(output, allow_nan=False)
    return output


if __name__ == "__main__":
    output = render_catalog()
    OUTPUT.write_text(
        json.dumps(output, indent=2, ensure_ascii=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(
        f'Built {len(output)} problems with {sum(len(p["test_cases"]) for p in output)} test cases: {OUTPUT.name}'
    )
