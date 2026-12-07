import { useState } from "react";
import { AlertTriangle, Bell, IndianRupee, Lock, Package, RefreshCw, Users, Wallet } from "lucide-react";
import { runDailyJobs, updateShopCash } from "../api";

function rs(val) {
  return `₹${Number(val || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

function formatUpdated(isoStr) {
  if (!isoStr) return "-";
  const dt = new Date(isoStr.endsWith("Z") ? isoStr : `${isoStr}Z`);
  if (Number.isNaN(dt.getTime())) return "-";
  return dt.toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function MoneyDashboard({ data, lastUpdatedCustomer, onDataUpdated }) {
  const summary = data?.summary;
  const customers = data?.customers || [];
  const inventory = data?.inventory || [];
  const transactions = data?.recent_transactions || [];

  const [cashInput, setCashInput] = useState(summary ? String(summary.cash_in_hand) : "");
  const [savingCash, setSavingCash] = useState(false);
  const [jobResult, setJobResult] = useState(null);
  const [runningJobs, setRunningJobs] = useState(false);
  const [khataSort, setKhataSort] = useState("recent");

  if (!summary) return null;

  const sortedCustomers = [...customers].sort((a, b) => {
    if (khataSort === "recent") {
      const ta = a.last_updated ? new Date(a.last_updated).getTime() : 0;
      const tb = b.last_updated ? new Date(b.last_updated).getTime() : 0;
      if (tb !== ta) return tb - ta;
    }
    return (b.total_due || 0) - (a.total_due || 0);
  });

  const riskyBatches = inventory.filter((b) => b.is_risky);

  const handleSaveCash = async (e) => {
    e.preventDefault();
    const val = parseFloat(cashInput);
    if (Number.isNaN(val) || val < 0) return;
    setSavingCash(true);
    try {
      await updateShopCash(val);
      onDataUpdated?.();
    } finally {
      setSavingCash(false);
    }
  };

  const handleRunDaily = async () => {
    setRunningJobs(true);
    try {
      const res = await runDailyJobs();
      setJobResult(res.results?.[0] || null);
      onDataUpdated?.();
    } finally {
      setRunningJobs(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* The 3 Weekly "Real Money" Numbers */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-amber-200 bg-amber-50/80 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-amber-800">
              Locked in Khata
            </span>
            <Lock className="h-5 w-5 text-amber-600" />
          </div>
          <p className="mt-2 text-3xl font-bold text-amber-950">{rs(summary.locked_khata)}</p>
          <p className="mt-1 text-xs text-amber-700">Unpaid customer credit (never counted as cash)</p>
        </div>

        <div className="rounded-2xl border border-rose-200 bg-rose-50/80 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-rose-800">
              Stuck in Slow / Expiring Stock
            </span>
            <AlertTriangle className="h-5 w-5 text-rose-600" />
          </div>
          <p className="mt-2 text-3xl font-bold text-rose-950">{rs(summary.risky_stock_value)}</p>
          <p className="mt-1 text-xs text-rose-700">Expiring within 30 days or zero velocity</p>
        </div>

        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/90 p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-emerald-800">
              Safe-to-Spend Cash
            </span>
            <Wallet className="h-5 w-5 text-emerald-600" />
          </div>
          <p className="mt-2 text-3xl font-bold text-emerald-950">{rs(summary.safe_to_spend)}</p>
          <p className="mt-1 text-xs text-emerald-700">
            Cash {rs(summary.cash_in_hand)} minus {Math.round(summary.safety_buffer_pct * 100)}% safety buffer
          </p>
        </div>
      </div>

      {/* Cash Update & Daily Smart Alerts */}
      <div className="grid gap-4 md:grid-cols-2">
        <form onSubmit={handleSaveCash} className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
            <IndianRupee className="h-4 w-4 text-emerald-600" />
            Cash in Hand:
          </div>
          <input
            type="number"
            min="0"
            value={cashInput}
            onChange={(e) => setCashInput(e.target.value)}
            placeholder={String(summary.cash_in_hand)}
            className="w-32 rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-emerald-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={savingCash}
            className="rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {savingCash ? "Saving..." : "Update Cash"}
          </button>
        </form>

        <div className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div>
            <h3 className="text-sm font-semibold text-slate-800">Smart Timing & Expiry Alerts</h3>
            <p className="text-xs text-slate-500">Owner-only collection nudges, 21-day expiry & event checks</p>
          </div>
          <button
            onClick={handleRunDaily}
            disabled={runningJobs}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${runningJobs ? "animate-spin" : ""}`} />
            Run Daily Alerts
          </button>
        </div>
      </div>

      {/* Daily Job Alert Results */}
      {jobResult && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/60 p-4 shadow-sm">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-indigo-900">
            <Bell className="h-4 w-4" />
            Today&apos;s Owner-Only Reminders & Alerts
          </div>
          <div className="grid gap-3 md:grid-cols-3">
            <div className="rounded-xl bg-white p-3 text-xs">
              <p className="mb-1.5 font-semibold text-slate-700">Collection Nudges (Owner Only)</p>
              {jobResult.owner_collection_nudges.length === 0 ? (
                <p className="text-slate-400">No paydays in next 3 days.</p>
              ) : (
                <ul className="space-y-1 text-slate-600">
                  {jobResult.owner_collection_nudges.map((n) => (
                    <li key={n.customer_id}>• {n.message}</li>
                  ))}
                </ul>
              )}
            </div>
            <div className="rounded-xl bg-white p-3 text-xs">
              <p className="mb-1.5 font-semibold text-rose-700">Expiry Alerts (&le; 21 days)</p>
              {jobResult.expiry_alerts.length === 0 ? (
                <p className="text-slate-400">No urgent expiries.</p>
              ) : (
                <ul className="space-y-1 text-slate-600">
                  {jobResult.expiry_alerts.map((a) => (
                    <li key={a.batch_id}>• {a.item_name} ({a.days_left}d left, {rs(a.total_value)})</li>
                  ))}
                </ul>
              )}
            </div>
            <div className="rounded-xl bg-white p-3 text-xs">
              <p className="mb-1.5 font-semibold text-amber-700">Event Warnings (&le; 7 days)</p>
              {jobResult.event_warnings.length === 0 ? (
                <p className="text-slate-400">No events in next 7 days.</p>
              ) : (
                <ul className="space-y-1 text-slate-600">
                  {jobResult.event_warnings.map((w) => (
                    <li key={w.event_id}>• {w.event_name} ({w.event_date}): {w.high_demand_items.join(", ")}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Khata Ledger & Expiring/Slow Stock */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Users className="h-5 w-5 text-amber-600" />
              <h3 className="text-base font-semibold text-slate-800">Khata Ledger</h3>
            </div>
            <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setKhataSort("recent")}
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  khataSort === "recent"
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-500 hover:text-slate-800"
                }`}
              >
                Most Recent
              </button>
              <button
                type="button"
                onClick={() => setKhataSort("due")}
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  khataSort === "due"
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-500 hover:text-slate-800"
                }`}
              >
                Highest Due
              </button>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs text-slate-500">
                  <th className="py-2">Customer</th>
                  <th className="py-2">Income Cycle</th>
                  <th className="py-2">Last Updated</th>
                  <th className="py-2 text-right">Due</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sortedCustomers.map((c) => {
                  const isJustUpdated =
                    lastUpdatedCustomer &&
                    c.name.toLowerCase() === lastUpdatedCustomer.toLowerCase();
                  return (
                    <tr
                      key={c.id}
                      className={
                        isJustUpdated
                          ? "bg-emerald-50/90 ring-1 ring-inset ring-emerald-200 transition-colors"
                          : ""
                      }
                    >
                      <td className="py-2.5 font-medium text-slate-800">
                        <div className="flex items-center gap-2">
                          <span>{c.name}</span>
                          {isJustUpdated && (
                            <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                              Just updated
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-2.5 text-xs text-slate-500 capitalize">{c.income_cycle.replace("_", " ")}</td>
                      <td className="py-2.5 text-xs text-slate-500">{formatUpdated(c.last_updated)}</td>
                      <td className="py-2.5 text-right font-semibold text-amber-700">{rs(c.total_due)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2">
            <Package className="h-5 w-5 text-rose-600" />
            <h3 className="text-base font-semibold text-slate-800">Expiring & Slow-Moving Stock</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs text-slate-500">
                  <th className="py-2">Item</th>
                  <th className="py-2">Expiry</th>
                  <th className="py-2">Velocity</th>
                  <th className="py-2 text-right">Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {riskyBatches.map((b) => (
                  <tr key={b.id}>
                    <td className="py-2.5 font-medium text-slate-800">{b.item_name}</td>
                    <td className="py-2.5 text-xs text-rose-600">{b.expiry_date || "-"}</td>
                    <td className="py-2.5 text-xs text-slate-500">{b.velocity_score}</td>
                    <td className="py-2.5 text-right font-semibold text-rose-700">{rs(b.total_value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Recent Voice/Text Khata Transactions */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="mb-3 text-base font-semibold text-slate-800">Recent Khata Activity</h3>
        <div className="space-y-2">
          {transactions.slice(0, 6).map((t) => (
            <div key={t.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-3.5 py-2.5 text-sm">
              <div>
                <span className="font-semibold text-slate-800">{t.customer_name}</span>
                <span className="ml-2 text-xs text-slate-500">
                  {t.raw_transcript || (t.txn_type === "credit" ? "Udhaar" : "Repayment")}
                </span>
              </div>
              <span className={`font-bold ${t.txn_type === "credit" ? "text-amber-700" : "text-emerald-700"}`}>
                {t.txn_type === "credit" ? `+${rs(t.amount)}` : `-${rs(t.amount)}`}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
