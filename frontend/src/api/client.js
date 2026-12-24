const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

export async function fetchComparisons({ q, locality, zomatoGold, swiggyOne, payment }) {
  const params = new URLSearchParams();
  if (q) params.set('q', q);
  if (locality && locality !== 'All') params.set('locality', locality);
  params.set('zomato_gold', String(Boolean(zomatoGold)));
  params.set('swiggy_one', String(Boolean(swiggyOne)));
  if (payment && payment !== 'ANY') params.set('payment', payment);

  const res = await fetch(`${API_BASE}/compare/?${params.toString()}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch comparisons (${res.status})`);
  }
  return res.json();
}

export async function compareCart({ items, zomatoGold, swiggyOne, payment, customCoupon }) {
  const body = {
    items: items.map((i) => ({ dish_id: i.dish_id, quantity: i.quantity })),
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
