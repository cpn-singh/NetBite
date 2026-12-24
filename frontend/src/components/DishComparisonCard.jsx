import { Plus, Sparkles, Tag, Clock, AlertCircle, CheckCircle2, ArrowUpRight } from 'lucide-react';
import { cn } from '../utils/cn';

const APP_BADGE_STYLES = {
  ZOMATO: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  SWIGGY: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  MAGICPIN: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
  EATSURE: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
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
  return (
    <section className="overflow-hidden rounded-2xl border border-slate-800/90 bg-slate-900/60 shadow-xl shadow-black/20">
      {/* Dish Header */}
      <div className="flex flex-col gap-3 border-b border-slate-800/80 bg-slate-900/90 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <span
              title={dish.is_veg ? 'Veg' : 'Non-Veg'}
              className={cn(
                'inline-flex h-4 w-4 items-center justify-center rounded-sm border',
                dish.is_veg ? 'border-emerald-500' : 'border-rose-500'
              )}
            >
              <span
                className={cn(
                  'h-2 w-2 rounded-full',
                  dish.is_veg ? 'bg-emerald-500' : 'bg-rose-500'
                )}
              />
            </span>
            <h2 className="text-lg font-bold text-white">{dish.dish_name}</h2>
            <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-xs font-medium text-slate-300">
              {dish.category}
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            {dish.restaurant.name} · <span className="text-slate-300">{dish.restaurant.locality}</span>
          </p>
        </div>

        <div className="flex items-center gap-3">
          {dish.max_savings > 0 && (
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-semibold text-emerald-300">
              Save up to {formatCurrency(dish.max_savings)}
            </div>
          )}
          <button
            type="button"
            onClick={() => onAddToCart(dish)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-2 text-xs font-bold text-slate-950 hover:bg-emerald-400 transition cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            Add to Cart
          </button>
        </div>
      </div>

      {/* Breakdown Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-800/70 text-xs uppercase tracking-wider text-slate-400">
              <th className="px-5 py-3 font-semibold">Platform</th>
              <th className="px-3 py-3 font-semibold text-right">Base</th>
              <th className="px-3 py-3 font-semibold text-right">Pkg</th>
              <th className="px-3 py-3 font-semibold text-right">Delivery</th>
              <th className="px-3 py-3 font-semibold text-right">Platform</th>
              <th className="px-3 py-3 font-semibold text-right">GST</th>
              <th className="px-4 py-3 font-semibold">Auto Coupon</th>
              <th className="px-5 py-3 font-semibold text-right">Final Total</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {dish.apps.map((app) => (
              <tr
                key={app.app_name}
                className={cn(
                  'transition',
                  app.is_best_deal
                    ? 'bg-emerald-500/[0.06] hover:bg-emerald-500/[0.09]'
                    : 'hover:bg-slate-800/40'
                )}
              >
                <td className="px-5 py-3.5">
                  <div className="flex flex-col gap-1">
                    <div className="flex items-center gap-2">
                      <span
                        className={cn(
                          'inline-flex items-center rounded-lg border px-2 py-0.5 text-xs font-bold',
                          APP_BADGE_STYLES[app.app_name] || 'bg-slate-800 text-slate-200 border-slate-700'
                        )}
                      >
                        {app.app_label}
                      </span>
                      {app.is_best_deal && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500 px-2 py-0.5 text-[11px] font-bold text-slate-950">
                          <Sparkles className="h-3 w-3" />
                          Best Deal
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2 text-[11px] text-slate-400">
                      {app.is_estimated ? (
                        <span className="inline-flex items-center gap-1 text-amber-400">
                          <AlertCircle className="h-3 w-3" />
                          Estimated
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-emerald-400">
                          <CheckCircle2 className="h-3 w-3" />
                          Synced
                        </span>
                      )}
                      <span className="inline-flex items-center gap-0.5">
                        <Clock className="h-3 w-3" />
                        {formatRelativeTime(app.last_synced)}
                      </span>
                    </div>
                  </div>
                </td>

                <td className="px-3 py-3.5 text-right font-medium text-slate-200">
                  {formatCurrency(app.item_base_price)}
                </td>
                <td className="px-3 py-3.5 text-right text-slate-300">
                  {formatCurrency(app.packaging_charge)}
                </td>
                <td className="px-3 py-3.5 text-right">
                  {app.effective_delivery_fee === 0 && app.original_delivery_fee > 0 ? (
                    <div className="flex flex-col items-end">
                      <span className="text-xs line-through text-slate-500">
                        {formatCurrency(app.original_delivery_fee)}
                      </span>
                      <span className="text-xs font-bold text-emerald-400">FREE</span>
                    </div>
                  ) : (
                    <span className="text-slate-300">{formatCurrency(app.effective_delivery_fee)}</span>
                  )}
                </td>
                <td className="px-3 py-3.5 text-right text-slate-300">
                  {formatCurrency(app.platform_fee)}
                </td>
                <td className="px-3 py-3.5 text-right text-slate-300" title={`Food GST: ${formatCurrency(app.food_gst)} | Service GST: ${formatCurrency(app.service_gst)}`}>
                  {formatCurrency(app.gst_total)}
                </td>

                <td className="px-4 py-3.5">
                  <div className="flex flex-col gap-1">
                    {app.applied_coupon ? (
                      <span className="inline-flex w-fit items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-xs font-semibold text-emerald-300">
                        <Tag className="h-3 w-3" />
                        {app.applied_coupon.code} (-{formatCurrency(app.applied_coupon.discount_amount)})
                      </span>
                    ) : (
                      <span className="text-xs text-slate-500">No eligible coupon</span>
                    )}
                    {app.next_best_coupon && (
                      <span className="text-[11px] font-medium text-amber-300/90">
                        {app.next_best_coupon.message}
                      </span>
                    )}
                  </div>
                </td>

                <td className="px-5 py-3.5 text-right">
                  <div className="flex flex-col items-end">
                    <span
                      className={cn(
                        'text-base font-extrabold',
                        app.is_best_deal ? 'text-emerald-400' : 'text-white'
                      )}
                    >
                      {formatCurrency(app.final_price)}
                    </span>
                    {app.savings_vs_highest > 0 && (
                      <span className="text-[11px] font-medium text-emerald-400/90">
                        Saves {formatCurrency(app.savings_vs_highest)}
                      </span>
                    )}
                    {app.deep_link && (
                      <a
                        href={app.deep_link}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-0.5 inline-flex items-center gap-0.5 text-[11px] text-slate-400 hover:text-emerald-300"
                      >
                        Order <ArrowUpRight className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
