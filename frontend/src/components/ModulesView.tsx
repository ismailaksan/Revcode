import { useEffect, useMemo, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle,
  CheckCircle2,
  Code2,
  Download,
  Flame,
  GitBranch,
  RotateCcw,
  Scale,
  Search,
  Sliders,
  Sparkles,
  TrendingDown,
} from 'lucide-react';
import { fetchModuleDetail, simulateWhatIf } from '../api';
import type {
  ModuleDetailPayload,
  RiskTier,
  WhatIfResponse,
  WorkspacePayload,
} from '../types';
import { RiskBadge } from './RiskBadge';

interface ModulesViewProps {
  workspace: WorkspacePayload | null;
  selectedRowIndex: number | null;
  onSelectRowIndex: (idx: number) => void;
  onGoToAnalyze: () => void;
  onToggleLanguageNormalization: (enabled: boolean) => void;
}

type InspectorSubTab = 'shap' | 'whatif' | 'code';

export function ModulesView({
  workspace,
  selectedRowIndex,
  onSelectRowIndex,
  onGoToAnalyze,
  onToggleLanguageNormalization,
}: ModulesViewProps) {
  const [query, setQuery] = useState('');
  const [tierFilter, setTierFilter] = useState<'ALL' | 'FLAGGED' | 'HOTSPOT' | RiskTier>('ALL');
  const [langFilter, setLangFilter] = useState<string>('ALL');
  const [subTab, setSubTab] = useState<InspectorSubTab>('shap');
  const [detail, setDetail] = useState<ModuleDetailPayload | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [sliderValues, setSliderValues] = useState<Record<string, number>>({});
  const [whatIfResult, setWhatIfResult] = useState<WhatIfResponse | null>(null);

  const modules = workspace?.modules ?? [];
  const activeThresholdPct = Math.round((workspace?.decision_threshold ?? 0.5) * 100);
  const flaggedCount =
    workspace?.flagged_above_threshold_count ?? modules.filter((m) => m.flagged_at_threshold).length;
  const hotspotCount = workspace?.hotspot_count ?? modules.filter((m) => m.is_hotspot).length;
  const langNormOn = workspace?.language_normalization ?? true;
  const langBreakdown = workspace?.language_breakdown ?? [];
  const isCodeWorkspace =
    workspace?.source_kind === 'python_code' || workspace?.source_kind === 'polyglot_code';

  // Reset language filter if workspace changes and no longer contains that language
  useEffect(() => {
    if (langFilter !== 'ALL' && !langBreakdown.some((l) => l.language === langFilter)) {
      setLangFilter('ALL');
    }
  }, [langBreakdown, langFilter]);

  const filteredModules = useMemo(() => {
    return modules.filter((m) => {
      if (langFilter !== 'ALL' && m.language !== langFilter) return false;
      if (tierFilter === 'FLAGGED' && !m.flagged_at_threshold) return false;
      if (tierFilter === 'HOTSPOT' && !m.is_hotspot) return false;
      if (
        tierFilter !== 'ALL' &&
        tierFilter !== 'FLAGGED' &&
        tierFilter !== 'HOTSPOT' &&
        m.risk_tier !== tierFilter
      ) {
        return false;
      }
      if (query.trim() && !m.module_id.toLowerCase().includes(query.trim().toLowerCase())) {
        return false;
      }
      return true;
    });
  }, [modules, langFilter, tierFilter, query]);

  // Auto-select highest-risk module when workspace loads
  useEffect(() => {
    if (
      modules.length > 0 &&
      (selectedRowIndex === null || !modules.some((m) => m.row_index === selectedRowIndex))
    ) {
      onSelectRowIndex(modules[0].row_index);
    }
  }, [modules, selectedRowIndex, onSelectRowIndex]);

  // Fetch Local SHAP & What-If bounds when selected module or workspace normalization changes
  useEffect(() => {
    if (!workspace?.has_workspace || selectedRowIndex === null) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setDetailLoading(true);

    fetchModuleDetail(selectedRowIndex)
      .then((res) => {
        if (cancelled) return;
        setDetail(res);
        const initialSliders: Record<string, number> = {};
        res.what_if_sliders.forEach((s) => {
          initialSliders[s.feature] = s.current_value;
        });
        setSliderValues(initialSliders);
        setWhatIfResult(null);
      })
      .catch(() => {
        if (!cancelled) setDetail(null);
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [workspace, selectedRowIndex]);

  // Live debounced What-If simulation
  useEffect(() => {
    if (!detail || Object.keys(sliderValues).length === 0) return;
    const timer = window.setTimeout(() => {
      simulateWhatIf(detail.row_index, sliderValues)
        .then((res) => setWhatIfResult(res))
        .catch(() => {});
    }, 110);
    return () => window.clearTimeout(timer);
  }, [detail, sliderValues]);

  if (!workspace?.has_workspace || modules.length === 0) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center shadow-2xs">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl border border-slate-200 bg-slate-50">
          <Code2 className="h-6 w-6 text-indigo-600" aria-hidden="true" />
        </div>
        <h2 className="mt-4 text-lg font-bold text-slate-900">Henüz taranmış modül bulunmuyor</h2>
        <p className="mx-auto mt-1.5 max-w-md text-sm text-slate-600">
          Modül bazlı SHAP açıklamalarını, Git süreç geçmişini ve canlı refactoring simülatörünü kullanmak için önce kod paketi, Git deposu veya metrik tablosu analiz edin.
        </p>
        <button
          type="button"
          onClick={onGoToAnalyze}
          className="mt-5 inline-flex cursor-pointer items-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-slate-800"
        >
          Analiz Ekranına Dön
        </button>
      </div>
    );
  }

  const maxAbsShap = Math.max(
    ...(detail?.local_shap.map((item) => Math.abs(item.shap_value)) ?? [0.01]),
    0.01
  );

  const computeRealisticTarget = (s: {
    feature: string;
    current_value: number;
    min_value: number;
    max_value: number;
    is_integer: boolean;
  }) => {
    let rawTarget = s.current_value * 0.7;
    if (s.feature === 'l') {
      // Halstead Level = 1 / Difficulty; 30% lower difficulty raises level by 1/0.7
      rawTarget = s.current_value / 0.7;
    } else if (s.feature === 'lOComment') {
      // Refactoring preserves existing documentation/comments
      rawTarget = s.current_value;
    }
    const clamped = Math.min(s.max_value, Math.max(s.min_value, rawTarget));
    return s.is_integer ? Math.round(clamped) : Number(clamped.toFixed(4));
  };

  const applyRealisticRefactorPreset = () => {
    if (!detail) return;
    const next: Record<string, number> = {};
    detail.what_if_sliders.forEach((s) => {
      next[s.feature] = computeRealisticTarget(s);
    });
    setSliderValues(next);
  };

  const resetSliders = () => {
    if (!detail) return;
    const next: Record<string, number> = {};
    detail.what_if_sliders.forEach((s) => {
      next[s.feature] = s.current_value;
    });
    setSliderValues(next);
  };

  const origPct = whatIfResult?.original_pct ?? detail?.risk_pct ?? 0;
  const simPct = whatIfResult?.simulated_pct ?? detail?.risk_pct ?? 0;
  const deltaPts = whatIfResult?.delta_pct_pts ?? 0;

  return (
    <div className="space-y-4">
      {/* Filter, Normalization & Export Bar */}
      <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-1 flex-wrap items-center gap-3">
            <div className="relative min-w-[210px] flex-1 sm:max-w-xs">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Modül veya dosya ara..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pr-3 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap items-center gap-1 rounded-xl border border-slate-200 bg-slate-100/80 p-1">
              {(
                workspace.has_git_metrics
                  ? (['ALL', 'FLAGGED', 'HOTSPOT', 'Yüksek', 'Orta', 'Düşük'] as const)
                  : (['ALL', 'FLAGGED', 'Yüksek', 'Orta', 'Düşük'] as const)
              ).map((tier) => (
                <button
                  key={tier}
                  type="button"
                  onClick={() => setTierFilter(tier)}
                  className={`cursor-pointer rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                    tierFilter === tier
                      ? 'bg-white text-slate-900 shadow-2xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {tier === 'ALL'
                    ? `Tümü (${modules.length})`
                    : tier === 'FLAGGED'
                    ? `Eşik Üstü ≥%${activeThresholdPct} (${flaggedCount})`
                    : tier === 'HOTSPOT'
                    ? `Git Hotspot (${hotspotCount})`
                    : tier}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {isCodeWorkspace && (
              <button
                type="button"
                onClick={() => onToggleLanguageNormalization(!langNormOn)}
                className={`inline-flex cursor-pointer items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition-colors ${
                  langNormOn
                    ? 'border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100'
                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                }`}
              >
                <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Dil Normalizasyonu: {langNormOn ? 'Açık' : 'Kapalı'}</span>
              </button>
            )}

            <a
              href="/api/workspace/export-csv?only_above_threshold=true"
              className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-semibold text-indigo-700 shadow-2xs transition-colors hover:bg-indigo-100 sm:text-sm"
              title={`Yalnızca aktif karar eşiğinin (≥%${activeThresholdPct}) üzerindeki modülleri indir`}
            >
              <Download className="h-4 w-4" aria-hidden="true" />
              <span>Eşik Üstü CSV ({flaggedCount})</span>
            </a>

            <a
              href="/api/workspace/export-csv"
              className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white shadow-2xs transition-colors hover:bg-slate-800 sm:text-sm"
            >
              <Download className="h-4 w-4" aria-hidden="true" />
              <span>Tüm Liste (.csv)</span>
            </a>
          </div>
        </div>

        {/* Polyglot Language Filter Bar */}
        {langBreakdown.length > 1 && (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2.5 text-xs">
            <span className="mr-1 font-semibold text-slate-500">Dil Filtresi:</span>
            <button
              type="button"
              onClick={() => setLangFilter('ALL')}
              className={`cursor-pointer rounded-lg border px-2.5 py-1 font-semibold transition-colors ${
                langFilter === 'ALL'
                  ? 'border-slate-900 bg-slate-900 text-white'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100'
              }`}
            >
              Tüm Diller ({modules.length})
            </button>
            {langBreakdown.map((lb) => (
              <button
                key={lb.language}
                type="button"
                onClick={() => setLangFilter(lb.language)}
                className={`cursor-pointer rounded-lg border px-2.5 py-1 font-mono-num font-semibold transition-colors ${
                  langFilter === lb.language
                    ? 'border-indigo-600 bg-indigo-600 text-white'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                {lb.language} ({lb.count})
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Master-Detail Split Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Master Ranked List */}
        <div className="rounded-2xl border border-slate-200 bg-white shadow-2xs lg:col-span-5">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Öncelik Sıralaması ({filteredModules.length})
            </span>
            <span className="text-xs text-slate-400">
              {workspace.has_git_metrics ? 'Birleşik Risk' : 'Risk Skoru'}
            </span>
          </div>

          <div className="max-h-[660px] divide-y divide-slate-100 overflow-y-auto p-2">
            {filteredModules.map((mod) => {
              const isSelected = mod.row_index === selectedRowIndex;
              return (
                <button
                  key={mod.row_index}
                  type="button"
                  onClick={() => onSelectRowIndex(mod.row_index)}
                  className={`flex w-full cursor-pointer flex-col gap-2 rounded-xl p-3.5 text-left transition-all ${
                    isSelected
                      ? 'border border-indigo-200 bg-indigo-50/55 shadow-2xs'
                      : 'border border-transparent hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="font-mono-num text-xs font-semibold text-slate-400">
                        #{mod.rank}
                      </span>
                      <span className="truncate font-mono-num text-sm font-semibold text-slate-900">
                        {mod.module_id}
                      </span>
                    </div>
                    <span className="font-mono-num text-sm font-bold text-slate-900">
                      %{mod.risk_pct.toFixed(1)}
                    </span>
                  </div>

                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${Math.min(100, Math.max(3, mod.risk_pct))}%` }}
                      transition={{ duration: 0.4, ease: 'easeOut' }}
                      className={`h-full rounded-full ${
                        mod.risk_tier === 'Yüksek'
                          ? 'bg-rose-500'
                          : mod.risk_tier === 'Orta'
                          ? 'bg-amber-500'
                          : 'bg-emerald-500'
                      }`}
                    />
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                    <div className="flex flex-wrap items-center gap-2 font-mono-num">
                      {mod.language && mod.language !== 'Tablosal' && (
                        <span className="rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                          {mod.language}
                        </span>
                      )}
                      {mod.loc !== null && <span>LOC {mod.loc}</span>}
                      {mod.vg !== null && <span>v(g) {mod.vg}</span>}
                      {mod.git_meta && <span>{mod.git_meta.commit_count}c</span>}
                      {mod.is_hotspot && (
                        <span className="inline-flex items-center gap-0.5 rounded border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                          <Flame className="h-2.5 w-2.5 text-amber-600" aria-hidden="true" />
                          Hotspot
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                          mod.flagged_at_threshold
                            ? 'border-indigo-200 bg-indigo-50 text-indigo-700'
                            : 'border-slate-200 bg-slate-50 text-slate-600'
                        }`}
                      >
                        {mod.flagged_at_threshold ? 'Eşik Üstü' : 'Temiz'}
                      </span>
                      <RiskBadge tier={mod.risk_tier} />
                    </div>
                  </div>
                </button>
              );
            })}

            {filteredModules.length === 0 && (
              <div className="p-8 text-center text-sm text-slate-500">
                Filtreyle eşleşen modül bulunamadı.
              </div>
            )}
          </div>
        </div>

        {/* Right Detail Inspector */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-7">
          {detailLoading || !detail ? (
            <div className="flex h-96 items-center justify-center text-sm text-slate-500">
              Modül analizi yükleniyor...
            </div>
          ) : (
            <AnimatePresence mode="wait">
              <motion.div
                key={detail.row_index}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.22 }}
                className="space-y-5"
              >
                {/* Selected Module Header */}
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                        Seçili Modül İncelemesi
                      </span>
                      {detail.language && detail.language !== 'Tablosal' && (
                        <span className="rounded-md border border-indigo-200 bg-indigo-50 px-2 py-0.5 font-mono-num text-[11px] font-semibold text-indigo-700">
                          {detail.language}
                          {detail.language_normalization_active &&
                          detail.language_verbosity &&
                          detail.language_verbosity > 1.01
                            ? ` • Kalibrasyon ÷${detail.language_verbosity.toFixed(2)}x`
                            : ''}
                        </span>
                      )}
                      {detail.language_percentile !== null &&
                        detail.language_percentile !== undefined && (
                          <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono-num text-[11px] text-slate-600">
                            Dil İçi Yüzdelik: %{detail.language_percentile.toFixed(0)}
                          </span>
                        )}
                    </div>
                    <h2 className="font-mono-num text-lg font-bold text-slate-900">
                      {detail.module_id}
                    </h2>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="text-right">
                      <div className="text-xs text-slate-500">
                        {detail.git_meta ? 'Birleşik Risk' : 'Tahmini Risk'}
                      </div>
                      <div className="font-mono-num text-xl font-bold text-slate-900">
                        %{detail.risk_pct.toFixed(1)}
                      </div>
                    </div>
                    {(() => {
                      const isAbove =
                        modules.find((m) => m.row_index === detail.row_index)?.flagged_at_threshold ??
                        detail.risk_pct >= activeThresholdPct;
                      return (
                        <span
                          className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-semibold ${
                            isAbove
                              ? 'border-indigo-200 bg-indigo-50 text-indigo-700'
                              : 'border-slate-200 bg-slate-50 text-slate-600'
                          }`}
                        >
                          {isAbove ? 'Eşik Üstü' : 'Temiz'}
                        </span>
                      );
                    })()}
                    <RiskBadge tier={detail.risk_tier} />
                  </div>
                </div>

                {/* Git Process + Static ML Score Fusion Banner (when Git history exists) */}
                {detail.git_meta && (
                  <div className="rounded-xl border border-slate-200 bg-slate-50/90 p-3.5">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800">
                        <GitBranch className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
                        <span>Statik Kod + Git Süreç Füzyonu</span>
                      </span>
                      {detail.git_meta.is_hotspot && (
                        <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800">
                          <Flame className="h-3 w-3 text-amber-600" aria-hidden="true" />
                          <span>Yüksek Sirkülasyonlu Git Hotspot</span>
                        </span>
                      )}
                    </div>

                    <div className="mt-2.5 grid grid-cols-2 gap-2.5 sm:grid-cols-5 font-mono-num text-xs">
                      <div className="rounded-lg border border-slate-200 bg-white px-2.5 py-2">
                        <div className="text-[10px] font-sans text-slate-500">Statik ML</div>
                        <div className="mt-0.5 font-bold text-slate-900">
                          %{(detail.static_risk_pct ?? detail.risk_pct).toFixed(1)}
                        </div>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-white px-2.5 py-2">
                        <div className="text-[10px] font-sans text-slate-500">Git Süreç</div>
                        <div className="mt-0.5 font-bold text-indigo-700">
                          %{detail.git_meta.process_risk_pct.toFixed(1)}
                        </div>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-white px-2.5 py-2">
                        <div className="text-[10px] font-sans text-slate-500">Commit / Yazar</div>
                        <div className="mt-0.5 font-bold text-slate-900">
                          {detail.git_meta.commit_count} / {detail.git_meta.unique_authors} kişi
                        </div>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-white px-2.5 py-2">
                        <div className="text-[10px] font-sans text-slate-500">Kod Churn</div>
                        <div className="mt-0.5 font-bold text-slate-900">
                          {detail.git_meta.churn_lines} satır
                        </div>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-white px-2.5 py-2 col-span-2 sm:col-span-1">
                        <div className="text-[10px] font-sans text-slate-500">Son Değişiklik</div>
                        <div className="mt-0.5 font-bold text-slate-900">
                          {detail.git_meta.days_since_last_commit} gün önce
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {/* Inspector Sub-Tabs */}
                <div className="flex flex-wrap gap-1.5 rounded-xl border border-slate-200 bg-slate-100/80 p-1">
                  {[
                    { id: 'shap' as const, label: 'SHAP Kök Neden', icon: Sparkles },
                    { id: 'whatif' as const, label: 'What-If Refactoring', icon: Sliders },
                    {
                      id: 'code' as const,
                      label: detail.code_detail ? 'Kod & Fonksiyonlar' : 'Tüm Metrikler',
                      icon: Code2,
                    },
                  ].map((t) => {
                    const Icon = t.icon;
                    const active = subTab === t.id;
                    return (
                      <button
                        key={t.id}
                        type="button"
                        onClick={() => setSubTab(t.id)}
                        className={`flex flex-1 cursor-pointer items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-all sm:text-sm ${
                          active
                            ? 'bg-white text-slate-900 shadow-2xs'
                            : 'text-slate-600 hover:text-slate-900'
                        }`}
                      >
                        <Icon className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                        <span>{t.label}</span>
                      </button>
                    );
                  })}
                </div>

                {/* SUB-TAB 1: LOCAL SHAP */}
                {subTab === 'shap' && (
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                      <span>
                        Statik ML skoruna (<strong>%{(detail.static_risk_pct ?? detail.risk_pct).toFixed(1)}</strong>) en çok etki eden metrikler:
                      </span>
                      <div className="flex items-center gap-3">
                        <span className="inline-flex items-center gap-1 font-semibold text-rose-700">
                          <span className="h-2 w-2 rounded-full bg-rose-500" /> + Riski Artıran
                        </span>
                        <span className="inline-flex items-center gap-1 font-semibold text-emerald-700">
                          <span className="h-2 w-2 rounded-full bg-emerald-500" /> - Riski Düşüren
                        </span>
                      </div>
                    </div>

                    <div className="space-y-2.5">
                      {detail.local_shap.map((item, idx) => {
                        const isPos = item.shap_value >= 0;
                        const widthPct = Math.min(
                          100,
                          Math.max(4, (Math.abs(item.shap_value) / maxAbsShap) * 100)
                        );
                        return (
                          <div
                            key={item.feature}
                            className="rounded-xl border border-slate-100 bg-slate-50/70 px-3.5 py-2.5"
                          >
                            <div className="flex items-center justify-between gap-2 text-xs">
                              <div className="truncate">
                                <span className="font-mono-num font-bold text-slate-900">
                                  {item.feature}
                                </span>
                                <span className="ml-1.5 font-mono-num text-slate-500">
                                  = {Number(item.raw_value.toFixed(2))}
                                </span>
                                <span className="ml-2 text-slate-500">
                                  ({item.description_tr})
                                </span>
                              </div>
                              <span
                                className={`shrink-0 font-mono-num font-bold ${
                                  isPos ? 'text-rose-600' : 'text-emerald-600'
                                }`}
                              >
                                {isPos ? '+' : ''}
                                {item.shap_value.toFixed(4)}
                              </span>
                            </div>

                            <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-200/70">
                              <motion.div
                                initial={{ width: 0 }}
                                animate={{ width: `${widthPct}%` }}
                                transition={{ delay: idx * 0.03, duration: 0.35, ease: 'easeOut' }}
                                className={`h-full rounded-full ${
                                  isPos ? 'bg-rose-500' : 'bg-emerald-500'
                                }`}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* SUB-TAB 2: WHAT-IF REFACTORING SIMULATOR */}
                {subTab === 'whatif' && (
                  <div className="space-y-5">
                    <div className="rounded-xl border border-slate-200 bg-slate-50/90 p-4">
                      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                        <div className="rounded-lg border border-slate-200 bg-white p-3.5 text-center">
                          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                            Mevcut Risk
                          </div>
                          <div className="mt-1 font-mono-num text-2xl font-bold text-slate-900">
                            %{origPct.toFixed(1)}
                          </div>
                        </div>

                        <div className="rounded-lg border border-indigo-200 bg-white p-3.5 text-center shadow-2xs">
                          <div className="text-[11px] font-semibold uppercase tracking-wider text-indigo-600">
                            Refactoring Sonrası
                          </div>
                          <div
                            className={`mt-1 font-mono-num text-2xl font-bold ${
                              deltaPts < -0.05
                                ? 'text-emerald-600'
                                : deltaPts > 0.05
                                ? 'text-rose-600'
                                : 'text-slate-900'
                            }`}
                          >
                            %{simPct.toFixed(1)}
                          </div>
                        </div>

                        <div className="flex flex-col items-center justify-center rounded-lg border border-slate-200 bg-white p-3.5 text-center">
                          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                            Net Değişim
                          </div>
                          <div
                            className={`mt-1 inline-flex items-center gap-1 font-mono-num text-lg font-bold ${
                              deltaPts <= 0 ? 'text-emerald-600' : 'text-rose-600'
                            }`}
                          >
                            <TrendingDown className="h-4 w-4" aria-hidden="true" />
                            <span>
                              {deltaPts > 0 ? '+' : ''}
                              {deltaPts.toFixed(1)} puan
                            </span>
                          </div>
                        </div>
                      </div>

                      <div className="mt-4">
                        <div className="relative h-3 w-full overflow-hidden rounded-full bg-gradient-to-r from-emerald-200 via-amber-200 to-rose-200">
                          <motion.div
                            animate={{ width: `${Math.min(100, Math.max(0, simPct))}%` }}
                            transition={{ type: 'spring', stiffness: 260, damping: 28 }}
                            className="h-full rounded-full bg-indigo-600"
                          />
                          <div
                            title={`Mevcut Risk: %${origPct.toFixed(1)}`}
                            style={{ left: `${Math.min(99, Math.max(1, origPct))}%` }}
                            className="absolute top-0 bottom-0 w-1 bg-slate-900"
                          />
                        </div>
                        <div className="mt-1 flex justify-between font-mono-num text-[11px] text-slate-500">
                          <span>%0 Düşük</span>
                          <span>%35 Orta</span>
                          <span>%65 Yüksek</span>
                          <span>%100</span>
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={applyRealisticRefactorPreset}
                        className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-2xs transition-colors hover:bg-indigo-700"
                        title="Karmaşıklık ve boyut metriklerini mevcut değer üzerinden kademeli olarak %30 azaltır"
                      >
                        <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Gerçekçi Refactoring (-%30 Azalt)</span>
                      </button>
                      <button
                        type="button"
                        onClick={resetSliders}
                        className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50"
                      >
                        <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Sıfırla</span>
                      </button>
                    </div>

                    <div className="space-y-4">
                      {detail.what_if_sliders.map((spec) => {
                        const val = sliderValues[spec.feature] ?? spec.current_value;
                        const target30 = computeRealisticTarget(spec);
                        return (
                          <div
                            key={spec.feature}
                            className="rounded-xl border border-slate-200/90 bg-white p-3.5"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                              <div>
                                <span className="font-mono-num font-bold text-slate-900">
                                  {spec.feature}
                                </span>
                                <span className="ml-1.5 text-slate-500">
                                  — {spec.description_tr}
                                </span>
                              </div>
                              <div className="font-mono-num text-xs">
                                <span className="text-slate-400">
                                  Mevcut: {Number(spec.current_value.toFixed(2))} | -%30 Hedef:{' '}
                                  {spec.is_integer ? target30 : Number(target30.toFixed(2))}
                                </span>
                                <span className="ml-2 rounded-md bg-indigo-50 px-2 py-0.5 font-bold text-indigo-700">
                                  {spec.is_integer ? Math.round(val) : Number(val.toFixed(2))}
                                </span>
                              </div>
                            </div>
                            <input
                              type="range"
                              min={spec.min_value}
                              max={spec.max_value}
                              step={spec.step}
                              value={val}
                              onChange={(e) => {
                                const parsed = Number(e.target.value);
                                setSliderValues((prev) => ({
                                  ...prev,
                                  [spec.feature]: spec.is_integer ? Math.round(parsed) : parsed,
                                }));
                              }}
                              className="revcode-slider mt-2.5 w-full"
                            />
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* SUB-TAB 3: POLYGLOT AST DETAILS & ALL 21 METRICS */}
                {subTab === 'code' && (
                  <div className="space-y-5">
                    {detail.code_detail && (
                      <>
                        <div className="grid grid-cols-3 gap-3">
                          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-center">
                            <div className="text-[11px] font-semibold text-slate-500">
                              Bakım İndeksi (MI)
                            </div>
                            <div className="mt-1 font-mono-num text-lg font-bold text-slate-900">
                              {detail.code_detail.maintainability_index} ({detail.code_detail.maintainability_rank})
                            </div>
                          </div>
                          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-center">
                            <div className="text-[11px] font-semibold text-slate-500">
                              Maks. Karmaşıklık
                            </div>
                            <div className="mt-1 font-mono-num text-lg font-bold text-slate-900">
                              v(g) = {detail.code_detail.max_function_cc}
                            </div>
                          </div>
                          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-center">
                            <div className="text-[11px] font-semibold text-slate-500">
                              Fonksiyon Sayısı
                            </div>
                            <div className="mt-1 font-mono-num text-lg font-bold text-slate-900">
                              {detail.code_detail.function_count}
                            </div>
                          </div>
                        </div>

                        <div className="space-y-2">
                          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                            İyileştirme Önerileri
                          </div>
                          {detail.code_detail.recommendations.map((rec) => {
                            const clean = rec.includes('sağlıklı sınırlarda');
                            return (
                              <div
                                key={rec}
                                className={`flex items-start gap-2.5 rounded-xl border p-3 text-xs leading-relaxed ${
                                  clean
                                    ? 'border-emerald-200 bg-emerald-50/70 text-emerald-900'
                                    : 'border-amber-200 bg-amber-50/70 text-amber-900'
                                }`}
                              >
                                {clean ? (
                                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                                ) : (
                                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                                )}
                                <span>{rec}</span>
                              </div>
                            );
                          })}
                        </div>

                        {detail.code_detail.functions.length > 0 && (
                          <div className="overflow-x-auto rounded-xl border border-slate-200">
                            <table className="w-full text-left text-xs">
                              <thead className="bg-slate-50 text-slate-500">
                                <tr>
                                  <th className="px-3.5 py-2.5 font-semibold">Fonksiyon</th>
                                  <th className="px-3.5 py-2.5 font-semibold">Satır</th>
                                  <th className="px-3.5 py-2.5 font-semibold">v(g)</th>
                                  <th className="px-3.5 py-2.5 font-semibold">Sınıf</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-100 font-mono-num">
                                {detail.code_detail.functions.map((fn) => (
                                  <tr key={`${fn['Fonksiyon / Metot']}-${fn['Başlangıç Satırı']}`}>
                                    <td className="px-3.5 py-2 font-semibold text-slate-900">
                                      {fn['Fonksiyon / Metot']}
                                    </td>
                                    <td className="px-3.5 py-2 text-slate-500">
                                      L{fn['Başlangıç Satırı']} ({fn['Satır Uzunluğu']} satır)
                                    </td>
                                    <td className="px-3.5 py-2 font-bold text-slate-900">
                                      {fn['Karmaşıklık v(g)']}
                                    </td>
                                    <td className="px-3.5 py-2">
                                      <span className="rounded-md bg-slate-100 px-2 py-0.5 font-bold text-slate-700">
                                        {fn['Risk Sınıfı (A-F)']}
                                      </span>
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )}
                      </>
                    )}

                    {/* All Metric Measurements (Raw vs Calibrated) */}
                    <div>
                      <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Ölçülen Kod Metrikleri ({detail.all_metrics.length})
                      </div>
                      <div className="max-h-64 overflow-y-auto rounded-xl border border-slate-200">
                        <table className="w-full text-left text-xs">
                          <thead className="sticky top-0 bg-slate-50 text-slate-500">
                            <tr>
                              <th className="px-3.5 py-2 font-semibold">Metrik</th>
                              <th className="px-3.5 py-2 font-semibold">Açıklama</th>
                              <th className="px-3.5 py-2 text-right font-semibold">Ham Ölçüm</th>
                              <th className="px-3.5 py-2 text-right font-semibold">Kalibre</th>
                              <th className="px-3.5 py-2 text-right font-semibold">Temiz Ref.</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {detail.all_metrics.map((m) => (
                              <tr key={m.feature}>
                                <td className="px-3.5 py-2 font-mono-num font-semibold text-slate-900">
                                  {m.feature}
                                </td>
                                <td className="px-3.5 py-2 text-slate-600">{m.description_tr}</td>
                                <td className="px-3.5 py-2 text-right font-mono-num text-slate-600">
                                  {Number((m.raw_value ?? m.value).toFixed(2))}
                                </td>
                                <td className="px-3.5 py-2 text-right font-mono-num font-semibold text-slate-900">
                                  {Number(m.value.toFixed(2))}
                                </td>
                                <td className="px-3.5 py-2 text-right font-mono-num text-slate-500">
                                  {Number(m.clean_median.toFixed(2))}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      {detail.code_detail && detail.code_detail.source_code && (
                        <div className="mt-4">
                          <div className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                            Kaynak Kod Önizleme
                          </div>
                          <pre className="max-h-60 overflow-auto rounded-xl border border-slate-200 bg-slate-950 p-3.5 font-mono-num text-xs leading-relaxed text-slate-100">
                            {detail.code_detail.source_code}
                          </pre>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </motion.div>
            </AnimatePresence>
          )}
        </div>
      </div>
    </div>
  );
}
