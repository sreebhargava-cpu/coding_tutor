import React, { useEffect, useState } from 'react';
import { ConceptTurn, ExplainConceptResponse } from '../types';
import { X, HelpCircle, Code, Lightbulb, Sparkles, AlertCircle, WifiOff, RotateCcw } from 'lucide-react';

interface ConceptModalProps {
  isOpen: boolean;
  onClose: () => void;
  conceptData: ExplainConceptResponse | null;
  streamingText?: string;
  loading: boolean;
  error?: string | null;
  onSearchConcept: (conceptName: string, isFollowUp?: boolean) => void;
  onResetConversation?: () => void;
  history?: ConceptTurn[];
  initialSelection?: string;
}

export const ConceptModal: React.FC<ConceptModalProps> = ({
  isOpen,
  onClose,
  conceptData,
  streamingText = '',
  loading,
  error,
  onSearchConcept,
  onResetConversation,
  history = [],
  initialSelection,
}) => {
  const [inputVal, setInputVal] = useState(initialSelection || '');

  useEffect(() => {
    if (initialSelection) {
      setInputVal(initialSelection);
    }
  }, [initialSelection]);

  if (!isOpen) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (loading || !inputVal.trim()) return;
    const query = inputVal.trim();
    onSearchConcept(query, history.length > 0);
    setInputVal('');
  };

  const quickConcepts = [
    'Explain recursion from scratch',
    'What is dynamic programming?',
    'Why does Python use decorators?',
    'range()',
    'dict.get()',
    'list slicing [::-1]',
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col max-h-[85vh]">
        {/* Modal Header */}
        <div className="px-5 py-3.5 bg-slate-850 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center space-x-2 text-indigo-400 font-semibold text-sm">
            <HelpCircle className="h-4 w-4" />
            <span>Programming &amp; Concept Learning Assistant</span>
          </div>
          <div className="flex items-center gap-2">
            {(conceptData || history.length > 0) && onResetConversation && (
              <button
                onClick={() => {
                  setInputVal('');
                  onResetConversation();
                }}
                className="flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] text-slate-400 hover:text-white hover:bg-slate-800 transition"
                title="Start a new topic"
              >
                <RotateCcw className="h-3 w-3" />
                <span>New topic</span>
              </button>
            )}
            <button
              onClick={onClose}
              aria-label="Close"
              className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Search Bar / Quick Suggestions */}
        <div className="p-4 bg-slate-900 border-b border-slate-800 space-y-2">
          <form onSubmit={handleSubmit} className="flex gap-2">
            <input
              type="text"
              value={inputVal}
              onChange={(e) => setInputVal(e.target.value)}
              placeholder={
                history.length > 0
                  ? 'Ask a follow-up question or a new programming question...'
                  : 'Ask anything: e.g. "Explain recursion from scratch", "What is DP?", "decorators"...'
              }
              className="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <button
              type="submit"
              disabled={loading || !inputVal.trim()}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shadow transition disabled:opacity-50 flex items-center gap-1.5"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>{loading ? 'Explaining...' : history.length > 0 ? 'Ask' : 'Explain'}</span>
            </button>
          </form>

          {/* Quick concept pills */}
          <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-400">
            <span>Topics:</span>
            {quickConcepts.map((q) => (
              <button
                key={q}
                disabled={loading}
                onClick={() => {
                  setInputVal('');
                  onSearchConcept(q, false);
                }}
                className="px-2 py-0.5 rounded-full bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition disabled:opacity-50"
              >
                {q}
              </button>
            ))}
          </div>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4 text-xs leading-relaxed">
          {error && (
            <div role="alert" className="p-3.5 rounded-xl bg-rose-950/50 border border-rose-800/60 text-rose-200 flex items-start gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* Previous turns */}
          {history.length > 2 && (
            <div className="space-y-2 border-b border-slate-800 pb-3">
              <div className="text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
                Conversation History
              </div>
              {history.slice(0, -2).map((turn, idx) => (
                <div
                  key={idx}
                  className={`p-2.5 rounded-lg text-[11px] ${
                    turn.role === 'student'
                      ? 'bg-indigo-950/40 border border-indigo-800/40 text-indigo-200'
                      : 'bg-slate-850 border border-slate-800 text-slate-300'
                  }`}
                >
                  <span className="font-semibold uppercase text-[10px] mr-1.5 text-slate-400">
                    {turn.role === 'student' ? 'You:' : 'Tutor:'}
                  </span>
                  <span className="whitespace-pre-wrap">{turn.content.slice(0, 320)}{turn.content.length > 320 ? '...' : ''}</span>
                </div>
              ))}
            </div>
          )}

          {loading ? (
            streamingText ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2 text-indigo-300 text-[11px] font-mono">
                  <div className="animate-spin rounded-full h-3.5 w-3.5 border-b-2 border-indigo-400"></div>
                  <span>Streaming explanation...</span>
                </div>
                <div className="p-4 rounded-xl bg-slate-850 border border-slate-800 text-slate-200 whitespace-pre-wrap">
                  {streamingText}
                </div>
              </div>
            ) : (
              <div className="py-12 flex flex-col items-center justify-center text-slate-400 space-y-2">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-500"></div>
                <p className="font-mono">Preparing clear explanation and examples...</p>
              </div>
            )
          ) : conceptData ? (
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-2 flex-wrap">
                <div>
                  <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 font-mono">
                    Concept
                  </span>
                  <h3 className="text-base font-bold text-white mt-1">{conceptData.concept_name}</h3>
                </div>
                {conceptData.is_fallback ? (
                  <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/25 font-mono">
                    <WifiOff className="h-3 w-3" /> Offline Reference
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-300 border border-indigo-500/25 font-mono">
                    <Sparkles className="h-3 w-3" /> Gemini AI
                  </span>
                )}
              </div>

              {conceptData.is_fallback && conceptData.fallback_reason && (
                <div className="px-3 py-1.5 rounded-lg bg-amber-500/10 border border-amber-500/25 text-amber-300 text-[11px]">
                  {conceptData.fallback_reason}
                </div>
              )}

              {/* General Explanation */}
              <div className="p-3.5 rounded-xl bg-slate-850 border border-slate-800 text-slate-200 space-y-1.5">
                <div className="font-semibold text-slate-300">Explanation</div>
                <div className="whitespace-pre-wrap">{conceptData.explanation}</div>
              </div>

              {/* Context in Your Code / Applications */}
              {conceptData.context_in_your_code && (
                <div className="p-3.5 rounded-xl bg-indigo-950/30 border border-indigo-800/40 text-indigo-200 space-y-1">
                  <div className="font-semibold text-indigo-300">Context &amp; Practical Use</div>
                  <p className="whitespace-pre-wrap">{conceptData.context_in_your_code}</p>
                </div>
              )}

              {/* Mini Example */}
              {conceptData.mini_example && (
                <div className="space-y-1">
                  <div className="font-semibold text-slate-300 flex items-center gap-1.5">
                    <Code className="h-3.5 w-3.5 text-indigo-400" />
                    <span>Python Example</span>
                  </div>
                  <pre className="p-3 rounded-xl bg-slate-950 border border-slate-800 font-mono text-indigo-300 overflow-x-auto text-xs">
                    <code>{conceptData.mini_example}</code>
                  </pre>
                </div>
              )}

              {/* Pro Tip */}
              {conceptData.pro_tip && (
                <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-300 flex items-start gap-2">
                  <Lightbulb className="h-4 w-4 shrink-0 text-amber-400 mt-0.5" />
                  <div>
                    <span className="font-semibold text-amber-200">Pro-Tip: </span>
                    {conceptData.pro_tip}
                  </div>
                </div>
              )}

              {/* Follow-up suggestions */}
              {conceptData.follow_up_suggestions && conceptData.follow_up_suggestions.length > 0 && (
                <div className="pt-1 space-y-1.5">
                  <div className="text-[11px] font-semibold text-slate-400">Continue exploring:</div>
                  <div className="flex flex-wrap gap-1.5">
                    {conceptData.follow_up_suggestions.map((sug, i) => (
                      <button
                        key={i}
                        disabled={loading}
                        onClick={() => onSearchConcept(sug, true)}
                        className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-indigo-600/30 text-indigo-200 border border-slate-700 hover:border-indigo-500/40 text-[11px] transition disabled:opacity-50"
                      >
                        {sug}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-10 text-slate-500 space-y-2">
              <p>Ask any Python or computer science question, or select code in the editor to explain it.</p>
              <p className="text-[11px] text-slate-600">
                Examples: "Explain recursion from scratch", "What is dynamic programming?", "Why does Python use decorators?"
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
