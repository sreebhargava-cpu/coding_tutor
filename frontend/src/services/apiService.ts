import {
  ProblemSummary,
  ProblemDetail,
  HintResponse,
  ExplainErrorResponse,
  ExplainConceptResponse,
  ConceptTurn,
  CodeQualityResponse,
  EdgeCaseResponse,
  ProgressSummary,
  ExecutionResult,
} from "../types";

const API_BASE = "/api";
async function authenticatedFetch(input: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  const token = localStorage.getItem("tutorToken");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(input, { ...init, headers });
  if (res.status === 401) window.dispatchEvent(new Event("session-expired"));
  if (!res.ok) {
    const data = await res
      .clone()
      .json()
      .catch(() => ({}));
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Request failed. Try again.",
    );
  }
  return res;
}

export async function fetchProblems(): Promise<ProblemSummary[]> {
  const res = await authenticatedFetch(`${API_BASE}/problems`);
  if (!res.ok) throw new Error("Failed to fetch problems");
  return res.json();
}

export async function fetchProblemDetail(
  problemId: string,
): Promise<ProblemDetail> {
  const res = await authenticatedFetch(`${API_BASE}/problems/${problemId}`);
  if (!res.ok) throw new Error(`Failed to fetch problem ${problemId}`);
  return res.json();
}

export async function requestSocraticHint(
  problemId: string,
  code: string,
  executionResult: ExecutionResult | null,
  currentHintLevel: number,
  previousHints: string[],
  attemptNumber: number,
  signal?: AbortSignal,
): Promise<HintResponse> {
  const res = await authenticatedFetch(`${API_BASE}/tutor/hint`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify({
      problem_id: problemId,
      code,
      execution_result: executionResult,
      current_hint_level: currentHintLevel,
      previous_hints: previousHints,
      attempt_number: attemptNumber,
    }),
  });
  return res.json();
}

export async function requestExplainError(
  problemId: string,
  code: string,
  errorType: string,
  errorMessage: string,
  errorLine?: number,
  traceback?: string,
  signal?: AbortSignal,
): Promise<ExplainErrorResponse> {
  const res = await authenticatedFetch(`${API_BASE}/tutor/explain-error`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify({
      problem_id: problemId,
      code,
      error_type: errorType,
      error_message: errorMessage,
      error_line: errorLine,
      traceback,
    }),
  });
  return res.json();
}

export async function requestExplainConcept(
  problemId: string | undefined,
  code: string,
  selectedText: string,
  conceptName?: string,
  question?: string,
  conversationHistory: ConceptTurn[] = [],
  signal?: AbortSignal,
): Promise<ExplainConceptResponse> {
  const res = await authenticatedFetch(`${API_BASE}/tutor/explain-concept`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify({
      problem_id: problemId || null,
      code,
      selected_text: selectedText,
      concept_name: conceptName || selectedText,
      question: question || conceptName || selectedText,
      conversation_history: conversationHistory,
    }),
  });
  return res.json();
}

export async function streamExplainConcept(
  params: {
    problemId?: string;
    code: string;
    selectedText: string;
    conceptName?: string;
    question?: string;
    conversationHistory?: ConceptTurn[];
  },
  onChunk: (chunkText: string) => void,
  signal?: AbortSignal,
): Promise<ExplainConceptResponse> {
  const res = await authenticatedFetch(`${API_BASE}/tutor/explain-concept/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify({
      problem_id: params.problemId || null,
      code: params.code,
      selected_text: params.selectedText,
      concept_name: params.conceptName || params.selectedText,
      question: params.question || params.conceptName || params.selectedText,
      conversation_history: params.conversationHistory || [],
    }),
  });

  if (!res.body) {
    return requestExplainConcept(
      params.problemId,
      params.code,
      params.selectedText,
      params.conceptName,
      params.question,
      params.conversationHistory || [],
      signal,
    );
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalResponse: ExplainConceptResponse | null = null;

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop() || "";
    for (const rawEvent of events) {
      const dataLine = rawEvent
        .split("\n")
        .find((line) => line.startsWith("data: "));
      if (!dataLine) continue;
      try {
        const parsed = JSON.parse(dataLine.slice(6));
        if (parsed.event === "chunk" && typeof parsed.text === "string") {
          onChunk(parsed.text);
        } else if (parsed.event === "done" && parsed.response) {
          finalResponse = parsed.response as ExplainConceptResponse;
        }
      } catch {
        // Ignore malformed SSE chunk
      }
    }
  }

  if (finalResponse) return finalResponse;
  return requestExplainConcept(
    params.problemId,
    params.code,
    params.selectedText,
    params.conceptName,
    params.question,
    params.conversationHistory || [],
    signal,
  );
}

export async function requestCodeQuality(
  problemId: string,
  code: string,
  signal?: AbortSignal,
): Promise<CodeQualityResponse> {
  const res = await authenticatedFetch(`${API_BASE}/tutor/code-quality`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify({
      problem_id: problemId,
      code,
    }),
  });
  return res.json();
}

export async function requestEdgeCases(
  problemId: string,
  code: string,
  signal?: AbortSignal,
): Promise<EdgeCaseResponse> {
  const res = await authenticatedFetch(`${API_BASE}/tutor/edge-cases`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify({
      problem_id: problemId,
      code,
    }),
  });
  return res.json();
}

export async function recordAttempt(
  problemId: string,
  code: string,
  result: ExecutionResult,
  bugCategory?: string,
  hintsUsed: number = 0,
): Promise<{ status: string; attempt_id: number; is_solved: boolean }> {
  const res = await authenticatedFetch(`${API_BASE}/progress/attempt`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      problem_id: problemId,
      code,
      status: result.status,
      error_type: result.error_type,
      error_message: result.error_message,
      error_line: result.error_line,
      bug_category: bugCategory,
      passed_tests: result.passed_tests,
      total_tests: result.total_tests,
      execution_time_ms: result.execution_time_ms,
      hints_used: hintsUsed,
    }),
  });
  if (!res.ok) throw new Error("Failed to record attempt");
  return res.json();
}

export async function fetchProgressSummary(): Promise<ProgressSummary> {
  const res = await authenticatedFetch(`${API_BASE}/progress/summary`);
  if (!res.ok) throw new Error("Failed to fetch progress summary");
  return res.json();
}

export async function resetProgress(): Promise<{ status: string }> {
  const res = await authenticatedFetch(`${API_BASE}/progress/reset`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to reset progress");
  return res.json();
}

export async function fetchApiStatus(): Promise<{ gemini_available: boolean }> {
  try {
    const res = await authenticatedFetch("/api/status");
    if (!res.ok) return { gemini_available: false };
    return res.json();
  } catch {
    return { gemini_available: false };
  }
}

export async function generateCustomProblem(description: string): Promise<any> {
  const res = await authenticatedFetch(`${API_BASE}/problems/custom/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ description }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to generate custom problem");
  }
  return res.json();
}

export async function saveCustomProblem(
  problem: any,
): Promise<{ status: string; id: string; title: string }> {
  const res = await authenticatedFetch(`${API_BASE}/problems/custom/save`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(problem),
  });
  if (!res.ok) throw new Error("Failed to save custom problem");
  return res.json();
}

export async function deleteCustomProblem(
  problemId: string,
): Promise<{
  status: string;
  message: string;
  deleted_attempts_count: number;
}> {
  const res = await authenticatedFetch(`${API_BASE}/problems/${problemId}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to delete problem");
  }
  return res.json();
}
