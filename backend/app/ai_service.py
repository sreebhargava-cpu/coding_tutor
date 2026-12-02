import ast
import difflib
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, Generator, List, Optional, Tuple

from .config import settings
from .schemas import (
    CodeQualityResponse,
    ConceptTurn,
    EdgeCaseItem,
    EdgeCaseResponse,
    ExplainConceptResponse,
    ExplainErrorResponse,
    HintResponse,
)

logger = logging.getLogger("ai_service")

# Cached Gemini client keyed by API key so env/test overrides take effect cleanly.
_gemini_client = None
_gemini_client_key: Optional[str] = None

_BUILTIN_NAMES = {
    "abs", "all", "any", "bin", "bool", "bytearray", "bytes", "callable", "chr",
    "classmethod", "complex", "dict", "dir", "divmod", "enumerate", "eval",
    "filter", "float", "format", "frozenset", "getattr", "globals", "hasattr",
    "hash", "hex", "id", "input", "int", "isinstance", "issubclass", "iter",
    "len", "list", "locals", "map", "max", "min", "next", "object", "oct",
    "open", "ord", "pow", "print", "property", "range", "repr", "reversed",
    "round", "set", "setattr", "slice", "sorted", "staticmethod", "str", "sum",
    "super", "tuple", "type", "vars", "zip",
}

_CONVENTIONAL_SHORT_NAMES = {
    "i", "j", "k", "n", "m", "x", "y", "z", "a", "b", "c", "s", "t", "v", "p", "q", "r", "_"
}

_QUALITY_RUBRIC_MAX: Dict[str, int] = {
    "syntax_and_completeness": 20,
    "naming_and_clarity": 20,
    "structure_and_modularity": 20,
    "readability_and_formatting": 20,
    "pythonic_idioms_and_safety": 20,
}


@dataclass
class GeminiCallResult:
    text: Optional[str]
    error_reason: Optional[str] = None
    latency_ms: float = 0.0
    model: str = ""


def _resolve_api_key() -> str:
    return (settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY", "")).strip()


def _resolve_model() -> str:
    return (os.environ.get("GEMINI_MODEL") or settings.GEMINI_MODEL or "gemini-3.5-flash-lite").strip()


def get_gemini_client():
    """Return a configured google-genai client, or None if no API key is set."""
    global _gemini_client, _gemini_client_key
    api_key = _resolve_api_key()
    if not api_key:
        _gemini_client = None
        _gemini_client_key = None
        return None
    if _gemini_client is None or _gemini_client_key != api_key:
        try:
            from google import genai
            from google.genai import types

            timeout_ms = max(3000, int(settings.GEMINI_TIMEOUT_SECONDS * 1000))
            # Disable SDK's hidden 5-attempt 60s exponential retry so retries stay fast & bounded.
            _gemini_client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    timeout=timeout_ms,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
            _gemini_client_key = api_key
        except Exception as e:
            logger.warning(f"Failed to initialize google-genai client: {e}")
            _gemini_client = None
            _gemini_client_key = None
            return None
    return _gemini_client


def _classify_gemini_error(exc: Exception) -> Tuple[str, bool, bool]:
    """Return (user_friendly_reason, is_retryable, is_config_rejection)."""
    msg = str(exc)
    lower = msg.lower()
    if "api_key_invalid" in lower or "api key not valid" in lower or "401" in lower or "403" in lower:
        return ("Gemini API authentication failed (check API key).", False, False)
    if "429" in lower or "resource_exhausted" in lower or "quota" in lower:
        return ("Gemini API rate limit reached (429).", True, False)
    if "503" in lower or "unavailable" in lower or "high demand" in lower:
        return ("Gemini API is temporarily overloaded (503).", True, False)
    if "504" in lower or "deadline" in lower or "timed out" in lower or "timeout" in lower:
        return ("Gemini API request timed out.", True, False)
    if "400" in lower or "invalid_argument" in lower:
        is_cfg = any(tok in lower for tok in ("thinking", "response_mime_type", "json"))
        return (f"Gemini rejected request parameters: {msg[:120]}", False, is_cfg)
    if any(tok in lower for tok in ("connect", "network", "dns", "ssl", "reset", "eof")):
        return ("Network error reaching Gemini API.", True, False)
    return (f"Gemini API error: {msg[:120]}", False, False)


def _build_generation_config(
    system_instruction: str,
    temperature: float,
    max_output_tokens: int,
    expect_json: bool = False,
    use_thinking_budget: bool = True,
    thinking_budget: int = 0,
):
    from google.genai import types

    model_name = _resolve_model().removeprefix("models/")
    # Newer Flash models reject the legacy sampling and thinking-budget flags.
    # Keep their defaults while preserving the existing Gemini 2.5 controls.
    legacy_controls = model_name.startswith("gemini-2.5-")
    kwargs: Dict[str, Any] = {"max_output_tokens": max_output_tokens}
    if legacy_controls:
        kwargs["temperature"] = temperature
    if system_instruction:
        kwargs["system_instruction"] = system_instruction
    if expect_json:
        kwargs["response_mime_type"] = "application/json"
    if use_thinking_budget and legacy_controls:
        kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=thinking_budget)
    return types.GenerateContentConfig(**kwargs)


def call_gemini_detailed(
    prompt: str,
    system_instruction: str = "",
    *,
    temperature: float = 0.25,
    max_output_tokens: int = 500,
    expect_json: bool = False,
    thinking_budget: int = 0,
) -> GeminiCallResult:
    """Query Gemini with bounded timeout, fast controlled retries, and error classification."""
    client = get_gemini_client()
    model = _resolve_model()
    if not client:
        return GeminiCallResult(text=None, error_reason="Gemini API key not configured.", model=model)

    max_attempts = max(1, min(3, settings.GEMINI_MAX_RETRIES))
    use_thinking = True
    use_json_mime = expect_json
    last_reason = "Gemini API unavailable."
    start = time.perf_counter()

    for attempt in range(max_attempts):
        try:
            cfg = _build_generation_config(
                system_instruction=system_instruction,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                expect_json=use_json_mime,
                use_thinking_budget=use_thinking,
                thinking_budget=thinking_budget,
            )
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=cfg,
            )
            text = getattr(response, "text", None)
            elapsed = round((time.perf_counter() - start) * 1000, 1)
            if text and text.strip():
                return GeminiCallResult(text=text, latency_ms=elapsed, model=model)
            last_reason = "Gemini returned an empty response."
        except Exception as exc:
            reason, retryable, is_cfg = _classify_gemini_error(exc)
            last_reason = reason
            logger.warning(f"Gemini call attempt {attempt + 1}/{max_attempts} failed: {reason}")
            if is_cfg and (use_thinking or use_json_mime):
                # Retry immediately without model-specific optional flags.
                use_thinking = False
                use_json_mime = False
                continue
            if not retryable or attempt + 1 >= max_attempts:
                break
            time.sleep(0.45 * (attempt + 1))

    elapsed = round((time.perf_counter() - start) * 1000, 1)
    return GeminiCallResult(text=None, error_reason=last_reason, latency_ms=elapsed, model=model)


def call_gemini(prompt: str, system_instruction: str = "") -> Optional[str]:
    """Backward-compatible wrapper returning response text or None."""
    return call_gemini_detailed(prompt, system_instruction=system_instruction).text


def stream_gemini_text(
    prompt: str,
    system_instruction: str = "",
    *,
    temperature: float = 0.35,
    max_output_tokens: int = 1100,
    thinking_budget: int = 0,
) -> Generator[Tuple[str, Optional[str]], None, None]:
    """Yield (chunk_text, error_reason) pairs from Gemini streaming API."""
    client = get_gemini_client()
    model = _resolve_model()
    if not client:
        yield ("", "Gemini API key not configured.")
        return

    use_thinking = True
    for attempt in range(2):
        try:
            cfg = _build_generation_config(
                system_instruction=system_instruction,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                expect_json=False,
                use_thinking_budget=use_thinking,
                thinking_budget=thinking_budget,
            )
            emitted = False
            for chunk in client.models.generate_content_stream(
                model=model,
                contents=prompt,
                config=cfg,
            ):
                txt = getattr(chunk, "text", None)
                if txt:
                    emitted = True
                    yield (txt, None)
            if not emitted:
                yield ("", "Gemini returned an empty stream.")
            return
        except Exception as exc:
            reason, retryable, is_cfg = _classify_gemini_error(exc)
            logger.warning(f"Gemini stream attempt {attempt + 1} failed: {reason}")
            if is_cfg and use_thinking:
                use_thinking = False
                continue
            if retryable and attempt == 0:
                time.sleep(0.4)
                continue
            yield ("", reason)
            return


def extract_json(raw_text: Optional[str]) -> Optional[Dict[str, Any]]:
    """Extract JSON object from model response even if surrounded by markdown fences."""
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
        if match:
            cleaned = match.group(1).strip()
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except Exception:
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if match:
            try:
                obj = json.loads(match.group(0))
                return obj if isinstance(obj, dict) else None
            except Exception:
                pass
    return None


def _clip_text(text: str, max_chars: int = 800) -> str:
    if not text:
        return ""
    text = text.strip()
    return text if len(text) <= max_chars else text[: max_chars - 3] + "..."


