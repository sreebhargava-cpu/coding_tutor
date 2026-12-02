import React from 'react';
import { ExplainErrorResponse } from '../types';
import { X, AlertTriangle, HelpCircle, Sparkles, AlertCircle, WifiOff, ListChecks } from 'lucide-react';

interface ExplainErrorModalProps {
  isOpen: boolean;
  onClose: () => void;
  data: ExplainErrorResponse | null;
  loading: boolean;
  error?: string | null;
}

export const ExplainErrorModal: React.FC<ExplainErrorModalProps> = ({
  isOpen,
  onClose,
  data,
  loading,
  error,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-xl overflow-hidden shadow-2xl flex flex-col max-h-[85vh]">
        {/* Header */}
        <div className="px-5 py-3.5 bg-slate-850 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center space-x-2 text-rose-400 font-semibold text-sm">
            <AlertTriangle className="h-4 w-4" />
            <span>Python Error Explanation</span>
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
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-rose-500"></div>
              <p className="font-mono">Analyzing error, traceback, and code context...</p>
            </div>
          ) : error ? (
            <div role="alert" className="p-4 rounded-xl bg-rose-950/50 border border-rose-800/60 text-rose-200 flex items-start gap-2.5">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
              <div>
                <div className="font-semibold text-rose-300">Could Not Explain Error</div>
                <p className="mt-1">{error}</p>
              </div>
            </div>
          ) : data ? (
            <div className="space-y-4">
              {/* Error type, Line & Category */}
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-2">
                  <span className="text-base font-bold text-white font-mono">{data.error_type}</span>
                  {data.relevant_line && (
                    <span className="text-[11px] px-2 py-0.5 rounded bg-rose-900/50 text-rose-200 border border-rose-700/50 font-mono">
                      Line {data.relevant_line}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  {data.is_fallback ? (
                    <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/25 font-mono">
                      <WifiOff className="h-3 w-3" /> Local Analyzer
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-300 border border-indigo-500/25 font-mono">
                      <Sparkles className="h-3 w-3" /> Gemini AI
                    </span>
                  )}
                  <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded bg-rose-500/10 text-rose-400 border border-rose-500/20 font-mono">
                    {data.bug_category}
                  </span>
                </div>
              </div>

              {data.is_fallback && data.fallback_reason && (
                <div className="px-3 py-1.5 rounded-lg bg-amber-500/10 border border-amber-500/25 text-amber-300 text-[11px]">
                  {data.fallback_reason}
                </div>
              )}

              {/* Friendly summary */}
              <div className="p-3.5 rounded-xl bg-rose-950/30 border border-rose-800/40 text-rose-200">
                <div className="font-semibold text-rose-300 mb-0.5">Summary</div>
                <p>{data.friendly_summary}</p>
              </div>

              {/* Relevant code snippet */}
              {data.code_snippet && (
                <div className="space-y-1">
                  <div className="font-semibold text-slate-300">Relevant Code</div>
                  <pre className="p-3 rounded-xl bg-slate-950 border border-slate-800 font-mono text-xs text-slate-200 overflow-x-auto">
                    <code>{data.code_snippet}</code>
                  </pre>
                </div>
              )}

              {/* What happened */}
              <div className="p-3.5 rounded-xl bg-slate-850 border border-slate-800 space-y-1 text-slate-200">
                <div className="font-semibold text-slate-300">What Python Attempted</div>
                <p>{data.what_happened}</p>
              </div>

              {/* Why it happened */}
              <div className="p-3.5 rounded-xl bg-slate-850 border border-slate-800 space-y-1 text-slate-200">
                <div className="font-semibold text-slate-300">Why It Happened</div>
                <p>{data.why_it_happened}</p>
              </div>

              {/* Debugging approach */}
              {data.debugging_steps && data.debugging_steps.length > 0 && (
                <div className="p-3.5 rounded-xl bg-slate-850 border border-slate-800 space-y-1.5 text-slate-200">
                  <div className="font-semibold text-emerald-300 flex items-center gap-1.5">
                    <ListChecks className="h-3.5 w-3.5" />
                    <span>How to Debug This</span>
                  </div>
                  <ol className="space-y-1 pl-4 list-decimal text-slate-300">
                    {data.debugging_steps.map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ol>
                </div>
              )}

              {/* Guiding Socratic Question */}
              <div className="p-4 rounded-xl bg-gradient-to-br from-indigo-950/60 to-slate-900 border border-indigo-800/50 space-y-1.5">
                <div className="text-[11px] font-semibold text-indigo-300 flex items-center gap-1.5">
                  <HelpCircle className="h-3.5 w-3.5 text-indigo-400" />
                  <span>Next Step for You</span>
                </div>
                <blockquote className="text-sm font-medium text-white italic border-l-2 border-indigo-500 pl-3">
                  "{data.guiding_question}"
                </blockquote>
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
