import type { KnowledgePassage } from "../../types/api";

/** BR6.1: the similarity to 2 decimals, or "n/a" when it is missing or not a finite number. */
function formatScore(similarity: KnowledgePassage["similarity"]): string {
  return typeof similarity === "number" && Number.isFinite(similarity)
    ? similarity.toFixed(2)
    : "n/a";
}

export function KnowledgeTab({ passages }: { passages: KnowledgePassage[] }) {
  if (passages.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-stone-200 p-6 text-center text-xs text-ink-muted">
        Ask a policy question to see passages retrieved from pgvector (`kb_chunks`).
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {passages.map((p, idx) => (
        <article
          key={`${p.source}-${idx}`}
          className="rounded-lg border border-stone-200 p-3 text-xs"
        >
          <div className="flex items-center justify-between gap-2 font-medium text-ink">
            <span>{p.heading}</span>
            <span
              title="Similarity score"
              className="rounded bg-brand-soft px-1.5 py-0.5 text-xs text-brand"
            >
              <span className="sr-only">Similarity score </span>
              {formatScore(p.similarity)}
            </span>
          </div>
          <p className="mt-1 text-xs text-ink-subtle">{p.source}</p>
          <p className="mt-1.5 leading-relaxed text-ink-muted">{p.text}</p>
        </article>
      ))}
    </div>
  );
}