def _numbered_code_window(
    code: str,
    center_line: Optional[int] = None,
    max_lines: int = 75,
) -> str:
    """Format code with 1-based line numbers, focusing around center_line if very long."""
    lines = code.splitlines()
    if not lines:
        return ""
    if len(lines) <= max_lines:
        return "\n".join(f"{i}: {line}" for i, line in enumerate(lines, 1))
    if center_line and 1 <= center_line <= len(lines):
        half = max_lines // 2
        start = max(1, center_line - half)
        end = min(len(lines), start + max_lines - 1)
        start = max(1, end - max_lines + 1)
        snippet = "\n".join(f"{i}: {lines[i - 1]}" for i in range(start, end + 1))
        return f"# Showing lines {start}-{end} of {len(lines)}\n{snippet}"
    head = "\n".join(f"{i}: {lines[i - 1]}" for i in range(1, max_lines + 1))
    return f"{head}\n# ... ({len(lines) - max_lines} more lines omitted)"


def _summarize_execution_result(execution_result: Optional[Dict[str, Any]]) -> str:
    """Build a compact summary of execution status without bloating tokens."""
    if not execution_result:
        return "Not executed yet."
    parts = [f"status={execution_result.get('status', 'unknown')}"]
    if execution_result.get("error_type"):
        parts.append(
            f"error={execution_result.get('error_type')}: {_clip_text(str(execution_result.get('error_message', '')), 200)}"
        )
    if execution_result.get("error_line"):
        parts.append(f"line={execution_result.get('error_line')}")
    total = execution_result.get("total_tests", 0)
    if total:
        parts.append(f"tests={execution_result.get('passed_tests', 0)}/{total}")
    failing = next(
        (t for t in execution_result.get("test_results", []) if not t.get("passed")),
        None,
    )
    if failing:
        parts.append(
            "first_fail=("
            f"in={_clip_text(str(failing.get('input_str', '')), 80)}, "
            f"exp={_clip_text(str(failing.get('expected_str', '')), 80)}, "
            f"got={_clip_text(str(failing.get('actual_str') or failing.get('error') or ''), 80)})"
        )
    stderr = _clip_text(str(execution_result.get("stderr") or ""), 200)
    if stderr:
        parts.append(f"stderr={stderr}")
    return " | ".join(parts)


# ==============================================================================
# 1. SOCRATIC DEBUGGING & ADAPTIVE 3-LEVEL HINT SYSTEM
# ==============================================================================

def generate_socratic_hint(
    problem_title: str,
    problem_desc: str,
    learning_obj: str,
    student_code: str,
    execution_result: Optional[Dict[str, Any]],
    hint_level: int,
    previous_hints: List[str],
    student_weaknesses: Optional[List[str]] = None,
) -> HintResponse:
    """
    Produces adaptive Socratic hints:
    - Level 1: Conceptual question
    - Level 2: Directional clue
    - Level 3: Specific guidance
    NEVER reveals the complete solution or corrected code.
    """
    hint_level = max(1, min(3, int(hint_level)))
    weakness_str = ", ".join((student_weaknesses or [])[:2])
    recent_prev = [_clip_text(h, 140) for h in (previous_hints or [])[-2:]]
    err_line = (execution_result or {}).get("error_line")

    system_prompt = (
        "You are a Socratic Python tutor. Guide the student to find bugs on their own.\n"
        "Rules: NEVER write corrected solution code or say 'change line X to Y'. "
        "Match hint level: 1=broad conceptual question, 2=directional clue pointing to variable/block, "
        "3=specific state/boundary guidance without giving the fix. Return valid JSON only."
    )

    prompt = (
        f"Problem: {problem_title} | Goal: {_clip_text(learning_obj, 180)}\n"
        f"Summary: {_clip_text(problem_desc, 420)}\n"
        + (f"Weaknesses: {weakness_str}\n" if weakness_str else "")
        + f"Code:\n```python\n{_numbered_code_window(student_code, err_line, max_lines=65)}\n```\n"
        f"Execution: {_summarize_execution_result(execution_result)}\n"
        f"Hint Level: {hint_level}/3 | Prior hints: {json.dumps(recent_prev)}\n"
        "JSON keys: bug_category (syntax_error|variable_error|conditional_logic|loops|indexing|functions|data_structures|type_error|logical_error|edge_case), "
        "hint_title, socratic_question, hint_body, targeted_line (int or null)."
    )

    result = call_gemini_detailed(
        prompt,
        system_instruction=system_prompt,
        temperature=0.3,
        max_output_tokens=380,
        expect_json=True,
        thinking_budget=0,
    )
    parsed = extract_json(result.text)

    if parsed and isinstance(parsed.get("socratic_question"), str) and parsed["socratic_question"].strip():
        line_count = max(1, len(student_code.splitlines()))
        raw_line = parsed.get("targeted_line")
        valid_line = raw_line if isinstance(raw_line, int) and 1 <= raw_line <= line_count else None
        return HintResponse(
            bug_category=str(parsed.get("bug_category") or "logical_error"),
            hint_level=hint_level,
            hint_title=str(parsed.get("hint_title") or f"Level {hint_level} Hint"),
            socratic_question=parsed["socratic_question"].strip(),
            hint_body=str(parsed.get("hint_body") or "Trace your variables step by step.").strip(),
            targeted_line=valid_line,
            should_reveal_solution=False,
            next_hint_available=(hint_level < 3),
            source="gemini",
            is_fallback=False,
            fallback_reason=None,
        )

    fallback = _fallback_socratic_hint(student_code, execution_result, hint_level, problem_title)
    fallback.is_fallback = True
    fallback.source = "fallback"
    fallback.fallback_reason = result.error_reason or "Gemini returned an invalid hint format."
    return fallback


def _fallback_socratic_hint(
    student_code: str,
    execution_result: Optional[Dict[str, Any]],
    hint_level: int,
    problem_title: str,
) -> HintResponse:
    """Rule-based Socratic hints when offline or Gemini fails."""
    status = (execution_result or {}).get("status", "")
    err_type = (execution_result or {}).get("error_type", "")
    err_msg = (execution_result or {}).get("error_message", "")
    err_line = (execution_result or {}).get("error_line")

    category = "logical_error"
    title = "Investigating Behavior"
    question = "What values do your variables hold when your code executes?"
    body = f"Trace your code for {problem_title} step by step on a small input."

    if err_type == "IndexError" or "index" in err_msg.lower():
        category = "indexing"
        title = "List Index Boundary"
        if hint_level == 1:
            question = "How many elements are in your collection, and what is the valid index of the last item?"
            body = "Python uses zero-based indexing: N items have valid indices 0 through N - 1."
        elif hint_level == 2:
            question = "At what iteration or offset does your index reach or exceed the collection length?"
            body = "Check your loop range or index arithmetic before accessing the item."
        else:
            question = "Could your index be reaching `len(collection)` instead of stopping at `len(collection) - 1`?"
            body = f"Inspect line {err_line or 'of the indexing operation'} to verify the upper bound."

    elif err_type == "TypeError" or "type" in err_msg.lower():
        category = "type_error"
        title = "Data Type Compatibility"
        if hint_level == 1:
            question = "What data types are you combining or passing into this operation?"
            body = "Operators and functions behave differently across numbers, strings, lists, and `None`."
        elif hint_level == 2:
            question = "Is one of your variables holding `None` or text where a number or sequence was expected?"
            body = "Trace what each expression returns right before the operation."
        else:
            question = "Do you need an explicit conversion (like `int()` or `str()`) or did a function miss a `return`?"
            body = f"Check the types evaluated on line {err_line or 'where the error occurred'}."

    elif err_type in ("NameError", "UnboundLocalError") or "is not defined" in err_msg.lower():
        category = "variable_error"
        title = "Variable Scope & Definition"
        if hint_level == 1:
            question = "Has this name been assigned in the current scope before your code reads it?"
            body = "Variables must be defined before they are read, and local scope separates function variables."
        elif hint_level == 2:
            question = "Does the spelling and capitalization match where the variable was defined?"
            body = "Python identifiers are case-sensitive; compare definition and usage letter by letter."
        else:
            question = "Is the variable only assigned inside one `if` branch or loop that might not run?"
            body = f"Inspect line {err_line or 'indicated in the error'} and verify initialization on every path."

    elif status == "syntax_error" or err_type in ("SyntaxError", "IndentationError"):
        category = "syntax_error"
        title = "Python Syntax Structure"
        if hint_level == 1:
            question = "Does every header (`def`, `if`, `for`, `while`) and expression follow Python grammar?"
            body = "Look for colons `:`, balanced brackets `() [] {}`, matching quotes, and consistent indentation."
        elif hint_level == 2:
            question = "Check both the reported line and the line right above it—is punctuation unclosed or missing?"
            body = "Python often reports a syntax error on the line right after an unclosed bracket or missing colon."
        else:
            question = "Look at the end of the previous line and the start of the flagged line. What delimiter or indent is off?"
            body = f"Carefully inspect lines {max(1, (err_line or 2) - 1)}–{err_line or 'flagged'}."

    elif status == "wrong_answer":
        category = "logical_error"
        title = "Expected vs Actual Output"
        if hint_level == 1:
            question = "How does your actual output on the first failing test compare to the expected output?"
            body = "Compare both the value and its type (e.g., list vs int, float vs int, None vs value)."
        elif hint_level == 2:
            question = "Does your function `return` the final value on all paths rather than printing or returning early?"
            body = "Tests check the returned value, and a `return` inside a loop exits on the very first iteration."
        else:
            question = "Hand-trace the first failing test input line by line. Where does state diverge from your expectation?"
            body = "Verify your loop bounds, conditional comparisons, and boundary inputs (empty, 0, negative)."

    return HintResponse(
        bug_category=category,
        hint_level=hint_level,
        hint_title=title,
        socratic_question=question,
        hint_body=body,
        targeted_line=err_line,
        should_reveal_solution=False,
        next_hint_available=(hint_level < 3),
        source="fallback",
        is_fallback=True,
    )


