import { Search, ShoppingBag, MapPin, CreditCard, Crown, X, Leaf, Sparkles } from 'lucide-react';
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
  vegOnly,
  onToggleVegOnly,
  payment,
  onPaymentChange,
  categories,
  selectedCategory,
  onSelectCategory,
  cartCount,
  onOpenCart,
  onOpenAISync,
}) {
  return (
    <header className="sticky top-0 z-30 border-b border-stone-200/90 bg-white/90 backdrop-blur-md">
      <div className="mx-auto max-w-7xl px-4 py-3.5 sm:px-6 lg:px-8">
        {/* Top Row: Brand + Search + Cart */}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Brand */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-900 text-white font-extrabold text-base shadow-sm">
                <span className="text-emerald-400">N</span>B
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="text-lg font-extrabold tracking-tight text-zinc-900">NetBite</h1>
                  <span className="hidden sm:inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 ring-1 ring-emerald-600/15">
                    True Checkout
                  </span>
                </div>
                <p className="text-xs text-zinc-500">Know the real bill before you bite</p>
              </div>
            </div>

            <div className="flex items-center gap-2 lg:hidden">
              <button
                type="button"
                onClick={onOpenAISync}
                className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-800 hover:bg-emerald-100 transition cursor-pointer"
              >
                <Sparkles className="h-3.5 w-3.5 text-emerald-600" />
                AI Sync
              </button>
              <button
                type="button"
                onClick={onOpenCart}
                className="relative inline-flex items-center gap-2 rounded-xl border border-stone-200 bg-white px-3.5 py-2 text-sm font-semibold text-zinc-900 shadow-xs hover:border-zinc-300 transition cursor-pointer"
              >
                <ShoppingBag className="h-4 w-4 text-emerald-600" />
                <span>Cart</span>
                {cartCount > 0 && (
                  <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-emerald-600 px-1.5 text-xs font-bold text-white">
                    {cartCount}
                  </span>
                )}
              </button>
            </div>
          </div>

          {/* Search & Locality */}
          <div className="flex flex-1 flex-col gap-2 sm:flex-row lg:max-w-xl">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
              <input
                type="text"
                value={query}
                onChange={(e) => onQueryChange(e.target.value)}
                placeholder="Search McSpicy, Starbucks, Domino's, Subway..."
                className="w-full rounded-xl border border-stone-200 bg-stone-50/80 py-2.5 pl-10 pr-9 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-emerald-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-emerald-600/15 transition"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => onQueryChange('')}
                  aria-label="Clear search"
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-zinc-400 hover:bg-stone-200/70 hover:text-zinc-700 cursor-pointer"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>

            <div className="relative sm:w-52">
              <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
              <select
                value={locality}
                onChange={(e) => onLocalityChange(e.target.value)}
                className="w-full appearance-none rounded-xl border border-stone-200 bg-stone-50/80 py-2.5 pl-9 pr-8 text-sm font-medium text-zinc-800 focus:border-emerald-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-emerald-600/15 transition cursor-pointer"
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
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onToggleZomatoGold}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition cursor-pointer',
                zomatoGold
                  ? 'border-amber-400 bg-amber-50 text-amber-900 shadow-xs'
                  : 'border-stone-200 bg-white text-zinc-600 hover:border-stone-300 hover:text-zinc-900'
              )}
            >
              <Crown className={cn('h-3.5 w-3.5', zomatoGold ? 'text-amber-600' : 'text-zinc-400')} />
              Zomato Gold
            </button>

            <button
              type="button"
              onClick={onToggleSwiggyOne}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition cursor-pointer',
                swiggyOne
                  ? 'border-orange-400 bg-orange-50 text-orange-900 shadow-xs'
                  : 'border-stone-200 bg-white text-zinc-600 hover:border-stone-300 hover:text-zinc-900'
              )}
            >
              <Crown className={cn('h-3.5 w-3.5', swiggyOne ? 'text-orange-600' : 'text-zinc-400')} />
              Swiggy One
            </button>

            <div className="relative">
              <CreditCard className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
              <select
                aria-label="Payment Method"
                value={payment}
                onChange={(e) => onPaymentChange(e.target.value)}
                className="rounded-xl border border-stone-200 bg-white py-2 pl-8 pr-6 text-xs font-semibold text-zinc-700 focus:border-emerald-600 focus:outline-none cursor-pointer"
              >
                <option value="ANY">Any Payment</option>
                <option value="UPI">UPI</option>
                <option value="HDFC">HDFC Card</option>
              </select>
            </div>

            <button
              type="button"
              onClick={onOpenAISync}
              className="hidden lg:inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-800 hover:bg-emerald-100 transition cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5 text-emerald-600" />
              AI Sync
            </button>

            <button
              type="button"
              onClick={onOpenCart}
              className="hidden lg:inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-zinc-800 transition cursor-pointer"
            >
              <ShoppingBag className="h-4 w-4 text-emerald-400" />
              <span>Cart</span>
              {cartCount > 0 && (
                <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-emerald-500 px-1.5 text-[11px] font-bold text-zinc-950">
                  {cartCount}
                </span>
              )}
            </button>
          </div>
        </div>

        {/* Bottom Row: Category Pills + Veg Only */}
        <div className="mt-3 flex items-center gap-2 border-t border-stone-100 pt-2.5">
          <div className="no-scrollbar flex flex-1 items-center gap-1.5 overflow-x-auto pr-1">
            {['All', ...categories].map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => onSelectCategory(cat)}
                className={cn(
                  'whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold transition cursor-pointer',
                  selectedCategory === cat
                    ? 'bg-zinc-900 text-white'
                    : 'bg-stone-100 text-zinc-600 hover:bg-stone-200/80 hover:text-zinc-900'
                )}
              >
                {cat}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={onToggleVegOnly}
            className={cn(
              'shrink-0 inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition cursor-pointer',
              vegOnly
                ? 'border-emerald-600 bg-emerald-50 text-emerald-800'
                : 'border-stone-200 bg-white text-zinc-600 hover:border-stone-300'
            )}
          >
            <Leaf className={cn('h-3.5 w-3.5', vegOnly ? 'text-emerald-600' : 'text-zinc-400')} />
            <span>Pure Veg</span>
          </button>
        </div>
      </div>
    </header>
  );
}
