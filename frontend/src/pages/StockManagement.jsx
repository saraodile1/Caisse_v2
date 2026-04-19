import React, { useState, useEffect, useCallback } from 'react';
import { listStock, getLowStockAlerts, adjustStock, getStockHistory } from '../services/api';
import toast from 'react-hot-toast';

// ── Helpers ──────────────────────────────────────────────────────────────────
const stockColor = (qty) => {
  if (qty === 0)  return 'text-red-600 bg-red-50 border-red-200';
  if (qty <= 5)   return 'text-amber-600 bg-amber-50 border-amber-200';
  return 'text-green-700 bg-green-50 border-green-200';
};
const stockLabel = (qty) => {
  if (qty === 0) return 'Épuisé';
  if (qty <= 5)  return 'Faible';
  return 'OK';
};
const movTypeLabel = (t) => ({
  vente: 'Vente', ajustement: 'Ajustement', reapprovisionnement: 'Réappro'
}[t] || t);
const movTypeColor = (t) => ({
  vente:               'text-red-600 bg-red-50',
  ajustement:          'text-blue-600 bg-blue-50',
  reapprovisionnement: 'text-green-600 bg-green-50',
}[t] || 'text-gray-600 bg-gray-100');

// ── Modal ajustement ─────────────────────────────────────────────────────────
const AdjustModal = ({ product, onClose, onSuccess }) => {
  const [qty, setQty] = useState('');
  const [type, setType] = useState('reapprovisionnement');
  const [note, setNote] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const n = parseInt(qty);
    if (isNaN(n) || n === 0) { toast.error('Quantité invalide'); return; }
    setLoading(true);
    try {
      await adjustStock(product.product_id, { quantity_change: n, movement_type: type, note: note || null });
      toast.success(`Stock mis à jour : ${product.name}`);
      onSuccess();
      onClose();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Erreur');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div className="bg-white rounded-2xl shadow-2xl p-6 w-full max-w-sm" onClick={e => e.stopPropagation()}>
        <h2 className="text-lg font-bold text-gray-800 mb-1">Ajuster le stock</h2>
        <p className="text-sm text-gray-500 mb-4">{product.name} — stock actuel : <strong>{product.stock_quantity}</strong></p>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-600 mb-1">Type de mouvement</label>
            <select className="input-field" value={type} onChange={e => setType(e.target.value)}>
              <option value="reapprovisionnement">Réapprovisionnement (+)</option>
              <option value="ajustement">Correction de stock (+ ou -)</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-600 mb-1">
              Quantité {type === 'ajustement' ? '(négatif pour sortie)' : '(positive)'}
            </label>
            <input
              type="number"
              className="input-field"
              placeholder={type === 'ajustement' ? '±0' : '+0'}
              value={qty}
              onChange={e => setQty(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-600 mb-1">Note (optionnel)</label>
            <input type="text" className="input-field" placeholder="Raison de l'ajustement…"
              value={note} onChange={e => setNote(e.target.value)} />
          </div>
          <div className="flex gap-3 pt-1">
            <button type="button" onClick={onClose}
              className="flex-1 py-2.5 text-sm font-medium text-gray-600 bg-surface rounded-xl hover:bg-gray-100 transition-all">
              Annuler
            </button>
            <button type="submit" disabled={loading}
              className="flex-1 py-2.5 text-sm font-medium text-white bg-primary rounded-xl hover:bg-primary-dark transition-all disabled:opacity-50">
              {loading ? 'Enregistrement…' : 'Confirmer'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

// ── Modal historique ─────────────────────────────────────────────────────────
const HistoryModal = ({ productId, productName, onClose }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getStockHistory(productId)
      .then(r => setData(r.data))
      .catch(() => toast.error('Erreur chargement historique'))
      .finally(() => setLoading(false));
  }, [productId]);

  return (
    <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div className="bg-white rounded-2xl shadow-2xl p-6 w-full max-w-lg max-h-[80vh] flex flex-col" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-lg font-bold text-gray-800">Historique des mouvements</h2>
            <p className="text-sm text-gray-500">{productName} — stock actuel : <strong>{data?.current_stock ?? '…'}</strong></p>
          </div>
          <button onClick={onClose} className="w-8 h-8 rounded-full bg-surface flex items-center justify-center hover:bg-gray-200 transition-all text-gray-500">
            <i className="fa-solid fa-times"></i>
          </button>
        </div>
        <div className="overflow-y-auto flex-1">
          {loading ? (
            <div className="flex justify-center py-8">
              <div className="w-8 h-8 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
            </div>
          ) : !data?.movements?.length ? (
            <p className="text-center text-gray-400 py-8">Aucun mouvement enregistré</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs text-gray-400 border-b border-surface-border">
                  <th className="text-left pb-2">Type</th>
                  <th className="text-right pb-2">Qté</th>
                  <th className="text-right pb-2">Après</th>
                  <th className="text-right pb-2">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-border">
                {data.movements.map(m => (
                  <tr key={m.id} className="py-2">
                    <td className="py-2">
                      <span className={`px-2 py-0.5 rounded text-xs font-medium ${movTypeColor(m.movement_type)}`}>
                        {movTypeLabel(m.movement_type)}
                      </span>
                      {m.note && <p className="text-xs text-gray-400 mt-0.5">{m.note}</p>}
                    </td>
                    <td className={`text-right py-2 font-bold ${m.quantity_change < 0 ? 'text-red-500' : 'text-green-600'}`}>
                      {m.quantity_change > 0 ? '+' : ''}{m.quantity_change}
                    </td>
                    <td className="text-right py-2 text-gray-600">{m.quantity_after}</td>
                    <td className="text-right py-2 text-gray-400 text-xs">
                      {m.created_at ? new Date(m.created_at).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
};

// ── Page principale ───────────────────────────────────────────────────────────
const StockManagement = () => {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('all');          // all | low | out
  const [search, setSearch] = useState('');
  const [adjustProduct, setAdjustProduct] = useState(null);
  const [historyProduct, setHistoryProduct] = useState(null);

  const load = useCallback(async () => {
    try {
      const res = await listStock();
      setProducts(res.data);
    } catch {
      toast.error('Erreur de chargement du stock');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const filtered = products.filter(p => {
    const matchSearch = p.name.toLowerCase().includes(search.toLowerCase()) ||
                        p.category.toLowerCase().includes(search.toLowerCase());
    const matchFilter =
      filter === 'all' ? true :
      filter === 'low' ? (p.low_stock && !p.out_of_stock) :
      filter === 'out' ? p.out_of_stock : true;
    return matchSearch && matchFilter;
  });

  const totalProducts  = products.length;
  const outOfStock     = products.filter(p => p.out_of_stock).length;
  const lowStock       = products.filter(p => p.low_stock && !p.out_of_stock).length;
  const totalStockValue = products.reduce((sum, p) => sum + p.stock_quantity * p.price, 0);

  if (loading) {
    return (
      <div className="min-h-screen bg-surface-light flex items-center justify-center">
        <div className="w-10 h-10 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-surface-light p-3 sm:p-4 lg:p-6">
      <div className="max-w-7xl mx-auto">

        {/* Header */}
        <div className="mb-6">
          <h1 className="text-xl sm:text-2xl font-bold text-gray-800">
            <i className="fa-solid fa-warehouse mr-2 text-primary"></i>Gestion du Stock
          </h1>
          <p className="text-xs sm:text-sm text-gray-500 mt-1">
            Inventaire complet du magasin — ajustements et historique des mouvements
          </p>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 sm:gap-4 mb-6">
          <div className="card flex items-center gap-3 !p-4">
            <div className="w-10 h-10 rounded-xl bg-blue-50 flex items-center justify-center">
              <i className="fa-solid fa-box text-blue-500"></i>
            </div>
            <div>
              <p className="text-xs text-gray-400">Produits</p>
              <p className="text-xl font-bold text-gray-800">{totalProducts}</p>
            </div>
          </div>
          <div className="card flex items-center gap-3 !p-4">
            <div className="w-10 h-10 rounded-xl bg-amber-50 flex items-center justify-center">
              <i className="fa-solid fa-triangle-exclamation text-amber-500"></i>
            </div>
            <div>
              <p className="text-xs text-gray-400">Stock faible</p>
              <p className="text-xl font-bold text-amber-600">{lowStock}</p>
            </div>
          </div>
          <div className="card flex items-center gap-3 !p-4">
            <div className="w-10 h-10 rounded-xl bg-red-50 flex items-center justify-center">
              <i className="fa-solid fa-circle-xmark text-red-500"></i>
            </div>
            <div>
              <p className="text-xs text-gray-400">Épuisé</p>
              <p className="text-xl font-bold text-red-600">{outOfStock}</p>
            </div>
          </div>
          <div className="card flex items-center gap-3 !p-4">
            <div className="w-10 h-10 rounded-xl bg-green-50 flex items-center justify-center">
              <i className="fa-solid fa-coins text-green-500"></i>
            </div>
            <div>
              <p className="text-xs text-gray-400">Valeur stock</p>
              <p className="text-lg font-bold text-green-700">{totalStockValue.toLocaleString('fr-FR')} <span className="text-xs">FCFA</span></p>
            </div>
          </div>
        </div>

        {/* Filters & Search */}
        <div className="flex flex-col sm:flex-row gap-3 mb-5">
          <input
            type="text"
            placeholder="Rechercher un produit ou catégorie…"
            className="input-field flex-1"
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
          <div className="flex gap-2">
            {[
              { key: 'all', label: 'Tous', count: totalProducts },
              { key: 'low', label: 'Faible', count: lowStock },
              { key: 'out', label: 'Épuisé', count: outOfStock },
            ].map(f => (
              <button
                key={f.key}
                onClick={() => setFilter(f.key)}
                className={`px-3 py-2 text-sm rounded-xl font-medium transition-all ${
                  filter === f.key
                    ? 'bg-primary text-white'
                    : 'bg-white text-gray-600 border border-surface-border hover:bg-surface'
                }`}
              >
                {f.label}
                {f.count > 0 && (
                  <span className={`ml-1.5 text-xs px-1.5 py-0.5 rounded-full ${
                    filter === f.key ? 'bg-white/20' : 'bg-surface-border'
                  }`}>{f.count}</span>
                )}
              </button>
            ))}
          </div>
        </div>

        {/* Table */}
        {filtered.length === 0 ? (
          <div className="card text-center py-12">
            <i className="fa-solid fa-boxes-stacked text-5xl text-gray-300 mb-3 block"></i>
            <p className="text-gray-500">Aucun produit correspondant</p>
          </div>
        ) : (
          <div className="card !p-0 overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-surface border-b border-surface-border">
                <tr>
                  <th className="text-left px-4 py-3 text-xs font-medium text-gray-400 uppercase tracking-wide">Produit</th>
                  <th className="text-left px-4 py-3 text-xs font-medium text-gray-400 uppercase tracking-wide hidden sm:table-cell">Catégorie</th>
                  <th className="text-right px-4 py-3 text-xs font-medium text-gray-400 uppercase tracking-wide">Prix</th>
                  <th className="text-right px-4 py-3 text-xs font-medium text-gray-400 uppercase tracking-wide">Stock</th>
                  <th className="text-center px-4 py-3 text-xs font-medium text-gray-400 uppercase tracking-wide">Statut</th>
                  <th className="text-right px-4 py-3 text-xs font-medium text-gray-400 uppercase tracking-wide">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-border">
                {filtered.map(p => (
                  <tr key={p.product_id} className="hover:bg-surface/50 transition-colors">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        {p.image_url ? (
                          <img src={p.image_url} alt={p.name} className="w-9 h-9 rounded-lg object-cover flex-shrink-0" />
                        ) : (
                          <div className="w-9 h-9 rounded-lg bg-surface flex items-center justify-center flex-shrink-0">
                            <i className="fa-solid fa-box text-gray-300 text-sm"></i>
                          </div>
                        )}
                        <span className="font-medium text-gray-800">{p.name}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 hidden sm:table-cell text-gray-500">{p.category || '—'}</td>
                    <td className="px-4 py-3 text-right text-gray-700 font-medium">
                      {p.price.toLocaleString('fr-FR')} <span className="text-xs text-gray-400">FCFA</span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className={`font-bold text-base ${p.out_of_stock ? 'text-red-600' : p.low_stock ? 'text-amber-600' : 'text-gray-800'}`}>
                        {p.stock_quantity}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span className={`text-xs px-2 py-1 rounded-full border font-medium ${stockColor(p.stock_quantity)}`}>
                        {stockLabel(p.stock_quantity)}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => setAdjustProduct(p)}
                          className="px-2.5 py-1.5 text-xs font-medium text-primary bg-primary/10 rounded-lg hover:bg-primary/20 transition-all"
                          title="Ajuster le stock"
                        >
                          <i className="fa-solid fa-sliders mr-1"></i>Ajuster
                        </button>
                        <button
                          onClick={() => setHistoryProduct(p)}
                          className="px-2.5 py-1.5 text-xs font-medium text-gray-500 bg-surface rounded-lg hover:bg-gray-100 transition-all"
                          title="Voir l'historique"
                        >
                          <i className="fa-solid fa-clock-rotate-left"></i>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modals */}
      {adjustProduct && (
        <AdjustModal
          product={adjustProduct}
          onClose={() => setAdjustProduct(null)}
          onSuccess={load}
        />
      )}
      {historyProduct && (
        <HistoryModal
          productId={historyProduct.product_id}
          productName={historyProduct.name}
          onClose={() => setHistoryProduct(null)}
        />
      )}
    </div>
  );
};

export default StockManagement;
