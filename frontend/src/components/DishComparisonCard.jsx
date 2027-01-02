import { useEffect, useState } from 'react';
import { Plus, Sparkles, Tag, Clock, AlertCircle, CheckCircle2, ArrowUpRight, UtensilsCrossed, Copy } from 'lucide-react';
import { cn } from '../utils/cn';

const PRECISION_BADGE = {
  dish_search: {
    label: 'Direct Search',
    cls: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  },
  outlet_direct: {
    label: 'Direct Outlet · Scroll to Dish',
    cls: 'bg-sky-50 text-sky-700 border-sky-200',
  },
  city_portal: {
    label: 'Portal + Copy Dish',
    cls: 'bg-amber-50 text-amber-800 border-amber-200',
  },
};

const APP_THEME = {
  ZOMATO: {
    pill: 'bg-rose-50 text-rose-700 border-rose-200',
    dot: 'bg-rose-500',
  },
  SWIGGY: {
    pill: 'bg-orange-50 text-orange-700 border-orange-200',
    dot: 'bg-orange-500',
  },
  MAGICPIN: {
    pill: 'bg-violet-50 text-violet-700 border-violet-200',
    dot: 'bg-violet-600',
  },
  EATSURE: {
    pill: 'bg-sky-50 text-sky-700 border-sky-200',
    dot: 'bg-sky-500',
  },
};

function formatCurrency(val) {
  const num = Number(val || 0);
  return `₹${num.toFixed(2).replace(/\.00$/, '')}`;
}

function formatRelativeTime(isoString) {
  if (!isoString) return 'recently';
  const diffMs = Date.now() - new Date(isoString).getTime();
  const mins = Math.max(1, Math.round(diffMs / 60000));
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  return `${hrs}h ago`;
}

