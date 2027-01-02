import { useEffect, useRef, useState } from 'react';
import {
  Search,
  ShoppingBag,
  MapPin,
  CreditCard,
  Crown,
  X,
  Leaf,
  LocateFixed,
  ChevronDown,
  Loader2,
} from 'lucide-react';
import { cn } from '../utils/cn';

export function TopBar({
  query,
  onQueryChange,
  selectedZone,
  activeZone,
  customLocationLabel,
  zones,
  onZoneChange,
  onSelectCoords,
  onDetectGps,
  gpsLoading,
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
}) {
  const [locOpen, setLocOpen] = useState(false);
  const [locSearch, setLocSearch] = useState('');
  const [geoResults, setGeoResults] = useState([]);
  const [geoSearching, setGeoSearching] = useState(false);
  const popoverRef = useRef(null);

  useEffect(() => {
    const handleOutside = (e) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target)) {
        setLocOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  useEffect(() => {
    const q = locSearch.trim();
    if (q.length < 3) {
      setGeoResults([]);
      return;
    }
    const timer = setTimeout(() => {
      setGeoSearching(true);
      fetch(
        `https://nominatim.openstreetmap.org/search?format=json&countrycodes=in&limit=4&q=${encodeURIComponent(q)}`
      )
        .then((r) => (r.ok ? r.json() : []))
        .then((items) => {
          setGeoResults(Array.isArray(items) ? items : []);
        })
        .catch(() => setGeoResults([]))
        .finally(() => setGeoSearching(false));
    }, 300);
    return () => clearTimeout(timer);
  }, [locSearch]);

  const currentZoneObj = zones.find((z) => z.slug === selectedZone) || activeZone;
  const displayLocation =
    customLocationLabel ||
    (currentZoneObj ? `${currentZoneObj.name}, ${currentZoneObj.city}` : 'Select location');

  const filteredZones = zones.filter((z) => {
    const q = locSearch.trim().toLowerCase();
    if (!q) return true;
    return (
      z.name.toLowerCase().includes(q) ||
      z.city.toLowerCase().includes(q) ||
      z.pincode.toLowerCase().includes(q)
    );
  });

  return (
    <header className="sticky top-0 z-30 border-b border-stone-200/90 bg-white/95 backdrop-blur-md">
      <div className="mx-auto max-w-7xl px-4 py-3.5 sm:px-6 lg:px-8">
        {/* Top Row: Brand + Zomato-style Unified Location & Search Bar + Controls */}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Brand */}
          <div className="flex items-center justify-between shrink-0">
            <div className="flex items-center gap-2.5">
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

            <button
              type="button"
              onClick={onOpenCart}
              className="relative inline-flex lg:hidden items-center gap-2 rounded-xl border border-stone-200 bg-white px-3.5 py-2 text-sm font-semibold text-zinc-900 shadow-xs hover:border-zinc-300 transition cursor-pointer"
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

          {/* Zomato-style Unified Location + Search Pill */}
          <div ref={popoverRef} className="relative flex-1 lg:max-w-2xl">
            <div className="flex flex-col sm:flex-row sm:items-center rounded-xl border border-stone-200 bg-white shadow-xs focus-within:border-zinc-400 focus-within:shadow-sm transition">
              {/* Location Picker Trigger */}
              <button
                type="button"
                onClick={() => setLocOpen((o) => !o)}
                aria-label="Delivery Location"
                className="flex items-center justify-between gap-2 px-3.5 py-2.5 sm:w-60 shrink-0 text-left hover:bg-stone-50/80 rounded-t-xl sm:rounded-l-xl sm:rounded-tr-none transition cursor-pointer"
              >
                <span className="flex items-center gap-2 min-w-0">
                  <MapPin className="h-4 w-4 shrink-0 text-rose-500 fill-rose-500/15" />
                  <span className="truncate text-sm font-medium text-zinc-800">
                    {gpsLoading ? 'Detecting location...' : displayLocation}
                  </span>
                </span>
                <ChevronDown
                  className={cn(
                    'h-4 w-4 shrink-0 text-zinc-500 transition-transform',
                    locOpen && 'rotate-180'
                  )}
                />
              </button>

              {/* Divider */}
              <div className="hidden sm:block h-6 w-px bg-stone-200 shrink-0" />
              <div className="block sm:hidden h-px w-full bg-stone-100" />

              {/* Dish / Restaurant Search Input */}
              <div className="relative flex-1 flex items-center">
                <Search className="pointer-events-none absolute left-3.5 h-4 w-4 text-zinc-400" />
                <input
                  type="text"
                  value={query}
                  onChange={(e) => onQueryChange(e.target.value)}
                  placeholder="Search for restaurant, cuisine or a dish"
                  className="w-full rounded-b-xl sm:rounded-r-xl sm:rounded-bl-none bg-transparent py-2.5 pl-10 pr-9 text-sm text-zinc-900 placeholder:text-zinc-400 focus:outline-none"
                />
                {query && (
                  <button
                    type="button"
                    onClick={() => onQueryChange('')}
                    aria-label="Clear search"
                    className="absolute right-2.5 rounded-md p-1 text-zinc-400 hover:bg-stone-100 hover:text-zinc-700 cursor-pointer"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>

            {/* Location Popover Dropdown */}
            {locOpen && (
              <div className="absolute left-0 top-full z-40 mt-2 w-full sm:w-96 overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-xl">
                <div className="p-3 border-b border-stone-100 space-y-2.5">
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
                    <input
                      type="text"
                      autoFocus
                      value={locSearch}
                      onChange={(e) => setLocSearch(e.target.value)}
                      placeholder="Type area, street, or pincode (e.g. Maujpur, Shahdara)"
                      className="w-full rounded-xl border border-stone-200 bg-stone-50 py-2 pl-8 pr-3 text-xs text-zinc-900 placeholder:text-zinc-400 focus:border-rose-400 focus:bg-white focus:outline-none"
                    />
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      onDetectGps();
                      setLocOpen(false);
                    }}
                    disabled={gpsLoading}
                    className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-semibold text-rose-600 hover:bg-rose-50 transition cursor-pointer"
                  >
                    <LocateFixed className={cn('h-4 w-4 shrink-0', gpsLoading && 'animate-spin')} />
                    <div>
                      <p className="font-bold">Detect current location</p>
                      <p className="text-[11px] font-normal text-zinc-500">Using GPS & network</p>
                    </div>
                  </button>
                </div>

                <div className="max-h-80 overflow-y-auto divide-y divide-stone-100">
                  {geoSearching && (
                    <div className="flex items-center gap-2 px-4 py-2.5 text-xs text-zinc-500">
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-rose-500" />
                      Searching address...
                    </div>
                  )}

                  {geoResults.length > 0 && (
                    <div className="bg-stone-50/50">
                      <p className="px-4 pt-2 pb-1 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                        Address Matches
                      </p>
                      {geoResults.map((place) => (
                        <button
                          key={place.place_id}
                          type="button"
                          onClick={() => {
                            onSelectCoords(
                              Number(place.lat),
                              Number(place.lon),
                              place.display_name
                                .split(',')
                                .map((s) => s.trim())
                                .filter(Boolean)
                                .slice(0, 2)
                                .join(', ')
                            );
                            setLocOpen(false);
                            setLocSearch('');
                          }}
                          className="flex w-full items-start gap-2.5 px-4 py-2 text-left text-xs hover:bg-stone-100 transition cursor-pointer"
                        >
                          <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-500" />
                          <span className="line-clamp-2 text-zinc-700">{place.display_name}</span>
                        </button>
                      ))}
                    </div>
                  )}

                  <div>
                    <p className="px-4 pt-2 pb-1 text-[10px] font-bold uppercase tracking-wider text-zinc-400">
                      {zones.some((z) => z.distance_km != null)
                        ? `Nearest Outlets & Zones (${filteredZones.length})`
                        : `Delivery Zones (${filteredZones.length})`}
                    </p>
                    {filteredZones.map((z) => (
                      <button
                        key={z.slug}
                        type="button"
                        onClick={() => {
                          onZoneChange(z.slug);
                          setLocOpen(false);
                          setLocSearch('');
                        }}
                        className={cn(
                          'flex w-full items-center justify-between px-4 py-2.5 text-left text-xs hover:bg-stone-50 transition cursor-pointer',
                          selectedZone === z.slug && 'bg-emerald-50/70 font-bold text-emerald-900'
                        )}
                      >
                        <span>
                          {z.name}, {z.city}{' '}
                          <span className="text-zinc-400 font-normal">({z.pincode})</span>
                        </span>
                        {z.distance_km != null && (
                          <span className="text-[11px] font-semibold text-emerald-700">
                            {z.distance_km} km
                          </span>
                        )}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Memberships, Payment & Cart */}
          <div className="flex flex-wrap items-center gap-2 shrink-0">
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
