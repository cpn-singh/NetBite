import { useEffect, useState } from 'react';
import { X, Minus, Plus, Trash2, Tag, Sparkles, ShoppingBag } from 'lucide-react';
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
  }, [isOpen, cartItems, zomatoGold, swiggyOne, payment, appliedCustom]);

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
    <div className="fixed inset-0 z-50 flex justify-end bg-black/65 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-lg flex-col border-l border-slate-800 bg-slate-950 shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <ShoppingBag className="h-5 w-5 text-emerald-400" />
            <h2 className="text-lg font-bold text-white">Multi-Item Cart Comparator</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white cursor-pointer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-6">
          {cartItems.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-800 p-8 text-center">
              <p className="text-sm font-medium text-slate-300">Your NetBite cart is empty.</p>
              <p className="mt-1 text-xs text-slate-500">
                Add dishes from the dashboard to unlock higher-value cart coupons and compare total bills.
              </p>
            </div>
          ) : (
            <>
              {/* Cart Items */}
              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    Items ({cartItems.reduce((s, i) => s + i.quantity, 0)})
                  </h3>
                  <button
                    type="button"
                    onClick={onClearCart}
                    className="text-xs text-rose-400 hover:text-rose-300 cursor-pointer"
                  >
                    Clear all
                  </button>
                </div>

                {cartItems.map((item) => (
                  <div
                    key={item.dish_id}
                    className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-900/70 px-3.5 py-2.5"
                  >
                    <div>
                      <p className="text-sm font-semibold text-white">{item.dish_name}</p>
                      <p className="text-xs text-slate-400">{item.restaurant_name}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <div className="flex items-center rounded-lg border border-slate-700 bg-slate-950">
                        <button
                          type="button"
                          onClick={() => onUpdateQty(item.dish_id, item.quantity - 1)}
                          className="p-1.5 text-slate-300 hover:text-white cursor-pointer"
                        >
                          <Minus className="h-3.5 w-3.5" />
                        </button>
                        <span className="px-2 text-xs font-bold text-white">{item.quantity}</span>
                        <button
                          type="button"
                          onClick={() => onUpdateQty(item.dish_id, item.quantity + 1)}
                          className="p-1.5 text-slate-300 hover:text-white cursor-pointer"
                        >
                          <Plus className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <button
                        type="button"
                        onClick={() => onRemoveItem(item.dish_id)}
                        className="p-1.5 text-slate-500 hover:text-rose-400 cursor-pointer"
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
                className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 space-y-3"
              >
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold uppercase tracking-wider text-slate-300">
                    Personal / One-Time Coupon
                  </label>
                  {appliedCustom && (
                    <button
                      type="button"
                      onClick={() => {
                        setAppliedCustom(null);
                        setCustomCode('');
                        setCustomDiscount('');
                      }}
                      className="text-xs text-slate-400 hover:text-white cursor-pointer"
                    >
                      Remove
                    </button>
                  )}
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <select
                    value={customApp}
                    onChange={(e) => setCustomApp(e.target.value)}
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-white"
                  >
                    <option value="ZOMATO">Zomato</option>
                    <option value="SWIGGY">Swiggy</option>
                    <option value="MAGICPIN">Magicpin</option>
                    <option value="EATSURE">EatSure</option>
                  </select>
                  <input
                    type="text"
                    value={customCode}
                    onChange={(e) => setCustomCode(e.target.value)}
                    placeholder="Code (e.g. VIP150)"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-white placeholder:text-slate-500"
                  />
                  <input
                    type="number"
                    min="1"
                    value={customDiscount}
                    onChange={(e) => setCustomDiscount(e.target.value)}
                    placeholder="Flat ₹ off"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-white placeholder:text-slate-500"
                  />
                </div>
                <button
                  type="submit"
                  className="w-full rounded-lg bg-slate-800 py-2 text-xs font-bold text-emerald-300 hover:bg-slate-700 transition cursor-pointer"
                >
                  Recalculate with Personal Coupon
                </button>
              </form>

              {/* Results */}
              {loading && (
                <p className="text-center text-xs text-slate-400">Calculating best cart checkout...</p>
              )}
              {error && (
                <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
                  {error}
                </div>
              )}

              {cartResult && (
                <div className="space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    Cart Checkout Comparison
                  </h3>
                  {cartResult.apps.map((app) => (
                    <div
                      key={app.app_name}
                      className={cn(
                        'rounded-xl border p-4 space-y-2',
                        app.is_best_deal
                          ? 'border-emerald-500/50 bg-emerald-500/[0.08]'
                          : 'border-slate-800 bg-slate-900/60'
                      )}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-bold text-white">{app.app_label}</span>
                          {app.is_best_deal && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500 px-2 py-0.5 text-[11px] font-bold text-slate-950">
                              <Sparkles className="h-3 w-3" />
                              Winner
                            </span>
                          )}
                        </div>
                        <div className="text-right">
                          <p className={cn('text-lg font-extrabold', app.is_best_deal ? 'text-emerald-400' : 'text-white')}>
                            {formatCurrency(app.final_price)}
                          </p>
                          {app.savings_vs_highest > 0 && (
                            <p className="text-[11px] text-emerald-400">
                              Saves {formatCurrency(app.savings_vs_highest)}
                            </p>
                          )}
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-slate-400 border-t border-slate-800/80 pt-2">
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
                        <span className="text-right text-emerald-300">
                          {app.applied_coupon ? (
                            <span className="inline-flex items-center gap-1">
                              <Tag className="h-3 w-3" />
                              {app.applied_coupon.code} (-{formatCurrency(app.applied_coupon.discount_amount)})
                            </span>
                          ) : (
                            'No coupon'
                          )}
                        </span>
                      </div>

                      {app.next_best_coupon && (
                        <p className="text-[11px] font-medium text-amber-300">
                          {app.next_best_coupon.message}
                        </p>
                      )}
                    </div>
                  ))}

                  {cartResult.unavailable_apps?.length > 0 && (
                    <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-3 text-xs text-slate-400">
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
