import { useCallback, useEffect, useState } from "react";
import { BarChart3, ClipboardList, Globe, MessageCircle, Store } from "lucide-react";
import { fetchDashboardSummary, updateShopLanguage } from "./api";
import WhatsAppSimulator from "./components/WhatsAppSimulator";
import MoneyDashboard from "./components/MoneyDashboard";
import SalesmanOrderCard from "./components/SalesmanOrderCard";
import VillageInsights from "./components/VillageInsights";

const TABS = [
  { id: "simulator", label: "WhatsApp Simulator", icon: MessageCircle },
  { id: "money", label: "Shop Money & Khata", icon: BarChart3 },
  { id: "order", label: "Salesman Order", icon: ClipboardList },
  { id: "village", label: "Village Insights", icon: Globe },
];

const LANGS = [
  { code: "hi", label: "हिन्दी" },
  { code: "kn", label: "ಕನ್ನಡ" },
  { code: "en", label: "English" },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("simulator");
  const [dashboardData, setDashboardData] = useState(null);
  const [lastUpdatedCustomer, setLastUpdatedCustomer] = useState(null);
  const [error, setError] = useState("");

  const loadData = useCallback(async (simResponse) => {
    if (simResponse?.metadata?.customer) {
      setLastUpdatedCustomer(simResponse.metadata.customer);
    }
    try {
      const res = await fetchDashboardSummary(1);
      setDashboardData(res);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleLanguageChange = async (lang) => {
    await updateShopLanguage(lang, 1);
    loadData();
  };

  const shopName = dashboardData?.summary?.shop_name || "Shree Lakshmi Kirana";
  const language = dashboardData?.summary?.language || "hi";

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900">
      {/* Top Navbar */}
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm">
              <Store className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold leading-tight text-slate-900">Khata Saathi</h1>
              <p className="text-xs text-slate-500">{shopName} • ₹0 Cash-Aware Kirana Advisor</p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 rounded-xl bg-slate-100 p-1">
            {LANGS.map((l) => (
              <button
                key={l.code}
                onClick={() => handleLanguageChange(l.code)}
                className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                  language === l.code
                    ? "bg-white text-emerald-700 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {l.label}
              </button>
            ))}
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="mx-auto flex max-w-6xl gap-1 overflow-x-auto px-4 pb-2">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                  active
                    ? "bg-emerald-600 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Icon className="h-4 w-4" />
                {t.label}
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-6xl px-4 py-6">
        {error && (
          <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            Backend connection notice: {error}
          </div>
        )}

        {activeTab === "simulator" && (
          <WhatsAppSimulator shopName={shopName} language={language} onDataUpdated={loadData} />
        )}
        {activeTab === "money" && (
          <MoneyDashboard
            data={dashboardData}
            lastUpdatedCustomer={lastUpdatedCustomer}
            onDataUpdated={loadData}
          />
        )}
        {activeTab === "order" && (
          <SalesmanOrderCard
            order={dashboardData?.latest_order}
            summary={dashboardData?.summary}
            onDataUpdated={loadData}
          />
        )}
        {activeTab === "village" && <VillageInsights />}
      </main>
    </div>
  );
}
