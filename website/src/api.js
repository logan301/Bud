// Bud Premium backend (Cloudflare Worker).
//
//   GET  /api/config           -> PayPal client id + price for the checkout page (sets up the PayPal webhook the first time)
//   GET  /api/steam?q=...      -> look up a Steam profile link / custom URL / SteamID64
//   POST /api/order            -> {steam}   -> creates a PayPal order for PRICE, tagged with that Steam ID -> {id}
//   POST /api/capture          -> {orderId} -> takes the payment once the buyer approved it in PayPal
//   POST /api/paypal-webhook   -> PayPal reports payment changes (completed, refunded, charged back...)
//   GET  /api/check?steam=...  -> Bud asks "has this Steam ID paid?"  ->  {active, status, until}
//
// Premium is a one-time purchase that never runs out. Nothing PayPal sends is trusted as-is: every payment is
// re-read from PayPal's API with our own credentials, and a new payment must be at least PRICE in US dollars.
// Storage (KV "SUBS"):  steam:<id> -> {order, capture, status, amount, email, updated}   setup -> {webhook}

const STEAM_RE = /^7656119\d{10}$/;
const PAYPAL_ID_RE = /^[A-Z0-9]{8,32}$/;
const PAID = new Set(["COMPLETED", "PARTIALLY_REFUNDED"]);   // PayPal capture statuses that count as paid
const RECHECK_SECONDS = 7 * 86400;         // re-read a payment from PayPal weekly, in case a refund webhook was missed
const RECHECK_PENDING = 3600;              // ...and hourly while PayPal is still processing it
const WEBHOOK_EVENTS = [
  "CHECKOUT.ORDER.APPROVED", "PAYMENT.CAPTURE.COMPLETED", "PAYMENT.CAPTURE.PENDING", "PAYMENT.CAPTURE.DENIED",
  "PAYMENT.CAPTURE.REFUNDED", "PAYMENT.CAPTURE.REVERSED",
];

const json = (data, status = 200, extra = {}) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json", "cache-control": "no-store", ...extra },
  });

export async function handle(request, env) {
  const url = new URL(request.url);
  const path = url.pathname.replace(/\/+$/, "");
  try {
    if (path === "/api/check" && request.method === "GET") return await check(url, env);
    if (path === "/api/steam" && request.method === "GET") return await steamLookup(url);
    if (path === "/api/config" && request.method === "GET") return await config(url, env);
    if (path === "/api/order" && request.method === "POST") return await createOrder(request, env);
    if (path === "/api/capture" && request.method === "POST") return await captureOrder(request, env);
    if (path === "/api/paypal-webhook" && request.method === "POST") return await webhook(request, env);
    return json({ error: "not found" }, 404);
  } catch (e) {
    console.log("api error", path, e && e.stack || e);
    return json({ error: "Something went wrong on our side. Nothing was charged. Try again in a minute." }, 500);
  }
}

// ------------------------------------------------------------------ PayPal
let tokenCache = { token: "", exp: 0 };

async function paypalToken(env) {
  if (!env.PAYPAL_CLIENT_ID || !env.PAYPAL_SECRET) throw new Error("PayPal isn't connected yet (PAYPAL_CLIENT_ID / PAYPAL_SECRET)");
  if (tokenCache.token && tokenCache.exp > Date.now() + 60_000) return tokenCache.token;
  const r = await fetch(`${env.PAYPAL_API}/v1/oauth2/token`, {
    method: "POST",
    headers: {
      authorization: "Basic " + btoa(`${env.PAYPAL_CLIENT_ID}:${env.PAYPAL_SECRET}`),
      "content-type": "application/x-www-form-urlencoded",
    },
    body: "grant_type=client_credentials",
  });
  if (!r.ok) throw new Error(`PayPal login failed (${r.status})`);
  const d = await r.json();
  tokenCache = { token: d.access_token, exp: Date.now() + (d.expires_in || 3000) * 1000 };
  return tokenCache.token;
}

