import React, { useRef, useEffect, useCallback, useState } from 'react';
import Webcam from 'react-webcam';
import { getWsUrl } from '../services/api';

// Palette de couleurs distinctes pour les boîtes
const BOX_COLORS = [
  '#16a34a', '#f97316', '#a855f7', '#eab308',
  '#ef4444', '#06b6d4', '#ec4899', '#3b82f6',
];

const CameraFeed = ({ onDetections, isActive, setIsActive }) => {
  const webcamRef  = useRef(null);
  const canvasRef  = useRef(null);
  const wsRef      = useRef(null);
  const sendTimer  = useRef(null);
  const detectionsRef = useRef([]);     // dernières détections (pas de re-render)
  const animRef    = useRef(null);
  const reconnectTimer = useRef(null);
  const isActiveRef = useRef(false);
  const [wsStatus, setWsStatus] = useState('disconnected');
  const [message, setMessage]   = useState('');

  // Keep ref in sync
  useEffect(() => { isActiveRef.current = isActive; }, [isActive]);

  // ── Dessin des boîtes sur le canvas (requestAnimationFrame) ──── //
  const drawBoxes = useCallback(() => {
    const canvas = canvasRef.current;
    const video  = webcamRef.current?.video;
    if (!canvas || !video) { animRef.current = requestAnimationFrame(drawBoxes); return; }

    const dw = video.videoWidth  || video.offsetWidth  || canvas.width;
    const dh = video.videoHeight || video.offsetHeight || canvas.height;

    // Adapter le canvas à la taille réelle du container
    const rect = canvas.parentElement.getBoundingClientRect();
    if (canvas.width !== rect.width || canvas.height !== rect.height) {
      canvas.width  = rect.width;
      canvas.height = rect.height;
    }

    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const dets = detectionsRef.current;
    dets.forEach((det, i) => {
      const color = BOX_COLORS[i % BOX_COLORS.length];
      const bboxes = det.bboxes || [det.bbox].filter(Boolean);
      bboxes.forEach((bbox, bboxIdx) => {
        if (!bbox) return;
        const [x1n, y1n, x2n, y2n] = bbox;
        // Indicateur centré compact — le bbox du backend = région de crop,
        // on affiche un carré de taille fixe centré sur la détection
        const cxn = (x1n + x2n) / 2;
        const cyn = (y1n + y2n) / 2;
        const iWn = 0.22;  // 22% de la largeur du canvas
        const iHn = 0.28;  // 28% de la hauteur du canvas
        const ix1 = Math.max(0, (cxn - iWn / 2)) * canvas.width;
        const iy1 = Math.max(0, (cyn - iHn / 2)) * canvas.height;
        const iw  = iWn * canvas.width;
        const ih  = iHn * canvas.height;

        ctx.strokeStyle = color;
        ctx.lineWidth   = 2.5;
        ctx.strokeRect(ix1, iy1, iw, ih);

        // Label uniquement sur la 1ère boîte de chaque produit
        if (bboxIdx === 0) {
          const count  = det.count || 1;
          const prefix = count > 1 ? `${count}\u00d7 ` : '';
          const label  = `${prefix}${det.product_name}  ${Math.round(det.similarity * 100)}%`;
          ctx.font      = 'bold 12px system-ui, sans-serif';
          const tw      = ctx.measureText(label).width;
          const th      = 16;
          const lx      = ix1;
          const ly      = iy1 > th + 4 ? iy1 - 4 : iy1 + ih + th + 4;
          ctx.fillStyle = color;
          ctx.fillRect(lx, ly - th, tw + 8, th + 4);
          ctx.fillStyle = '#ffffff';
          ctx.fillText(label, lx + 4, ly - 2);
        }
      });
    });

    animRef.current = requestAnimationFrame(drawBoxes);
  }, []);

  // ── WebSocket ─────────────────────────────────────────────────── //
  const connectWebSocket = useCallback(() => {
    // Fermer proprement toute connexion précédente
    if (wsRef.current) {
      try { wsRef.current.close(); } catch (_) {}
      wsRef.current = null;
    }

    const url = getWsUrl();
    console.log('[CameraFeed] Connecting WS:', url);
    let ws;
    try {
      ws = new WebSocket(url);
    } catch (e) {
      console.error('[CameraFeed] WS creation failed:', e);
      setWsStatus('error');
      return;
    }

    ws.onopen = () => {
      console.log('[CameraFeed] WS connected');
      setWsStatus('connected');
      setMessage('');
      clearTimeout(reconnectTimer.current);
    };

    ws.onclose = (ev) => {
      console.log('[CameraFeed] WS closed:', ev.code, ev.reason);
      setWsStatus('disconnected');
      // Auto-reconnect si toujours actif
      if (isActiveRef.current) {
        reconnectTimer.current = setTimeout(() => {
          console.log('[CameraFeed] Auto-reconnecting...');
          connectWebSocket();
        }, 2000);
      }
    };

    ws.onerror = (ev) => {
      console.error('[CameraFeed] WS error:', ev);
      setWsStatus('error');
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.detections !== undefined) {
          detectionsRef.current = data.detections;
          onDetections(data.detections);
        }
        if (data.message) setMessage(data.message);
      } catch (e) {
        console.error('WS parse error:', e);
      }
    };

    wsRef.current = ws;
  }, [onDetections]);

  // ── Envoi de frame vers le backend ────────────────────────────── //
  const sendFrame = useCallback(() => {
    if (!webcamRef.current || wsRef.current?.readyState !== WebSocket.OPEN) return;
    const img = webcamRef.current.getScreenshot();
    if (img) wsRef.current.send(JSON.stringify({ type: 'frame', data: img }));
  }, []);

  // ── Cycle de vie ─────────────────────────────────────────────── //
  useEffect(() => {
    if (isActive) {
      connectWebSocket();
      sendTimer.current = setInterval(sendFrame, 150);
      animRef.current   = requestAnimationFrame(drawBoxes);
    } else {
      clearInterval(sendTimer.current);
      sendTimer.current = null;
      clearTimeout(reconnectTimer.current);
      if (wsRef.current) { wsRef.current.onclose = null; wsRef.current.close(); wsRef.current = null; }
      cancelAnimationFrame(animRef.current);
      detectionsRef.current = [];
      const canvas = canvasRef.current;
      if (canvas) canvas.getContext('2d').clearRect(0, 0, canvas.width, canvas.height);
      setWsStatus('disconnected');
    }
    return () => {
      clearInterval(sendTimer.current);
      clearTimeout(reconnectTimer.current);
      cancelAnimationFrame(animRef.current);
      if (wsRef.current) { wsRef.current.onclose = null; wsRef.current.close(); wsRef.current = null; }
    };
  }, [isActive]);  // eslint-disable-line react-hooks/exhaustive-deps

  const statusColors = { connected: 'bg-primary', disconnected: 'bg-gray-400', error: 'bg-red-500' };
  const statusLabels = { connected: 'Connecté',   disconnected: 'Déconnecté',  error: 'Erreur' };

  return (
    <div className="flex flex-col h-full">
      {/* Status bar */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <div className={`w-3 h-3 rounded-full ${statusColors[wsStatus]} ${wsStatus === 'connected' ? 'animate-pulse-green' : ''}`}></div>
          <span className="text-sm text-gray-600">{statusLabels[wsStatus]}</span>
        </div>
        <button
          onClick={() => setIsActive(!isActive)}
          className={`text-sm font-medium px-4 py-1.5 rounded-lg transition-all ${
            isActive ? 'bg-red-100 text-red-600 hover:bg-red-200' : 'bg-primary/10 text-primary hover:bg-primary/20'
          }`}
        >
          {isActive ? <><i className="fa-solid fa-stop mr-1.5"></i>Arrêter</> : <><i className="fa-solid fa-play mr-1.5"></i>Démarrer</>}
        </button>
      </div>

      {/* Camera view */}
      <div className="relative flex-1 bg-gray-900 rounded-2xl overflow-hidden min-h-[250px] sm:min-h-[350px]">
        {isActive ? (
          <>
            {/* Webcam toujours en temps réel (30fps) */}
            <Webcam
              ref={webcamRef}
              audio={false}
              screenshotFormat="image/jpeg"
              screenshotQuality={0.30}
              videoConstraints={{ facingMode: 'environment', width: 320, height: 240 }}
              className="absolute inset-0 w-full h-full object-cover"
            />
            {/* Canvas pour les boîtes (mis à jour en temps réel client-side) */}
            <canvas
              ref={canvasRef}
              className="absolute inset-0 w-full h-full"
              style={{ zIndex: 2, pointerEvents: 'none' }}
            />
            {message && (
              <div className="absolute bottom-4 left-4 right-4 bg-black/70 text-white text-sm py-2 px-4 rounded-lg" style={{ zIndex: 3 }}>
                {message}
              </div>
            )}
          </>
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-white/70">
            <i className="fa-solid fa-video-slash text-4xl sm:text-5xl mb-4"></i>
            <p className="text-base sm:text-lg font-medium">Caméra inactive</p>
            <p className="text-xs sm:text-sm mt-1">Cliquez sur "Démarrer" pour commencer la détection</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default CameraFeed;
