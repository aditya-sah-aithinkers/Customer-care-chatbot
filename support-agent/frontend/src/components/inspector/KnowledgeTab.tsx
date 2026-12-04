import type { KnowledgePassage } from "../../types/api";

export function KnowledgeTab({ passages }: { passages: KnowledgePassage[] }) {
  if (passages.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-stone-200 p-6 text-center text-xs text-stone-500">
        Ask a policy question to see passages retrieved from pgvector (`kb_chunks`).
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {passages.map((p, idx) => (
        <article key={`${p.source}-${idx}`} className="rounded-lg border border-stone-200 p-3 text-xs">
          <div className="flex items-center justify-between gap-2 font-medium text-stone-800">
            <span>{p.heading}</span>
            {p.score !== undefined && (
              <span className="rounded bg-brand-soft px-1.5 py-0.5 text-[10px] text-brand">
                {p.score.toFixed(2)}
              </span>
            )}
          </div>
          <p className="mt-1 text-[11px] text-stone-400">{p.source}</p>
          <p className="mt-1.5 leading-relaxed text-stone-600">{p.content}</p>
        </article>
      ))}
    </div>
  );
}
