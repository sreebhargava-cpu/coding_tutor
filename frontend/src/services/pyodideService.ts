import { ExecutionResult, TestCase } from "../types";
let worker: Worker | undefined;
let sequence = 0;
let busy = false;
const pending = new Map<
  number,
  {
    resolve: (value: any) => void;
    reject: (error: Error) => void;
    timer: ReturnType<typeof setTimeout>;
  }
>();
function instance() {
  if (!worker) {
    worker = new Worker(new URL("./python.worker.ts", import.meta.url), {
      type: "module",
    });
    worker.onmessage = ({ data }) => {
      const task = pending.get(data.id);
      if (!task) return;
      clearTimeout(task.timer);
      pending.delete(data.id);
      if (data.error) task.reject(new Error(data.error));
      else task.resolve(data.result);
    };
    worker.onerror = () => dispose("Python runtime failed to load. Try again.");
  }
  return worker;
}
function dispose(reason: string) {
  worker?.terminate();
  worker = undefined;
  for (const task of pending.values()) {
    clearTimeout(task.timer);
    task.reject(new Error(reason));
  }
  pending.clear();
}
export function stopExecution() {
  dispose("Execution stopped by you.");
}
function request(payload: object, timeout: number) {
  return new Promise<any>((resolve, reject) => {
    const id = ++sequence;
    const timer = setTimeout(
      () => dispose("Execution timed out. Check for an infinite loop."),
      timeout,
    );
    pending.set(id, { resolve, reject, timer });
    instance().postMessage({ id, ...payload });
  });
}
export function getPyodide() {
  return request({ mode: "ready" }, 60000);
}
async function execute(payload: object): Promise<any> {
  if (busy) throw new Error("Wait for the current run or stop it first.");
  busy = true;
  const start = performance.now();
  try {
    await getPyodide();
    return {
      ...(await request(payload, 10000)),
      execution_time_ms: Math.round(performance.now() - start),
    };
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    return {
      status: message.includes("timed out") ? "timeout" : "runtime_error",
      error_type: message.includes("stopped") ? "Cancelled" : "ExecutionError",
      error_message: message,
      stdout: "",
      stderr: "",
      passed_tests: 0,
      total_tests: 0,
      test_results: [],
      steps: [],
      execution_time_ms: Math.round(performance.now() - start),
    };
  } finally {
    dispose("Execution finished");
    busy = false;
  }
}
export function executeAndTestCode(
  code: string,
  functionName: string,
  tests: TestCase[],
): Promise<ExecutionResult> {
  return execute({ mode: "test", code, functionName, tests });
}
export interface ScriptExecutionResult {
  status: "success" | "runtime_error" | "syntax_error" | "timeout";
  stdout: string;
  stderr: string;
  error_type?: string;
  error_message?: string;
  error_line?: number;
  execution_time_ms: number;
}
export function runWithInput(
  code: string,
  input: string,
): Promise<ScriptExecutionResult> {
  return execute({ mode: "script", code, input });
}
export interface TraceStep {
  line: number;
  event: string;
  function: string;
  locals: Record<string, string>;
  stack: string[];
  return_value?: string;
}
export interface TraceResult {
  steps: TraceStep[];
  truncated: boolean;
  error_message?: string;
  stdout: string;
}
export function traceCode(
  code: string,
  functionName: string,
  tests: TestCase[],
): Promise<TraceResult> {
  return execute({
    mode: "trace",
    code,
    functionName,
    tests: tests.filter((t) => !t.is_hidden).slice(0, 1),
  });
}
