import { useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  Play,
  RotateCcw,
  UploadCloud,
} from 'lucide-react';
import { studioInspectCsv, studioTrainEngine } from '../api';
import type { EnginePayload, StudioInspectResponse, WorkspacePayload } from '../types';

interface StudioViewProps {
  engine: EnginePayload | null;
  onEngineUpdated: (nextEngine: EnginePayload, nextWorkspace: WorkspacePayload) => void;
  onSwitchMode: (mode: 'nasa_core' | 'custom') => void;
}

export function StudioView({ engine, onEngineUpdated, onSwitchMode }: StudioViewProps) {
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [staged, setStaged] = useState<StudioInspectResponse | null>(null);
  const [engineTitle, setEngineTitle] = useState('Özel Kurumsal Model');
  const [targetCol, setTargetCol] = useState('');
  const [selectedFeatures, setSelectedFeatures] = useState<string[]>([]);
  const [strategy, setStrategy] = useState<'smote' | 'class_weight' | 'none'>('smote');
  const [nSplits, setNSplits] = useState(5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handleInspectFile = async (file: File) => {
    setBusy(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const info = await studioInspectCsv(file);
      setStaged(info);
      setTargetCol(info.suggested_target);
      setSelectedFeatures(info.suggested_features);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'CSV incelenirken hata oluştu.');
    } finally {
      setBusy(false);
    }
  };

  const toggleFeature = (col: string) => {
    setSelectedFeatures((prev) =>
      prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]
    );
  };

  const handleTrain = async () => {
    if (!staged) return;
    if (!selectedFeatures.length) {
      setError('En az bir sayısal metrik sütunu seçmelisiniz.');
      return;
    }
    setBusy(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const res = await studioTrainEngine({
        engine_title: engineTitle,
        target_column: targetCol,
        feature_columns: selectedFeatures,
        imbalance_strategy: strategy,
        n_splits: nSplits,
        activate_immediately: true,
      });
      onEngineUpdated(res.active_engine, res.workspace);
      setSuccessMsg(
        `${res.trained_engine.engine_title} (${res.trained_engine.champion_model}) başarıyla eğitildi ve aktif tahmin motoru olarak ayarlandı.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Model eğitimi başarısız oldu.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Studio Header Card */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs"
      >
        <div className="max-w-2xl space-y-1.5">
          <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-0.5 text-xs font-semibold text-slate-700">
            <Cpu className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
            <span>Gelişmiş Kalibrasyon Stüdyosu</span>
          </div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
            Kendi geçmiş hata kayıtlarınızla özel model eğitin
          </h1>
          <p className="text-xs leading-relaxed text-slate-600 sm:text-sm">
            Revcode varsayılan olarak hazır NASA Core motoruyla çalışır. Kurumunuza ait etiketli (hata/temiz sütunu bulunan) geçmiş metrik veriniz varsa burada özel bir motor eğitip tek tıkla devreye alabilirsiniz.
          </p>
        </div>

        {engine?.active_engine_mode === 'custom' && (
          <button
            type="button"
            onClick={() => onSwitchMode('nasa_core')}
            className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 shadow-2xs transition-colors hover:bg-slate-50 sm:text-sm"
          >
            <RotateCcw className="h-4 w-4 text-slate-500" aria-hidden="true" />
            <span>Varsayılan NASA Core Motoruna Dön</span>
          </button>
        )}
      </motion.div>

      {/* Step 1: Upload Labeled CSV */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs">
        <input
          ref={fileRef}
          type="file"
          accept=".csv"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleInspectFile(f);
            e.target.value = '';
          }}
        />

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              1. Etiketli Eğitim Veri Seti (.csv)
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Sayısal yazılım metriklerini ve ikili hata etiketini (ör. defects, bug, problems) içeren CSV yükleyin.
            </p>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={() => fileRef.current?.click()}
            className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-slate-800 disabled:opacity-50"
          >
            <UploadCloud className="h-4 w-4" aria-hidden="true" />
            <span>{staged ? 'Farklı CSV Seç' : 'Eğitim CSV Dosyası Yükle'}</span>
          </button>
        </div>

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
            <span>{error}</span>
          </div>
        )}

        {successMsg && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
            <span>{successMsg}</span>
          </div>
        )}

        {/* Step 2: Schema & Pipeline Configuration */}
        {staged && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-6 space-y-6 border-t border-slate-100 pt-6"
          >
            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
              <span className="rounded-lg bg-slate-100 px-2.5 py-1 font-mono-num font-semibold text-slate-800">
                {staged.filename}
              </span>
              <span>•</span>
              <span className="font-mono-num">{staged.row_count} satır algılandı</span>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Model Başlığı</label>
                <input
                  type="text"
                  value={engineTitle}
                  onChange={(e) => setEngineTitle(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:bg-white focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Hedef (Hata) Sütunu
                </label>
                <select
                  value={targetCol}
                  onChange={(e) => {
                    const nextTarget = e.target.value;
                    setTargetCol(nextTarget);
                    setSelectedFeatures((prev) => prev.filter((c) => c !== nextTarget));
                  }}
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:bg-white focus:outline-none"
                >
                  {staged.columns.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Sınıf Dengesizliği Stratejisi
                </label>
                <select
                  value={strategy}
                  onChange={(e) =>
                    setStrategy(e.target.value as 'smote' | 'class_weight' | 'none')
                  }
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:bg-white focus:outline-none"
                >
                  <option value="smote">SMOTE + StandardScaler</option>
                  <option value="class_weight">Dengeli Sınıf Ağırlığı</option>
                  <option value="none">Yalnızca StandardScaler</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  StratifiedKFold (k = {nSplits})
                </label>
                <input
                  type="range"
                  min={3}
                  max={10}
                  step={1}
                  value={nSplits}
                  onChange={(e) => setNSplits(Number(e.target.value))}
                  className="revcode-slider mt-3.5 w-full"
                />
              </div>
            </div>

            {/* Feature Column Chips */}
            <div>
              <div className="mb-2 flex items-center justify-between">
                <label className="text-xs font-semibold text-slate-700">
                  Eğitime Dahil Edilecek Sayısal Metrikler ({selectedFeatures.length} seçili)
                </label>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {staged.columns
                  .filter((c) => c !== targetCol && c !== staged.detected_id_column)
                  .map((col) => {
                    const active = selectedFeatures.includes(col);
                    return (
                      <button
                        key={col}
                        type="button"
                        onClick={() => toggleFeature(col)}
                        className={`cursor-pointer rounded-lg border px-2.5 py-1 font-mono-num text-xs font-medium transition-colors ${
                          active
                            ? 'border-indigo-200 bg-indigo-50 text-indigo-800'
                            : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50'
                        }`}
                      >
                        {col}
                      </button>
                    );
                  })}
              </div>
            </div>

            <div className="flex justify-end">
              <button
                type="button"
                disabled={busy}
                onClick={handleTrain}
                className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-indigo-700 disabled:opacity-50"
              >
                <Play className="h-4 w-4" aria-hidden="true" />
                <span>
                  {busy
                    ? '3 Algoritma Çapraz Doğrulamayla Eğitiliyor...'
                    : 'Modeli Eğit ve Etkinleştir'}
                </span>
              </button>
            </div>
          </motion.div>
        )}
      </div>
    </div>
  );
}
