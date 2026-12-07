import { useState } from "react";
import { CheckCircle2, Sparkles, XCircle, ClipboardList } from "lucide-react";
import { generateSalesmanOrder, sendOrderAction } from "../api";

function rs(val) {
  return `₹${Number(val || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

export default function SalesmanOrderCard({ order, summary, onDataUpdated }) {
  const [busy, setBusy] = useState(false);

  const handleGenerate = async () => {
    setBusy(true);
    try {
      await generateSalesmanOrder();
      onDataUpdated?.();
    } finally {
      setBusy(false);
    }
  };

  const handleAction = async (action) => {
    if (!order) return;
    setBusy(true);
    try {
      await sendOrderAction(order.id, action);
      onDataUpdated?.();
    } finally {
      setBusy(false);
    }
  };

  const usedPct =
    order && order.budget_limit > 0
      ? Math.min(100, Math.round((order.total_estimated_cost / order.budget_limit) * 100))
      : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900">
            <ClipboardList className="h-5 w-5 text-emerald-600" />
            Salesman Visit Prep ({summary?.salesman_visit_day || "Wednesday"})
          </h2>
          <p className="text-sm text-slate-500">
            Greedy restock plan strictly capped at your Safe-to-Spend budget ({rs(summary?.safe_to_spend)}).
          </p>
        </div>
        <button
          onClick={handleGenerate}
          disabled={busy}
          className="rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-700 disabled:opacity-50"
        >
          {busy ? "Working..." : "Generate Fresh Order Plan"}
        </button>
      </div>

      {!order ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          No purchase order generated yet. Click &ldquo;Generate Fresh Order Plan&rdquo; above.
        </div>
      ) : (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          {/* Status & Budget Bar */}
          <div className="mb-5 flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-4">
            <div>
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                Order #{order.id}
              </span>
              <div className="mt-1 flex items-center gap-2">
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    order.status === "approved"
                      ? "bg-emerald-100 text-emerald-800"
                      : order.status === "rejected"
                      ? "bg-rose-100 text-rose-800"
                      : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {order.status.replace("_", " ").toUpperCase()}
                </span>
                <span className="text-sm font-semibold text-slate-700">
                  {rs(order.total_estimated_cost)} / {rs(order.budget_limit)} budget
                </span>
              </div>
            </div>

            {order.status === "pending_approval" && (
              <div className="flex gap-2">
                <button
                  onClick={() => handleAction("approve")}
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Approve Order
                </button>
                <button
                  onClick={() => handleAction("reject")}
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-rose-50 px-4 py-2 text-sm font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                >
                  <XCircle className="h-4 w-4" />
                  Reject
                </button>
              </div>
            )}
          </div>

          <div className="mb-6">
            <div className="mb-1 flex justify-between text-xs text-slate-500">
              <span>Budget Utilization</span>
              <span>{usedPct}%</span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
              <div className="h-full rounded-full bg-emerald-600 transition-all" style={{ width: `${usedPct}%` }} />
            </div>
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            {/* Order List */}
            <div>
              <h3 className="mb-3 text-sm font-bold text-emerald-800">
                ✅ ORDER LIST ({order.order_items.length})
              </h3>
              <div className="space-y-2">
                {order.order_items.map((item) => (
                  <div
                    key={item.item_name}
                    className="flex items-center justify-between rounded-xl border border-emerald-100 bg-emerald-50/40 px-3.5 py-2.5"
                  >
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="text-sm font-semibold text-slate-800">{item.item_name}</span>
                        {item.event_boosted && (
                          <span className="inline-flex items-center gap-0.5 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                            <Sparkles className="h-2.5 w-2.5" /> +50% Event
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-500">
                        Qty: {item.recommended_qty} × {rs(item.unit_cost)} • {item.reason}
                      </p>
                    </div>
                    <span className="text-sm font-bold text-emerald-800">{rs(item.estimated_cost)}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Skip List */}
            <div>
              <h3 className="mb-3 text-sm font-bold text-rose-800">
                ⛔ SKIP LIST ({order.skip_items.length})
              </h3>
              <div className="space-y-2">
                {order.skip_items.map((item) => (
                  <div
                    key={item.item_name}
                    className="rounded-xl border border-rose-100 bg-rose-50/50 px-3.5 py-2.5"
                  >
                    <div className="text-sm font-semibold text-slate-800">{item.item_name}</div>
                    <p className="text-xs text-rose-700">{item.reason}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