# ==============================================================================
# 2. CONTEXTUAL ERROR EXPLANATION (Section 9)
# ==============================================================================

def _parse_error_details(
    student_code: str,
    error_type: str,
    error_message: str,
    error_line: Optional[int],
    traceback_text: Optional[str] = None,
) -> Tuple[str, str, Optional[int]]:
    """Normalize exception type, message, and 1-based line number from traceback/inputs."""
    lines = student_code.splitlines()
    norm_type = (error_type or "").strip()
    norm_msg = (error_message or "").strip()
    norm_line = error_line if isinstance(error_line, int) and error_line >= 1 else None

    if traceback_text:
        tb_lines = re.findall(r'File\s+"<student_code>",\s+line\s+(\d+)', traceback_text)
        if not tb_lines:
            tb_lines = re.findall(r'line\s+(\d+)', traceback_text)
        if tb_lines and norm_line is None:
            try:
                norm_line = int(tb_lines[-1])
            except ValueError:
                pass
        exc_match = re.findall(r'([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))\s*:\s*(.+)', traceback_text)
        if exc_match:
            parsed_type, parsed_msg = exc_match[-1]
            if not norm_type or norm_type == "ExecutionError":
                norm_type = parsed_type.strip()
            if not norm_msg:
                norm_msg = parsed_msg.strip()

    if (not norm_type or norm_type == "ExecutionError") and ":" in norm_msg:
        head, tail = norm_msg.split(":", 1)
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)", head.strip()):
            norm_type = head.strip()
            norm_msg = tail.strip()

    if not norm_type:
        norm_type = "RuntimeError"

    if norm_line is not None and lines:
        norm_line = max(1, min(len(lines), norm_line))
    elif norm_line is not None and not lines:
        norm_line = None

    return norm_type, norm_msg, norm_line


def _extract_code_snippet(student_code: str, center_line: Optional[int], radius: int = 2) -> str:
    lines = student_code.splitlines()
    if not lines:
        return ""
    if center_line and 1 <= center_line <= len(lines):
        start = max(1, center_line - radius)
        end = min(len(lines), center_line + radius)
    else:
        start = 1
        end = min(len(lines), 8)
    out = []
    for ln in range(start, end + 1):
        prefix = ">>" if center_line == ln else "  "
        out.append(f"{prefix} {ln:>3}: {lines[ln - 1]}")
    return "\n".join(out)


def _analyze_python_error_locally(
    student_code: str,
    error_type: str,
    error_message: str,
    error_line: Optional[int],
) -> Dict[str, Any]:
    """Produce accurate, code-grounded local explanation for Python errors."""
    lines = student_code.splitlines()
    offending_line = lines[error_line - 1].strip() if error_line and 1 <= error_line <= len(lines) else ""
    prev_line = lines[error_line - 2].strip() if error_line and error_line >= 2 and error_line - 1 <= len(lines) else ""
    loc_label = f"line {error_line}" if error_line else "your code"

    # Syntax & Indentation Errors
    if error_type in ("SyntaxError", "IndentationError", "TabError"):
        why_detail = f"On {loc_label}"
        if offending_line:
            why_detail += f" (`{offending_line}`)"
        hint_steps = [
            f"Inspect {loc_label} and the line right before it (`{prev_line or 'start of file'}`).",
            "Check for a missing colon `:`, unclosed quotes, or unmatched `()`, `[]`, `{}`.",
        ]
        if error_type in ("IndentationError", "TabError"):
            summary = "Python found inconsistent or unexpected spacing at the start of a line."
            what = "Python uses indentation to determine which statements belong inside a function, loop, or `if` block."
            why_detail += ", the indentation level does not match the surrounding block (or mixes tabs and spaces)."
            hint_steps = [
                f"Check the leading spaces on {loc_label} compared to the block header above it.",
                "Use 4 spaces consistently for each indented block and avoid mixing tabs with spaces.",
            ]
            question = "Which block (`def`, `if`, `for`, `while`) should this line belong to, and does its indentation match?"
        else:
            summary = "Python could not parse the grammar of your code before running it."
            what = f"The Python parser stopped at {loc_label} because a statement or expression is structurally incomplete."
            if re.match(r"^(def|if|elif|else|for|while|try|except|finally|with|class)\b", offending_line) and not offending_line.endswith(":"):
                why_detail += ", a block header is missing its trailing colon `:`."
            elif re.match(r"^(if|elif|while)\b.*[^=!<>]=[^=]", offending_line):
                why_detail += ", `=` (assignment) appears in a condition where `==` (comparison) is expected."
            elif prev_line.count("(") > prev_line.count(")") or prev_line.count("[") > prev_line.count("]"):
                why_detail = f"The previous line (`{prev_line}`) has an unclosed bracket or parenthesis, causing the parser to fail on {loc_label}."
            else:
                why_detail += f": {error_message or 'invalid Python syntax'}."
            question = "Reading from the line above down to the flagged line, what punctuation, keyword, or operator is out of place?"
        return {
            "summary": summary,
            "what": what,
            "why": why_detail,
            "question": question,
            "cat": "syntax_error",
            "steps": hint_steps,
        }

    if error_type in ("NameError", "UnboundLocalError"):
        m = re.search(r"name '([^']+)' is not defined|local variable '([^']+)'", error_message)
        ident = (m.group(1) or m.group(2)) if m else ""
        if error_type == "UnboundLocalError":
            summary = f"Python treated `{ident or 'this variable'}` as a local variable before it was assigned inside the function."
            what = "When a function assigns to a name anywhere in its body, Python requires that name to be assigned before it is read."
            why = f"On {loc_label}, `{ident}` is read before its local assignment runs (or a conditional branch skipped assigning it)."
            steps = [
                f"Search the function for every assignment to `{ident}`.",
                "Ensure it has an initial value before any read, or use `global`/`nonlocal` only if modifying an outer variable intentionally.",
            ]
        else:
            defined = set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", student_code)) | _BUILTIN_NAMES
            candidates = [c for c in defined if c != ident]
            close = difflib.get_close_matches(ident, candidates, n=2, cutoff=0.65) if ident else []
            suggestion = f" Did you mean {', '.join(f'`{c}`' for c in close)}?" if close else ""
            summary = f"Python encountered `{ident or 'a variable name'}` which has not been defined in this scope."
            what = "Every variable or function name must be defined before Python evaluates it."
            why = f"On {loc_label}" + (f" (`{offending_line}`)" if offending_line else "") + f", `{ident or 'the name'}` was not yet assigned or was misspelled.{suggestion}"
            steps = [
                f"Verify the spelling and capitalization of `{ident or 'the identifier'}` on {loc_label}.",
                "Check that the line defining it actually executes before this line (not skipped by an `if` branch or defined inside another function).",
            ]
        return {
            "summary": summary,
            "what": what,
            "why": why,
            "question": "Where should this name be initialized before it is used, and does its spelling match everywhere?",
            "cat": "variable_error",
            "steps": steps,
        }

    if error_type == "IndexError":
        summary = "Your code tried to access a position in a sequence that does not exist."
        what = "Sequences like lists and strings only allow indices from `0` up to `len(seq) - 1` (or `-1` down to `-len(seq)`)."
        why = f"On {loc_label}" + (f" (`{offending_line}`)" if offending_line else "") + ", the index went past the end of the list/string (or accessed an empty collection)."
        return {
            "summary": summary,
            "what": what,
            "why": why,
            "question": "What is the length of the sequence right before this line, and could the input be empty or your loop go one step too far?",
            "cat": "indexing",
            "steps": [
                "Print or trace `len(sequence)` and the index value right before the failing line.",
                "Check whether `range(...)` or `i + 1` reaches `len(sequence)` or if an empty input `[]` triggers index `0`.",
            ],
        }

    if error_type == "KeyError":
        summary = "Your code looked up a dictionary key that is not present."
        what = "Bracket lookup `d[key]` raises `KeyError` immediately when `key` is missing from `d`."
        why = f"On {loc_label}" + (f" (`{offending_line}`)" if offending_line else "") + f", the key {error_message or 'requested'} was not found in the dictionary."
        return {
            "summary": summary,
            "what": what,
            "why": why,
            "question": "How can you check whether the key exists or provide a default value before reading it?",
            "cat": "data_structures",
            "steps": [
                "Inspect what keys are actually in the dictionary before this line.",
                "Consider guarding with `if key in my_dict:` or using `my_dict.get(key, default)`.",
            ],
        }

    if error_type == "TypeError":
        lower_msg = error_message.lower()
        if "nonetype" in lower_msg:
            why_extra = "One of your values is `None` (often from a function missing a `return` or an in-place method like `.sort()`/`.append()`)."
        elif "not subscriptable" in lower_msg:
            why_extra = "You used `[...]` indexing on a value (such as an `int` or `None`) that does not support indexing."
        elif "not callable" in lower_msg:
            why_extra = "You placed `(...)` after a value that is not a function (maybe a variable shadowed a function name)."
        elif "not iterable" in lower_msg:
            why_extra = "You tried to loop over or unpack a single value (like an `int` or `None`) instead of a sequence."
        else:
            why_extra = error_message or "The operand or argument types do not match what the operation expects."
        return {
            "summary": "An operation or function received a value of an incompatible data type.",
            "what": "Python checks that operators and function calls receive compatible types at runtime.",
            "why": f"On {loc_label}" + (f" (`{offending_line}`)" if offending_line else "") + f": {why_extra}",
            "question": "What exact `type(...)` does each variable or expression on this line evaluate to?",
            "cat": "type_error",
            "steps": [
                f"Check the data type of each variable used on {loc_label}.",
                "Verify that helper functions `return` a value instead of implicitly returning `None`.",
            ],
        }

    if error_type == "ValueError":
        return {
            "summary": "A function received the right type of data, but an invalid value.",
            "what": "Operations like `int('abc')`, `list.remove(x)`, or unpacking mismatched lengths raise `ValueError`.",
            "why": f"On {loc_label}" + (f" (`{offending_line}`)" if offending_line else "") + f", Python rejected the value: {error_message or 'invalid value'}.",
            "question": "What actual value was passed in when this line ran, and why didn't it fit the expected format or range?",
            "cat": "type_error",
            "steps": [
                f"Inspect the input value arriving at {loc_label}.",
                "Check edge cases like empty strings, non-numeric characters, or missing items.",
            ],
        }

    if error_type == "AttributeError":
        extra = " Notice that `NoneType` usually means a previous call returned `None` (for example missing `return` or `lst = lst.sort()`)." if "NoneType" in error_message else ""
        return {
            "summary": "Your code tried to access a method or attribute that this object type does not have.",
            "what": "Each Python type supports specific methods (e.g., lists have `.append()`, strings have `.split()`).",
            "why": f"On {loc_label}" + (f" (`{offending_line}`)" if offending_line else "") + f": {error_message}.{extra}",
            "question": "What type is the object before the `.`, and does that type actually define that method?",
            "cat": "type_error",
            "steps": [
                "Check the type of the expression to the left of the dot `.`.",
                "Verify you didn't assign the return value of an in-place method like `.append()` or `.sort()` (which return `None`).",
            ],
        }

    if error_type == "ZeroDivisionError":
        return {
            "summary": "Your code attempted to divide or take modulo by zero.",
            "what": "Division (`/`, `//`) and modulo (`%`) are undefined when the right-hand divisor equals `0`.",
            "why": f"On {loc_label}" + (f" (`{offending_line}`)" if offending_line else "") + ", the divisor evaluated to `0`.",
            "question": "Under what input or loop state can the denominator become `0`, and how should that case be handled first?",
            "cat": "edge_case",
            "steps": [
                f"Identify the divisor expression on {loc_label}.",
                "Add a guard checking `== 0` before performing the division or handle empty-count inputs.",
            ],
        }

    if error_type == "RecursionError":
        return {
            "summary": "A function called itself too many times without reaching a stopping condition.",
            "what": "Python limits call stack depth (usually ~1000 nested calls) to prevent crashing memory.",
            "why": f"On {loc_label}" + (f" (`{offending_line}`)" if offending_line else "") + ", the recursive call never reached its base case (or didn't move closer to it).",
            "question": "What is your base case, and does every recursive call strictly shrink the problem toward it?",
            "cat": "functions",
            "steps": [
                "Verify the base case condition runs BEFORE the recursive call.",
                "Trace a tiny input (like `0` or `1`) to make sure the argument actually changes toward the base case.",
            ],
        }

    if error_type in ("Timeout", "Cancelled") or "timed out" in error_message.lower():
        return {
            "summary": "Your program ran for too long and was stopped (likely an infinite loop).",
            "what": "Execution exceeded the time limit because a loop or recursion kept running without terminating.",
            "why": "A `while` loop condition stayed `True`, a loop counter didn't advance, or recursion grew unboundedly.",
            "question": "Which variable controls your loop exit, and is it guaranteed to change on every iteration?",
            "cat": "loops",
            "steps": [
                "Check every `while` loop to confirm the condition variable updates on all branches.",
                "Trace the loop for 3 iterations on paper or use Visualize execution.",
            ],
        }

    return {
        "summary": f"Your program raised `{error_type}` while executing.",
        "what": error_message or "An unhandled runtime exception stopped execution.",
        "why": f"On {loc_label}" + (f" (`{offending_line}`)" if offending_line else "") + ", Python encountered a condition it could not proceed past.",
        "question": "What assumption did your code make about the inputs or variables right before this line?",
        "cat": "runtime_error",
        "steps": [
            f"Inspect the variable values right before {loc_label}.",
            "Test with the smallest failing input to isolate the trigger.",
        ],
    }


