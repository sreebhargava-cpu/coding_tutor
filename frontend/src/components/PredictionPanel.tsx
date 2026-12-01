import { useEffect, useState } from "react";
import { api } from "../services/auth";
import { runWithInput } from "../services/pyodideService";
export function PredictionPanel() {
  const [quizzes, setQuizzes] = useState<any[]>([]);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState("");
  const [feedback, setFeedback] = useState<any>(null);
  const [output, setOutput] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    api("/learning/predictions")
      .then(setQuizzes)
      .catch((e) => setError(e.message));
  }, []);
  const quiz = quizzes[index];
  return (
    <section className="hub-card space-y-3">
      <h2 className="font-semibold">Predict the output</h2>
      <p className="text-xs text-slate-400">
        Make a prediction before running each short exercise.
      </p>
      {error && (
        <p role="alert" className="text-rose-300">
          {error}
        </p>
      )}
      {quiz && (
        <>
          <p className="text-sm text-indigo-300">
            {quiz.concept} · Exercise {index + 1}/{quizzes.length}
          </p>
          <pre className="bg-slate-950 p-3 rounded text-xs whitespace-pre-wrap">
            {quiz.code}
          </pre>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setBusy(true);
              setError("");
              try {
                setFeedback(
                  await api(`/learning/predictions/${quiz.id}`, {
                    method: "POST",
                    body: JSON.stringify({ answer }),
                  }),
                );
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            <label className="text-sm">
              Your prediction
              <input
                required
                className="hub-input"
                value={answer}
                onChange={(e) => {
                  setAnswer(e.target.value);
                  setFeedback(null);
                  setOutput(null);
                }}
              />
            </label>
            <button className="hub-primary mt-2" disabled={busy}>
              Check prediction
            </button>
          </form>
          {feedback && (
            <>
              <p
                className={
                  feedback.correct ? "text-emerald-300" : "text-amber-300"
                }
              >
                {feedback.correct ? "Correct! " : "Try tracing the values. "}
                {feedback.explanation}
              </p>
              <button
                className="hub-button"
                disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  try {
                    const result = await runWithInput(quiz.code, "");
                    setOutput(result.error_message || result.stdout);
                  } catch (e) {
                    setError((e as Error).message);
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                Run this exercise
              </button>
              {output !== null && (
                <pre className="text-emerald-200">{output}</pre>
              )}
              <button
                className="hub-button ml-2"
                onClick={() => {
                  setIndex((index + 1) % quizzes.length);
                  setAnswer("");
                  setFeedback(null);
                  setOutput(null);
                }}
              >
                Next exercise
              </button>
            </>
          )}
        </>
      )}
    </section>
  );
}
