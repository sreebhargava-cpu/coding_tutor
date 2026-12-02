import React, { useEffect, useState, useCallback, useRef } from "react";
import {
  HintResponse,
  ExplainConceptResponse,
  ConceptTurn,
  CodeQualityResponse,
  EdgeCaseResponse,
  ExplainErrorResponse,
  ProblemSummary,
  ProblemDetail,
  ExecutionResult,
} from "./types";
import {
  fetchProblems,
  fetchProblemDetail,
  requestSocraticHint,
  requestExplainError,
  streamExplainConcept,
  requestCodeQuality,
  requestEdgeCases,
  recordAttempt,
  fetchProgressSummary,
} from "./services/apiService";
import {
  stopExecution,
  getPyodide,
  executeAndTestCode,
  runWithInput,
  ScriptExecutionResult,
} from "./services/pyodideService";
import { Navbar } from "./components/Navbar";
import { ProblemDescription } from "./components/ProblemDescription";
import { CodeEditor } from "./components/CodeEditor";
import { ConsoleOutput } from "./components/ConsoleOutput";
import { TutorPanel } from "./components/TutorPanel";
import { ConceptModal } from "./components/ConceptModal";
import { QualityFeedbackModal } from "./components/QualityFeedbackModal";
import { EdgeCaseModal } from "./components/EdgeCaseModal";
import { ExplainErrorModal } from "./components/ExplainErrorModal";
import { Dashboard } from "./components/Dashboard";
import { HomePage } from "./components/HomePage";

import { api, Account, AuthScreen } from "./services/auth";
import { LearningHub } from "./components/LearningHub";
import { TracePanel } from "./components/TracePanel";

