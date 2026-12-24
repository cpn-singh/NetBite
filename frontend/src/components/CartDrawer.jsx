import { useEffect, useState } from 'react';
import { X, Minus, Plus, Trash2, Tag, Sparkles, ShoppingBag, ArrowUpRight, Copy } from 'lucide-react';
import { compareCart } from '../api/client';
import { cn } from '../utils/cn';

function formatCurrency(val) {
  const num = Number(val || 0);
  return `₹${num.toFixed(2).replace(/\.00$/, '')}`;
}

export function CartDrawer({
  isOpen,
  onClose,
  cartItems,
  onUpdateQty,
  onRemoveItem,
  onClearCart,
  selectedZone,
  zomatoGold,
  swiggyOne,
  payment,
}) {
  const [customApp, setCustomApp] = useState('ZOMATO');
  const [customCode, setCustomCode] = useState('');
  const [customDiscount, setCustomDiscount] = useState('');
  const [appliedCustom, setAppliedCustom] = useState(null);

  const [cartResult, setCartResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [copiedNotice, setCopiedNotice] = useState(null);

  useEffect(() => {
    if (!copiedNotice) return;
    const t = setTimeout(() => setCopiedNotice(null), 3000);
    return () => clearTimeout(t);
  }, [copiedNotice]);

  useEffect(() => {
    if (!isOpen || cartItems.length === 0) {
      setCartResult(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError('');

    compareCart({
      items: cartItems,
      zone: selectedZone,
      zomatoGold,
      swiggyOne,
      payment,
      customCoupon: appliedCustom,
    })
      .then((data) => {
        if (!cancelled) setCartResult(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isOpen, cartItems, selectedZone, zomatoGold, swiggyOne, payment, appliedCustom]);

  if (!isOpen) return null;

  const handleApplyCustom = (e) => {
    e.preventDefault();
    if (!customCode.trim() || Number(customDiscount) <= 0) {
      setAppliedCustom(null);
      return;
    }
    setAppliedCustom({
      app_name: customApp,
      code: customCode.trim().toUpperCase(),
      flat_discount: Number(customDiscount),
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-zinc-950/40 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-lg flex-col border-l border-stone-200 bg-[#FAF9F6] shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-stone-200 bg-white px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
              <ShoppingBag className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-zinc-900">Cart Bill Comparator</h2>
              <p className="text-xs text-zinc-500">Combine items to unlock bigger coupons</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-stone-100 hover:text-zinc-700 cursor-pointer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-5">
          {cartItems.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
              <ShoppingBag className="mx-auto h-8 w-8 text-stone-300" />
              <p className="mt-3 text-sm font-bold text-zinc-800">Your NetBite cart is empty</p>
              <p className="mt-1 text-xs text-zinc-500">
                Add items from the dashboard to compare full multi-item checkout bills.
              </p>
            </div>
          ) : (
            <>
              {/* Cart Items */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-500">
                    Your Items ({cartItems.reduce((s, i) => s + i.quantity, 0)})
                  </h3>
                  <button
                    type="button"
                    onClick={onClearCart}
                    className="text-xs font-semibold text-rose-600 hover:text-rose-700 cursor-pointer"
                  >
                    Clear all
                  </button>
                </div>

                {cartItems.map((item) => (
                  <div
                    key={item.dish_id}
                    className="flex items-center justify-between rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 shadow-2xs"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      {item.image_url && (
                        <img
                          src={item.image_url}
                          alt={item.dish_name}
                          className="h-10 w-10 shrink-0 rounded-lg object-cover border border-stone-200 bg-stone-100"
                        />
                      )}
                      <div className="min-w-0">
                        <p className="truncate text-sm font-bold text-zinc-900">{item.dish_name}</p>
                        <p className="truncate text-xs text-zinc-500">{item.restaurant_name}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <div className="flex items-center rounded-lg border border-stone-200 bg-stone-50">
                        <button
                          type="button"
                          onClick={() => onUpdateQty(item.dish_id, item.quantity - 1)}
                          className="p-1.5 text-zinc-600 hover:text-zinc-900 cursor-pointer"
                        >
                          <Minus className="h-3.5 w-3.5" />
                        </button>
                        <span className="px-2 text-xs font-bold text-zinc-900 tabular-nums">
                          {item.quantity}
                        </span>
                        <button
                          type="button"
                          onClick={() => onUpdateQty(item.dish_id, item.quantity + 1)}
                          className="p-1.5 text-zinc-600 hover:text-zinc-900 cursor-pointer"
                        >
                          <Plus className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <button
                        type="button"
                        onClick={() => onRemoveItem(item.dish_id)}
                        className="p-1.5 text-zinc-400 hover:text-rose-600 cursor-pointer"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              {/* Personal One-Time Coupon */}
              <form
                onSubmit={handleApplyCustom}
                className="rounded-xl border border-stone-200 bg-white p-4 space-y-3"
              >
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold uppercase tracking-wider text-zinc-600">
                    Test a Personal Coupon
                  </label>
                  {appliedCustom && (
                    <button
                      type="button"
                      onClick={() => {
                        setAppliedCustom(null);
                        setCustomCode('');
                        setCustomDiscount('');
                      }}
                      className="text-xs font-semibold text-zinc-500 hover:text-zinc-900 cursor-pointer"
                    >
                      Remove
                    </button>
                  )}
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  <select
                    value={customApp}
                    onChange={(e) => setCustomApp(e.target.value)}
                    className="rounded-lg border border-stone-200 bg-stone-50 px-2.5 py-2 text-xs font-semibold text-zinc-800"
                  >
                    <option value="ZOMATO">Zomato</option>
                    <option value="SWIGGY">Swiggy</option>
                    <option value="MAGICPIN">Magicpin</option>
                    <option value="EATSURE">EatSure</option>
                  </select>
                  <input
                    type="number"
                    min="1"
                    value={customDiscount}
                    onChange={(e) => setCustomDiscount(e.target.value)}
                    placeholder="Flat ₹ off"
                    className="rounded-lg border border-stone-200 bg-stone-50 px-2.5 py-2 text-xs text-zinc-900 placeholder:text-zinc-400"
                  />
                  <input
                    type="text"
                    value={customCode}
                    onChange={(e) => setCustomCode(e.target.value)}
                    placeholder="Code (e.g. VIP200)"
                    className="col-span-2 sm:col-span-1 rounded-lg border border-stone-200 bg-stone-50 px-2.5 py-2 text-xs text-zinc-900 placeholder:text-zinc-400"
                  />
                </div>
                <button
                  type="submit"
                  className="w-full rounded-lg bg-zinc-900 py-2 text-xs font-bold text-white hover:bg-emerald-600 transition cursor-pointer"
                >
                  Recalculate with Personal Coupon
                </button>
              </form>

              {/* Results */}
              {loading && (
                <p className="text-center text-xs font-medium text-zinc-500">
                  Calculating best cart checkout...
                </p>
              )}
              {error && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs font-medium text-rose-700">
                  {error}
                </div>
              )}

              {cartResult && (
                <div className="space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-500">
                    Ranked Cart Totals
                  </h3>
                  {cartResult.apps.map((app) => (
                    <div
                      key={app.app_name}
                      className={cn(
                        'rounded-xl border p-4 space-y-2.5 bg-white',
                        app.is_best_deal
                          ? 'border-emerald-500 ring-2 ring-emerald-500/15 shadow-sm'
                          : 'border-stone-200'
                      )}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-extrabold text-zinc-900">
                            {app.app_label}
                          </span>
                          {app.is_best_deal && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[10px] font-bold uppercase text-white">
                              <Sparkles className="h-3 w-3" />
                              Winner
                            </span>
                          )}
                        </div>
                        <div className="text-right tabular-nums">
                          <p
                            className={cn(
                              'text-lg font-extrabold',
                              app.is_best_deal ? 'text-emerald-700' : 'text-zinc-900'
                            )}
                          >
                            {formatCurrency(app.final_price)}
                          </p>
                          {app.savings_vs_highest > 0 && (
                            <p className="text-[11px] font-semibold text-emerald-700">
                              Saves {formatCurrency(app.savings_vs_highest)}
                            </p>
                          )}
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-zinc-500 border-t border-dashed border-stone-200 pt-2 tabular-nums">
                        <span>Base: {formatCurrency(app.item_base_price)}</span>
                        <span className="text-right">Pkg: {formatCurrency(app.packaging_charge)}</span>
                        <span>
                          Delivery:{' '}
                          {app.effective_delivery_fee === 0 && app.original_delivery_fee > 0
                            ? 'FREE'
                            : formatCurrency(app.effective_delivery_fee)}
                        </span>
                        <span className="text-right">Platform: {formatCurrency(app.platform_fee)}</span>
                        <span>GST: {formatCurrency(app.gst_total)}</span>
                        <span className="text-right font-semibold text-emerald-700">
                          {app.applied_coupon ? (
                            <span className="inline-flex items-center gap-1">
                              <Tag className="h-3 w-3" />
                              {app.applied_coupon.code} (-{formatCurrency(app.applied_coupon.discount_amount)})
                            </span>
                          ) : (
                            <span className="font-normal text-zinc-400">No coupon</span>
                          )}
                        </span>
                      </div>

                      {app.next_best_coupon && (
                        <p className="rounded-lg bg-amber-50 px-2.5 py-1.5 text-[11px] font-medium text-amber-800 border border-amber-200/60">
                          {app.next_best_coupon.message}
                        </p>
                      )}

                      {app.action_url && (
                        <div className="pt-1 space-y-1">
                          <a
                            href={app.action_url}
                            target="_blank"
                            rel="noreferrer"
                            onClick={() => {
                              if (app.link_precision === 'city_portal' && app.copy_query) {
                                try {
                                  navigator.clipboard?.writeText(app.copy_query);
                                } catch {
                                  // ignore
                                }
                                setCopiedNotice({
                                  appName: app.app_name,
                                  message: `Copied "${app.copy_query}" — paste it in ${app.app_label} search`,
                                });
                              }
                            }}
                            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-stone-200 bg-stone-50 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-900 hover:text-white transition"
                          >
                            {app.link_precision === 'city_portal' && <Copy className="h-3 w-3" />}
                            Open on {app.app_label}
                            <ArrowUpRight className="h-3.5 w-3.5" />
                          </a>
                          {copiedNotice?.appName === app.app_name && (
                            <p className="rounded-md bg-emerald-50 px-2 py-1 text-[11px] font-semibold text-emerald-800 border border-emerald-200">
                              {copiedNotice.message}
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  ))}

                  {cartResult.unavailable_apps?.length > 0 && (
                    <div className="rounded-xl border border-stone-200 bg-stone-100/80 p-3 text-xs text-zinc-600">
                      Unavailable for full cart:{' '}
                      {cartResult.unavailable_apps
                        .map((u) => `${u.app_label} (missing ${u.missing_dishes.join(', ')})`)
                        .join(' · ')}
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
