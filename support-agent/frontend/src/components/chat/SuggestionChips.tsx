const PROMPTS = [
  "Where is my latest order?",
  "How long do I have to return an item?",
  "I want a refund for order E1001",
  "Cancel order E1005 please",
];

interface SuggestionChipsProps {
  visible: boolean;
  onPick: (prompt: string) => void;
}

export function SuggestionChips({ visible, onPick }: SuggestionChipsProps) {
  if (!visible) return null;
  return (
    <div className="flex flex-wrap justify-center gap-2 px-4 pb-3">
      {PROMPTS.map((text) => (
        <button
          key={text}
          type="button"
          onClick={() => onPick(text)}
          className="rounded-full border border-stone-200 bg-white px-3 py-1.5 text-xs text-stone-700 shadow-sm transition hover:border-brand hover:text-brand"
        >
          {text}
        </button>
      ))}
    </div>
  );
}
