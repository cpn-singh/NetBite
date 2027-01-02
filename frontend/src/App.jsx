import { useEffect, useMemo, useRef, useState } from 'react';
import { Loader2, MapPin } from 'lucide-react';
import { fetchComparisons, fetchLocations } from './api/client';
import { TopBar } from './components/TopBar';
import { DishComparisonCard } from './components/DishComparisonCard';
import { CartDrawer } from './components/CartDrawer';

export function App() {
  const [query, setQuery] = useState('');
  const [selectedZone, setSelectedZone] = useState(
    () => localStorage.getItem('netbite_zone') || ''
  );
  const [zones, setZones] = useState([]);
  const [activeZone, setActiveZone] = useState(null);
  const [customLocationLabel, setCustomLocationLabel] = useState(
    () => localStorage.getItem('netbite_location_label') || ''
  );
  const [coords, setCoords] = useState(() => {
    try {
      const raw = localStorage.getItem('netbite_coords');
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed.lat === 'number' && typeof parsed.lng === 'number') {
        return parsed;
      }
    } catch {
      // ignore corrupted storage
    }
    return null;
  });
  const [gpsLoading, setGpsLoading] = useState(false);
  const [zomatoGold, setZomatoGold] = useState(false);
  const [swiggyOne, setSwiggyOne] = useState(false);
  const [vegOnly, setVegOnly] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState('All');
  const [payment, setPayment] = useState('ANY');

  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [cartItems, setCartItems] = useState([]);
  const skipNextFetchRef = useRef(false);
  const [cartOpen, setCartOpen] = useState(false);

  const reverseGeocodeLabel = async (lat, lng, fallbackLabel = '') => {
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}&zoom=16&addressdetails=1`
      );
      if (res.ok) {
        const data = await res.json();
        const addr = data?.address || {};
        const primary =
          addr.neighbourhood ||
          addr.suburb ||
          addr.quarter ||
          addr.residential ||
          addr.village ||
          addr.town ||
          addr.city_district ||
          addr.road;
        const secondary = addr.city || addr.state_district || addr.county || addr.state;
        const parts = [primary, secondary].filter(Boolean);
        if (parts.length > 0) {
          return parts.join(', ');
        }
        if (data?.display_name) {
          return data.display_name
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean)
            .slice(0, 2)
            .join(', ');
        }
      }
    } catch {
      // fall through to fallback
    }
    return fallbackLabel || `Current Location (${lat.toFixed(3)}, ${lng.toFixed(3)})`;
  };

  const applyDetectedCoords = (lat, lng, fallbackLabel = '') => {
    const nextCoords = { lat, lng };
    setCoords(nextCoords);
    localStorage.setItem('netbite_coords', JSON.stringify(nextCoords));
    if (fallbackLabel) {
      setCustomLocationLabel(fallbackLabel);
      localStorage.setItem('netbite_location_label', fallbackLabel);
    }
    reverseGeocodeLabel(lat, lng, fallbackLabel).then((label) => {
      setCustomLocationLabel(label);
      localStorage.setItem('netbite_location_label', label);
    });
  };

  const detectLocationWithFallback = (onSuccess, onFailure) => {
    const fallbackToIp = () => {
      fetch('https://ipwho.is/')
        .then((r) => (r.ok ? r.json() : Promise.reject()))
        .then((geo) => {
          if (geo && geo.success !== false && geo.latitude != null && geo.longitude != null) {
            const ipLabel = [geo.city, geo.region].filter(Boolean).join(', ');
            onSuccess(Number(geo.latitude), Number(geo.longitude), ipLabel);
          } else {
            onFailure('Unable to detect location automatically. Please select your location.');
          }
        })
        .catch(() => {
          onFailure('Unable to detect location automatically. Please select your location.');
        });
    };

    if (!navigator.geolocation) {
      fallbackToIp();
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        onSuccess(
          Number(pos.coords.latitude.toFixed(6)),
          Number(pos.coords.longitude.toFixed(6)),
          ''
        );
      },
      () => {
        // Retry with network/Wi-Fi accuracy (desktops/laptops often fail high-accuracy GPS)
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            onSuccess(
              Number(pos.coords.latitude.toFixed(6)),
              Number(pos.coords.longitude.toFixed(6)),
              ''
            );
          },
          () => {
            fallbackToIp();
          },
          { enableHighAccuracy: false, timeout: 6000, maximumAge: 300000 }
        );
      },
      { enableHighAccuracy: true, timeout: 5000, maximumAge: 60000 }
    );
  };

  useEffect(() => {
    const savedZone = localStorage.getItem('netbite_zone');
    const savedCoordsRaw = localStorage.getItem('netbite_coords');

    fetchLocations()
      .then((data) => {
        const list = data.locations || [];
        setZones(list);

        // If user already has detected/picked coordinates, keep them active
        if (savedCoordsRaw) {
          return;
        }
        // If user manually picked a specific zone (without GPS), respect it
        if (savedZone && list.some((z) => z.slug === savedZone)) {
          setSelectedZone(savedZone);
          return;
        }
        // First visit: auto-detect customer's actual current location
        const first = list[0]?.slug || '';
        if (first) {
          setSelectedZone(first);
        }
        setGpsLoading(true);
        detectLocationWithFallback(
          (lat, lng, fallbackLabel) => {
            applyDetectedCoords(lat, lng, fallbackLabel);
            setGpsLoading(false);
          },
          () => {
            setGpsLoading(false);
          }
        );
      })
      .catch(() => {
        // Fallback: compare endpoint also returns zones and active_zone
      });
  }, []);

  useEffect(() => {
    if (skipNextFetchRef.current) {
      skipNextFetchRef.current = false;
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      setError('');
      // Pass coords so backend always computes real distance from customer's current location
      // and ranks all outlets/zones nearest-first.
      fetchComparisons({
        q: query,
        zone: coords ? '' : selectedZone,
        coords,
        zomatoGold,
        swiggyOne,
        payment,
      })
        .then((data) => {
          setResults(data.results || []);
          if (Array.isArray(data.zones) && data.zones.length > 0) {
            setZones(data.zones);
          }
          setActiveZone(data.active_zone || null);
          if (data.active_zone?.slug && !coords && !selectedZone) {
            setSelectedZone(data.active_zone.slug);
            localStorage.setItem('netbite_zone', data.active_zone.slug);
          }
        })
        .catch((err) => {
          if (err.name !== 'AbortError') {
            setError(err.message || 'Failed to load prices');
          }
        })
        .finally(() => setLoading(false));
    }, 150);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, selectedZone, coords, zomatoGold, swiggyOne, payment]);

  const handleZoneChange = (nextZone) => {
    // User explicitly picked a specific outlet/zone from the list
    setCoords(null);
    localStorage.removeItem('netbite_coords');
    localStorage.removeItem('netbite_location_label');
    setCustomLocationLabel('');
    setSelectedZone(nextZone);
    localStorage.setItem('netbite_zone', nextZone);
  };

  const handleSelectCoords = (lat, lng, label) => {
    const nextCoords = { lat, lng };
    setCoords(nextCoords);
    localStorage.setItem('netbite_coords', JSON.stringify(nextCoords));
    setCustomLocationLabel(label || '');
    if (label) {
      localStorage.setItem('netbite_location_label', label);
    } else {
      localStorage.removeItem('netbite_location_label');
    }
    localStorage.removeItem('netbite_zone');
  };

  const handleDetectGps = () => {
    setGpsLoading(true);
    setError('');
    localStorage.removeItem('netbite_zone');
    detectLocationWithFallback(
      (lat, lng, fallbackLabel) => {
        applyDetectedCoords(lat, lng, fallbackLabel);
        setGpsLoading(false);
      },
      (msg) => {
        setError(msg);
        setGpsLoading(false);
      }
    );
  };

  const categories = useMemo(() => {
    const set = new Set(results.map((r) => r.category).filter(Boolean));
    return Array.from(set).sort();
  }, [results]);

  const filteredResults = useMemo(() => {
    return results.filter((dish) => {
      if (vegOnly && !dish.is_veg) return false;
      if (selectedCategory !== 'All' && dish.category !== selectedCategory) return false;
      return true;
    });
  }, [results, vegOnly, selectedCategory]);

  const handleAddToCart = (dish) => {
    setCartItems((prev) => {
      const existing = prev.find((i) => i.dish_id === dish.dish_id);
      if (existing) {
        return prev.map((i) =>
          i.dish_id === dish.dish_id ? { ...i, quantity: i.quantity + 1 } : i
        );
      }
      return [
        ...prev,
        {
          dish_id: dish.dish_id,
          dish_name: dish.dish_name,
          restaurant_name: dish.restaurant.name,
          image_url: dish.image_url,
          quantity: 1,
        },
      ];
    });
    setCartOpen(true);
  };

  const handleUpdateQty = (dishId, nextQty) => {
    if (nextQty <= 0) {
      setCartItems((prev) => prev.filter((i) => i.dish_id !== dishId));
    } else {
      setCartItems((prev) =>
        prev.map((i) => (i.dish_id === dishId ? { ...i, quantity: nextQty } : i))
      );
    }
  };

  const totalCartCount = cartItems.reduce((sum, i) => sum + i.quantity, 0);

  return (
    <div className="min-h-screen bg-[#F7F6F2] text-zinc-900">
      <TopBar
        query={query}
        onQueryChange={setQuery}
        selectedZone={selectedZone}
        activeZone={activeZone}
        customLocationLabel={customLocationLabel}
        zones={zones}
        onZoneChange={handleZoneChange}
        onSelectCoords={handleSelectCoords}
        onDetectGps={handleDetectGps}
        gpsLoading={gpsLoading}
        zomatoGold={zomatoGold}
        onToggleZomatoGold={() => setZomatoGold((v) => !v)}
        swiggyOne={swiggyOne}
        onToggleSwiggyOne={() => setSwiggyOne((v) => !v)}
        vegOnly={vegOnly}
        onToggleVegOnly={() => setVegOnly((v) => !v)}
        payment={payment}
        onPaymentChange={setPayment}
        categories={categories}
        selectedCategory={selectedCategory}
        onSelectCategory={setSelectedCategory}
        cartCount={totalCartCount}
        onOpenCart={() => setCartOpen(true)}
      />

      <main className="mx-auto max-w-7xl px-3 py-4 sm:px-6 sm:py-6 lg:px-8">
        {/* Summary Strip */}
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2.5">
            {activeZone && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-800">
                <MapPin className="h-3.5 w-3.5 text-emerald-600" />
                Prices matched for: {activeZone.name} ({activeZone.pincode})
                {activeZone.distance_km != null && (
                  <span className="font-semibold text-emerald-700">
                    · {activeZone.distance_km} km (5 km radius)
                  </span>
                )}
                {activeZone.oldest_last_synced && (
                  <span className="font-medium text-emerald-700/80">
                    · Oldest sync {new Date(activeZone.oldest_last_synced).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                  </span>
                )}
              </span>
            )}
            <p className="text-sm text-zinc-600">
              Showing <span className="font-bold text-zinc-900">{filteredResults.length}</span>{' '}
              {filteredResults.length === 1 ? 'item' : 'items'}
            </p>
          </div>

          {(loading || gpsLoading) && (
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-zinc-500">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-emerald-600" />
              {gpsLoading ? 'Auto-detecting location...' : 'Updating zone prices...'}
            </span>
          )}
        </div>

        {/* Nearest Outlets / Zones ranked by distance from customer's detected location */}
        {customLocationLabel && zones.some((z) => z.distance_km != null) && (
          <div className="mb-4 rounded-2xl border border-stone-200 bg-white px-4 py-3 shadow-2xs">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <p className="text-xs font-bold text-zinc-800">
                Nearest outlets from <span className="text-rose-600">{customLocationLabel}</span>
              </p>
              <span className="text-[11px] font-medium text-zinc-500">
                Sorted closest first · tap to switch prices
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              {zones.slice(0, 6).map((z) => {
                const isActive = activeZone?.slug === z.slug;
                return (
                  <button
                    key={z.slug}
                    type="button"
                    onClick={() => handleZoneChange(z.slug)}
                    className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition cursor-pointer ${
                      isActive
                        ? 'border-emerald-600 bg-emerald-600 text-white shadow-xs'
                        : 'border-stone-200 bg-stone-50 text-zinc-700 hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-900'
                    }`}
                  >
                    <span>{z.name}</span>
                    {z.distance_km != null && (
                      <span
                        className={`tabular-nums text-[11px] ${
                          isActive ? 'text-emerald-100' : 'text-zinc-500'
                        }`}
                      >
                        {z.distance_km} km
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* 5 km Delivery Radius & Extra Charge Note Section */}
        {activeZone?.delivery_radius_info?.note && (
          <div
            className={`mb-5 rounded-2xl border px-4 py-3 text-xs sm:text-sm ${
              activeZone.delivery_radius_info.within_radius
                ? 'border-emerald-200 bg-emerald-50/90 text-emerald-900'
                : 'border-amber-300 bg-amber-50 text-amber-950'
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-bold">
                {activeZone.delivery_radius_info.within_radius
                  ? 'Delivery Radius Note · Within 5 km'
                  : `Extra Delivery Charge Note · +₹${activeZone.delivery_radius_info.extra_delivery_fee} (+₹${activeZone.delivery_radius_info.extra_delivery_gst} GST)`}
              </p>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                  activeZone.delivery_radius_info.within_radius
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-amber-200 text-amber-900'
                }`}
              >
                {activeZone.delivery_radius_info.distance_km} km / 5 km standard
              </span>
            </div>
            <p className="mt-1 leading-relaxed opacity-90">
              {activeZone.delivery_radius_info.note}
            </p>
          </div>
        )}

        {error && (
          <div className="mb-6 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm font-medium text-rose-700">
            {error}
          </div>
        )}

        {loading && results.length === 0 ? (
          <div className="grid gap-5">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="h-64 animate-pulse rounded-2xl border border-stone-200 bg-white/80"
              />
            ))}
          </div>
        ) : filteredResults.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-12 text-center">
            <p className="text-base font-bold text-zinc-800">No matching items found</p>
            <p className="mt-1 text-sm text-zinc-500">
              Try clearing your search, disabling Pure Veg, or switching to All Localities.
            </p>
          </div>
        ) : (
          <div className="space-y-6">
            {filteredResults.map((dish) => (
              <DishComparisonCard
                key={dish.dish_id}
                dish={dish}
                onAddToCart={handleAddToCart}
              />
            ))}
          </div>
        )}
      </main>

      <CartDrawer
        isOpen={cartOpen}
        onClose={() => setCartOpen(false)}
        cartItems={cartItems}
        onUpdateQty={handleUpdateQty}
        onRemoveItem={(id) => setCartItems((prev) => prev.filter((i) => i.dish_id !== id))}
        onClearCart={() => setCartItems([])}
        selectedZone={selectedZone}
        zomatoGold={zomatoGold}
        swiggyOne={swiggyOne}
        payment={payment}
      />
    </div>
  );
}

export default App;
