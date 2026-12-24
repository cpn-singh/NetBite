import { useState } from 'react';
import { X, Sparkles, Upload, CheckCircle2, AlertTriangle } from 'lucide-react';
import { aiSyncPrice, ingestPromo } from '../api/client';
import { cn } from '../utils/cn';

export function AISyncModal({ isOpen, onClose, dishes, onSynced }) {
  const [mode, setMode] = useState('PRICE'); // 'PRICE' | 'PROMO'
  const [dishId, setDishId] = useState(dishes[0]?.dish_id || '');
  const [appName, setAppName] = useState('ZOMATO');
  const [rawText, setRawText] = useState('');
  const [imageData, setImageData] = useState({ base64: '', mime: 'image/png', name: '' });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  if (!isOpen) return null;

  const activeDishId = dishId || dishes[0]?.dish_id || '';

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      setImageData({
        base64: String(reader.result || ''),
        mime: file.type || 'image/png',
        name: file.name,
      });
    };
    reader.readAsDataURL(file);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setResult(null);

    try {
      if (mode === 'PRICE') {
        const res = await aiSyncPrice({
          dishId: activeDishId,
          appName,
          rawText,
          imageBase64: imageData.base64,
          imageMime: imageData.mime,
        });
        setResult(res);
        if (res.routed_to === 'LIVE') {
          onSynced();
        }
      } else {
        const res = await ingestPromo({ appName, rawText });
        setResult(res);
        if (res.routed_to === 'LIVE') {
          onSynced();
        }
      }
    } catch (err) {
      setError(err.message || 'Extraction failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/50 p-4 backdrop-blur-xs">
      <div className="w-full max-w-lg overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-stone-100 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-extrabold text-zinc-900">AI Live Price & Promo Sync</h2>
              <p className="text-xs text-zinc-500">
                Paste live checkout text or upload a screenshot (Pydantic-validated)
              </p>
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

        {/* Mode Tabs */}
        <div className="flex gap-2 border-b border-stone-100 bg-stone-50/70 px-5 py-2.5">
          <button
            type="button"
            onClick={() => {
              setMode('PRICE');
              setResult(null);
              setError('');
            }}
            className={cn(
              'rounded-lg px-3 py-1.5 text-xs font-bold transition cursor-pointer',
              mode === 'PRICE'
                ? 'bg-zinc-900 text-white'
                : 'text-zinc-600 hover:bg-stone-200/70'
            )}
          >
            Sync Live Price
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('PROMO');
              setResult(null);
              setError('');
            }}
            className={cn(
              'rounded-lg px-3 py-1.5 text-xs font-bold transition cursor-pointer',
              mode === 'PROMO'
                ? 'bg-zinc-900 text-white'
                : 'text-zinc-600 hover:bg-stone-200/70'
            )}
          >
            Ingest Promo Coupon
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {mode === 'PRICE' && (
              <div>
                <label className="block text-xs font-bold text-zinc-700 mb-1">Menu Item</label>
                <select
                  value={activeDishId}
                  onChange={(e) => setDishId(e.target.value)}
                  className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-xs font-semibold text-zinc-900"
                >
                  {dishes.map((d) => (
                    <option key={d.dish_id} value={d.dish_id}>
                      {d.dish_name} ({d.restaurant.name})
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className={mode === 'PROMO' ? 'sm:col-span-2' : ''}>
              <label className="block text-xs font-bold text-zinc-700 mb-1">Platform</label>
              <select
                value={appName}
                onChange={(e) => setAppName(e.target.value)}
                className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-xs font-semibold text-zinc-900"
              >
                <option value="ZOMATO">Zomato</option>
                <option value="SWIGGY">Swiggy</option>
                <option value="MAGICPIN">Magicpin (ONDC)</option>
                <option value="EATSURE">EatSure</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-zinc-700 mb-1">
              {mode === 'PRICE' ? 'Checkout / Menu Text' : 'Promo / Offer Text'}
            </label>
            <textarea
              rows={3}
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
              placeholder={
                mode === 'PRICE'
                  ? 'e.g. Item ₹229, Packaging ₹20, Delivery ₹42, Platform fee ₹10'
                  : 'e.g. 50% OFF up to ₹100 | Use TRYNEW above ₹159'
              }
              className="w-full rounded-xl border border-stone-200 bg-stone-50 p-3 text-xs text-zinc-900 placeholder:text-zinc-400 focus:border-emerald-600 focus:bg-white focus:outline-none"
            />
          </div>

          {mode === 'PRICE' && (
            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                Or Upload Checkout Screenshot (uses Gemini Vision when GEMINI_API_KEY is set)
              </label>
              <label className="flex items-center justify-center gap-2 rounded-xl border border-dashed border-stone-300 bg-stone-50 px-4 py-3 text-xs font-semibold text-zinc-600 hover:border-emerald-500 hover:text-emerald-700 transition cursor-pointer">
                <Upload className="h-4 w-4" />
                <span>{imageData.name || 'Choose screenshot image...'}</span>
                <input
                  type="file"
                  accept="image/*"
                  onChange={handleFileChange}
                  className="hidden"
                />
              </label>
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs font-medium text-rose-700">
              {error}
            </div>
          )}

          {result && (
            <div
              className={cn(
                'rounded-xl border p-3.5 text-xs space-y-1',
                result.routed_to === 'LIVE'
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                  : 'border-amber-200 bg-amber-50 text-amber-900'
              )}
            >
              <div className="flex items-center gap-1.5 font-bold">
                {result.routed_to === 'LIVE' ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                ) : (
                  <AlertTriangle className="h-4 w-4 text-amber-600" />
                )}
                <span>
                  Routed to {result.routed_to} (Confidence:{' '}
                  {Math.round((result.confidence ?? result.detected?.confidence ?? 0) * 100)}%)
                </span>
              </div>
              {result.routed_to === 'LIVE' ? (
                <p>Live comparison prices updated! Close or check the updated card.</p>
              ) : (
                <p>Confidence &lt; 75% — queued in StagingIngestion for human review.</p>
              )}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-zinc-900 py-2.5 text-xs font-bold text-white hover:bg-emerald-600 disabled:opacity-50 transition cursor-pointer"
          >
            {loading ? 'Extracting & Validating...' : 'Extract & Sync with AI'}
          </button>
        </form>
      </div>
    </div>
  );
}
