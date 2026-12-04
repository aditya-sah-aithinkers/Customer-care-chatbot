import type { Customer } from "../../types/api";

export function AccountTab({ customer }: { customer: Customer | null }) {
  if (!customer) {
    return <p className="text-xs text-stone-500">No demo account selected.</p>;
  }

  return (
    <div className="space-y-3 text-xs">
      <div className="rounded-lg border border-stone-200 bg-stone-50 p-3">
        <div className="font-semibold text-stone-900">{customer.name}</div>
        <div className="text-stone-500">{customer.email}</div>
      </div>
      <div>
        <h3 className="mb-2 font-semibold text-stone-700">Recent orders</h3>
        <div className="space-y-1.5">
          {customer.orders.map((order) => (
            <div
              key={order.order_id}
              className="flex items-center justify-between rounded-lg border border-stone-200 px-3 py-2"
            >
              <span className="font-mono font-medium text-stone-800">{order.order_id}</span>
              <span className="text-stone-500">{order.status}</span>
              <span className="font-medium text-stone-800">${order.total}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
