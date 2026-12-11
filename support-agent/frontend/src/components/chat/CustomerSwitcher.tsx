import { ChevronDown } from "lucide-react";
import { focusRing } from "../../theme/colors";
import type { Customer } from "../../types/api";

interface CustomerSwitcherProps {
  customers: Customer[];
  selected: Customer | null;
  onSelect: (customer: Customer) => void;
}

export function CustomerSwitcher({ customers, selected, onSelect }: CustomerSwitcherProps) {
  return (
    <div className="relative flex items-center gap-2">
      <label htmlFor="customer-select" className="text-xs text-ink-muted">
        Demo account:
      </label>
      <div className="relative">
        <select
          id="customer-select"
          value={selected?.email || ""}
          onChange={(e) => {
            const match = customers.find((c) => c.email === e.target.value);
            if (match) onSelect(match);
          }}
          className={`appearance-none rounded-lg border border-field bg-white py-1.5 pl-3 pr-8 text-xs font-medium text-ink shadow-sm ${focusRing}`}
        >
          {customers.map((c) => (
            <option key={c.email} value={c.email}>
              {c.name} ({c.email})
            </option>
          ))}
        </select>
        <ChevronDown
          aria-hidden="true"
          className="pointer-events-none absolute right-2.5 top-2 h-3.5 w-3.5 text-ink-subtle"
        />
      </div>
    </div>
  );
}
