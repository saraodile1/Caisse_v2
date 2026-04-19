import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import Webcam from 'react-webcam';
import { createProduct, updateProduct, getProduct, trainProduct } from '../services/api';
import toast from 'react-hot-toast';

// ────────────────────────────────────────────────────────────────
//  Constantes
// ────────────────────────────────────────────────────────────────
const MAX_IMAGES = 10;
const VIEW_ANGLES = ['Face', 'Dessus', 'Gauche', 'Droite', 'Arrière',
                     'Vue 6', 'Vue 7', 'Vue 8', 'Vue 9', 'Vue 10'];

// ────────────────────────────────────────────────────────────────
//  Composant principal
// ────────────────────────────────────────────────────────────────
const AddProduct = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const editId    = searchParams.get('edit');
  const trainId   = searchParams.get('train');
  const trainName = searchParams.get('name');

  // mode dérivé des params — recalculé à chaque changement d'URL
  const mode = trainId ? 'train' : editId ? 'edit' : 'create';

  // ── Formulaire produit ──────────────────────────────────────
  const [loading, setLoading]   = useState(false);
  const [product, setProduct]   = useState({ name: '', price: '', category: '', stock_quantity: '' });

  // ── Images d'entraînement ───────────────────────────────────
  const [slots, setSlots]           = useState(Array(MAX_IMAGES).fill(null)); // File | null
  const [previews, setPreviews]     = useState(Array(MAX_IMAGES).fill(null)); // dataURL | null
  const [forceRetrain, setForceRetrain] = useState(false);
  const [trainingProgress, setTrainingProgress] = useState(0);

  // ── Webcam ──────────────────────────────────────────────────
  const webcamRef           = useRef(null);
  const [webcamActive, setWebcamActive]   = useState(false);
  const [webcamError, setWebcamError]     = useState(false);
  const [activeSlot, setActiveSlot]       = useState(null); // index du slot en attente de capture

  // ── Chargement produit en mode édition ──────────────────────
  useEffect(() => {
    if (editId) loadProduct(editId);
  }, [editId]);

  const loadProduct = async (id) => {
    try {
      const res = await getProduct(id);
      const p   = res.data;
      setProduct({ name: p.name, price: String(p.price), category: p.category || '', stock_quantity: String(p.stock_quantity) });
    } catch {
      toast.error('Produit non trouvé');
      navigate('/admin/products');
    }
  };

  // ────────────────────────────────────────────────────────────
  //  Gestion des images
  // ────────────────────────────────────────────────────────────

  const setSlot = useCallback((idx, file, dataUrl) => {
    setSlots(prev => { const n = [...prev]; n[idx] = file; return n; });
    setPreviews(prev => { const n = [...prev]; n[idx] = dataUrl; return n; });
  }, []);

  const clearSlot = useCallback((idx) => {
    setSlots(prev => { const n = [...prev]; n[idx] = null; return n; });
    setPreviews(prev => { const n = [...prev]; n[idx] = null; return n; });
  }, []);

  // Depuis fichier
  const handleFileChange = (e, idx) => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onloadend = () => setSlot(idx, file, reader.result);
    reader.readAsDataURL(file);
  };

  // Depuis webcam
  const captureFromWebcam = useCallback((idx) => {
    if (!webcamRef.current) return;
    const dataUrl = webcamRef.current.getScreenshot();
    if (!dataUrl) return;
    // Convertir dataURL en File
    fetch(dataUrl)
      .then(r => r.blob())
      .then(blob => {
        const file = new File([blob], `capture_${idx}.jpg`, { type: 'image/jpeg' });
        setSlot(idx, file, dataUrl);
        setActiveSlot(null);
      });
  }, []);

  // Slot cliqué → si webcam active, capturer; sinon, ouvrir input fichier
  const handleSlotClick = (idx) => {
    if (previews[idx]) return; // déjà rempli
    if (webcamActive) {
      setActiveSlot(idx);
    } else {
      document.getElementById(`img-input-${idx}`)?.click();
    }
  };

  const filledCount = slots.filter(Boolean).length;

  // ────────────────────────────────────────────────────────────
  //  Soumission formulaire produit
  // ────────────────────────────────────────────────────────────

  const handleProductSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    const data = {
      name:           product.name,
      price:          parseFloat(product.price),
      category:       product.category || null,
      stock_quantity: parseInt(product.stock_quantity) || 0,
    };
    try {
      if (editId) {
        await updateProduct(editId, data);
        toast.success('Produit mis à jour !');
        navigate('/admin/products');
      } else {
        const res = await createProduct(data);
        toast.success('Produit créé ! Prenez les photos pour l\'entraîner.');
        navigate(`/admin/add-product?train=${res.data.id}&name=${encodeURIComponent(res.data.name)}`);
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Erreur');
    } finally {
      setLoading(false);
    }
  };

  // ────────────────────────────────────────────────────────────
  //  Entraînement
  // ────────────────────────────────────────────────────────────

  const handleTrain = async () => {
    const validFiles = slots.filter(Boolean);
    if (validFiles.length === 0) {
      toast.error('Ajoutez au moins une photo');
      return;
    }
    setLoading(true);

    const formData = new FormData();
    validFiles.forEach(f => formData.append('images', f));

    try {
      await trainProduct(trainId, formData, forceRetrain);
      toast.success(`${validFiles.length} photo(s) envoyée(s) — entraînement en file d'attente !`);
      navigate('/admin/products');
    } catch (err) {
      toast.error(err.response?.data?.detail || "Erreur d'envoi des photos");
    } finally {
      setLoading(false);
    }
  };

  // ────────────────────────────────────────────────────────────
  //  MODE ENTRAÎNEMENT
  // ────────────────────────────────────────────────────────────

  if (mode === 'train' && trainId) {
    return (
      <div className="min-h-screen bg-surface-light p-3 sm:p-4 lg:p-6">
        <div className="max-w-4xl mx-auto">

          {/* Retour */}
          <button onClick={() => navigate('/admin/products')}
            className="text-sm text-gray-500 hover:text-gray-700 mb-4 flex items-center gap-1">
            <i className="fa-solid fa-arrow-left mr-1"></i> Retour aux produits
          </button>

          <div className="card">
            {/* En-tête */}
            <div className="text-center mb-6">
              <div className="w-16 h-16 bg-primary/10 rounded-2xl flex items-center justify-center mx-auto mb-3">
                <i className="fa-solid fa-brain text-2xl text-primary"></i>
              </div>
              <h1 className="text-2xl font-bold text-gray-800">Entraînement IA</h1>
              <p className="text-gray-500 mt-1 text-sm">
                Photographiez <span className="font-bold text-primary">{trainName || 'ce produit'}</span> sous
                plusieurs angles — le modèle apprend automatiquement.
              </p>
              <p className="text-xs text-gray-400 mt-1">
                Chaque photo génère automatiquement des variantes augmentées pour maximiser la précision.
              </p>
            </div>

            {/* Contrôle webcam */}
            <div className="flex items-center justify-between mb-4 p-3 bg-surface-light rounded-xl border border-surface-border">
              <div className="flex items-center gap-2">
                <div className={`w-3 h-3 rounded-full ${webcamActive ? 'bg-primary animate-pulse-green' : 'bg-gray-400'}`}></div>
                <span className="text-sm font-medium text-gray-700">
                  {webcamActive ? 'Webcam active — cliquez sur un slot pour capturer' : 'Webcam désactivée'}
                </span>
              </div>
              <button
                onClick={() => { setWebcamActive(v => !v); setActiveSlot(null); setWebcamError(false); }}
                className={`text-sm font-medium px-4 py-1.5 rounded-lg transition-all ${
                  webcamActive ? 'bg-red-100 text-red-600 hover:bg-red-200' : 'bg-primary/10 text-primary hover:bg-primary/20'
                }`}
              >
                {webcamActive ? <><i className="fa-solid fa-stop mr-1.5"></i>Désactiver</> : <><i className="fa-solid fa-camera mr-1.5"></i>Activer webcam</>}
              </button>
            </div>

            {/* Webcam */}
            {webcamActive && (
              <div className="mb-5 relative rounded-2xl overflow-hidden bg-gray-900" style={{ aspectRatio: '16/9', maxHeight: '300px' }}>
                {webcamError ? (
                  <div className="absolute inset-0 flex flex-col items-center justify-center text-white/70">
                    <i className="fa-solid fa-video-slash text-4xl mb-2"></i>
                    <p className="text-sm">Accès à la caméra refusé ou indisponible</p>
                  </div>
                ) : (
                  <Webcam
                    ref={webcamRef}
                    audio={false}
                    screenshotFormat="image/jpeg"
                    screenshotQuality={0.92}
                    videoConstraints={{ facingMode: 'environment', width: 640, height: 480 }}
                    onUserMediaError={() => setWebcamError(true)}
                    className="w-full h-full object-cover"
                  />
                )}

                {/* Bouton capture rapide si un slot est actif */}
                {activeSlot !== null && !webcamError && (
                  <button
                    onClick={() => captureFromWebcam(activeSlot)}
                    className="absolute bottom-3 left-1/2 -translate-x-1/2 bg-primary text-white font-bold px-6 py-2.5 rounded-xl shadow-lg hover:bg-primary-dark transition-all flex items-center gap-2"
                  >
                    <i className="fa-solid fa-camera"></i>
                    Capturer pour « {VIEW_ANGLES[activeSlot]} »
                  </button>
                )}

                {activeSlot === null && !webcamError && (
                  <div className="absolute bottom-3 left-1/2 -translate-x-1/2 bg-black/60 text-white text-xs px-4 py-2 rounded-lg">
                    Cliquez sur un slot ci-dessous pour capturer
                  </div>
                )}
              </div>
            )}

            {/* Grille des slots */}
            <div className="grid grid-cols-5 gap-2 sm:gap-3 mb-5">
              {Array.from({ length: MAX_IMAGES }).map((_, idx) => (
                <div key={idx} className="relative">
                  <div
                    onClick={() => handleSlotClick(idx)}
                    className={`aspect-square rounded-xl border-2 border-dashed flex flex-col items-center justify-center cursor-pointer transition-all overflow-hidden select-none
                      ${previews[idx] ? 'border-primary bg-primary/5' : ''}
                      ${activeSlot === idx ? 'border-primary ring-2 ring-primary/30 bg-primary/5' : ''}
                      ${!previews[idx] && activeSlot !== idx ? 'border-surface-border hover:border-primary/50 bg-surface-light' : ''}
                    `}
                  >
                    {previews[idx] ? (
                      <>
                        <img src={previews[idx]} alt={`Vue ${idx + 1}`} className="w-full h-full object-cover" />
                        <button
                          onClick={(e) => { e.stopPropagation(); clearSlot(idx); if (activeSlot === idx) setActiveSlot(null); }}
                          className="absolute top-1 right-1 w-6 h-6 bg-red-500 text-white rounded-full text-xs flex items-center justify-center hover:bg-red-600 z-10"
                        >✕</button>
                      </>
                    ) : (
                      <>
                        <i className={`fa-solid ${webcamActive ? 'fa-camera' : 'fa-folder-open'} text-xl mb-1 ${activeSlot === idx ? 'text-primary' : 'text-gray-400'}`}></i>
                        <span className="text-[10px] text-gray-400">{VIEW_ANGLES[idx]}</span>
                      </>
                    )}
                  </div>
                  {/* Input fichier caché */}
                  <input
                    id={`img-input-${idx}`}
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => handleFileChange(e, idx)}
                  />
                </div>
              ))}
            </div>

            {/* Compteur */}
            <p className="text-center text-sm text-gray-500 mb-4">
              <span className={`font-bold ${filledCount > 0 ? 'text-primary' : 'text-gray-400'}`}>{filledCount}</span>/{MAX_IMAGES} photos
              {filledCount > 0 && (
                <span className="ml-2 text-xs text-gray-400">
                  → ~{filledCount * 9} embeddings générés automatiquement
                </span>
              )}
            </p>

            {/* Option force retrain */}
            <label className="flex items-start gap-3 p-3 bg-amber-50 border border-amber-200 rounded-xl mb-5 cursor-pointer hover:bg-amber-100 transition-all">
              <input
                type="checkbox"
                checked={forceRetrain}
                onChange={(e) => setForceRetrain(e.target.checked)}
                className="mt-0.5 w-4 h-4 accent-amber-500"
              />
              <div>
                <p className="text-sm font-medium text-amber-800">
                  <i className="fa-solid fa-rotate-right mr-1.5"></i>Réentraîner depuis zéro
                </p>
                <p className="text-xs text-amber-600 mt-0.5">
                  Cochez si l'apparence du produit a changé. Les anciens embeddings seront supprimés
                  et remplacés par les nouvelles photos.
                </p>
              </div>
            </label>

            {/* Bouton entraîner */}
            <button
              onClick={handleTrain}
              disabled={filledCount === 0 || loading}
              className="w-full btn-primary text-lg !py-4 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? (
                <span className="flex items-center justify-center gap-2">
                  <span className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                  Envoi des photos…
                </span>
              ) : (
                <>
                  <i className="fa-solid fa-paper-plane mr-2"></i>
                  Envoyer à l&apos;entraînement ({filledCount} photo{filledCount > 1 ? 's' : ''})
                </>
              )}
            </button>
            <p className="text-center text-xs text-gray-400 mt-2">
              <i className="fa-solid fa-circle-info mr-1"></i>
              L&apos;entraînement se lance en arrière-plan — vous pouvez ajouter d&apos;autres produits immédiatement.
            </p>
          </div>
        </div>
      </div>
    );
  }

  // ────────────────────────────────────────────────────────────
  //  MODE CRÉATION / ÉDITION
  // ────────────────────────────────────────────────────────────

  return (
    <div className="min-h-screen bg-surface-light p-3 sm:p-4 lg:p-6">
      <div className="max-w-2xl mx-auto">
        <button onClick={() => navigate('/admin/products')}
          className="text-sm text-gray-500 hover:text-gray-700 mb-4 flex items-center gap-1">
          <i className="fa-solid fa-arrow-left mr-1"></i> Retour aux produits
        </button>

        <div className="card">
          <div className="text-center mb-8">
            <div className="w-16 h-16 bg-primary/10 rounded-2xl flex items-center justify-center mx-auto mb-3">
              {editId
                ? <i className="fa-solid fa-pen-to-square text-2xl text-primary"></i>
                : <i className="fa-solid fa-plus-circle text-2xl text-primary"></i>
              }
            </div>
            <h1 className="text-2xl font-bold text-gray-800">
              {editId ? 'Modifier le Produit' : 'Nouveau Produit'}
            </h1>
            <p className="text-gray-500 mt-1 text-sm">
              {editId
                ? 'Modifiez les informations du produit'
                : 'Remplissez les infos puis prenez les photos pour entraîner l\'IA'}
            </p>
          </div>

          <form onSubmit={handleProductSubmit} className="space-y-5">
            <div>
              <label className="block text-sm font-medium text-gray-600 mb-1.5">Nom du produit *</label>
              <input type="text" className="input-field" placeholder="ex: Jus d'orange 1L"
                value={product.name}
                onChange={(e) => setProduct({ ...product, name: e.target.value })}
                required />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-600 mb-1.5">Prix (FCFA) *</label>
                <input type="number" step="0.01" min="0" className="input-field" placeholder="0.00"
                  value={product.price}
                  onChange={(e) => setProduct({ ...product, price: e.target.value })}
                  required />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-600 mb-1.5">Stock</label>
                <input type="number" min="0" className="input-field" placeholder="0"
                  value={product.stock_quantity}
                  onChange={(e) => setProduct({ ...product, stock_quantity: e.target.value })} />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-600 mb-1.5">Catégorie</label>
              <input type="text" className="input-field" placeholder="ex: Boissons, Fruits…"
                value={product.category}
                onChange={(e) => setProduct({ ...product, category: e.target.value })} />
            </div>

            <button type="submit" disabled={loading}
              className="w-full btn-primary text-lg !py-3.5 disabled:opacity-50">
              {loading ? 'Enregistrement…' : editId ? 'Mettre à jour' : 'Créer le produit'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};

export default AddProduct;
