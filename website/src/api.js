// Bud Premium backend (Cloudflare Pages Functions).
//
//   GET  /api/config           -> PayPal client id + plan id for the checkout page (sets up PayPal the first time)
//   GET  /api/steam?q=...      -> look up a Steam profile link / custom URL / SteamID64
//   POST /api/subscribed       -> the checkout page reports a new PayPal subscription
//   POST /api/paypal-webhook   -> PayPal reports subscription changes (cancelled, payment failed, renewed...)
//   GET  /api/check?steam=...  -> Bud asks "has this Steam ID paid?"  ->  {active, until, status}
//
// Nothing PayPal sends is trusted as-is: every change is re-read from PayPal's API with our own credentials.
// Storage (KV "SUBS"):  steam:<id> -> {sub, status, until, email, updated}   setup -> {product, plan, webhook, price}

const STEAM_RE = /^7656119\d{10}$/;
const SUB_RE = /^I-[A-Z0-9]{6,30}$/;
const RECHECK_SECONDS = 6 * 3600;          // re-read a subscription from PayPal at most this often per Steam ID
const GRACE_SECONDS = 2 * 86400;           // a renewal can arrive a little after next_billing_time
const ALIVE = new Set(["ACTIVE", "APPROVED"]);   // APPROVED = paid, PayPal is still switching it on
const WEBHOOK_EVENTS = [
  "BILLING.SUBSCRIPTION.ACTIVATED", "BILLING.SUBSCRIPTION.UPDATED", "BILLING.SUBSCRIPTION.RE-ACTIVATED",
  "BILLING.SUBSCRIPTION.CANCELLED", "BILLING.SUBSCRIPTION.SUSPENDED", "BILLING.SUBSCRIPTION.EXPIRED",
  "BILLING.SUBSCRIPTION.PAYMENT.FAILED", "PAYMENT.SALE.COMPLETED", "PAYMENT.SALE.REFUNDED",
  "PAYMENT.SALE.REVERSED",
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
    if (path === "/api/subscribed" && request.method === "POST") return await subscribed(request, env);
    if (path === "/api/paypal-webhook" && request.method === "POST") return await webhook(request, env);
    return json({ error: "not found" }, 404);
  } catch (e) {
    console.log("api error", path, e && e.stack || e);
    return json({ error: "Something went wrong on our side. Try again in a minute." }, 500);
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

// Creates the PayPal product, the monthly plan and the webhook the first time (and a new plan if PRICE changes).
async function ensureSetup(env, origin) {
  const setup = (await env.SUBS.get("setup", "json")) || {};
  const price = env.PRICE || "3.99";
  let changed = false;
  if (!setup.product) {
    const r = await paypal(env, "POST", "/v1/catalogs/products",
      { name: "Bud Premium", type: "SERVICE", category: "SOFTWARE", description: "Unlocks every Bud feature" });
    if (!r.ok) throw new Error(`PayPal product: ${r.status} ${JSON.stringify(r.data).slice(0, 300)}`);
    setup.product = r.data.id;
    changed = true;
  }
  if (!setup.plan || setup.price !== price) {
    const r = await paypal(env, "POST", "/v1/billing/plans", {
      product_id: setup.product,
      name: `Bud Premium - monthly`,
      description: `Bud Premium, $${price} per month`,
      status: "ACTIVE",
      billing_cycles: [{
        frequency: { interval_unit: "MONTH", interval_count: 1 },
        tenure_type: "REGULAR", sequence: 1, total_cycles: 0,
        pricing_scheme: { fixed_price: { value: price, currency_code: "USD" } },
      }],
      payment_preferences: { auto_bill_outstanding: true, payment_failure_threshold: 1 },
    });
    if (!r.ok) throw new Error(`PayPal plan: ${r.status} ${JSON.stringify(r.data).slice(0, 300)}`);
    if (setup.plan) setup.oldPlans = [...(setup.oldPlans || []), setup.plan];   // old buyers keep their price
    setup.plan = r.data.id;
    setup.price = price;
    changed = true;
  }
  if (!setup.webhook && origin.startsWith("https://")) {
    const r = await paypal(env, "POST", "/v1/notifications/webhooks", {
      url: `${origin}/api/paypal-webhook`,
      event_types: WEBHOOK_EVENTS.map((name) => ({ name })),
    });
    if (r.ok) setup.webhook = r.data.id;
    else if (JSON.stringify(r.data).includes("WEBHOOK_URL_ALREADY_EXISTS")) setup.webhook = "existing";
    else console.log("webhook setup failed", r.status, JSON.stringify(r.data).slice(0, 300));
    changed = changed || !!setup.webhook;
  }
  if (changed) await env.SUBS.put("setup", JSON.stringify(setup));
  return setup;
}

async function config(url, env) {
  if (!env.PAYPAL_CLIENT_ID || !env.PAYPAL_SECRET) return json({ error: "Checkout isn't open yet." }, 503);
  const setup = await ensureSetup(env, url.origin);
  return json({ clientId: env.PAYPAL_CLIENT_ID, planId: setup.plan, price: setup.price });
}

// ------------------------------------------------------------------ subscriptions
function untilFrom(sub, old) {
  // Paid up to the next billing date; keep the old date if PayPal drops it (e.g. after cancelling).
  const next = Date.parse(sub?.billing_info?.next_billing_time || "") / 1000 || 0;
  const last = Date.parse(sub?.billing_info?.last_payment?.time || "") / 1000 || 0;
  const fromLast = last ? last + 31 * 86400 : 0;
  return Math.max(next, fromLast, old?.until || 0);
}

// Read a subscription from PayPal and store it under its Steam ID. Returns the stored record or null.
async function syncSubscription(env, subId) {
  if (!SUB_RE.test(subId || "")) return null;
  const setup = (await env.SUBS.get("setup", "json")) || {};
  const r = await paypal(env, "GET", `/v1/billing/subscriptions/${subId}`);
  if (!r.ok) return null;
  const sub = r.data;
  const steam = (sub.custom_id || "").trim();
  if (!STEAM_RE.test(steam)) return null;
  if (setup.plan && sub.plan_id !== setup.plan && !(setup.oldPlans || []).includes(sub.plan_id)) {
    // a plan from before a price change still counts; anything else isn't ours
    const plan = await paypal(env, "GET", `/v1/billing/plans/${sub.plan_id}`);
    if (!plan.ok || plan.data.product_id !== setup.product) return null;
  }
  const key = `steam:${steam}`;
  const old = await env.SUBS.get(key, "json");
  // a newer, active subscription for the same Steam ID wins over an old cancelled one
  if (old && old.sub !== sub.id && ALIVE.has(old.status) && !ALIVE.has(sub.status)) return old;
  const rec = {
    sub: sub.id,
    status: sub.status,
    until: sub.status === "SUSPENDED" ? 0 : untilFrom(sub, old && old.sub === sub.id ? old : null),
    email: sub.subscriber?.email_address || old?.email || "",
    updated: Math.floor(Date.now() / 1000),
  };
  const same = old && old.sub === rec.sub && old.status === rec.status && old.until === rec.until;
  if (!same) await env.SUBS.put(key, JSON.stringify(rec));   // KV has a daily write limit: only write changes
  return rec;
}

function isActive(rec, now = Date.now() / 1000) {
  if (!rec) return false;
  if (ALIVE.has(rec.status)) return rec.until === 0 || rec.until + GRACE_SECONDS > now;
  if (rec.status === "CANCELLED") return rec.until > now;     // cancelled: works until the paid month ends
  return false;                                               // suspended (payment failed), expired, pending
}

async function subscribed(request, env) {
  const body = await request.json().catch(() => ({}));
  const rec = await syncSubscription(env, String(body.subscriptionId || ""));
  if (!rec) return json({ ok: false, error: "We couldn't find that PayPal subscription. If you were charged, contact us." }, 400);
  return json({ ok: isActive(rec), status: rec.status });
}

async function webhook(request, env) {
  const event = await request.json().catch(() => null);
  const res = event?.resource || {};
  const subId = event?.event_type?.startsWith("BILLING.SUBSCRIPTION") ? res.id : res.billing_agreement_id;
  if (subId) await syncSubscription(env, subId);
  return json({ ok: true });                                  // always 200 so PayPal doesn't retry forever
}

async function check(url, env) {
  const steam = (url.searchParams.get("steam") || "").trim();
  if (!STEAM_RE.test(steam)) return json({ error: "steam must be a SteamID64" }, 400);
  let rec = await env.SUBS.get(`steam:${steam}`, "json");
  const now = Math.floor(Date.now() / 1000);
  // re-read from PayPal now and then, in case a webhook was missed (at most every 6 hours per Steam ID)
  if (rec && env.PAYPAL_SECRET && now - (rec.updated || 0) > RECHECK_SECONDS) {
    const cache = caches.default;
    const marker = new Request(`https://bud-cache/recheck/${steam}`);
    if (!(await cache.match(marker))) {
      await cache.put(marker, new Response("1", { headers: { "cache-control": `max-age=${RECHECK_SECONDS}` } }));
      rec = (await syncSubscription(env, rec.sub)) || rec;
    }
  }
  const active = isActive(rec, now);
  return json({ active, status: rec?.status || "NONE", until: active ? rec.until : 0 });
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