def explain_runtime_error(
    problem_title: str,
    student_code: str,
    error_type: str,
    error_message: str,
    error_line: Optional[int],
    traceback_text: Optional[str] = None,
) -> ExplainErrorResponse:
    """Translates Python syntax/runtime errors into contextual, student-friendly explanations."""
    norm_type, norm_msg, norm_line = _parse_error_details(
        student_code, error_type, error_message, error_line, traceback_text
    )
    local = _analyze_python_error_locally(student_code, norm_type, norm_msg, norm_line)
    snippet = _extract_code_snippet(student_code, norm_line)

    system_prompt = (
        "You are an encouraging Python debugging tutor. Explain the exact error clearly without giving away the full corrected solution.\n"
        "Base your explanation strictly on the code and error provided; never fabricate line numbers or symbols. Return valid JSON only."
    )
    prompt = (
        f"Problem: {problem_title}\n"
        f"Error: {norm_type}: {_clip_text(norm_msg, 240)} | Line: {norm_line}\n"
        f"Code window:\n```python\n{snippet or _numbered_code_window(student_code, norm_line, 40)}\n```\n"
        + (f"Full code:\n```python\n{_numbered_code_window(student_code, norm_line, 45)}\n```\n" if len(student_code.splitlines()) > 5 else "")
        + "Return JSON with keys: friendly_summary, what_happened, why_it_happened, guiding_question, "
        "bug_category (syntax_error|variable_error|indexing|type_error|data_structures|edge_case|functions|loops|runtime_error), "
        "debugging_steps (array of 2-3 short steps without writing the fixed code)."
    )

    result = call_gemini_detailed(
        prompt,
        system_instruction=system_prompt,
        temperature=0.25,
        max_output_tokens=480,
        expect_json=True,
        thinking_budget=0,
    )
    parsed = extract_json(result.text)

    if parsed and isinstance(parsed.get("friendly_summary"), str) and parsed["friendly_summary"].strip():
        steps = parsed.get("debugging_steps")
        valid_steps = [str(s).strip() for s in steps if str(s).strip()][:4] if isinstance(steps, list) else local["steps"]
        return ExplainErrorResponse(
            error_type=norm_type,
            friendly_summary=parsed["friendly_summary"].strip(),
            what_happened=str(parsed.get("what_happened") or local["what"]).strip(),
            why_it_happened=str(parsed.get("why_it_happened") or local["why"]).strip(),
            guiding_question=str(parsed.get("guiding_question") or local["question"]).strip(),
            bug_category=str(parsed.get("bug_category") or local["cat"]).strip(),
            relevant_line=norm_line,
            code_snippet=snippet,
            debugging_steps=valid_steps or local["steps"],
            source="gemini",
            is_fallback=False,
            fallback_reason=None,
        )

    return ExplainErrorResponse(
        error_type=norm_type,
        friendly_summary=local["summary"],
        what_happened=local["what"],
        why_it_happened=local["why"],
        guiding_question=local["question"],
        bug_category=local["cat"],
        relevant_line=norm_line,
        code_snippet=snippet,
        debugging_steps=local["steps"],
        source="local_analyzer",
        is_fallback=True,
        fallback_reason=result.error_reason or "Gemini unavailable; using local Python error analyzer.",
    )


# ==============================================================================
# 3. FLEXIBLE CONCEPT EXPLANATION & CS ASSISTANT (Section 14)
# ==============================================================================

