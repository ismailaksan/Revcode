import { useState } from 'react';
import { motion } from 'framer-motion';
import { Award, Database, Layers, ShieldCheck, SlidersHorizontal } from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { EnginePayload } from '../types';

interface EngineViewProps {
  engine: EnginePayload | null;
  onUpdateSettings: (patch: {
    decision_threshold?: number;
    qa_budget_pct?: number;
    active_engine_mode?: 'nasa_core' | 'custom';
    selected_model?: string;
  }) => void;
}

export function EngineView({ engine, onUpdateSettings }: EngineViewProps) {
  const [localThreshold, setLocalThreshold] = useState<number | null>(null);
  const [localBudget, setLocalBudget] = useState<number | null>(null);

  if (!engine) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-500">
        Model telemetrisi yükleniyor...
      </div>
    );
  }

  const th = localThreshold ?? engine.decision_threshold;
  const budget = localBudget ?? engine.qa_budget_pct;
  const tm = engine.threshold_metrics;
  const totalVal = Math.max(1, tm.tn + tm.fp + tm.fn + tm.tp);
  const maxGlobalShap = Math.max(
    ...engine.global_shap.map((g) => g.mean_abs_shap),
    0.001
  );

  const policyLabel =
    th < 0.38
      ? 'Agresif Yakalama (Yüksek Recall)'
      : th <= 0.62
      ? 'Dengeli Kalite Politikası'
      : 'Seçici İnceleme (Düşük Yanlış Alarm)';

  return (
    <div className="space-y-6">
      {/* Engine Header & Active Mode Switcher */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs"
      >
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-0.5 text-xs font-semibold text-emerald-700">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>
              {engine.is_pretrained ? 'Doğrulanmış Çekirdek Motor' : 'Özel Kalibre Edilmiş Motor'}
            </span>
          </div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
            {engine.engine_title} — {engine.champion_model}
          </h1>
          <p className="text-xs text-slate-600 sm:text-sm">
            <span className="font-mono-num font-semibold text-slate-800">
              {engine.total_training_modules.toLocaleString('tr-TR')}
            </span>{' '}
            tekilleştirilmiş modül ({engine.n_splits}-katlı sızıntısız StratifiedKFold •{' '}
            <span className="font-mono-num">{engine.imbalance_strategy.toUpperCase()}</span>) üzerinde doğrulandı.
          </p>
        </div>

        {engine.has_custom_engine && (
          <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => onUpdateSettings({ active_engine_mode: 'nasa_core' })}
              className={`cursor-pointer rounded-lg px-3 py-1.5 text-xs font-semibold transition-all ${
                engine.active_engine_mode === 'nasa_core'
                  ? 'bg-white text-slate-900 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              NASA Core
            </button>
            <button
              type="button"
              onClick={() => onUpdateSettings({ active_engine_mode: 'custom' })}
              className={`cursor-pointer rounded-lg px-3 py-1.5 text-xs font-semibold transition-all ${
                engine.active_engine_mode === 'custom'
                  ? 'bg-white text-slate-900 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {engine.custom_engine_title ?? 'Özel Model'}
            </button>
          </div>
        )}
      </motion.div>

      {/* Interactive Threshold & QA Effort Budget Controls */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <SlidersHorizontal className="h-4 w-4 text-indigo-600" aria-hidden="true" />
              <span className="text-sm font-bold text-slate-900">Karar Eşiği (Threshold)</span>
            </div>
            <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 font-mono-num text-xs font-bold text-indigo-700">
              {(th * 100).toFixed(0)}% • {policyLabel}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Düşük eşik kaçan hataları (FN) azaltır; yüksek eşik yanlış alarmları (FP) düşürür.
          </p>
          <input
            type="range"
            min={0.05}
            max={0.95}
            step={0.01}
            value={th}
            onChange={(e) => setLocalThreshold(Number(e.target.value))}
            onMouseUp={() => {
              if (localThreshold !== null) {
                onUpdateSettings({ decision_threshold: localThreshold });
                setLocalThreshold(null);
              }
            }}
            onTouchEnd={() => {
              if (localThreshold !== null) {
                onUpdateSettings({ decision_threshold: localThreshold });
                setLocalThreshold(null);
              }
            }}
            className="revcode-slider mt-4 w-full"
          />
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-indigo-600" aria-hidden="true" />
              <span className="text-sm font-bold text-slate-900">
                QA İnceleme Bütçesi (Top-%k Efor)
              </span>
            </div>
            <span className="whitespace-nowrap rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 font-mono-num text-xs font-bold text-emerald-700">
              Top %{budget} → %{engine.effort_aware.capture_at_budget.toFixed(1)} ({engine.effort_aware.lift_at_budget.toFixed(2)}x)
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            En riskli %{budget}&apos;lik modül dilimi incelendiğinde yakalanan toplam hata oranı.
          </p>
          <input
            type="range"
            min={5}
            max={50}
            step={5}
            value={budget}
            onChange={(e) => setLocalBudget(Number(e.target.value))}
            onMouseUp={() => {
              if (localBudget !== null) {
                onUpdateSettings({ qa_budget_pct: localBudget });
                setLocalBudget(null);
              }
            }}
            onTouchEnd={() => {
              if (localBudget !== null) {
                onUpdateSettings({ qa_budget_pct: localBudget });
                setLocalBudget(null);
              }
            }}
            className="revcode-slider mt-4 w-full"
          />
        </div>
      </div>

      {/* 6 Out-of-Fold Validation KPIs */}
      <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 lg:grid-cols-6">
        {[
          { label: 'Recall', val: tm.recall.toFixed(3), sub: `TP: ${tm.tp}` },
          { label: 'Precision', val: tm.precision.toFixed(3), sub: `FP: ${tm.fp}` },
          { label: 'F1-Score', val: tm.f1.toFixed(3), sub: `FN: ${tm.fn}` },
          { label: 'ROC-AUC', val: tm.roc_auc.toFixed(3), sub: 'Sıralama Gücü' },
          { label: 'PR-AUC', val: tm.pr_auc.toFixed(3), sub: `Baz: ${engine.base_defect_rate.toFixed(2)}` },
          { label: 'Accuracy', val: tm.accuracy.toFixed(3), sub: `TN: ${tm.tn}` },
        ].map((m) => (
          <div
            key={m.label}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs"
          >
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {m.label}
            </div>
            <div className="mt-1.5 font-mono-num text-xl font-bold text-slate-900">{m.val}</div>
            <div className="mt-0.5 font-mono-num text-xs text-slate-500">{m.sub}</div>
          </div>
        ))}
      </div>

      {/* 2x2 Analytical Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* 1. Crisp 2x2 Confusion Matrix Cards */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs">
          <h3 className="text-base font-bold text-slate-900">
            Hata Matrisi (Eşik = %{(tm.threshold * 100).toFixed(0)})
          </h3>
          <p className="mb-4 text-xs text-slate-500">
            Çapraz doğrulama (out-of-fold) tahminlerinin gerçek hata kayıtlarıyla karşılaştırması
          </p>

          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="text-xs font-semibold text-slate-500">Doğru Temiz (TN)</div>
              <div className="mt-1 font-mono-num text-2xl font-bold text-slate-900">
                {tm.tn.toLocaleString('tr-TR')}
              </div>
              <div className="mt-1 font-mono-num text-xs text-slate-500">
                %{((tm.tn / totalVal) * 100).toFixed(1)} toplam pay
              </div>
            </div>

            <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
              <div className="text-xs font-semibold text-amber-800">Yanlış Alarm (FP)</div>
              <div className="mt-1 font-mono-num text-2xl font-bold text-amber-900">
                {tm.fp.toLocaleString('tr-TR')}
              </div>
              <div className="mt-1 font-mono-num text-xs text-amber-700">
                %{((tm.fp / totalVal) * 100).toFixed(1)} fazladan inceleme
              </div>
            </div>

            <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-4">
              <div className="text-xs font-semibold text-rose-800">Kaçan Hata (FN)</div>
              <div className="mt-1 font-mono-num text-2xl font-bold text-rose-900">
                {tm.fn.toLocaleString('tr-TR')}
              </div>
              <div className="mt-1 font-mono-num text-xs text-rose-700">
                %{((tm.fn / totalVal) * 100).toFixed(1)} gözden kaçan risk
              </div>
            </div>

            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
              <div className="text-xs font-semibold text-emerald-800">Yakalanan Hata (TP)</div>
              <div className="mt-1 font-mono-num text-2xl font-bold text-emerald-900">
                {tm.tp.toLocaleString('tr-TR')}
              </div>
              <div className="mt-1 font-mono-num text-xs text-emerald-700">
                %{((tm.tp / totalVal) * 100).toFixed(1)} başarılı tespit
              </div>
            </div>
          </div>
        </div>

        {/* 2. Threshold Sensitivity FN vs FP Curve */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs">
          <h3 className="text-base font-bold text-slate-900">Eşik Hassasiyet Eğrisi (FN / FP)</h3>
          <p className="mb-4 text-xs text-slate-500">
            Karar eşiği değiştikçe kaçan hata ve yanlış alarm sayılarının değişimi
          </p>

          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={engine.threshold_tradeoff}
                margin={{ top: 8, right: 16, left: 0, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis
                  dataKey="threshold"
                  type="number"
                  domain={[0.05, 0.95]}
                  tick={{ fill: '#64748B', fontSize: 11 }}
                />
                <YAxis tick={{ fill: '#64748B', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FFFFFF',
                    borderColor: '#E2E8F0',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <ReferenceLine x={tm.threshold} stroke="#4F46E5" strokeDasharray="4 4" />
                <Line
                  type="monotone"
                  dataKey="fn"
                  name="Kaçan Hata (FN)"
                  stroke="#E11D48"
                  strokeWidth={2.4}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="fp"
                  name="Yanlış Alarm (FP)"
                  stroke="#D97706"
                  strokeWidth={2.4}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 3. Effort-Aware Cumulative Gain Chart */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-bold text-slate-900">
                Efor Odaklı Hata Yakalama Eğrisi
              </h3>
              <p className="text-xs text-slate-500">
                Top %20 modül incelendiğinde tüm hataların{' '}
                <strong className="text-slate-800">
                  %{engine.effort_aware.capture_at_20_pct.toFixed(1)}
                </strong>
                &apos;i yakalanır ({engine.effort_aware.lift_at_20_pct.toFixed(2)}x Lift)
              </p>
            </div>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={engine.effort_aware.curve}
                margin={{ top: 8, right: 16, left: -6, bottom: 4 }}
              >
                <defs>
                  <linearGradient id="gainGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#4F46E5" stopOpacity={0.22} />
                    <stop offset="95%" stopColor="#4F46E5" stopOpacity={0.01} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis
                  dataKey="inspected_pct"
                  type="number"
                  domain={[0, 100]}
                  unit="%"
                  tick={{ fill: '#64748B', fontSize: 11 }}
                />
                <YAxis domain={[0, 100]} unit="%" tick={{ fill: '#64748B', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FFFFFF',
                    borderColor: '#E2E8F0',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <ReferenceLine x={engine.qa_budget_pct} stroke="#059669" strokeDasharray="4 4" />
                <Area
                  type="monotone"
                  dataKey="captured_pct"
                  name="Revcode Yakalama (%)"
                  stroke="#4F46E5"
                  strokeWidth={2.6}
                  fill="url(#gainGrad)"
                />
                <Line
                  type="monotone"
                  dataKey="random_pct"
                  name="Rastgele İnceleme"
                  stroke="#94A3B8"
                  strokeDasharray="5 5"
                  dot={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 4. Global SHAP Drivers */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs">
          <h3 className="text-base font-bold text-slate-900">Global SHAP Metrik Etkisi</h3>
          <p className="mb-4 text-xs text-slate-500">
            Eğitim külliyatı genelinde hata olasılığını en çok belirleyen kod metrikleri
          </p>

          <div className="space-y-2.5">
            {engine.global_shap.slice(0, 8).map((item) => {
              const pct = Math.max(5, (item.mean_abs_shap / maxGlobalShap) * 100);
              const increases = item.direction.includes('Artırır');
              return (
                <div key={item.feature} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="truncate text-slate-700">
                      <strong className="font-mono-num text-slate-900">{item.feature}</strong> —{' '}
                      {item.description_tr}
                    </span>
                    <span className="font-mono-num font-semibold text-slate-600">
                      {item.mean_abs_shap.toFixed(4)}
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full ${
                        increases ? 'bg-indigo-600' : 'bg-emerald-500'
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Model Benchmark & Dataset Provenance Tables */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-7">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="flex items-center gap-2">
                <Award className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                <h3 className="text-base font-bold text-slate-900">
                  Algoritma Seçimi &amp; Karşılaştırma ({engine.n_splits}-Fold CV)
                </h3>
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                Aktif tahmin, SHAP ve What-If motorunu değiştirmek için istediğiniz modeli seçin
              </p>
            </div>
          </div>
          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500">
                <tr>
                  <th className="px-3.5 py-2.5 font-semibold">Model</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">PR-AUC</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">ROC-AUC</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">F1</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">Recall</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">Precision</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold">Durum</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono-num">
                {engine.comparison.map((row) => {
                  const isActive = row.Model === engine.champion_model;
                  const cvLeader = row.Model === (engine.cv_winner_model ?? engine.comparison[0]?.Model);
                  const canSelect =
                    !engine.available_models || engine.available_models.includes(row.Model);
                  return (
                    <tr
                      key={row.Model}
                      onClick={() => {
                        if (!isActive && canSelect) {
                          onUpdateSettings({ selected_model: row.Model });
                        }
                      }}
                      className={`transition-colors ${
                        isActive
                          ? 'bg-indigo-50/60'
                          : canSelect
                          ? 'cursor-pointer hover:bg-slate-50'
                          : ''
                      }`}
                    >
                      <td className="px-3.5 py-2.5 font-sans font-semibold text-slate-900">
                        <span>{row.Model}</span>
                        {cvLeader && (
                          <span className="ml-2 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-700">
                            ★ En Yüksek PR-AUC
                          </span>
                        )}
                      </td>
                      <td className="px-3.5 py-2.5 text-right font-bold text-slate-900">
                        {row['PR-AUC'].toFixed(3)}
                      </td>
                      <td className="px-3.5 py-2.5 text-right text-slate-700">
                        {row['ROC-AUC'].toFixed(3)}
                      </td>
                      <td className="px-3.5 py-2.5 text-right text-slate-700">
                        {row['F1-Score'].toFixed(3)}
                      </td>
                      <td className="px-3.5 py-2.5 text-right text-slate-700">
                        {row.Recall.toFixed(3)}
                      </td>
                      <td className="px-3.5 py-2.5 text-right text-slate-700">
                        {row.Precision.toFixed(3)}
                      </td>
                      <td className="px-3.5 py-2.5 text-right font-sans">
                        {isActive ? (
                          <span className="inline-flex items-center rounded-full border border-indigo-200 bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white shadow-2xs">
                            Aktif Motor
                          </span>
                        ) : canSelect ? (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onUpdateSettings({ selected_model: row.Model });
                            }}
                            className="inline-flex cursor-pointer items-center rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 shadow-2xs transition-colors hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
                          >
                            Aktif Et
                          </button>
                        ) : (
                          <span className="text-[11px] text-slate-400">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-5">
          <div className="mb-3 flex items-center gap-2">
            <Database className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            <h3 className="text-base font-bold text-slate-900">Eğitim Veri Kaynakları</h3>
          </div>
          <div className="space-y-2.5">
            {engine.corpus_repos.map((repo) => (
              <div
                key={repo.name}
                className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/80 px-3.5 py-2.5"
              >
                <div className="min-w-0">
                  <div className="font-mono-num text-xs font-bold text-slate-900">{repo.name}</div>
                  <div className="truncate text-xs text-slate-500">{repo.description_tr}</div>
                </div>
                <div className="shrink-0 text-right font-mono-num text-xs">
                  <div className="font-semibold text-slate-800">
                    {repo.clean_rows.toLocaleString('tr-TR')} modül
                  </div>
                  <div className="text-slate-500">
                    %{(repo.defect_rate * 100).toFixed(1)} hata
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