async function paypal(env, method, path, body) {
  const r = await fetch(`${env.PAYPAL_API}${path}`, {
    method,
    headers: {
      authorization: `Bearer ${await paypalToken(env)}`,
      "content-type": "application/json",
      prefer: "return=representation",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await r.text();
  let data = {};
  try { data = text ? JSON.parse(text) : {}; } catch { data = { raw: text }; }
  return { ok: r.ok, status: r.status, data };
}

const price = (env) => Number(env.PRICE || "5").toFixed(2);

// True if `amount` (a PayPal {currency_code, value}) pays for Premium.
const enough = (amount, env) =>
  amount?.currency_code === "USD" && Number(amount?.value) + 0.001 >= Number(price(env));

// Creates the PayPal webhook the first time (needs the site's public https address).
async function ensureSetup(env, origin) {
  const setup = (await env.SUBS.get("setup", "json")) || {};
  if (!setup.webhook && origin.startsWith("https://")) {
    const r = await paypal(env, "POST", "/v1/notifications/webhooks", {
      url: `${origin}/api/paypal-webhook`,
      event_types: WEBHOOK_EVENTS.map((name) => ({ name })),
    });
    if (r.ok) setup.webhook = r.data.id;
    else if (JSON.stringify(r.data).includes("WEBHOOK_URL_ALREADY_EXISTS")) setup.webhook = "existing";
    else console.log("webhook setup failed", r.status, JSON.stringify(r.data).slice(0, 300));
    if (setup.webhook) await env.SUBS.put("setup", JSON.stringify(setup));
  }
  return setup;
}

async function config(url, env) {
  if (!env.PAYPAL_CLIENT_ID || !env.PAYPAL_SECRET) return json({ error: "Checkout isn't open yet." }, 503);
  await ensureSetup(env, url.origin);
  return json({ clientId: env.PAYPAL_CLIENT_ID, price: price(env) });
}

// ------------------------------------------------------------------ purchases
function isActive(rec) {
  return !!rec && PAID.has(rec.status);
}

// Store a PayPal capture (a taken payment) under its Steam ID. Returns the stored record or null if it isn't ours.
async function saveCapture(env, capture, steam, orderId, email, touch = false) {
  if (!capture?.id || !STEAM_RE.test(steam || "")) return null;
  const key = `steam:${steam}`;
  const old = await env.SUBS.get(key, "json");
  const known = !!old && old.capture === capture.id;
  if (!known && !enough(capture.amount, env)) return null;          // not a Bud Premium payment
  if (old && !known && isActive(old) && !PAID.has(capture.status)) return old;   // a paid purchase wins
  const rec = {
    order: orderId || (known && old.order) || "",
    capture: capture.id,
    status: capture.status,
    amount: capture.amount?.value || (known && old.amount) || "",
    email: email || (known && old.email) || "",
    updated: Math.floor(Date.now() / 1000),
  };
  // KV has a daily write limit: only write changes (or the weekly "still paid" re-check)
  if (touch || !known || old.status !== rec.status || (!old.order && rec.order)) await env.SUBS.put(key, JSON.stringify(rec));
  return rec;
}

// Read an order from PayPal, take the payment if the buyer approved it, and store the result.
async function syncOrder(env, orderId) {
  if (!PAYPAL_ID_RE.test(orderId || "")) return null;
  let r = await paypal(env, "GET", `/v2/checkout/orders/${orderId}`);
  if (!r.ok) return null;
  let order = r.data;
  const unit = order.purchase_units?.[0] || {};
  const steam = (unit.custom_id || "").trim();
  if (!STEAM_RE.test(steam)) return null;
  if (order.status === "APPROVED") {
    if (!enough(unit.amount, env)) return null;                     // never take less than the price
    const c = await paypal(env, "POST", `/v2/checkout/orders/${orderId}/capture`, {});
    if (c.ok) order = c.data;
    else {                                                          // already taken (webhook + page both tried) or declined
      r = await paypal(env, "GET", `/v2/checkout/orders/${orderId}`);
      if (!r.ok) return null;
      order = r.data;
    }
  }
  const capture = order.purchase_units?.[0]?.payments?.captures?.[0];
  if (!capture) return null;
  return saveCapture(env, capture, steam, order.id, order.payer?.email_address || "");
}

// Read a capture from PayPal (after a refund, chargeback, or for the weekly re-check) and store it.
async function syncCapture(env, captureId, touch = false) {
  if (!PAYPAL_ID_RE.test(captureId || "")) return null;
  const r = await paypal(env, "GET", `/v2/payments/captures/${captureId}`);
  if (!r.ok) return null;
  const cap = r.data;
  const orderId = cap.supplementary_data?.related_ids?.order_id || "";
  return saveCapture(env, cap, (cap.custom_id || "").trim(), orderId, "", touch);
}

async function createOrder(request, env) {
  if (!env.PAYPAL_CLIENT_ID || !env.PAYPAL_SECRET) return json({ error: "Checkout isn't open yet." }, 503);
  const body = await request.json().catch(() => ({}));
  const steam = String(body.steam || "").trim();
  if (!STEAM_RE.test(steam)) return json({ error: "Find your Steam account first." }, 400);
  if (isActive(await env.SUBS.get(`steam:${steam}`, "json")))
    return json({ error: "This Steam account already has Bud Premium, so there's nothing to pay." }, 409);
  const r = await paypal(env, "POST", "/v2/checkout/orders", {
    intent: "CAPTURE",
    purchase_units: [{
      reference_id: "bud-premium",
      description: "Bud Premium (one-time purchase, yours forever)",
      custom_id: steam,
      amount: { currency_code: "USD", value: price(env) },
    }],
    application_context: { brand_name: "Bud", shipping_preference: "NO_SHIPPING", user_action: "PAY_NOW" },
  });
  if (!r.ok) throw new Error(`PayPal order: ${r.status} ${JSON.stringify(r.data).slice(0, 300)}`);
  return json({ id: r.data.id });
}

async function captureOrder(request, env) {
  const body = await request.json().catch(() => ({}));
  const rec = await syncOrder(env, String(body.orderId || ""));
  if (!rec) return json({ ok: false, error: "PayPal didn't take the payment. Try again, or pick another card." }, 400);
  return json({ ok: isActive(rec), status: rec.status });
}

async function webhook(request, env) {
  const event = await request.json().catch(() => null);
  const type = event?.event_type || "";
  const res = event?.resource || {};
  if (type.startsWith("CHECKOUT.ORDER")) await syncOrder(env, res.id);     // buyer approved but closed the page
  else if (type.startsWith("PAYMENT.CAPTURE")) {
    // refunds send the refund; its "up" link points at the payment it refunds
    const up = (res.links || []).find((l) => l.rel === "up" && /\/captures\//.test(l.href || ""));
    const id = up ? up.href.split("/captures/")[1].split(/[/?#]/)[0] : res.id;
    await syncCapture(env, id);
  }
  return json({ ok: true });                                  // always 200 so PayPal doesn't retry forever
}

async function check(url, env) {
  const steam = (url.searchParams.get("steam") || "").trim();
  if (!STEAM_RE.test(steam)) return json({ error: "steam must be a SteamID64" }, 400);
  let rec = await env.SUBS.get(`steam:${steam}`, "json");
  const now = Math.floor(Date.now() / 1000);
  const every = rec?.status === "PENDING" ? RECHECK_PENDING : RECHECK_SECONDS;
  if (rec?.capture && env.PAYPAL_SECRET && now - (rec.updated || 0) > every) {
    rec = (await syncCapture(env, rec.capture, true)) || rec;
  }
  return json({ active: isActive(rec), status: rec?.status || "NONE", until: 0 });
}

// ------------------------------------------------------------------ Steam lookup (for the checkout page)
async function steamLookup(url) {
  const q = (url.searchParams.get("q") || "").trim();
  let path = "";
  let m;
  if (STEAM_RE.test(q)) path = `profiles/${q}`;
  else if ((m = q.match(/steamcommunity\.com\/profiles\/(7656119\d{10})/))) path = `profiles/${m[1]}`;
  else if ((m = q.match(/steamcommunity\.com\/id\/([A-Za-z0-9_-]{2,64})/))) path = `id/${m[1]}`;
  else if (/^[A-Za-z0-9_-]{2,64}$/.test(q)) path = `id/${q}`;
  else return json({ error: "Paste your Steam profile link, e.g. https://steamcommunity.com/id/yourname" }, 400);
  let xml = "";
  try {
    const r = await fetch(`https://steamcommunity.com/${path}/?xml=1`, { headers: { "user-agent": "Bud" } });
    xml = r.ok ? await r.text() : "";
  } catch { xml = ""; }
  const tag = (t) => {
    const mm = xml.match(new RegExp(`<${t}>(?:<!\\[CDATA\\[)?([\\s\\S]*?)(?:\\]\\]>)?</${t}>`));
    return mm ? mm[1].trim() : "";
  };
  const steamId = tag("steamID64");
  if (!STEAM_RE.test(steamId)) {
    if (path.startsWith("profiles/")) return json({ steamId: path.slice(9), name: "", avatar: "" });  // Steam is down: trust the number
    return json({ error: "No Steam profile found. Paste the full link to your Steam profile." }, 404);
  }
  return json({ steamId, name: tag("steamID"), avatar: tag("avatarMedium") });
}
