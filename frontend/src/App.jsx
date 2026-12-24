import { useEffect, useState } from 'react';
import { fetchComparisons } from './api/client';
import { TopBar } from './components/TopBar';
import { DishComparisonCard } from './components/DishComparisonCard';
import { CartDrawer } from './components/CartDrawer';

export function App() {
  const [query, setQuery] = useState('');
  const [locality, setLocality] = useState('All');
  const [localities, setLocalities] = useState([]);
  const [zomatoGold, setZomatoGold] = useState(false);
  const [swiggyOne, setSwiggyOne] = useState(false);
  const [payment, setPayment] = useState('ANY');

  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [cartItems, setCartItems] = useState([]);
  const [cartOpen, setCartOpen] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      setError('');
      fetchComparisons({ q: query, locality, zomatoGold, swiggyOne, payment })
        .then((data) => {
          setResults(data.results || []);
          if (Array.isArray(data.localities)) {
            setLocalities(data.localities);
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
  }, [query, locality, zomatoGold, swiggyOne, payment]);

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
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <TopBar
        query={query}
        onQueryChange={setQuery}
        locality={locality}
        localities={localities}
        onLocalityChange={setLocality}
        zomatoGold={zomatoGold}
        onToggleZomatoGold={() => setZomatoGold((v) => !v)}
        swiggyOne={swiggyOne}
        onToggleSwiggyOne={() => setSwiggyOne((v) => !v)}
        payment={payment}
        onPaymentChange={setPayment}
        cartCount={totalCartCount}
        onOpenCart={() => setCartOpen(true)}
      />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-slate-400">
            Showing <span className="font-semibold text-white">{results.length}</span> dishes with
            true checkout totals (Base + Packaging + Delivery + Platform Fee + GST - Best Coupon)
          </p>
        </div>

        {error && (
          <div className="mb-6 rounded-2xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-300">
            {error}
          </div>
        )}

        {loading && results.length === 0 ? (
          <div className="grid gap-4">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="h-52 animate-pulse rounded-2xl border border-slate-800 bg-slate-900/50"
              />
            ))}
          </div>
        ) : results.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-800 p-12 text-center">
            <p className="text-base font-semibold text-slate-300">No matching dishes found</p>
            <p className="mt-1 text-sm text-slate-500">
              Try clearing your search or switching to All Localities.
            </p>
          </div>
        ) : (
          <div className="space-y-6">
            {results.map((dish) => (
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
        zomatoGold={zomatoGold}
        swiggyOne={swiggyOne}
        payment={payment}
      />
    </div>
  );
}

export default App;
