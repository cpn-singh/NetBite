import { Search, ShoppingBag, MapPin, CreditCard, Crown } from 'lucide-react';
import { cn } from '../utils/cn';

export function TopBar({
  query,
  onQueryChange,
  locality,
  localities,
  onLocalityChange,
  zomatoGold,
  onToggleZomatoGold,
  swiggyOne,
  onToggleSwiggyOne,
  payment,
  onPaymentChange,
  cartCount,
  onOpenCart,
}) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur-md">
      <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          {/* Brand */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-400 to-teal-600 text-slate-950 font-black text-lg shadow-lg shadow-emerald-500/20">
                NB
              </div>
              <div>
                <h1 className="text-xl font-bold tracking-tight text-white">NetBite</h1>
                <p className="text-xs text-slate-400">Know the real bill before you bite</p>
              </div>
            </div>

            <button
              type="button"
              onClick={onOpenCart}
              className="relative inline-flex lg:hidden items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-sm font-semibold text-white hover:border-emerald-500/60 transition"
            >
              <ShoppingBag className="h-4 w-4 text-emerald-400" />
              <span>Cart</span>
              {cartCount > 0 && (
                <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-emerald-500 px-1.5 text-xs font-bold text-slate-950">
                  {cartCount}
                </span>
              )}
            </button>
          </div>

          {/* Search & Locality */}
          <div className="flex flex-1 flex-col gap-2.5 sm:flex-row lg:max-w-xl">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={query}
                onChange={(e) => onQueryChange(e.target.value)}
                placeholder="Search item or chain (e.g. McSpicy, Starbucks, Pizza)..."
                className="w-full rounded-xl border border-slate-800 bg-slate-900/90 py-2.5 pl-10 pr-4 text-sm text-white placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <div className="relative sm:w-52">
              <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <select
                value={locality}
                onChange={(e) => onLocalityChange(e.target.value)}
                className="w-full appearance-none rounded-xl border border-slate-800 bg-slate-900/90 py-2.5 pl-9 pr-8 text-sm text-white focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
              >
                <option value="All">All Localities</option>
                {localities.map((loc) => (
                  <option key={loc} value={loc}>
                    {loc}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Memberships, Payment & Cart */}
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={onToggleZomatoGold}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition cursor-pointer',
                zomatoGold
                  ? 'border-amber-500/60 bg-amber-500/15 text-amber-300 shadow-sm shadow-amber-500/10'
                  : 'border-slate-800 bg-slate-900 text-slate-400 hover:border-slate-700 hover:text-slate-200'
              )}
            >
              <Crown className="h-3.5 w-3.5" />
              Zomato Gold
            </button>

            <button
              type="button"
              onClick={onToggleSwiggyOne}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition cursor-pointer',
                swiggyOne
                  ? 'border-orange-500/60 bg-orange-500/15 text-orange-300 shadow-sm shadow-orange-500/10'
                  : 'border-slate-800 bg-slate-900 text-slate-400 hover:border-slate-700 hover:text-slate-200'
              )}
            >
              <Crown className="h-3.5 w-3.5" />
              Swiggy One
            </button>

            <div className="relative">
              <CreditCard className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <select
                aria-label="Payment Method"
                value={payment}
                onChange={(e) => onPaymentChange(e.target.value)}
                className="rounded-xl border border-slate-800 bg-slate-900 py-2 pl-8 pr-6 text-xs font-semibold text-slate-200 focus:border-emerald-500 focus:outline-none"
              >
                <option value="ANY">Any Payment</option>
                <option value="UPI">UPI</option>
                <option value="HDFC">HDFC Card</option>
              </select>
            </div>

            <button
              type="button"
              onClick={onOpenCart}
              className="hidden lg:inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-sm font-semibold text-white hover:border-emerald-500/60 transition cursor-pointer"
            >
              <ShoppingBag className="h-4 w-4 text-emerald-400" />
              <span>Cart</span>
              {cartCount > 0 && (
                <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-emerald-500 px-1.5 text-xs font-bold text-slate-950">
                  {cartCount}
                </span>
              )}
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
