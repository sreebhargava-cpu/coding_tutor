import { useState } from "react";
export interface Account {
  id: string;
  username: string;
  display_name: string;
  role: "learner" | "teacher";
}
export async function api<T = any>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  const token = localStorage.getItem("tutorToken");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body) headers.set("Content-Type", "application/json");
  const res = await fetch(path.startsWith("/api") ? path : `/api${path}`, {
    ...init,
    headers,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && !path.includes("/auth/"))
      window.dispatchEvent(new Event("session-expired"));
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Please check the submitted fields and try again.",
    );
  }
  return data;
}
export function AuthScreen({
  onLogin,
}: {
  onLogin: (account: Account) => void;
}) {
  const [register, setRegister] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const data = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const result = await api(`/auth/${register ? "register" : "login"}`, {
        method: "POST",
        body: JSON.stringify(data),
      });
      localStorage.setItem("tutorToken", result.token);
      onLogin(result.user);
    } catch (e) {
      setError(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-6">
      <form
        onSubmit={submit}
        className="w-full max-w-md space-y-5 rounded-2xl border border-slate-700 bg-slate-900 p-8"
      >
        <p className="text-indigo-300 font-semibold">Adaptive Coding Tutor</p>
        <h1 className="text-2xl font-bold">
          {register ? "Create your learning account" : "Continue your learning"}
        </h1>
        <p className="text-slate-400 text-sm">
          Practice Python, understand your mistakes, and build independent
          problem-solving skills.
        </p>
        <label className="block">
          Username
          <input
            required
            name="username"
            autoComplete="username"
            minLength={3}
            maxLength={80}
            pattern="[a-zA-Z0-9_.-]+"
            className="hub-input"
          />
        </label>
        {register && (
          <label className="block">
            Display name
            <input
              required
              name="display_name"
              maxLength={80}
              className="hub-input"
            />
          </label>
        )}
        <label className="block">
          Password
          <input
            required
            name="password"
            aria-label="Password"
            type="password"
            minLength={10}
            maxLength={128}
            autoComplete={register ? "new-password" : "current-password"}
            className="hub-input"
          />
          <span className="text-xs text-slate-400">At least 10 characters</span>
        </label>
        {register && (
          <label className="block">
            Account type
            <select name="role" className="hub-input">
              <option value="learner">Learner</option>
              <option value="teacher">Teacher</option>
            </select>
          </label>
        )}
        {error && (
          <p role="alert" className="text-rose-300">
            {error}
          </p>
        )}
        <button disabled={busy} className="hub-primary w-full">
          {busy ? "Please wait…" : register ? "Create account" : "Sign in"}
        </button>
        <button
          type="button"
          className="text-sm text-indigo-300"
          onClick={() => {
            setRegister(!register);
            setError("");
          }}
        >
          {register
            ? "Already have an account? Sign in"
            : "New here? Create an account"}
        </button>
      </form>
    </main>
  );
}