_CONCEPT_KNOWLEDGE_BASE: Dict[str, Dict[str, Any]] = {
    "recursion": {
        "name": "Recursion",
        "explanation": (
            "Recursion is a technique where a function solves a problem by breaking it down into smaller "
            "instances of the same problem and calling itself.\n\n"
            "Every working recursive function needs two parts:\n"
            "1. **Base case**: the simplest input where the function returns directly without calling itself.\n"
            "2. **Recursive case**: a step that transforms the input closer to the base case and calls the function again.\n\n"
            "Each call gets its own local variables on Python's call stack until the base case returns and the results unwind back up."
        ),
        "example": "def factorial(n):\n    if n <= 1:  # Base case\n        return 1\n    return n * factorial(n - 1)  # Recursive step",
        "tip": "Always check that every recursive branch moves strictly toward the base case, otherwise Python raises RecursionError.",
        "follow_ups": ["Show how the call stack traces factorial(4)", "When should I use iteration instead of recursion?", "What is memoization?"],
    },
    "dynamic programming": {
        "name": "Dynamic Programming (DP)",
        "explanation": (
            "Dynamic Programming solves complex problems by breaking them into overlapping subproblems and storing each "
            "subproblem's answer so you never recompute the same work twice.\n\n"
            "Two common ways to write DP:\n"
            "1. **Top-down (Memoization)**: Write a recursive solution and cache results in a dict or `@functools.lru_cache`.\n"
            "2. **Bottom-up (Tabulation)**: Fill a `dp` array/table iteratively from the smallest base cases up to the target.\n\n"
            "A problem is a good fit for DP when it has **optimal substructure** (best answer builds from best sub-answers) "
            "and **overlapping subproblems** (identical sub-states repeat)."
        ),
        "example": "def fib(n):\n    dp = [0, 1]\n    for i in range(2, n + 1):\n        dp.append(dp[i - 1] + dp[i - 2])\n    return dp[n]",
        "tip": "Start by defining clearly what `dp[i]` represents in plain English before writing loop bounds.",
        "follow_ups": ["Compare memoization vs tabulation", "How do I identify DP state transitions?", "Walk through Coin Change with DP"],
    },
    "decorator": {
        "name": "Python Decorators",
        "explanation": (
            "A decorator is a function that wraps another function to add behavior (like logging, timing, caching, or auth checks) "
            "without modifying the original function's source code.\n\n"
            "Because functions are first-class objects in Python, they can be passed into another function and returned. "
            "The `@my_decorator` syntax above `def f():` is shorthand for `f = my_decorator(f)`."
        ),
        "example": "def log_calls(fn):\n    def wrapper(*args, **kwargs):\n        print(f'Calling {fn.__name__}')\n        return fn(*args, **kwargs)\n    return wrapper\n\n@log_calls\ndef greet(name):\n    return f'Hello, {name}'",
        "tip": "Use `@functools.wraps(fn)` on your inner `wrapper` so the wrapped function keeps its original `__name__` and docstring.",
        "follow_ups": ["Why do decorators use *args and **kwargs?", "How do decorators with arguments work?", "What does @functools.wraps do?"],
    },
    "range": {
        "name": "range()",
        "explanation": (
            "`range(start, stop, step)` generates a sequence of integers lazily on demand:\n"
            "- `range(5)` -> `0, 1, 2, 3, 4` (starts at 0, stops *before* 5)\n"
            "- `range(2, 6)` -> `2, 3, 4, 5`\n"
            "- `range(10, 0, -2)` -> `10, 8, 6, 4, 2`"
        ),
        "example": "for i in range(1, 5):\n    print(i)  # prints 1, 2, 3, 4",
        "tip": "Because `stop` is exclusive, `range(len(items))` produces valid indices `0` to `len(items) - 1`. When you also need items, prefer `enumerate(items)`.",
        "follow_ups": ["How is enumerate() different from range(len())?", "How do I count backwards with range()?"],
    },
    "dict.get": {
        "name": "dict.get()",
        "explanation": (
            "`d.get(key, default)` safely looks up `key` in dictionary `d`. Unlike `d[key]`, it returns `default` "
            "(or `None` if omitted) instead of raising `KeyError` when the key is missing."
        ),
        "example": "counts = {}\nfor ch in 'aba':\n    counts[ch] = counts.get(ch, 0) + 1\n# {'a': 2, 'b': 1}",
        "tip": "Use `dict.get(key, 0)` for frequency counting or `collections.Counter` for even cleaner code.",
        "follow_ups": ["When should I use dict.setdefault vs dict.get?", "What is collections.defaultdict?"],
    },
    "slicing": {
        "name": "List & String Slicing",
        "explanation": (
            "Slicing extracts a portion of a sequence using `seq[start:stop:step]`:\n"
            "- `start` is inclusive (defaults to start)\n"
            "- `stop` is exclusive (defaults to end)\n"
            "- `step` controls stride; negative steps reverse direction (e.g. `[::-1]`)."
        ),
        "example": "nums = [10, 20, 30, 40, 50]\nmiddle = nums[1:4]   # [20, 30, 40]\nrev = nums[::-1]     # [50, 40, 30, 20, 10]",
        "tip": "Slicing creates a shallow copy and never raises `IndexError` if bounds exceed the sequence length.",
        "follow_ups": ["Why does slicing create a copy?", "How do negative indices work in slices?"],
    },
}


def _lookup_concept_fallback(query: str, problem_title: Optional[str]) -> Dict[str, Any]:
    low = query.lower()
    for key, entry in _CONCEPT_KNOWLEDGE_BASE.items():
        if key in low or entry["name"].lower() in low:
            return {
                "concept_name": entry["name"],
                "explanation": entry["explanation"],
                "context_in_your_code": (
                    f"You can apply {entry['name']} whenever it clarifies or simplifies logic in problems like {problem_title}."
                    if problem_title
                    else "Commonly used across Python algorithms and production code."
                ),
                "mini_example": entry["example"],
                "pro_tip": entry["tip"],
                "follow_up_suggestions": entry["follow_ups"],
            }
    return {
        "concept_name": query or "Programming Concept",
        "explanation": (
            f"'{query}' is a programming concept best understood by breaking down what inputs it takes, "
            "what state or behavior it changes, and what output it produces.\n\n"
            "Try asking a specific question or reconnecting Gemini for a tailored walkthrough and examples."
        ),
        "context_in_your_code": (
            f"Consider whether '{query}' helps simplify your current approach in {problem_title}."
            if problem_title
            else "Test small examples in Run Script mode to observe how Python evaluates this construct."
        ),
        "mini_example": f"# Experimenting with {query or 'concept'} in Python\nitems = [1, 2, 3]\nprint([x * 2 for x in items])",
        "pro_tip": "Test edge cases (empty inputs, 0, negative values) to verify your mental model.",
        "follow_up_suggestions": ["Give me a step-by-step example", "What are common mistakes with this?"],
    }


def _build_concept_prompts(
    problem_title: Optional[str],
    student_code: str,
    selected_text: str,
    concept_name: Optional[str],
    question: Optional[str] = None,
    conversation_history: Optional[List[ConceptTurn]] = None,
    for_stream: bool = False,
) -> Tuple[str, str, str]:
    """Build concise, flexible prompts for both general CS questions and code-specific queries."""
    topic = (question or concept_name or selected_text or "Python programming").strip()
    is_code_selection = bool(selected_text and selected_text.strip() and selected_text.strip() in (student_code or ""))

    history_block = ""
    if conversation_history:
        turns = conversation_history[-6:]
        formatted = [f"{t.role.upper()}: {_clip_text(t.content, 500)}" for t in turns]
        history_block = "Previous conversation:\n" + "\n".join(formatted) + "\n\n"

    code_block = ""
    if student_code and student_code.strip():
        code_block = f"Student's current editor code ({problem_title or 'workspace'}):\n```python\n{_numbered_code_window(student_code, max_lines=45)}\n```\n"

    system_prompt = (
        "You are a knowledgeable, encouraging Computer Science and Python mentor.\n"
        "Guidelines:\n"
        "- Answer ANY programming, Python, algorithm, data structure, paradigm, or debugging question thoroughly.\n"
        "- Do NOT force an artificial connection to the current coding problem if the student asked a broad conceptual question (e.g. 'Explain recursion from scratch' or 'What is dynamic programming?').\n"
        "- If the student selected code from their editor or asked specifically about their code, connect your explanation directly to it.\n"
        "- Adapt explanation depth to the question: give thorough step-by-step breakdowns, analogies, and clear Python examples when helpful.\n"
        "- Stay educational and focused on programming and computer science. Never dump the full solution to the active coding problem."
    )

    if for_stream:
        prompt = (
            f"{history_block}"
            f"Student question / topic: {topic}\n"
            + (f"Selected code snippet: `{_clip_text(selected_text, 200)}`\n" if is_code_selection else "")
            + (code_block if (is_code_selection or "my code" in topic.lower() or "this problem" in topic.lower()) else "")
            + "\nWrite a clear, well-structured markdown explanation with:\n"
            "- **Concept overview** (intuitive explanation + analogy if helpful)\n"
            "- **Step-by-step breakdown / example** in a ```python``` block\n"
            "- **Practical tip or common pitfall**"
        )
    else:
        prompt = (
            f"{history_block}"
            f"Student question / topic: {topic}\n"
            + (f"Selected code snippet: `{_clip_text(selected_text, 200)}`\n" if is_code_selection else "")
            + (code_block if code_block else "")
            + "\nReturn ONLY valid JSON with these keys:\n"
            "{\n"
            '  "concept_name": "Clear title for the topic",\n'
            '  "explanation": "Rich, clear markdown explanation (as detailed as needed, with step-by-step breakdown or analogy)",\n'
            '  "context_in_your_code": "How it relates to their code/problem if relevant, OR practical real-world uses if this is a general CS question",\n'
            '  "mini_example": "Clean runnable Python example demonstrating the concept",\n'
            '  "pro_tip": "Important pitfall, complexity note, or best practice",\n'
            '  "follow_up_suggestions": ["2-3 short follow-up questions the student could ask next"]\n'
            "}"
        )
    return system_prompt, prompt, topic


def explain_concept_in_context(
    problem_title: Optional[str],
    student_code: str,
    selected_text: str,
    concept_name: Optional[str] = None,
    question: Optional[str] = None,
    conversation_history: Optional[List[ConceptTurn]] = None,
) -> ExplainConceptResponse:
    """Flexible programming learning assistant for both contextual and broad CS concepts."""
    system_prompt, prompt, topic = _build_concept_prompts(
        problem_title=problem_title,
        student_code=student_code,
        selected_text=selected_text,
        concept_name=concept_name,
        question=question,
        conversation_history=conversation_history,
        for_stream=False,
    )

    result = call_gemini_detailed(
        prompt,
        system_instruction=system_prompt,
        temperature=0.35,
        max_output_tokens=1100,
        expect_json=True,
        thinking_budget=0,
    )
    parsed = extract_json(result.text)

    if parsed and isinstance(parsed.get("explanation"), str) and parsed["explanation"].strip():
        follow_ups = parsed.get("follow_up_suggestions")
        valid_follow_ups = [str(f).strip() for f in follow_ups if str(f).strip()][:3] if isinstance(follow_ups, list) else []
        return ExplainConceptResponse(
            concept_name=str(parsed.get("concept_name") or topic).strip(),
            explanation=parsed["explanation"].strip(),
            context_in_your_code=str(parsed.get("context_in_your_code") or "").strip(),
            mini_example=str(parsed.get("mini_example") or "").strip(),
            pro_tip=str(parsed.get("pro_tip") or "").strip(),
            follow_up_suggestions=valid_follow_ups,
            source="gemini",
            is_fallback=False,
            fallback_reason=None,
        )

    fb = _lookup_concept_fallback(topic, problem_title)
    return ExplainConceptResponse(
        concept_name=fb["concept_name"],
        explanation=fb["explanation"],
        context_in_your_code=fb["context_in_your_code"],
        mini_example=fb["mini_example"],
        pro_tip=fb["pro_tip"],
        follow_up_suggestions=fb["follow_up_suggestions"],
        source="fallback",
        is_fallback=True,
        fallback_reason=result.error_reason or "Gemini unavailable; showing offline reference explanation.",
    )


