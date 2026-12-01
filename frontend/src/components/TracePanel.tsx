import { useEffect, useState, useRef } from "react";
import { traceCode, TraceResult } from "../services/pyodideService";
import { ProblemDetail } from "../types";
export function TracePanel({
  code,
  problem,
  onClose,
  onStop,
}: {
  code: string;
  problem: ProblemDetail;
  onClose: () => void;
  onStop: () => void;
}) {
  const [result, setResult] = useState<TraceResult | null>(null);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState("");
  const recording = useRef<Promise<TraceResult> | null>(null);
  useEffect(() => {
    let active = true;
    if (!recording.current)
      recording.current = traceCode(
        code,
        problem.function_name,
        problem.test_cases,
      );
    recording.current
      .then((r) => {
        if (active) setResult(r);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, []);
  useEffect(() => {
    if (!playing || !result) return;
    const timer = setInterval(
      () =>
        setIndex((i) => {
          if (i >= result.steps.length - 1) {
            setPlaying(false);
            return i;
          }
          return i + 1;
        }),
      600,
    );
    return () => clearInterval(timer);
  }, [playing, result]);
  const step = result?.steps[index];
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Execution visualizer"
      className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4"
    >
      <section className="hub-card w-full max-w-6xl max-h-[95vh] overflow-y-auto text-slate-100 space-y-4">
        <div className="flex justify-between">
          <h2 className="text-xl font-semibold">Execution visualizer</h2>
          <button
            className="hub-button"
            onClick={() => {
              if (!result && !error) onStop();
              onClose();
            }}
          >
            Close visualizer
          </button>
        </div>
        <p className="text-sm text-slate-400">
          A replay of your code with the first visible test input. Each line
          event shows state immediately before that line runs. Up to 500 events
          are captured.
        </p>
        {!result && !error && (
          <p>
            Recording execution…{" "}
            <button className="hub-button" onClick={onStop}>
              Stop recording
            </button>
          </p>
        )}
        {(error || result?.error_message) && (
          <p role="alert" className="text-rose-300">
            {error || result?.error_message}
          </p>
        )}
        {result && (
          <>
            <div className="flex gap-3 items-center flex-wrap">
              <button
                className="hub-button"
                disabled={!step || index === 0}
                onClick={() => {
                  setPlaying(false);
                  setIndex((i) => i - 1);
                }}
              >
                Previous
              </button>
              <button
                className="hub-primary"
                disabled={!step}
                onClick={() => {
                  if (index === result.steps.length - 1) setIndex(0);
                  setPlaying(!playing);
                }}
              >
                {playing ? "Pause" : "Play"}
              </button>
              <button
                className="hub-button"
                disabled={!step || index === result.steps.length - 1}
                onClick={() => {
                  setPlaying(false);
                  setIndex((i) => i + 1);
                }}
              >
                Next step
              </button>
              <span>
                Step {step ? index + 1 : 0} / {result.steps.length}
              </span>
            </div>
            <input
              aria-label="Execution step"
              className="w-full"
              type="range"
              min={0}
              max={Math.max(0, result.steps.length - 1)}
              value={index}
              onChange={(e) => {
                setPlaying(false);
                setIndex(Number(e.target.value));
              }}
            />
            <div className="grid md:grid-cols-2 gap-4">
              <pre className="bg-slate-950 p-3 rounded overflow-auto text-sm max-h-[55vh]">
                {code.split("\n").map((line, i) => (
                  <div
                    key={i}
                    className={
                      step?.line === i + 1
                        ? "bg-indigo-700/70 text-white"
                        : "text-slate-300"
                    }
                  >
                    <span className="text-slate-500 inline-block w-10">
                      {i + 1}
                    </span>
                    {line || " "}
                  </div>
                ))}
              </pre>
              <div className="space-y-3">
                <h3>Call stack</h3>
                <p className="font-mono text-indigo-200">
                  {step?.stack.join(" → ") || "No trace events"}
                </p>
                <p className="text-xs text-slate-400">
                  {step?.event} in {step?.function}
                  {step?.event === "return" ? ` → ${step.return_value}` : ""}
                </p>
                <h3>Variables</h3>
                <dl className="text-sm font-mono space-y-2">
                  {Object.entries(step?.locals || {}).map(([k, v]) => (
                    <div key={k} className="grid grid-cols-3 gap-2">
                      <dt className="text-indigo-300">{k}</dt>
                      <dd className="col-span-2 break-all">{v}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            </div>
            {result.truncated && (
              <p className="text-amber-300">
                Recording stopped at 500 events. Execution continued under the
                time limit.
              </p>
            )}
            <pre className="text-xs whitespace-pre-wrap">{result.stdout}</pre>
          </>
        )}
      </section>
    </div>
  );
}
