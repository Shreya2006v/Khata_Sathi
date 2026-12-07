import { useEffect, useState } from "react";
import { Calendar, TrendingUp, AlertOctagon } from "lucide-react";
import { fetchVillageInsights } from "../api";

export default function VillageInsights() {
  const [insights, setInsights] = useState(null);

  useEffect(() => {
    fetchVillageInsights().then(setInsights).catch(() => {});
  }, []);

  if (!insights) {
    return <div className="p-6 text-center text-sm text-slate-500">Loading village demand trends...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Anonymized Village Demand & Distributor View</h2>
            <p className="text-xs text-slate-500">Aggregated item velocity & local events — zero customer PII shared.</p>
          </div>
          <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">
            Privacy Safe
          </span>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 flex items-center gap-2 text-base font-semibold text-slate-800">
            <TrendingUp className="h-5 w-5 text-emerald-600" />
            Top Village Fast-Movers
          </h3>
          <div className="space-y-2.5">
            {insights.top_village_demand.map((item, idx) => (
              <div key={item.item_name} className="flex items-center justify-between rounded-xl bg-slate-50 px-3.5 py-2.5">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-600 text-xs font-bold text-white">
                    {idx + 1}
                  </span>
                  <span className="text-sm font-medium text-slate-800">{item.item_name}</span>
                </div>
                <span className="text-xs font-semibold text-emerald-700">
                  Velocity {item.velocity_score} • {item.stock_units} units
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 flex items-center gap-2 text-base font-semibold text-slate-800">
              <Calendar className="h-5 w-5 text-amber-600" />
              Upcoming Village Events
            </h3>
            <div className="space-y-2.5">
              {insights.upcoming_village_events.map((ev) => (
                <div key={ev.event_name} className="rounded-xl border border-amber-100 bg-amber-50/50 p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-800">{ev.event_name}</span>
                    <span className="text-xs font-medium text-amber-800">{ev.event_date}</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    Surge items: {(ev.high_demand_items || []).join(", ")}
                  </p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 flex items-center gap-2 text-base font-semibold text-slate-800">
              <AlertOctagon className="h-5 w-5 text-rose-600" />
              Dead-Stock Watch (Zero Velocity)
            </h3>
            <div className="flex flex-wrap gap-2">
              {insights.slow_moving_categories.map((s) => (
                <span key={s.item_name} className="rounded-full bg-rose-50 px-3 py-1 text-xs font-medium text-rose-700">
                  {s.item_name} ({s.stock_units} units)
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
