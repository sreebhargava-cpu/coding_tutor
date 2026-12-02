from pydantic import BaseModel, Field, model_validator, ConfigDict
from typing import List, Optional, Any, Dict, Literal
from datetime import datetime

class TestCaseItem(BaseModel):
    input: Any
    input_str: Optional[str] = None
    expected: Any
    expected_str: Optional[str] = None
    is_hidden: bool = False
    explanation: Optional[str] = None

class ProblemBase(BaseModel):
    id: str
    title: str
    difficulty: str
    category: str
    learning_objective: str
    order_index: int = 0
    is_preset: bool = True

class ProblemSummary(ProblemBase):
    is_solved: bool = False
    attempt_count: int = 0

    model_config = ConfigDict(from_attributes=True)

class ProblemDetail(ProblemBase):
    description: str = Field(min_length=1, max_length=12000)
    starter_code: str
    function_name: str
    test_cases: List[TestCaseItem]
    edge_cases: Optional[List[Dict[str, Any]]] = None
    hints: Optional[List[str]] = None
    is_solved: bool = False

    model_config = ConfigDict(from_attributes=True)

class CustomProblemGenerateRequest(BaseModel):
    description: str = Field(min_length=1, max_length=12000)

class CustomProblemSaveRequest(BaseModel):
    id: Optional[str] = None
    title: str = Field(min_length=1, max_length=150)
    difficulty: str = Field(default="Beginner", max_length=20)
    category: str = Field(default="Custom", min_length=1, max_length=50)
    description: str = Field(min_length=1, max_length=12000)
    learning_objective: str
    starter_code: str
    function_name: str = Field(min_length=1, max_length=80)
    test_cases: List[TestCaseItem]
    solution_approach: Optional[str] = ""
    edge_cases: Optional[List[Dict[str, Any]]] = None
    hints: Optional[List[str]] = None

class TestResultDetail(BaseModel):
    test_index: int
    input_str: str
    expected_str: str
    actual_str: Optional[str] = None
    passed: bool
    is_hidden: bool = False
    error: Optional[str] = None

class ExecutionResultPayload(BaseModel):
    status: str # passed, wrong_answer, runtime_error, syntax_error, timeout
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    error_line: Optional[int] = None
    stdout: Optional[str] = ""
    stderr: Optional[str] = ""
    passed_tests: int = 0
    total_tests: int = 0
    test_results: List[TestResultDetail] = []
    execution_time_ms: float = 0.0

class HintRequest(BaseModel):
    problem_id: str
    code: str = Field(max_length=50000)
    execution_result: Optional[ExecutionResultPayload] = None
    current_hint_level: int = Field(default=1, ge=1, le=3)
    previous_hints: List[str] = []
    attempt_number: int = 1

class HintResponse(BaseModel):
    bug_category: str
    hint_level: int # 1: Conceptual, 2: Directional, 3: Specific
    hint_title: str
    socratic_question: str
    hint_body: str
    targeted_line: Optional[int] = None
    should_reveal_solution: bool = False
    next_hint_available: bool = True
    source: str = "gemini"
    is_fallback: bool = False
    fallback_reason: Optional[str] = None

class ExplainErrorRequest(BaseModel):
    problem_id: str
    code: str = Field(max_length=50000)
    error_type: str = ""
    error_message: str = ""
    error_line: Optional[int] = None
    traceback: Optional[str] = None

class ExplainErrorResponse(BaseModel):
    error_type: str
    friendly_summary: str
    what_happened: str
    why_it_happened: str
    guiding_question: str
    bug_category: str
    relevant_line: Optional[int] = None
    code_snippet: Optional[str] = None
    debugging_steps: List[str] = Field(default_factory=list)
    source: str = "gemini"
    is_fallback: bool = False
    fallback_reason: Optional[str] = None

class ConceptTurn(BaseModel):
    role: Literal["student", "tutor"]
    content: str = Field(max_length=4000)

class ExplainConceptRequest(BaseModel):
    problem_id: Optional[str] = None
    code: str = Field(default="", max_length=50000)
    selected_text: str = Field(default="", max_length=2000)
    concept_name: Optional[str] = None
    question: Optional[str] = Field(default=None, max_length=2000)
    conversation_history: List[ConceptTurn] = Field(default_factory=list)

class ExplainConceptResponse(BaseModel):
    concept_name: str
    explanation: str
    context_in_your_code: str = ""
    mini_example: str = ""
    pro_tip: str = ""
    follow_up_suggestions: List[str] = Field(default_factory=list)
    source: str = "gemini"
    is_fallback: bool = False
    fallback_reason: Optional[str] = None

class CodeQualityRequest(BaseModel):
    problem_id: str
    code: str = Field(max_length=50000)

class CodeQualityResponse(BaseModel):
    score: int = Field(ge=0, le=100)
    source: str = "AST analysis"
    rubric: Dict[str, int] = Field(default_factory=dict)
    rubric_max: Dict[str, int] = Field(default_factory=dict)
    findings: List[str] = Field(default_factory=list)
    line_references: List[Dict[str, Any]] = Field(default_factory=list)
    readability_feedback: str
    strengths: List[str]
    improvement_questions: List[str]
    pythonic_tips: List[str]
    is_fallback: bool = False
    fallback_reason: Optional[str] = None

class EdgeCaseRequest(BaseModel):
    problem_id: str
    code: str = Field(max_length=50000)

class EdgeCaseItem(BaseModel):
    name: str
    input_example: str
    why_important: str
    what_could_go_wrong: str

class EdgeCaseResponse(BaseModel):
    challenge_title: str
    intro_message: str
    edge_cases: List[EdgeCaseItem]
    socratic_challenge_question: str
    source: str = "gemini"
    is_fallback: bool = False
    fallback_reason: Optional[str] = None

class RecordAttemptRequest(BaseModel):
    problem_id: str
    code: str = Field(max_length=50000)
    status: Literal["passed", "wrong_answer", "runtime_error", "syntax_error", "timeout"]
    error_type: Optional[str] = Field(default=None, max_length=80)
    error_message: Optional[str] = None
    error_line: Optional[int] = None
    bug_category: Optional[str] = Field(default=None, max_length=50)
    passed_tests: int = Field(default=0, ge=0)
    total_tests: int = Field(default=0, ge=0)
    execution_time_ms: float = Field(default=0, ge=0, allow_inf_nan=False)
    hints_used: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def valid_counts(self):
        if self.passed_tests > self.total_tests:
            raise ValueError("Passed tests cannot exceed total tests")
        return self

class DifficultyStat(BaseModel):
    category: str
    display_name: str
    count: int

class ProgressSummaryResponse(BaseModel):
    problems_attempted: int
    problems_solved: int
    total_problems: int
    completion_rate_percent: float
    attempt_success_rate_percent: float
    success_rate_percent: float # Kept for backward compatibility
    total_attempts: int
    common_difficulties: List[DifficultyStat]
    recurring_weaknesses: List[str]
    suggested_focus: str
    recent_attempts: List[Dict[str, Any]]