export function App() {
  const [account, setAccount] = useState<Account | null>(null);
  const [checking, setChecking] = useState(true);
  useEffect(() => {
    let active = true;
    const expire = () => {
      stopExecution();
      localStorage.removeItem("tutorToken");
      setAccount(null);
    };
    window.addEventListener("session-expired", expire);
    if (localStorage.getItem("tutorToken"))
      api<Account>("/auth/me")
        .then((a) => {
          if (active) setAccount(a);
        })
        .catch(expire)
        .finally(() => {
          if (active) setChecking(false);
        });
    else setChecking(false);
    return () => {
      active = false;
      window.removeEventListener("session-expired", expire);
    };
  }, []);
  if (checking)
    return (
      <div className="p-8 text-slate-200 bg-slate-950 min-h-screen">
        Loading account...
      </div>
    );
  if (!account) return <AuthScreen onLogin={setAccount} />;
  return (
    <TutorApp
      key={account.id}
      account={account}
      onLogout={async () => {
        try {
          await api("/auth/logout", { method: "POST" });
        } catch {
          /* Discard local credentials even if the network is unavailable. */
        } finally {
          stopExecution();
          localStorage.removeItem("tutorToken");
          setAccount(null);
        }
      }}
    />
  );
}
function TutorApp({
  account,
  onLogout,
}: {
  account: Account;
  onLogout: () => void;
}) {
  const storageKey = (key: string) => `tutor_${account.id}_${key}`;
  const [notice, setNotice] = useState("");
  const [traceOpen, setTraceOpen] = useState(false);
  const running = useRef(false);
  const runGeneration = useRef(0);
  useEffect(
    () => () => {
      stopExecution();
    },
    [],
  );
  const [problems, setProblems] = useState<ProblemSummary[]>([]);

  const savedLastId = localStorage.getItem(storageKey("lastProblemId")) || "";
  const [currentProblemId, setCurrentProblemId] = useState<string>(savedLastId);
  const selectedProblem = useRef(currentProblemId);
  selectedProblem.current = currentProblemId;
  const [currentProblem, setCurrentProblem] = useState<ProblemDetail | null>(
    null,
  );
  const [loadingProblem, setLoadingProblem] = useState<boolean>(true);

  const [studentCode, setStudentCode] = useState<string>("");
  const [executionResult, setExecutionResult] =
    useState<ExecutionResult | null>(null);
  const [scriptResult, setScriptResult] =
    useState<ScriptExecutionResult | null>(null);
  const [activeRunMode, setActiveRunMode] = useState<"test" | "script">("test");
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [isPyodideReady, setIsPyodideReady] = useState<boolean>(false);

  // Socratic Hint State
  const [hint, setHint] = useState<HintResponse | null>(null);
  const [hintLevel, setHintLevel] = useState<number>(1);
  const [previousHints, setPreviousHints] = useState<string[]>([]);
  const [hintsUsedCount, setHintsUsedCount] = useState<number>(0);
  const [loadingHint, setLoadingHint] = useState<boolean>(false);
  const [hintError, setHintError] = useState<string | null>(null);
  const [recurringWeaknesses, setRecurringWeaknesses] = useState<string[]>([]);

  // Navigation View
  const [activeView, setActiveView] = useState<
    "home" | "workspace" | "dashboard" | "learning"
  >("home");

  // Modals state
  const [conceptModalOpen, setConceptModalOpen] = useState<boolean>(false);
  const [conceptData, setConceptData] = useState<ExplainConceptResponse | null>(
    null,
  );
  const [conceptStreamingText, setConceptStreamingText] = useState<string>("");
  const [conceptHistory, setConceptHistory] = useState<ConceptTurn[]>([]);
  const [conceptLoading, setConceptLoading] = useState<boolean>(false);
  const [conceptError, setConceptError] = useState<string | null>(null);
  const [selectedConceptText, setSelectedConceptText] = useState<string>("");

  const [qualityModalOpen, setQualityModalOpen] = useState<boolean>(false);
  const [qualityData, setQualityData] = useState<CodeQualityResponse | null>(
    null,
  );
  const [qualityLoading, setQualityLoading] = useState<boolean>(false);
  const [qualityError, setQualityError] = useState<string | null>(null);

  const [edgeCaseModalOpen, setEdgeCaseModalOpen] = useState<boolean>(false);
  const [edgeCaseData, setEdgeCaseData] = useState<EdgeCaseResponse | null>(
    null,
  );
  const [edgeCaseLoading, setEdgeCaseLoading] = useState<boolean>(false);

  const [errorModalOpen, setErrorModalOpen] = useState<boolean>(false);
  const [errorData, setErrorData] = useState<ExplainErrorResponse | null>(null);
  const [errorLoading, setErrorLoading] = useState<boolean>(false);
  const [errorExplainError, setErrorExplainError] = useState<string | null>(
    null,
  );

  // Track the exact code that produced the latest executionResult and in-flight requests
  const lastExecutedCodeRef = useRef<string>("");
  const abortRefs = useRef<Record<string, AbortController | null>>({});

  const cancelTutorRequests = useCallback(() => {
    Object.values(abortRefs.current).forEach((ctrl) => ctrl?.abort());
    abortRefs.current = {};
  }, []);

  useEffect(() => () => cancelTutorRequests(), [cancelTutorRequests]);

  // Preload Pyodide
  useEffect(() => {
    let active = true;
    getPyodide()
      .then(() => {
        if (active) setIsPyodideReady(true);
      })
      .catch((err) => {
        if (active) setNotice("Failed to load Python: " + String(err));
      });
    return () => {
      active = false;
    };
  }, []);

  // Helper: select a problem and persist to localStorage
  const handleSelectProblem = useCallback(
    (id: string) => {
      if (running.current || traceOpen) {
        stopExecution();
        runGeneration.current++;
        running.current = false;
        setIsRunning(false);
        setTraceOpen(false);
      }
      cancelTutorRequests();
      selectedProblem.current = id;
      setCurrentProblemId(id);
      setHint(null);
      setHintError(null);
      setLoadingHint(false);
      setConceptData(null);
      setConceptStreamingText("");
      setConceptHistory([]);
      setConceptError(null);
      setConceptLoading(false);
      setQualityData(null);
      setQualityError(null);
      setQualityLoading(false);
      setErrorData(null);
      setErrorExplainError(null);
      setErrorLoading(false);
      setEdgeCaseData(null);
      setEdgeCaseLoading(false);
      lastExecutedCodeRef.current = "";
      setConceptModalOpen(false);
      setQualityModalOpen(false);
      setErrorModalOpen(false);
      setEdgeCaseModalOpen(false);
      localStorage.setItem(storageKey("lastProblemId"), id);
    },
    [traceOpen, cancelTutorRequests],
  );

  // Fetch problem list on start
  const loadProblemList = useCallback(async () => {
    try {
      const list = await fetchProblems();
      setProblems(list);
      if (list.length && !list.some((p) => p.id === currentProblemId))
        handleSelectProblem(list[0].id);
    } catch (err) {
      setNotice("Failed to load problem list: " + String(err));
    }
  }, [currentProblemId, handleSelectProblem]);

  useEffect(() => {
    loadProblemList();
  }, [loadProblemList]);

  // Load selected problem detail
  useEffect(() => {
    if (!currentProblemId) return;

    let isMounted = true;
    setLoadingProblem(true);
    fetchProblemDetail(currentProblemId)
      .then((detail) => {
        if (!isMounted) return;
        setCurrentProblem(detail);

        // Restore saved code or use starter code
        const savedCode = localStorage.getItem(
          storageKey(`lastCode_${currentProblemId}`),
        );
        if (savedCode !== null) {
          setStudentCode(savedCode);
        } else {
          setStudentCode(detail.starter_code);
        }

        setExecutionResult(null);
        setHint(null);
        setHintLevel(1);
        setPreviousHints([]);
        setHintsUsedCount(0);
      })
      .catch((err) =>
        setNotice("Failed to load problem detail: " + String(err)),
      )
      .finally(() => {
        if (isMounted) setLoadingProblem(false);
      });

    return () => {
      isMounted = false;
    };
  }, [currentProblemId]);

  const updateCode = (value: string) => {
    setStudentCode(value);
    if (currentProblem?.id === currentProblemId) {
      try {
        localStorage.setItem(storageKey(`lastCode_${currentProblemId}`), value);
      } catch {
        setNotice(
          "Code could not be saved locally. Your browser storage may be full.",
        );
      }
    }
  };

  // Refresh weakness tracking on mount
  useEffect(() => {
    fetchProgressSummary()
      .then((summary) => setRecurringWeaknesses(summary.recurring_weaknesses))
      .catch((err) => setNotice("Failed to fetch summary: " + String(err)));
  }, []);

  // Run Script with custom input
  const handleRunWithInput = async (userInput: string) => {
    if (loadingProblem || running.current || traceOpen) return;
    running.current = true;
    const generation = ++runGeneration.current;
    const codeSnapshot = studentCode;
    setNotice("");
    setIsRunning(true);
    setActiveRunMode("script");

    try {
      const res = await runWithInput(codeSnapshot, userInput);
      if (generation !== runGeneration.current) return;
      lastExecutedCodeRef.current = codeSnapshot;
      setErrorData(null);
      setErrorExplainError(null);
      setScriptResult(res);
      setExecutionResult({
        status: res.status === "success" ? "passed" : (res.status as any),
        error_type: res.error_type,
        error_message: res.error_message,
        error_line: res.error_line,
        traceback: (res as any).traceback,
        stdout: res.stdout,
        stderr: res.stderr,
        passed_tests: res.status === "success" ? 1 : 0,
        total_tests: 1,
        test_results: [],
        execution_time_ms: res.execution_time_ms,
      });
    } catch (err) {
      setNotice("Script execution failed: " + String(err));
    } finally {
      if (generation === runGeneration.current) {
        running.current = false;
        setIsRunning(false);
      }
    }
  };

  // Run Code with Pyodide
  const handleRunCode = async () => {
    if (!currentProblem || loadingProblem || running.current || traceOpen)
      return;
    running.current = true;
    const generation = ++runGeneration.current;
    const codeSnapshot = studentCode;
    setNotice("");
    setIsRunning(true);
    setActiveRunMode("test");

    try {
      const res = await executeAndTestCode(
        codeSnapshot,
        currentProblem.function_name,
        currentProblem.test_cases,
      );
      if (generation !== runGeneration.current) return;
      lastExecutedCodeRef.current = codeSnapshot;
      setErrorData(null);
      setErrorExplainError(null);
      setExecutionResult(res);
      if (res.error_type === "Cancelled") return;

      // Record Attempt to Database
      const categories: Record<string, string> = {
        IndexError: "indexing",
        KeyError: "data_structures",
        TypeError: "type_error",
        SyntaxError: "syntax_error",
        NameError: "variable_error",
        ZeroDivisionError: "edge_case",
      };
      const bugCategory =
        categories[res.error_type || ""] ||
        (hint?.bug_category !== "preset_curated"
          ? hint?.bug_category
          : undefined) ||
        (res.status === "timeout" ? "loops" : "logical_error");
      await recordAttempt(
        currentProblem.id,
        codeSnapshot,
        res,
        bugCategory,
        hintsUsedCount,
      );

      // Refresh problem list to show solved checkmark
      if (res.status === "passed") {
        loadProblemList();
      }

      // Refresh weakness indicators
      fetchProgressSummary()
        .then((s) => setRecurringWeaknesses(s.recurring_weaknesses))
        .catch((e) => setNotice(e.message));
    } catch (err) {
      setNotice("Execution failed: " + String(err));
    } finally {
      if (generation === runGeneration.current) {
        running.current = false;
        setIsRunning(false);
      }
    }
  };

  // Socratic Hint Progression
  const handleRequestHint = async (nextLevel: boolean = false) => {
    if (!currentProblem || loadingProblem || loadingHint) return;
    const problemId = currentProblem.id;
    abortRefs.current.hint?.abort();
    const ctrl = new AbortController();
    abortRefs.current.hint = ctrl;

    const targetLevel = nextLevel ? Math.min(3, hintLevel + 1) : hintLevel;
    setLoadingHint(true);
    setHintError(null);

    try {
      const hintRes = await requestSocraticHint(
        currentProblem.id,
        studentCode,
        executionResult,
        targetLevel,
        previousHints,
        1,
        ctrl.signal,
      );

      if (selectedProblem.current !== problemId || ctrl.signal.aborted) return;
      setHint(hintRes);
      setHintLevel(targetLevel);
      setPreviousHints((prev) => [...prev, hintRes.socratic_question]);
      setHintsUsedCount((prev) => prev + 1);
    } catch (err: any) {
      if (err?.name === "AbortError") return;
      setHintError(err?.message || "Failed to request hint.");
    } finally {
      if (!ctrl.signal.aborted) {
        setLoadingHint(false);
      }
    }
  };

  // Explain Error Action (always uses latest execution error and its code snapshot)
  const handleAskExplainError = async () => {
    if (!currentProblem || loadingProblem || !executionResult) return;
    const errType =
      executionResult.error_type ||
      (executionResult.status === "timeout" ? "Timeout" : "");
    if (!errType) return;

    const problemId = currentProblem.id;
    abortRefs.current.error?.abort();
    const ctrl = new AbortController();
    abortRefs.current.error = ctrl;

    setErrorData(null);
    setErrorExplainError(null);
    setErrorLoading(true);
    setErrorModalOpen(true);

    try {
      const exp = await requestExplainError(
        currentProblem.id,
        lastExecutedCodeRef.current || studentCode,
        errType,
        executionResult.error_message || "",
        executionResult.error_line,
        executionResult.traceback || executionResult.stderr,
        ctrl.signal,
      );
      if (selectedProblem.current !== problemId || ctrl.signal.aborted) return;
      setErrorData(exp);
    } catch (err: any) {
      if (err?.name === "AbortError") return;
      setErrorExplainError(err?.message || "Failed to explain error.");
    } finally {
      if (!ctrl.signal.aborted) {
        setErrorLoading(false);
      }
    }
  };

  // Explain Concept Action
  const handleExplainSelection = (text: string) => {
    setSelectedConceptText(text);
    setConceptModalOpen(true);
    handleSearchConcept(text, false);
  };

  const handleSearchConcept = async (
    conceptName: string,
    isFollowUp: boolean = false,
  ) => {
    if (loadingProblem) return;
    const problemId = currentProblem?.id;
    abortRefs.current.concept?.abort();
    const ctrl = new AbortController();
    abortRefs.current.concept = ctrl;

    const nextHistory = isFollowUp ? conceptHistory : [];
    if (!isFollowUp) {
      setConceptHistory([]);
    }

    setConceptError(null);
    setConceptStreamingText("");
    setConceptLoading(true);

    try {
      const data = await streamExplainConcept(
        {
          problemId,
          code: studentCode,
          selectedText: conceptName,
          conceptName,
          question: conceptName,
          conversationHistory: nextHistory,
        },
        (chunk) => {
          if (!ctrl.signal.aborted) {
            setConceptStreamingText((prev) => prev + chunk);
          }
        },
        ctrl.signal,
      );
      if (
        (problemId && selectedProblem.current !== problemId) ||
        ctrl.signal.aborted
      ) {
        return;
      }
      setConceptData(data);
      setConceptHistory([
        ...nextHistory,
        { role: "student", content: conceptName },
        { role: "tutor", content: data.explanation },
      ]);
    } catch (err: any) {
      if (err?.name === "AbortError") return;
      setConceptError(err?.message || "Failed to explain concept.");
    } finally {
      if (!ctrl.signal.aborted) {
        setConceptLoading(false);
      }
    }
  };

  // Code Quality Coach Action
  const handleOpenQualityModal = async () => {
    if (!currentProblem || loadingProblem) return;
    const problemId = currentProblem.id;
    abortRefs.current.quality?.abort();
    const ctrl = new AbortController();
    abortRefs.current.quality = ctrl;

    setQualityData(null);
    setQualityError(null);
    setQualityModalOpen(true);
    setQualityLoading(true);
    try {
      const q = await requestCodeQuality(
        currentProblem.id,
        studentCode,
        ctrl.signal,
      );
      if (selectedProblem.current !== problemId || ctrl.signal.aborted) return;
      setQualityData(q);
    } catch (err: any) {
      if (err?.name === "AbortError") return;
      setQualityError(err?.message || "Failed to analyze code quality.");
    } finally {
      if (!ctrl.signal.aborted) {
        setQualityLoading(false);
      }
    }
  };

  // Edge-Case Coach Action
  const handleOpenEdgeCaseModal = async () => {
    if (!currentProblem || loadingProblem) return;
    const problemId = currentProblem.id;
    abortRefs.current.edge?.abort();
    const ctrl = new AbortController();
    abortRefs.current.edge = ctrl;

    setEdgeCaseData(null);
    setEdgeCaseModalOpen(true);
    setEdgeCaseLoading(true);
    try {
      const ec = await requestEdgeCases(
        currentProblem.id,
        studentCode,
        ctrl.signal,
      );
      if (selectedProblem.current !== problemId || ctrl.signal.aborted) return;
      setEdgeCaseData(ec);
    } catch (err: any) {
      if (err?.name === "AbortError") return;
      setNotice("Failed to get edge cases: " + String(err));
    } finally {
      if (!ctrl.signal.aborted) {
        setEdgeCaseLoading(false);
      }
    }
  };

  const handleResetCode = () => {
    if (
      currentProblem &&
      window.confirm("Reset editor to original starter code?")
    ) {
      updateCode(currentProblem.starter_code);
      lastExecutedCodeRef.current = "";
      setExecutionResult(null);
      setErrorData(null);
      setErrorExplainError(null);
    }
  };

  return (
    <div className="h-screen w-screen flex flex-col bg-slate-950 overflow-hidden font-sans">
      {/* Top Navbar */}
      <Navbar
        problems={problems}
        currentProblemId={currentProblemId}
        onSelectProblem={handleSelectProblem}
        activeView={activeView}
        setActiveView={setActiveView}
        isPyodideReady={isPyodideReady}
      />

      <div className="flex justify-between items-center px-4 py-2 bg-slate-900 border-b border-slate-800 text-slate-200 text-xs gap-3 flex-wrap">
        <span>
          {account.display_name} · {account.role}
        </span>
        <div className="flex gap-3">
          <button
            className="hub-button"
            onClick={() => setActiveView("learning")}
          >
            Learning studio
          </button>
          <button className="hub-button" onClick={onLogout}>
            Sign out
          </button>
        </div>
      </div>
      {notice && (
        <div
          role="alert"
          className="bg-rose-950 text-rose-200 p-3 text-sm flex justify-between"
        >
          {notice}
          <button onClick={() => setNotice("")}>Dismiss</button>
        </div>
      )}
      {/* Main View Area */}
      <main className="flex-1 overflow-hidden relative">
        {activeView === "learning" ? (
          <LearningHub
            account={account}
            problems={problems}
            onPractice={(id) => {
              handleSelectProblem(id);
              setActiveView("workspace");
            }}
          />
        ) : activeView === "home" ? (
          <HomePage
            problems={problems}
            onStartProblem={(id) => {
              handleSelectProblem(id);
              setActiveView("workspace");
            }}
            onGoToAnalytics={() => setActiveView("dashboard")}
            onRefreshProblems={loadProblemList}
            lastProblemId={localStorage.getItem(storageKey("lastProblemId"))}
            lastProblemCode={null}
          />
        ) : activeView === "dashboard" ? (
          <Dashboard
            onSelectProblem={(id) => {
              handleSelectProblem(id);
              setActiveView("workspace");
            }}
            onReturnToWorkspace={() => setActiveView("workspace")}
          />
        ) : loadingProblem ||
          !currentProblem ||
          currentProblem.id !== currentProblemId ? (
          <div role="status" className="p-8 text-slate-300">
            Loading problem...
          </div>
        ) : (
          <div className="h-full grid grid-cols-12 divide-x divide-slate-800">
            {/* Left Column: Problem Statement & Objectives (3 cols) */}
            <div className="col-span-3 h-full overflow-hidden bg-slate-900/60">
              <ProblemDescription
                problem={currentProblem}
                loading={loadingProblem}
              />
            </div>

            {/* Middle Column: Monaco Code Editor & Console Output (6 cols) */}
            <div className="col-span-6 h-full flex flex-col overflow-hidden">
              {/* Code Editor (60% height) */}
              <div className="h-[62%]">
                <CodeEditor
                  code={studentCode}
                  onChange={updateCode}
                  onRun={handleRunCode}
                  onRunWithInput={handleRunWithInput}
                  onReset={handleResetCode}
                  isRunning={isRunning || traceOpen}
                  disabled={loadingProblem}
                  onStop={stopExecution}
                  onTrace={() => {
                    if (!running.current) setTraceOpen(true);
                  }}
                  onExplainSelection={handleExplainSelection}
                />
              </div>

              {/* Console & Test Case Output (38% height) */}
              <div className="h-[38%] border-t border-slate-800">
                <ConsoleOutput
                  result={executionResult}
                  isRunning={isRunning}
                  onAskExplainError={handleAskExplainError}
                />
              </div>
            </div>

            {/* Right Column: AI Socratic Tutor Mentor Panel (3 cols) */}
            <div className="col-span-3 h-full overflow-hidden">
              <TutorPanel
                hint={hint}
                loadingHint={loadingHint}
                hintError={hintError}
                onRequestHint={handleRequestHint}
                onRequestExplainError={handleAskExplainError}
                onOpenConceptModal={() => setConceptModalOpen(true)}
                onOpenQualityModal={handleOpenQualityModal}
                onOpenEdgeCaseModal={handleOpenEdgeCaseModal}
                executionResult={executionResult}
                recurringWeaknesses={recurringWeaknesses}
              />
            </div>
          </div>
        )}
      </main>

      {traceOpen && currentProblem && (
        <TracePanel
          code={studentCode}
          problem={currentProblem}
          onStop={stopExecution}
          onClose={() => setTraceOpen(false)}
        />
      )}
      {/* Interactive Modals */}
      <ConceptModal
        isOpen={conceptModalOpen}
        onClose={() => setConceptModalOpen(false)}
        conceptData={conceptData}
        streamingText={conceptStreamingText}
        loading={conceptLoading}
        error={conceptError}
        onSearchConcept={handleSearchConcept}
        onResetConversation={() => {
          setConceptData(null);
          setConceptHistory([]);
          setConceptStreamingText("");
          setConceptError(null);
        }}
        history={conceptHistory}
        initialSelection={selectedConceptText}
      />

      <QualityFeedbackModal
        isOpen={qualityModalOpen}
        onClose={() => setQualityModalOpen(false)}
        data={qualityData}
        loading={qualityLoading}
        error={qualityError}
      />

      <EdgeCaseModal
        isOpen={edgeCaseModalOpen}
        onClose={() => setEdgeCaseModalOpen(false)}
        data={edgeCaseData}
        loading={edgeCaseLoading}
      />

      <ExplainErrorModal
        isOpen={errorModalOpen}
        onClose={() => setErrorModalOpen(false)}
        data={errorData}
        loading={errorLoading}
        error={errorExplainError}
      />
    </div>
  );
}

export default App;
