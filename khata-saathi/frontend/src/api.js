const API_BASE = "";

async function handleJson(res) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

export async function fetchDashboardSummary(shopId = 1) {
  const res = await fetch(`${API_BASE}/api/dashboard/summary?shop_id=${shopId}`);
  return handleJson(res);
}

export async function fetchVillageInsights() {
  const res = await fetch(`${API_BASE}/api/dashboard/village-insights`);
  return handleJson(res);
}

export async function updateShopLanguage(language, shopId = 1) {
  const res = await fetch(`${API_BASE}/api/dashboard/shop/language?shop_id=${shopId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ language }),
  });
  return handleJson(res);
}

export async function updateShopCash(cash_in_hand, shopId = 1) {
  const res = await fetch(`${API_BASE}/api/dashboard/shop/cash?shop_id=${shopId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cash_in_hand }),
  });
  return handleJson(res);
}

export async function generateSalesmanOrder(shopId = 1) {
  const res = await fetch(`${API_BASE}/api/dashboard/orders/generate?shop_id=${shopId}`, {
    method: "POST",
  });
  return handleJson(res);
}

export async function sendSimulatorText(text, shopId = 1) {
  const res = await fetch(`${API_BASE}/api/simulator/message`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ shop_id: shopId, text }),
  });
  return handleJson(res);
}

export async function sendSimulatorVoice(blob, shopId = 1) {
  const form = new FormData();
  form.append("shop_id", String(shopId));
  form.append("file", blob, "voice.webm");
  const res = await fetch(`${API_BASE}/api/simulator/voice`, {
    method: "POST",
    body: form,
  });
  return handleJson(res);
}

export async function sendSimulatorPhoto(file, shopId = 1) {
  const form = new FormData();
  form.append("shop_id", String(shopId));
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/simulator/photo`, {
    method: "POST",
    body: form,
  });
  return handleJson(res);
}

export async function sendOrderAction(orderId, action, shopId = 1) {
  const res = await fetch(`${API_BASE}/api/simulator/action`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ shop_id: shopId, order_id: orderId, action }),
  });
  return handleJson(res);
}

export async function runDailyJobs() {
  const res = await fetch(`${API_BASE}/api/jobs/run-daily`, {
    method: "POST",
  });
  return handleJson(res);
}
