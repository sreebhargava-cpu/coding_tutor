import { useEffect, useState } from "react";
import { AttemptDiff } from "./AttemptDiff";
import { api, Account } from "../services/auth";
import { ProblemSummary } from "../types";

export function LearningHub({
  account,
  problems,
  onPractice,
}: {
  account: Account;
  problems: ProblemSummary[];
  onPractice: (id: string) => void;
}) {
  const [tab, setTab] = useState("Learning path");
  const [path, setPath] = useState<any>(null);
  const [notes, setNotes] = useState<any[]>([]);
  const [history, setHistory] = useState<any[]>([]);
  const [classes, setClasses] = useState<any[]>([]);
  const [dashboards, setDashboards] = useState<Record<string, any>>({});
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("");
  const [before, setBefore] = useState("");
  const [after, setAfter] = useState("");
  const [reflection, setReflection] = useState("");
  const [busy, setBusy] = useState(false);
  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const [p, n, h, c] = await Promise.all([
        api("/learning/path"),
        api("/learning/notebook"),
        api("/progress/attempts"),
        api("/classes"),
      ]);
      setPath(p);
      setNotes(n);
      setHistory(h);
      setClasses(c);
      if (account.role === "teacher") {
        const results = await Promise.all(
          c.map(async (item: any) => [
            item.id,
            await api(`/classes/${item.id}/dashboard`),
          ]),
        );
        setDashboards(Object.fromEntries(results));
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    refresh();
  }, []);
  async function mutate(path: string, body: any, method = "POST") {
    setError("");
    setMessage("");
    setBusy(true);
    try {
      await api(path, {
        method,
        ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
      });
      setMessage("Saved successfully.");
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const attempts = history.filter((a) => a.problem_id === filter);
  const first = attempts.find((a) => String(a.id) === before);
  const second = attempts.find((a) => String(a.id) === after);
  return (
    <div className="h-full overflow-y-auto bg-slate-950 text-slate-100 p-4 md:p-8">
      <div className="max-w-6xl mx-auto space-y-6">
        <div className="flex justify-end">
          <button
            className="hub-button"
            disabled={loading || busy}
            onClick={refresh}
          >
            Refresh learning data
          </button>
        </div>
        <div>
          <p className="text-indigo-300">
            {account.display_name}'s learning studio
          </p>
          <h1 className="text-3xl font-bold mt-1">
            Build understanding, one attempt at a time.
          </h1>
        </div>
        <nav className="flex gap-2 flex-wrap" aria-label="Learning tools">
          {[
            "Learning path",
            "Mistake notebook",
            "Attempt history",
            "Classroom",
          ].map((t) => (
            <button
              key={t}
              aria-pressed={tab === t}
              onClick={() => {
                setTab(t);
                setMessage("");
              }}
              className={tab === t ? "hub-primary" : "hub-button"}
            >
              {t}
            </button>
          ))}
        </nav>
        {error && (
          <p role="alert" className="text-rose-300">
            {error}{" "}
            <button onClick={refresh} className="underline">
              Retry
            </button>
          </p>
        )}
        {message && (
          <p role="status" className="text-emerald-300">
            {message}
          </p>
        )}
        {loading && <p role="status">Loading your learning data…</p>}
        {tab === "Learning path" && path && (
          <>
            <section className="hub-card">
              <h2 className="text-xl font-semibold">Recommended next steps</h2>
              <p className="text-slate-400 my-2">
                {path.reviews_due} revision items due. Recommendations
                prioritize revision, unsolved problems, and foundational
                practice.
              </p>
              <div className="grid md:grid-cols-2 gap-3 mt-4">
                {path.recommendations.map((p: any) => (
                  <button
                    key={p.id}
                    onClick={() => onPractice(p.id)}
                    className="hub-card text-left hover:border-indigo-400"
                  >
                    <p className="font-semibold text-indigo-200">{p.title}</p>
                    <p className="text-xs text-slate-400 my-1">
                      {p.category} · {p.difficulty}
                    </p>
                    <p className="text-sm">{p.reason}</p>
                  </button>
                ))}
              </div>
            </section>
            <section className="hub-card">
              <h2 className="text-xl font-semibold mb-3">Concept mastery</h2>
              <p className="text-xs text-slate-400 mb-4">
                Last 10 attempts per concept, weighted toward recent work. Hints
                reduce independent mastery evidence. Mastered requires two
                distinct solved problems and a score of at least 80%.
              </p>
              <div className="grid md:grid-cols-3 gap-4">
                {path.mastery.map((m: any) => (
                  <div key={m.category}>
                    <div className="flex justify-between text-sm">
                      <span>{m.category}</span>
                      <span>{m.score}%</span>
                    </div>
                    <progress
                      aria-label={`${m.category} mastery`}
                      className="w-full accent-indigo-500"
                      max={100}
                      value={m.score}
                    />
                    <p className="text-xs text-slate-400">
                      {m.level} · {m.attempts} attempts
                    </p>
                  </div>
                ))}
              </div>
            </section>
          </>
        )}
        {tab === "Mistake notebook" && (
          <section className="space-y-4">
            <p className="text-slate-400">
              Failures become revision notes. Pass the original problem again to
              schedule the next review in 2, 4, 8, 16, then 30 days.
            </p>
            {!notes.length && (
              <p className="hub-card">
                No mistakes saved yet. Your next failed test will create a note
                here.
              </p>
            )}
            {notes.map((n) => (
              <article key={n.id} className="hub-card space-y-3">
                <div className="flex justify-between">
                  <h2 className="font-semibold">{n.title}</h2>
                  <span
                    className={n.due ? "text-amber-300" : "text-emerald-300"}
                  >
                    {n.due
                      ? "Review due"
                      : `Review ${new Date(n.due_at).toLocaleDateString()}`}
                  </span>
                </div>
                <p className="text-xs text-slate-400">
                  {n.category} · {n.occurrences} occurrences · {n.review_count}{" "}
                  successful reviews
                </p>
                <label className="block text-sm">
                  What did you learn?
                  <textarea
                    aria-label={`Note for ${n.title}`}
                    className="hub-input"
                    defaultValue={n.note}
                    onBlur={(e) => {
                      if (e.target.value !== n.note)
                        mutate(
                          `/learning/notebook/${n.id}`,
                          { note: e.target.value },
                          "PATCH",
                        );
                    }}
                  />
                </label>
                <div className="flex gap-3 flex-wrap">
                  <button
                    className="hub-primary"
                    onClick={() => onPractice(n.problem_id)}
                  >
                    Review original
                  </button>
                  <button
                    className="hub-button"
                    onClick={() => onPractice(n.practice_id)}
                  >
                    Related practice: {n.practice_title}
                  </button>
                </div>
              </article>
            ))}
          </section>
        )}
        {tab === "Attempt history" && (
          <section className="hub-card space-y-4">
            <h2 className="text-xl font-semibold">Compare your attempts</h2>
            <label className="block">
              Problem
              <select
                aria-label="Problem"
                className="hub-input"
                value={filter}
                onChange={(e) => {
                  setFilter(e.target.value);
                  setBefore("");
                  setAfter("");
                  setReflection("");
                }}
              >
                <option value="">Select a problem</option>
                {[...new Set(history.map((a) => a.problem_id))].map((id) => (
                  <option key={id} value={id}>
                    {history.find((a) => a.problem_id === id)?.problem_title}
                  </option>
                ))}
              </select>
            </label>
            {!history.length && (
              <p>Run a problem's tests to save your first attempt.</p>
            )}
            {filter && (
              <div className="grid md:grid-cols-2 gap-4">
                {["Earlier attempt", "Later attempt"].map((label, i) => (
                  <label key={label}>
                    {label}
                    <select
                      className="hub-input"
                      value={i ? after : before}
                      onChange={(e) => {
                        if (i) {
                          setAfter(e.target.value);
                          setReflection(
                            attempts.find(
                              (a) => String(a.id) === e.target.value,
                            )?.reflection || "",
                          );
                        } else setBefore(e.target.value);
                      }}
                    >
                      <option value="">Choose an attempt</option>
                      {attempts.map((a) => (
                        <option key={a.id} value={a.id}>
                          #{a.id} · {a.status} ·{" "}
                          {new Date(a.timestamp).toLocaleString()} ·{" "}
                          {a.hints_used} hints
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
            )}
            {first && second && (
              <>
                <p className="text-sm text-slate-400">
                  Left: attempt #{first.id}. Right: attempt #{second.id}.
                  Changes highlight how your solution evolved.
                </p>
                <div className="h-80 border border-slate-700">
                  <AttemptDiff original={first.code} modified={second.code} />
                </div>
                <label className="block">
                  Explain the fix
                  <textarea
                    className="hub-input"
                    value={reflection}
                    maxLength={4000}
                    onChange={(e) => setReflection(e.target.value)}
                    placeholder="What changed, and why did it fix the problem?"
                  />
                </label>
                <button
                  disabled={busy}
                  className="hub-primary"
                  onClick={() =>
                    mutate(
                      `/progress/attempts/${second.id}`,
                      { reflection },
                      "PATCH",
                    )
                  }
                >
                  Save reflection
                </button>
              </>
            )}
          </section>
        )}
        {tab === "Classroom" && (
          <section className="space-y-4">
            <form
              className="hub-card flex gap-3 flex-wrap items-end"
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget;
                const value = new FormData(form).get("value");
                mutate(
                  account.role === "teacher" ? "/classes" : "/classes/join",
                  account.role === "teacher"
                    ? { name: value }
                    : { code: value },
                );
                form.reset();
              }}
            >
              <label className="flex-1">
                {account.role === "teacher"
                  ? "New classroom name"
                  : "Join a classroom with a code"}
                <input
                  required
                  name="value"
                  maxLength={account.role === "teacher" ? 100 : 32}
                  className="hub-input"
                />
              </label>
              <button disabled={busy} className="hub-primary">
                {account.role === "teacher"
                  ? "Create classroom"
                  : "Join classroom"}
              </button>
            </form>
            {account.role === "learner" && (
              <p className="text-slate-400 text-sm">
                Joining shares your assignment completion, attempt counts, hint
                use, and assigned-problem difficulties with the classroom
                teacher.
              </p>
            )}
            {classes.map((c) => (
              <article key={c.id} className="hub-card space-y-4">
                <h2 className="text-xl font-semibold">{c.name}</h2>
                {c.join_code && (
                  <p className="text-indigo-300">
                    Join code:{" "}
                    <code className="select-text">{c.join_code}</code>
                  </p>
                )}
                {account.role === "teacher" && (
                  <form
                    className="grid md:grid-cols-4 gap-3 items-end"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = e.currentTarget;
                      const f = new FormData(form);
                      const date = f.get("due_at") as string;
                      mutate(`/classes/${c.id}/assignments`, {
                        problem_id: f.get("problem_id"),
                        title: f.get("title"),
                        due_at: date ? new Date(date).toISOString() : null,
                      });
                      form.reset();
                    }}
                  >
                    <label>
                      Problem
                      <select required name="problem_id" className="hub-input">
                        {problems.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.title}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Assignment title
                      <input
                        name="title"
                        required
                        maxLength={120}
                        className="hub-input"
                      />
                    </label>
                    <label>
                      Due date (optional)
                      <input
                        name="due_at"
                        type="datetime-local"
                        className="hub-input"
                      />
                    </label>
                    <button disabled={busy} className="hub-primary">
                      Assign problem
                    </button>
                  </form>
                )}
                {!c.assignments.length && (
                  <p className="text-slate-400">No assignments yet.</p>
                )}
                {c.assignments.map((a: any) => (
                  <div
                    key={a.id}
                    className="flex justify-between gap-3 border-t border-slate-700 pt-3"
                  >
                    <div>
                      <p>
                        {a.title}{" "}
                        {account.role === "learner" &&
                          (a.completed ? "✓ Complete" : "· To do")}
                      </p>
                      <p className="text-xs text-slate-400">
                        {a.due_at
                          ? `Due ${new Date(a.due_at).toLocaleString()}`
                          : "No deadline"}
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        className="hub-button"
                        onClick={() => onPractice(a.problem_id)}
                      >
                        Open problem
                      </button>
                      {account.role === "teacher" && (
                        <button
                          disabled={busy}
                          className="hub-button"
                          onClick={() =>
                            mutate(
                              `/classes/${c.id}/assignments/${a.id}`,
                              undefined,
                              "DELETE",
                            )
                          }
                        >
                          Remove
                        </button>
                      )}
                    </div>
                  </div>
                ))}
                {dashboards[c.id] && (
                  <>
                    <h3 className="font-semibold">Class progress</h3>
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-sm">
                        <thead>
                          <tr>
                            <th>Learner</th>
                            <th>Completed</th>
                            <th>Attempts</th>
                            <th>Hints used</th>
                          </tr>
                        </thead>
                        <tbody>
                          {dashboards[c.id].students.map(
                            (s: any, i: number) => (
                              <tr key={i}>
                                <td className="py-2">{s.name}</td>
                                <td>
                                  {s.completed}/{s.assigned}
                                </td>
                                <td>{s.attempts}</td>
                                <td>{s.hints_used}</td>
                              </tr>
                            ),
                          )}
                        </tbody>
                      </table>
                    </div>
                    {!dashboards[c.id].students.length && (
                      <p className="text-slate-400">
                        Share the join code to invite learners.
                      </p>
                    )}
                    <h3>Concepts needing attention</h3>
                    {dashboards[c.id].difficulties.map((d: any) => (
                      <p key={d.category} className="text-sm text-amber-300">
                        {d.category.replaceAll("_", " ")}: {d.count}{" "}
                        unsuccessful attempts
                      </p>
                    ))}
                  </>
                )}
              </article>
            ))}
          </section>
        )}
      </div>
    </div>
  );
}
