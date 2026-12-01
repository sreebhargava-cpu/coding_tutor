import { useMemo } from "react";
import { diffLines } from "diff";

/** Static line comparison avoids creating editable models for saved submissions. */
export function AttemptDiff({
  original,
  modified,
}: {
  original: string;
  modified: string;
}) {
  const changes = useMemo(
    () => diffLines(original, modified, { timeout: 200, maxEditLength: 2000 }),
    [original, modified],
  );
  if (!changes)
    return (
      <div className="h-full overflow-auto p-3">
        <p className="text-amber-300 text-sm mb-3">
          Large comparison: showing both submissions without change
          highlighting.
        </p>
        <div className="grid grid-cols-2 gap-4">
          <pre>{original}</pre>
          <pre>{modified}</pre>
        </div>
      </div>
    );
  let leftLine = 0,
    rightLine = 0;
  return (
    <div
      aria-label="Attempt code comparison"
      className="h-full overflow-auto bg-slate-950 text-xs font-mono"
    >
      <div className="grid grid-cols-2 sticky top-0 bg-slate-800 text-slate-200 p-2">
        <span>Earlier submission · − removed</span>
        <span>Later submission · + added</span>
      </div>
      <table className="w-full table-fixed border-collapse">
        <tbody>
          {changes.flatMap((part, block) => {
            const lines = part.value.replace(/\n$/, "").split("\n");
            return lines.map((line, index) => {
              const oldNo = part.added ? "" : ++leftLine;
              const newNo = part.removed ? "" : ++rightLine;
              return (
                <tr key={`${block}-${index}`}>
                  <td
                    className={`align-top w-1/2 border-r border-slate-700 ${part.removed ? "bg-rose-950/70 text-rose-200" : "text-slate-300"}`}
                  >
                    <div className="flex">
                      <span className="inline-block w-12 shrink-0 text-slate-500 p-1 text-right">
                        {oldNo}
                      </span>
                      <pre className="p-1 whitespace-pre-wrap break-all">
                        {part.added
                          ? ""
                          : `${part.removed ? "− " : "  "}${line}`}
                      </pre>
                    </div>
                  </td>
                  <td
                    className={`align-top w-1/2 ${part.added ? "bg-emerald-950/70 text-emerald-200" : "text-slate-300"}`}
                  >
                    <div className="flex">
                      <span className="inline-block w-12 shrink-0 text-slate-500 p-1 text-right">
                        {newNo}
                      </span>
                      <pre className="p-1 whitespace-pre-wrap break-all">
                        {part.removed
                          ? ""
                          : `${part.added ? "+ " : "  "}${line}`}
                      </pre>
                    </div>
                  </td>
                </tr>
              );
            });
          })}
        </tbody>
      </table>
    </div>
  );
}
