import React from "react";
import { CodeQualityResponse } from "../types";
import { X, CheckCircle2, HelpCircle, Sparkles, Award, AlertCircle, WifiOff } from "lucide-react";

interface QualityFeedbackModalProps {
  isOpen: boolean;
  onClose: () => void;
  data: CodeQualityResponse | null;
  loading: boolean;
  error?: string | null;
}

export const QualityFeedbackModal: React.FC<QualityFeedbackModalProps> = ({
  isOpen,
  onClose,
  data,
  loading,
  error,
}) => {
  if (!isOpen) return null;

  const formatLabel = (key: string) =>
    key.replace(/_/g, " ").replace(/\b\w/g, (c: string) => c.toUpperCase());

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-xl overflow-hidden shadow-2xl flex flex-col max-h-[85vh]">
        {/* Header */}
        <div className="px-5 py-3.5 bg-slate-850 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center space-x-2 text-emerald-400 font-semibold text-sm">
            <Award className="h-4 w-4" />
            <span>Code Quality Coaching</span>
          </div>
          <button
            onClick={onClose}
            aria-label="Close"
            className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4 text-xs leading-relaxed">
          {loading ? (
            <div className="py-12 flex flex-col items-center justify-center text-slate-400 space-y-2">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-emerald-500"></div>
              <p className="font-mono">
                Inspecting syntax, naming, modularity, formatting, and idioms...
              </p>
            </div>
          ) : error ? (
            <div role="alert" className="p-4 rounded-xl bg-rose-950/50 border border-rose-800/60 text-rose-200 flex items-start gap-2.5">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
              <div>
                <div className="font-semibold text-rose-300">Code Quality Analysis Failed</div>
                <p className="mt-1">{error}</p>
              </div>
            </div>
          ) : data ? (
            <div className="space-y-4">
              {/* Score card */}
              <div className="p-4 rounded-xl bg-slate-850 border border-slate-800 flex items-center justify-between">
                <div>
                  <div className="text-xs text-slate-400 font-medium">
                    Readability &amp; Quality Score
                  </div>
                  <div className="text-2xl font-bold text-white mt-0.5">
                    {data.score} / 100
                  </div>
                  <div className="text-[11px] text-slate-400 mt-1 flex items-center gap-1.5">
                    {data.is_fallback ? (
                      <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 text-[10px]">
                        <WifiOff className="h-3 w-3" /> Fallback ({data.source})
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-indigo-500/10 border border-indigo-500/25 text-indigo-300 text-[10px]">
                        <Sparkles className="h-3 w-3" /> {data.source || "Gemini AI"}
                      </span>
                    )}
                  </div>
                </div>
                <div
                  className={`h-14 w-14 rounded-full border-4 flex items-center justify-center font-bold text-sm ${
                    data.score >= 80
                      ? "border-emerald-500 text-emerald-400"
                      : data.score >= 55
                        ? "border-amber-500 text-amber-400"
                        : "border-rose-500 text-rose-400"
                  }`}
                >
                  {data.score}%
                </div>
              </div>

              {data.is_fallback && data.fallback_reason && (
                <div className="px-3 py-2 rounded-lg bg-amber-500/10 border border-amber-500/25 text-amber-300 text-[11px]">
                  {data.fallback_reason}
                </div>
              )}

              {/* Rubric breakdown */}
              {data.rubric && Object.keys(data.rubric).length > 0 && (
                <div className="p-3.5 rounded-xl bg-slate-850 border border-slate-800 space-y-2.5">
                  <div className="font-semibold text-slate-300">Scoring Rubric</div>
                  <div className="space-y-2">
                    {Object.entries(data.rubric).map(([key, value]) => {
                      const maxVal = data.rubric_max?.[key] ?? 20;
                      const pct = maxVal > 0 ? Math.round((value / maxVal) * 100) : 0;
                      return (
                        <div key={key} className="space-y-1">
                          <div className="flex justify-between text-[11px]">
                            <span className="text-slate-300">{formatLabel(key)}</span>
                            <span className="font-mono text-slate-200">
                              {value} / {maxVal}
                            </span>
                          </div>
                          <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                            <div
                              className={`h-full rounded-full ${
                                pct >= 80 ? "bg-emerald-500" : pct >= 55 ? "bg-amber-500" : "bg-rose-500"
                              }`}
                              style={{ width: `${Math.max(0, Math.min(100, pct))}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Findings with evidence */}
              {data.findings && data.findings.length > 0 && (
                <div className="p-3.5 rounded-xl bg-amber-500/5 border border-amber-500/20 space-y-2">
                  <div className="font-semibold text-amber-300">Specific Observations &amp; Deductions</div>
                  <ul className="space-y-1.5 pl-4 list-disc text-amber-200/90">
                    {data.findings.map((finding, i) => (
                      <li key={i}>{finding}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Readability Assessment */}
              <div className="p-3.5 rounded-xl bg-slate-850 border border-slate-800 space-y-1 text-slate-200">
                <div className="font-semibold text-slate-300">Overview</div>
                <p>{data.readability_feedback}</p>
              </div>

              {/* Strengths */}
              {data.strengths && data.strengths.length > 0 && (
                <div className="space-y-1.5">
                  <div className="font-semibold text-emerald-400 flex items-center gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    <span>What You Did Well</span>
                  </div>
                  <ul className="space-y-1 pl-4 list-disc text-slate-300">
                    {data.strengths.map((s, idx) => (
                      <li key={idx}>{s}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Socratic Improvement Questions */}
              {data.improvement_questions &&
                data.improvement_questions.length > 0 && (
                  <div className="p-3.5 rounded-xl bg-indigo-950/30 border border-indigo-800/40 space-y-2">
                    <div className="font-semibold text-indigo-300 flex items-center gap-1.5">
                      <HelpCircle className="h-3.5 w-3.5 text-indigo-400" />
                      <span>Questions to Consider for Improvement</span>
                    </div>
                    <ul className="space-y-1.5 pl-4 list-disc text-indigo-200">
                      {data.improvement_questions.map((q, idx) => (
                        <li key={idx}>{q}</li>
                      ))}
                    </ul>
                  </div>
                )}

              {/* Pythonic Tips */}
              {data.pythonic_tips && data.pythonic_tips.length > 0 && (
                <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/20 space-y-1.5 text-amber-200">
                  <div className="font-semibold text-amber-300 flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 text-amber-400" />
                    <span>Idiomatic Python Tips</span>
                  </div>
                  <ul className="space-y-1 pl-4 list-disc text-amber-300/90">
                    {data.pythonic_tips.map((t, idx) => (
                      <li key={idx}>{t}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