def stream_explain_concept(
    problem_title: Optional[str],
    student_code: str,
    selected_text: str,
    concept_name: Optional[str] = None,
    question: Optional[str] = None,
    conversation_history: Optional[List[ConceptTurn]] = None,
) -> Generator[Dict[str, Any], None, None]:
    """Stream concept explanation events for SSE responses, falling back cleanly if needed."""
    system_prompt, prompt, topic = _build_concept_prompts(
        problem_title=problem_title,
        student_code=student_code,
        selected_text=selected_text,
        concept_name=concept_name,
        question=question,
        conversation_history=conversation_history,
        for_stream=True,
    )

    accumulated: List[str] = []
    error_reason: Optional[str] = None
    for chunk, err in stream_gemini_text(
        prompt,
        system_instruction=system_prompt,
        temperature=0.35,
        max_output_tokens=1100,
        thinking_budget=0,
    ):
        if err:
            error_reason = err
            break
        if chunk:
            accumulated.append(chunk)
            yield {"event": "chunk", "text": chunk}

    if accumulated and not error_reason:
        full_md = "".join(accumulated).strip()
        yield {
            "event": "done",
            "response": ExplainConceptResponse(
                concept_name=topic,
                explanation=full_md,
                context_in_your_code="",
                mini_example="",
                pro_tip="",
                follow_up_suggestions=[],
                source="gemini",
                is_fallback=False,
                fallback_reason=None,
            ).model_dump(),
        }
        return

    fb = _lookup_concept_fallback(topic, problem_title)
    resp = ExplainConceptResponse(
        concept_name=fb["concept_name"],
        explanation=fb["explanation"],
        context_in_your_code=fb["context_in_your_code"],
        mini_example=fb["mini_example"],
        pro_tip=fb["pro_tip"],
        follow_up_suggestions=fb["follow_up_suggestions"],
        source="fallback",
        is_fallback=True,
        fallback_reason=error_reason or "Gemini unavailable; showing offline reference explanation.",
    )
    yield {"event": "done", "response": resp.model_dump()}


# ==============================================================================
# 4. CODE QUALITY COACHING (Evidence-Backed Rubric + Gemini Qualitative Review)
# ==============================================================================

def _is_stub_only(tree: ast.Module) -> bool:
    """Return True if module/functions only contain docstrings, pass, or Ellipsis."""
    meaningful = False
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.arguments, ast.arg, ast.Pass)):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and (isinstance(node.value.value, str) or node.value.value is ...):
            continue
        meaningful = True
        break
    return not meaningful


def _max_control_depth(node: ast.AST, level: int = 0) -> Tuple[int, Optional[int]]:
    is_ctrl = isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith))
    next_lvl = level + (1 if is_ctrl else 0)
    best_depth = next_lvl
    best_line = getattr(node, "lineno", None) if is_ctrl else None
    for child in ast.iter_child_nodes(node):
        d, ln = _max_control_depth(child, next_lvl)
        if d > best_depth:
            best_depth = d
            best_line = ln
    return best_depth, best_line


