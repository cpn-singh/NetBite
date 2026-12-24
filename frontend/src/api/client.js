const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

export async function fetchLocations() {
  const res = await fetch(`${API_BASE}/locations/`);
  if (!res.ok) {
    throw new Error(`Failed to fetch locations (${res.status})`);
  }
  return res.json();
}

export async function fetchComparisons({ q, zone, coords, zomatoGold, swiggyOne, payment }) {
  const params = new URLSearchParams();
  if (q) params.set('q', q);
  if (coords && coords.lat != null && coords.lng != null) {
    params.set('lat', String(coords.lat));
    params.set('lng', String(coords.lng));
  } else if (zone) {
    params.set('zone', zone);
  }
  params.set('zomato_gold', String(Boolean(zomatoGold)));
  params.set('swiggy_one', String(Boolean(swiggyOne)));
  if (payment && payment !== 'ANY') params.set('payment', payment);

  const res = await fetch(`${API_BASE}/compare/?${params.toString()}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch comparisons (${res.status})`);
  }
  return res.json();
}

export async function compareCart({ items, zone, zomatoGold, swiggyOne, payment, customCoupon }) {
  const body = {
    items: items.map((i) => ({ dish_id: i.dish_id, quantity: i.quantity })),
    zone: zone || '',
    zomato_gold: Boolean(zomatoGold),
    swiggy_one: Boolean(swiggyOne),
    payment: payment || 'ANY',
  };
  if (customCoupon && customCoupon.code && Number(customCoupon.flat_discount) > 0) {
    body.custom_coupon = {
      app_name: customCoupon.app_name,
      code: customCoupon.code.trim().toUpperCase(),
      flat_discount: Number(customCoupon.flat_discount),
    };
  }

  const res = await fetch(`${API_BASE}/compare-cart/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || `Cart comparison failed (${res.status})`);
  }
  return res.json();
}

export async function aiSyncPrice({ dishId, appName, rawText, imageBase64, imageMime }) {
  const res = await fetch(`${API_BASE}/ai/sync-price/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      dish_id: Number(dishId),
      app_name: appName,
      raw_text: rawText || '',
      image_base64: imageBase64 || '',
      image_mime: imageMime || 'image/png',
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || `AI sync failed (${res.status})`);
  }
  return res.json();
}

export async function ingestPromo({ appName, rawText, imageBase64, imageMime }) {
  const res = await fetch(`${API_BASE}/ingest/promo/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      app_name: appName,
      raw_text: rawText || '',
      image_base64: imageBase64 || '',
      image_mime: imageMime || 'image/png',
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || `Promo ingest failed (${res.status})`);
  }
  return res.json();
}
