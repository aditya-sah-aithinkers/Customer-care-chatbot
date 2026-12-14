import { useCallback, useState } from "react";
import { api } from "../api/client";
import type { Customer } from "../types/api";

export function useCustomers() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [selected, setSelected] = useState<Customer | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const list = await api.getCustomers();
      setCustomers(list);
      setSelected((prev) => prev || list[0] || null);
      setError(null);
      return list;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load customers");
      return [];
    }
  }, []);

  return { customers, selected, setSelected, load, error };
}