def _find_dead_code_lines(tree: ast.AST) -> List[int]:
    """Detect unreachable statements immediately following return/raise/break/continue."""
    dead_lines: List[int] = []
    for node in ast.walk(tree):
        for attr in ("body", "orelse", "finalbody"):
            stmts = getattr(node, attr, None)
            if isinstance(stmts, list):
                for idx, stmt in enumerate(stmts[:-1]):
                    if isinstance(stmt, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
                        nxt = stmts[idx + 1]
                        if getattr(nxt, "lineno", None):
                            dead_lines.append(nxt.lineno)
    return sorted(set(dead_lines))


def _find_duplicate_blocks(tree: ast.AST) -> List[Tuple[int, int]]:
    """Detect repeated 3-statement sequences or identical if/else branches."""
    dups: List[Tuple[int, int]] = []
    seen: Dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and node.body and node.orelse:
            b_dump = "|".join(ast.dump(s, include_attributes=False) for s in node.body)
            e_dump = "|".join(ast.dump(s, include_attributes=False) for s in node.orelse)
            if b_dump == e_dump and len(node.body) >= 1:
                dups.append((node.body[0].lineno, node.orelse[0].lineno))
        body = getattr(node, "body", None)
        if isinstance(body, list) and len(body) >= 3:
            for i in range(len(body) - 2):
                window = body[i : i + 3]
                sig = "|".join(ast.dump(s, include_attributes=False) for s in window)
                ln = getattr(window[0], "lineno", 0)
                if sig in seen and abs(ln - seen[sig]) >= 3:
                    dups.append((seen[sig], ln))
                elif ln:
                    seen[sig] = ln
    return dups[:3]


def _analyze_code_quality_deterministic(student_code: str) -> Dict[str, Any]:
    """Run deterministic AST and style checks with exact line references and rubric deductions."""
    rubric = dict(_QUALITY_RUBRIC_MAX)
    findings: List[str] = []
    strengths: List[str] = []
    line_refs: List[Dict[str, Any]] = []
    tips: List[str] = []

    def add_finding(category: str, deduction: int, line: Optional[int], message: str) -> None:
        if deduction > 0:
            rubric[category] = max(0, rubric[category] - deduction)
        prefix = f"Line {line}: " if line else ""
        text = f"{prefix}{message}" + (f" (-{deduction} {category.replace('_', ' ')})" if deduction > 0 else "")
        findings.append(text)
        line_refs.append({"line": line, "category": category, "deduction": deduction, "message": message})

    if not student_code or not student_code.strip():
        return {
            "score": 0,
            "rubric": {k: 0 for k in rubric},
            "findings": ["Submitted code is empty. Write your Python implementation before requesting a quality review."],
            "line_references": [],
            "strengths": [],
            "tips": ["Start by defining the required function and handling the base case."],
            "early_exit": True,
            "readability_feedback": "No code was submitted to evaluate. Code quality is assessed separately from functional correctness.",
            "improvement_questions": ["What inputs does the problem take, and what should your function return?"],
        }

    try:
        tree = ast.parse(student_code)
    except SyntaxError as exc:
        ln = exc.lineno
        return {
            "score": 0,
            "rubric": {k: 0 for k in rubric},
            "findings": [f"Line {ln or '?'}: {exc.msg}"],
            "line_references": [{"line": ln, "category": "syntax_and_completeness", "deduction": 20, "message": exc.msg}],
            "strengths": [],
            "tips": ["Verify colons `:`, matching brackets, and indentation before style analysis."],
            "early_exit": True,
            "readability_feedback": "Fix the syntax error before evaluating style. Functional correctness has not been evaluated.",
            "improvement_questions": ["What does Python expect at the reported line?"],
        }

    if _is_stub_only(tree):
        rubric["syntax_and_completeness"] = 5
        rubric["structure_and_modularity"] = 0
        rubric["pythonic_idioms_and_safety"] = 5
        return {
            "score": sum(rubric.values()),
            "rubric": rubric,
            "findings": ["This code contains only placeholders (`pass`/`...`) or comments; implement behavior before assessing quality."],
            "line_references": [{"line": 1, "category": "structure_and_modularity", "deduction": 20, "message": "Stub-only submission"}],
            "strengths": ["Valid Python syntax structure."],
            "tips": ["Replace placeholder `pass` statements with your implementation logic."],
            "early_exit": True,
            "readability_feedback": "Incomplete submission: only function signatures or placeholders were found. Code quality is separate from functional correctness.",
            "improvement_questions": ["What core steps does your function need to perform on its inputs?"],
        }

    strengths.append("Valid Python syntax with executable logic.")
    lines = student_code.splitlines()
    functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]

    # 1. Naming & Clarity
    bad_names: List[Tuple[int, str]] = []
    shadowed: List[Tuple[int, str]] = []
    cryptic: List[Tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not re.fullmatch(r"[a-z_][a-z0-9_]*", node.name):
                bad_names.append((node.lineno, node.name))
            if node.name in _BUILTIN_NAMES:
                shadowed.append((node.lineno, node.name))
            for arg in list(node.args.args) + list(node.args.kwonlyargs):
                if not re.fullmatch(r"[a-z_][a-z0-9_]*", arg.arg):
                    bad_names.append((arg.lineno, arg.arg))
                if arg.arg in _BUILTIN_NAMES:
                    shadowed.append((arg.lineno, arg.arg))
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            name = node.id
            if not re.fullmatch(r"[a-z_][a-z0-9_]*|[A-Z][A-Z0-9_]*", name):
                bad_names.append((node.lineno, name))
            if name in _BUILTIN_NAMES:
                shadowed.append((node.lineno, name))
            if len(name) == 1 and name not in _CONVENTIONAL_SHORT_NAMES:
                cryptic.append((node.lineno, name))

    if bad_names:
        unique_bad = sorted(set(bad_names), key=lambda x: x[0])[:4]
        ded = min(12, 4 * len(unique_bad))
        add_finding("naming_and_clarity", ded, unique_bad[0][0], f"Use snake_case (or UPPER_CASE for constants) instead of: {', '.join(n for _, n in unique_bad)}.")
    if shadowed:
        unique_sh = sorted(set(shadowed), key=lambda x: x[0])[:3]
        ded = min(8, 4 * len(unique_sh))
        add_finding("naming_and_clarity", ded, unique_sh[0][0], f"Avoid shadowing Python built-in name(s): {', '.join(n for _, n in unique_sh)}.")
    if len(cryptic) >= 2:
        add_finding("naming_and_clarity", 4, cryptic[0][0], f"Prefer descriptive variable names over single-letter names ({', '.join(n for _, n in cryptic[:3])}).")
    if not bad_names and not shadowed and len(cryptic) < 2:
        strengths.append("Identifiers follow snake_case conventions without shadowing built-ins.")

    # 2. Structure & Modularity
    max_depth, deep_line = _max_control_depth(tree)
    if max_depth > 3:
        ded = 10 if max_depth >= 5 else 6
        add_finding("structure_and_modularity", ded, deep_line, f"Control-flow nesting reaches {max_depth} levels; use guard clauses (`return` early) or helper functions.")

    for fn in functions:
        stmt_count = sum(1 for n in ast.walk(fn) if isinstance(n, ast.stmt))
        node_count = len(list(ast.walk(fn)))
        if stmt_count > 35 or node_count > 130:
            add_finding("structure_and_modularity", 6, fn.lineno, f"Function `{fn.name}` is large ({stmt_count} statements); split cohesive sub-tasks into helper functions.")

    dead_lines = _find_dead_code_lines(tree)
    if dead_lines:
        add_finding("structure_and_modularity", 5, dead_lines[0], f"Unreachable code detected after return/raise/break/continue (line {', '.join(map(str, dead_lines[:3]))}).")

    for fn in functions:
        assigned: Dict[str, int] = {}
        loaded = set()
        for child in ast.walk(fn):
            if isinstance(child, ast.Name):
                if isinstance(child.ctx, ast.Store) and not child.id.startswith("_"):
                    assigned.setdefault(child.id, child.lineno)
                elif isinstance(child.ctx, (ast.Load, ast.Del)):
                    loaded.add(child.id)
        unused = [(ln, nm) for nm, ln in assigned.items() if nm not in loaded]
        if unused:
            ded = min(6, 3 * len(unused))
            add_finding("structure_and_modularity", ded, unused[0][0], f"Unused variable(s) in `{fn.name}`: {', '.join(nm for _, nm in unused[:3])}.")

    dup_blocks = _find_duplicate_blocks(tree)
    if dup_blocks:
        ln1, ln2 = dup_blocks[0]
        add_finding("structure_and_modularity", 5, ln2, f"Repeated code block detected (lines {ln1} and {ln2}); extract shared logic or parameterize it.")

    if rubric["structure_and_modularity"] == _QUALITY_RUBRIC_MAX["structure_and_modularity"]:
        strengths.append("Clean control flow with shallow nesting and no dead or duplicated blocks.")

    # 3. Readability & Formatting
    long_lines = [i for i, line in enumerate(lines, 1) if len(line) > 88]
    if long_lines:
        ded = min(8, 2 * len(long_lines))
        add_finding("readability_and_formatting", ded, long_lines[0], f"Line(s) exceed 88 characters ({', '.join(map(str, long_lines[:5]))}); wrap long expressions for readability.")

    tab_lines = [i for i, line in enumerate(lines, 1) if line.startswith("\t") or re.match(r"^ +\t", line)]
    if tab_lines:
        add_finding("readability_and_formatting", 6, tab_lines[0], f"Tab indentation on line(s) {', '.join(map(str, tab_lines[:4]))}; PEP 8 recommends 4 spaces.")

    odd_indent_lines = [
        i for i, line in enumerate(lines, 1)
        if line.strip() and not line.strip().startswith("#") and (len(line) - len(line.lstrip(" "))) % 4 != 0
        and not line.startswith("\t")
    ]
    # Only flag odd indentation if no multiline bracket continuation is involved (heuristic: >1 line at top level/blocks)
    if len(odd_indent_lines) >= 2 and not tab_lines:
        add_finding("readability_and_formatting", 4, odd_indent_lines[0], f"Inconsistent indentation width on line(s) {', '.join(map(str, odd_indent_lines[:4]))}; use multiples of 4 spaces.")

    complex_undocumented = [
        fn for fn in functions
        if sum(1 for n in ast.walk(fn) if isinstance(n, ast.stmt)) >= 12 and not ast.get_docstring(fn)
    ]
    if complex_undocumented and "#" not in student_code:
        fn = complex_undocumented[0]
        add_finding("readability_and_formatting", 4, fn.lineno, f"Non-trivial function `{fn.name}` has no docstring or inline comments explaining key steps.")

    if rubric["readability_and_formatting"] == _QUALITY_RUBRIC_MAX["readability_and_formatting"]:
        strengths.append("Formatting and line lengths stay clean and easy to scan.")

    # 4. Pythonic Idioms & Safety
    bare_excepts = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler) and n.type is None]
    if bare_excepts:
        add_finding("pythonic_idioms_and_safety", 8, bare_excepts[0], "Avoid bare `except:` clauses; catch specific exceptions like `ValueError` or `KeyError`.")

    mutable_defaults = [
        fn.lineno for fn in functions
        for d in list(fn.args.defaults) + [d for d in fn.args.kw_defaults if d is not None]
        if isinstance(d, (ast.List, ast.Dict, ast.Set))
    ]
    if mutable_defaults:
        add_finding("pythonic_idioms_and_safety", 8, mutable_defaults[0], "Avoid mutable default arguments (`[]`, `{}`); default to `None` and initialize inside the function.")

    bool_eq_lines = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Compare) and any(isinstance(op, (ast.Eq, ast.NotEq)) for op in n.ops):
            all_vals = [n.left] + list(n.comparators)
            if any(isinstance(v, ast.Constant) and (v.value is None or isinstance(v.value, bool)) for v in all_vals):
                bool_eq_lines.append(n.lineno)
    if bool_eq_lines:
        add_finding("pythonic_idioms_and_safety", min(6, 3 * len(bool_eq_lines)), bool_eq_lines[0], "Prefer `is None` / `is not None` or direct truthiness (`if flag:`) over `== True`/`== None`.")

    range_len_lines = []
    for n in ast.walk(tree):
        if isinstance(n, ast.For) and isinstance(n.iter, ast.Call):
            fn_node = n.iter.func
            if isinstance(fn_node, ast.Name) and fn_node.id == "range" and len(n.iter.args) == 1:
                arg0 = n.iter.args[0]
                if isinstance(arg0, ast.Call) and isinstance(arg0.func, ast.Name) and arg0.func.id == "len":
                    range_len_lines.append(n.lineno)
    if range_len_lines:
        tips.append(f"Line {range_len_lines[0]}: Consider `for item in seq:` or `for idx, item in enumerate(seq):` instead of `range(len(seq))` when indexing isn't needed for arithmetic.")

    # Unused imports
    imported: List[Tuple[int, str]] = []
    used_names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                local_nm = (alias.asname or alias.name.split(".")[0])
                if local_nm not in used_names:
                    imported.append((node.lineno, local_nm))
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                local_nm = alias.asname or alias.name
                if local_nm != "*" and local_nm not in used_names:
                    imported.append((node.lineno, local_nm))
    if imported:
        add_finding("pythonic_idioms_and_safety", min(6, 3 * len(imported)), imported[0][0], f"Unused import(s): {', '.join(nm for _, nm in imported[:3])}.")

    if not tips:
        tips.append("Use descriptive variable names, `enumerate()` for index+value loops, and `dict.get()` for safe lookups.")

    total_score = sum(rubric.values())
    return {
        "score": total_score,
        "rubric": rubric,
        "findings": findings,
        "line_references": line_refs,
        "strengths": strengths,
        "tips": tips,
        "early_exit": False,
    }