export function DishComparisonCard({ dish, onAddToCart }) {
  const [imgError, setImgError] = useState(false);
  const [copiedNotice, setCopiedNotice] = useState(null);
  const winnerApp = dish.apps[0];

  useEffect(() => {
    if (!copiedNotice) return;
    const t = setTimeout(() => setCopiedNotice(null), 3000);
    return () => clearTimeout(t);
  }, [copiedNotice]);

  const handleOpenApp = (app) => {
    if (app.link_precision === 'city_portal' && app.copy_query) {
      try {
        navigator.clipboard?.writeText(app.copy_query);
      } catch {
        // Clipboard may be unavailable in non-secure contexts
      }
      setCopiedNotice({
        appName: app.app_name,
        message: `Copied "${app.copy_query}" — paste it in ${app.app_label} search`,
      });
    }
  };

  return (
    <section className="overflow-hidden rounded-2xl border border-stone-200/90 bg-white shadow-xs transition hover:shadow-md hover:border-stone-300/80">
      {/* Dish Header */}
      <div className="flex flex-col gap-3 border-b border-stone-100 px-4 py-3.5 sm:px-5 sm:py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3.5">
          {dish.image_url && !imgError ? (
            <img
              src={dish.image_url}
              alt={dish.dish_name}
              loading="lazy"
              onError={() => setImgError(true)}
              className="h-16 w-16 sm:h-20 sm:w-20 shrink-0 rounded-xl object-cover border border-stone-200 bg-stone-100 shadow-2xs"
            />
          ) : (
            <div className="flex h-16 w-16 sm:h-20 sm:w-20 shrink-0 items-center justify-center rounded-xl border border-stone-200 bg-stone-100 text-stone-400">
              <UtensilsCrossed className="h-6 w-6" />
            </div>
          )}

          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              {/* Authentic Veg / Non-Veg Mark */}
              <span
                title={dish.is_veg ? 'Veg' : 'Non-Veg'}
                className={cn(
                  'inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-[4px] border-[1.5px]',
                  dish.is_veg ? 'border-emerald-600' : 'border-rose-600'
                )}
              >
                <span
                  className={cn(
                    'h-2 w-2 rounded-full',
                    dish.is_veg ? 'bg-emerald-600' : 'bg-rose-600'
                  )}
                />
              </span>
              <h2 className="text-base sm:text-lg font-extrabold tracking-tight text-zinc-900">
                {dish.dish_name}
              </h2>
              <span className="rounded-full bg-stone-100 px-2.5 py-0.5 text-[11px] font-semibold text-zinc-600">
                {dish.category}
              </span>
            </div>
            <p className="mt-0.5 text-sm text-zinc-500">
              <span className="font-semibold text-zinc-700">{dish.restaurant.name}</span>
              {' · '}
              {dish.restaurant.locality}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 sm:justify-end">
          {dish.max_savings > 0 && winnerApp && (
            <div className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-800 ring-1 ring-emerald-600/20">
              <Sparkles className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
              Save {formatCurrency(dish.max_savings)} on {winnerApp.app_label}
            </div>
          )}
          <button
            type="button"
            onClick={() => onAddToCart(dish)}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-emerald-600 transition cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            Add to Cart
          </button>
        </div>
      </div>

      {/* Responsive App Comparison Cards Grid (keeps Zomato, Swiggy & Magicpin side-by-side) */}
      <div
        className={cn(
          'grid grid-cols-1 gap-3 p-3 sm:p-4 bg-stone-50/40',
          dish.apps.length >= 4
            ? 'sm:grid-cols-2 xl:grid-cols-4'
            : dish.apps.length === 3
              ? 'sm:grid-cols-2 lg:grid-cols-3'
              : dish.apps.length === 2
                ? 'sm:grid-cols-2'
                : 'grid-cols-1'
        )}
      >
        {dish.apps.map((app) => {
          const theme = APP_THEME[app.app_name] || {
            pill: 'bg-stone-100 text-zinc-700 border-stone-200',
            dot: 'bg-zinc-500',
          };

          return (
            <div
              key={app.app_name}
              className={cn(
                'relative flex flex-col justify-between rounded-xl border p-4 transition',
                app.is_best_deal
                  ? 'border-emerald-500 bg-white ring-2 ring-emerald-500/15 shadow-sm'
                  : 'border-stone-200/90 bg-white hover:border-stone-300'
              )}
            >
              {/* Top: App Pill + Best Deal + Freshness */}
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={cn(
                      'inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-bold',
                      theme.pill
                    )}
                  >
                    <span className={cn('h-1.5 w-1.5 rounded-full', theme.dot)} />
                    {app.app_label}
                  </span>

                  {app.is_best_deal ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[10px] font-extrabold uppercase tracking-wide text-white">
                      Best Deal
                    </span>
                  ) : (
                    app.savings_vs_highest > 0 && (
                      <span className="text-[11px] font-semibold text-emerald-700">
                        -{formatCurrency(app.savings_vs_highest)}
                      </span>
                    )
                  )}
                </div>

                {/* Hero Final Price */}
                <div className="mt-3 flex items-baseline justify-between">
                  <div>
                    <p className="text-[11px] font-medium uppercase tracking-wider text-zinc-400">
                      Final Checkout
                    </p>
                    <p
                      className={cn(
                        'text-2xl font-extrabold tracking-tight tabular-nums',
                        app.is_best_deal ? 'text-emerald-700' : 'text-zinc-900'
                      )}
                    >
                      {formatCurrency(app.final_price)}
                    </p>
                  </div>

                  <div className="text-right">
                    {app.is_estimated ? (
                      <span className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold text-amber-700">
                        <AlertCircle className="h-3 w-3" />
                        Est.
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-700">
                        <CheckCircle2 className="h-3 w-3" />
                        Synced
                      </span>
                    )}
                    <p className="mt-0.5 flex items-center justify-end gap-0.5 text-[11px] text-zinc-400">
                      <Clock className="h-3 w-3" />
                      {formatRelativeTime(app.last_synced)}
                    </p>
                  </div>
                </div>

                {/* Coupon & Upsell Nudge */}
                <div className="mt-3 space-y-1.5">
                  {app.applied_coupon ? (
                    <div className="flex items-center justify-between rounded-lg bg-emerald-50/90 px-2.5 py-1.5 text-xs border border-emerald-200/70">
                      <span className="inline-flex items-center gap-1 font-bold text-emerald-800">
                        <Tag className="h-3 w-3 text-emerald-600" />
                        {app.applied_coupon.code}
                      </span>
                      <span className="font-bold text-emerald-700 tabular-nums">
                        -{formatCurrency(app.applied_coupon.discount_amount)}
                      </span>
                    </div>
                  ) : (
                    <div className="rounded-lg bg-stone-50 px-2.5 py-1.5 text-xs text-zinc-400 border border-stone-100">
                      No eligible coupon
                    </div>
                  )}

                  {app.next_best_coupon && (
                    <p className="rounded-lg bg-amber-50/80 px-2.5 py-1.5 text-[11px] font-medium text-amber-800 border border-amber-200/60">
                      {app.next_best_coupon.message}
                    </p>
                  )}
                </div>
              </div>

              {/* Compact Receipt Breakdown */}
              <div className="mt-3.5 border-t border-dashed border-stone-200 pt-3">
                <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs text-zinc-500 tabular-nums">
                  <span>Item Base</span>
                  <span className="text-right font-medium text-zinc-800">
                    {formatCurrency(app.item_base_price)}
                  </span>

                  <span>Packaging</span>
                  <span className="text-right text-zinc-700">
                    {formatCurrency(app.packaging_charge)}
                  </span>

                  <span>Delivery</span>
                  <span className="text-right">
                    {app.effective_delivery_fee === 0 && app.original_delivery_fee > 0 ? (
                      <span className="inline-flex items-center gap-1">
                        <span className="line-through text-zinc-400">
                          {formatCurrency(app.original_delivery_fee)}
                        </span>
                        <span className="font-bold text-emerald-600">FREE</span>
                      </span>
                    ) : (
                      <span className="text-zinc-700">{formatCurrency(app.effective_delivery_fee)}</span>
                    )}
                  </span>

                  <span>Platform Fee</span>
                  <span className="text-right text-zinc-700">
                    {formatCurrency(app.platform_fee)}
                  </span>

                  <span title={`Food GST: ${formatCurrency(app.food_gst)} | Service GST: ${formatCurrency(app.service_gst)}`}>
                    GST (5% + 18%)
                  </span>
                  <span className="text-right text-zinc-700">
                    {formatCurrency(app.gst_total)}
                  </span>
                </div>

                {(app.action_url || app.deep_link) && (
                  <div className="mt-3 space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={cn(
                          'inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px] font-bold',
                          (PRECISION_BADGE[app.link_precision] || PRECISION_BADGE.city_portal).cls
                        )}
                      >
                        {app.link_precision === 'city_portal' && <Copy className="h-2.5 w-2.5" />}
                        {(PRECISION_BADGE[app.link_precision] || PRECISION_BADGE.city_portal).label}
                      </span>
                    </div>
                    <a
                      href={app.action_url || app.deep_link}
                      target="_blank"
                      rel="noreferrer"
                      onClick={() => handleOpenApp(app)}
                      className="inline-flex w-full items-center justify-center gap-1 rounded-lg border border-stone-200 bg-stone-50 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-900 hover:text-white hover:border-zinc-900 transition"
                    >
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
            </div>
          );
        })}
      </div>
    </section>
  );
}