def coach_code_quality(
    problem_title: str,
    student_code: str,
) -> CodeQualityResponse:
    """
    Gemini-first code quality evaluator matching the reference implementation.
    Uses AST checks only for syntax-error pre-checks and as an evidence-based fallback
    when Gemini is unavailable, never overriding Gemini's score or feedback.
    """
    if not student_code or not student_code.strip():
        return CodeQualityResponse(
            score=0,
            source="AST analysis",
            rubric={k: 0 for k in _QUALITY_RUBRIC_MAX},
            rubric_max=dict(_QUALITY_RUBRIC_MAX),
            findings=["Submitted code is empty. Write your Python implementation before requesting a quality review."],
            line_references=[],
            strengths=[],
            readability_feedback="No code was submitted to evaluate. Functional correctness has not been evaluated.",
            improvement_questions=["What inputs does the problem take, and what should your function return?"],
            pythonic_tips=["Start by defining the required function and handling the base case."],
            is_fallback=True,
            fallback_reason="No code submitted.",
        )

    try:
        ast.parse(student_code)
    except SyntaxError as exc:
        ln = exc.lineno
        return CodeQualityResponse(
            score=0,
            source="AST analysis",
            rubric={k: 0 for k in _QUALITY_RUBRIC_MAX},
            rubric_max=dict(_QUALITY_RUBRIC_MAX),
            findings=[f"Line {ln or '?'}: {exc.msg}"],
            line_references=[{"line": ln, "category": "syntax_and_completeness", "deduction": 20, "message": exc.msg}],
            strengths=[],
            readability_feedback="Fix the syntax error before evaluating style. Functional correctness has not been evaluated.",
            improvement_questions=["What does Python expect at the reported line?"],
            pythonic_tips=["Verify colons `:`, matching brackets, and indentation before style analysis."],
            is_fallback=False,
            fallback_reason=None,
        )

    client = get_gemini_client()
    if client:
        system_prompt = (
            "You are a Senior Python Software Engineer coaching a student. Evaluate code quality, readability, "
            "variable names, excessive nesting, and Pythonic practices. Ask questions rather than rewriting "
            "everything. Return strictly valid JSON."
        )
        prompt = f"""Problem Title: {problem_title}

Student's Complete Python Code:
```python
{student_code}
```

Evaluate the code above on:
1. Readability: Is the code easy to understand?
2. Variable naming: Are names meaningful and descriptive? (Note: standard loop indices like `i` or `j` in loops are reasonable—do not flag single-letter names blindly.)
3. Code structure: Is the code logically organised?
4. Nesting: Is there unnecessary nesting or complexity?
5. Pythonic practices: Is the student using appropriate Python features and conventions?
6. Simplicity: Are there unnecessary variables, repeated operations, or overly complicated expressions?

Important guidelines:
- Evaluate code quality independently from functional correctness; passing tests does not automatically earn a high score.
- Base every comment strictly on the submitted code. Cite specific identifiers, lines, or patterns you observed.
- Never give generic praise (like "Your code is clean") without explaining specifically why.
- Never suggest improvements the student already implemented, and never invent problems.
- Do not unnecessarily push list comprehensions, lambdas, or shorter code if a longer multi-line approach is already clear and understandable.
- Give a fair integer score from 0 to 100 reflecting actual quality—do not default to 80, 85, or 100.

Return ONLY strictly valid JSON matching this exact structure:
{{
  "score": <integer 0-100>,
  "readability_feedback": "A meaningful paragraph evaluating the actual code.",
  "strengths": [
    "Specific strength identified in the code"
  ],
  "improvement_questions": [
    "A Socratic question about a specific improvement"
  ],
  "pythonic_tips": [
    "An actionable Python improvement and why it matters"
  ]
}}"""

        result = call_gemini_detailed(
            prompt,
            system_instruction=system_prompt,
            temperature=0.3,
            max_output_tokens=700,
            expect_json=True,
            thinking_budget=0,
        )
        parsed = extract_json(result.text)

        if parsed and isinstance(parsed.get("readability_feedback"), str) and parsed["readability_feedback"].strip():
            raw_score = parsed.get("score")
            if isinstance(raw_score, (int, float)) and not isinstance(raw_score, bool):
                gemini_score = max(0, min(100, int(round(raw_score))))
                strengths = [str(s).strip() for s in (parsed.get("strengths") or []) if str(s).strip()]
                questions = [str(q).strip() for q in (parsed.get("improvement_questions") or []) if str(q).strip()]
                tips = [str(t).strip() for t in (parsed.get("pythonic_tips") or []) if str(t).strip()]
                return CodeQualityResponse(
                    score=gemini_score,
                    source="Gemini AI",
                    rubric={},
                    rubric_max={},
                    findings=[],
                    line_references=[],
                    readability_feedback=parsed["readability_feedback"].strip(),
                    strengths=strengths,
                    improvement_questions=questions,
                    pythonic_tips=tips,
                    is_fallback=False,
                    fallback_reason=None,
                )
        fallback_reason = result.error_reason or "Gemini returned an invalid code quality response; showing AST fallback analysis."
    else:
        fallback_reason = "Gemini API is unavailable; showing evidence-based AST fallback analysis."

    # Evidence-based fallback when Gemini is unavailable or fails (never fabricates a fixed score)
    det = _analyze_code_quality_deterministic(student_code)
    default_feedback = det.get("readability_feedback") or (
        f"Offline AST fallback score {det['score']}/100 across syntax/completeness, naming, structure, formatting, and Pythonic safety. "
        "Code quality is evaluated independently of functional correctness."
    )
    default_questions = det.get("improvement_questions") or (
        ["Which finding above can you address first without changing your test behavior?"]
        if det["findings"]
        else ["How well would a teammate understand your edge-case handling and variable names at a glance?"]
    )
    return CodeQualityResponse(
        score=det["score"],
        source="AST analysis",
        rubric=det["rubric"],
        rubric_max=dict(_QUALITY_RUBRIC_MAX),
        findings=det["findings"],
        line_references=det["line_references"],
        strengths=det["strengths"],
        readability_feedback=default_feedback,
        improvement_questions=default_questions,
        pythonic_tips=det["tips"],
        is_fallback=True,
        fallback_reason=fallback_reason,
    )


# ==============================================================================
# 5. EDGE-CASE COACHING (Section 15)
# ==============================================================================

def generate_edge_case_challenges(
    problem_title: str,
    student_code: str,
    predefined_edge_cases: Optional[List[Dict[str, Any]]] = None,
) -> EdgeCaseResponse:
    """Challenges students with boundary conditions, unusual inputs, and edge cases."""
    system_prompt = (
        "You are a software robustness tutor. Given working student code, identify 2-3 high-value boundary/edge cases "
        "without giving away code fixes. Return valid JSON only."
    )
    prompt = (
        f"Problem: {problem_title}\n"
        f"Code:\n```python\n{_numbered_code_window(student_code, max_lines=60)}\n```\n"
        f"Known edge cases: {json.dumps((predefined_edge_cases or [])[:4])}\n"
        "Return JSON with keys: challenge_title, intro_message, "
        "edge_cases ([{name, input_example, why_important, what_could_go_wrong}]), socratic_challenge_question."
    )
    result = call_gemini_detailed(
        prompt,
        system_instruction=system_prompt,
        temperature=0.3,
        max_output_tokens=500,
        expect_json=True,
        thinking_budget=0,
    )
    parsed = extract_json(result.text)

    if parsed and isinstance(parsed.get("edge_cases"), list) and parsed["edge_cases"]:
        cases = []
        for c in parsed["edge_cases"][:4]:
            if isinstance(c, dict):
                cases.append(
                    EdgeCaseItem(
                        name=str(c.get("name") or "Boundary Case"),
                        input_example=str(c.get("input_example") or ""),
                        why_important=str(c.get("why_important") or ""),
                        what_could_go_wrong=str(c.get("what_could_go_wrong") or ""),
                    )
                )
        if cases:
            return EdgeCaseResponse(
                challenge_title=str(parsed.get("challenge_title") or "Edge-Case Challenge"),
                intro_message=str(parsed.get("intro_message") or "Great job passing the core tests! Now test robustness."),
                edge_cases=cases,
                socratic_challenge_question=str(parsed.get("socratic_challenge_question") or "What happens on an empty or boundary input?"),
                source="gemini",
                is_fallback=False,
                fallback_reason=None,
            )

    cases = []
    if predefined_edge_cases:
        for ec in predefined_edge_cases:
            cases.append(
                EdgeCaseItem(
                    name=ec.get("name", "Boundary Value"),
                    input_example=ec.get("input_example", "[]"),
                    why_important=ec.get("why_important", "Ensures code does not crash on unexpected inputs."),
                    what_could_go_wrong=ec.get("what_could_go_wrong", "Potential index error or unhandled empty condition."),
                )
            )
    else:
        cases.append(
            EdgeCaseItem(
                name="Empty Collection",
                input_example="[] or ''",
                why_important="Functions should handle empty structures without raising IndexError.",
                what_could_go_wrong="Accessing index 0 will fail.",
            )
        )

    return EdgeCaseResponse(
        challenge_title="Edge-Case Challenge: Beyond the Happy Path",
        intro_message="Your code passes the basic tests. Now check how resilient it is against boundary inputs.",
        edge_cases=cases,
        socratic_challenge_question="If an unexpected boundary value arrives, does your code handle it gracefully or raise an error?",
        source="fallback",
        is_fallback=True,
        fallback_reason=result.error_reason or "Gemini unavailable; showing curated boundary cases.",
    )


# ==============================================================================
# 6. CUSTOM PROBLEM GENERATION (Section 4)
# ==============================================================================

def generate_custom_problem(user_prompt: str) -> Optional[Dict[str, Any]]:
    """Generates a complete, validated Python coding challenge from natural language prompt."""
    if not get_gemini_client():
        return None

    system_instruction = (
        "You are an expert Python curriculum designer. Create a clean, valid Python coding challenge.\n"
        "Requirements: 1) Starter code defines the function signature. "
        "2) At least 3 valid test cases (input list + expected). "
        "3) Exactly 3 progressive hints. 4) Return valid JSON only."
    )

    prompt = (
        f'Create a Python coding challenge for: "{_clip_text(user_prompt, 500)}"\n'
        "JSON structure: title, difficulty (Beginner|Intermediate|Advanced), category, description, "
        "learning_objective, function_name, starter_code, "
        "test_cases ([{input, expected, is_hidden, explanation}]), solution_approach, "
        "edge_cases ([{name, input_example, why_important, what_could_go_wrong}]), hints (3 strings)."
    )

    result = call_gemini_detailed(
        prompt,
        system_instruction=system_instruction,
        temperature=0.35,
        max_output_tokens=1200,
        expect_json=True,
        thinking_budget=0,
    )
    parsed = extract_json(result.text)

    if not parsed or not isinstance(parsed, dict):
        return None

    required_keys = ["title", "description", "function_name", "starter_code", "test_cases"]
    for k in required_keys:
        if k not in parsed or not parsed[k]:
            return None

    if not isinstance(parsed.get("test_cases"), list) or len(parsed["test_cases"]) < 2:
        return None

    diff = parsed.get("difficulty", "Beginner")
    if diff not in ["Beginner", "Intermediate", "Advanced"]:
        diff = "Beginner"
    parsed["difficulty"] = diff

    hints = parsed.get("hints", [])
    if not isinstance(hints, list) or len(hints) < 3:
        parsed["hints"] = [
            f"Think carefully about what {parsed['function_name']} needs to accomplish.",
            "Trace what happens to your inputs step by step.",
            f"Check your return value and edge conditions for {parsed['function_name']}.",
        ]

    return parsed
