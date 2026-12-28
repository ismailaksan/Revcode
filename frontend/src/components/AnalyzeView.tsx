import { useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Code2,
  FileSpreadsheet,
  Flame,
  FolderArchive,
  GitBranch,
  Globe,
  RotateCcw,
  Scale,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { EnginePayload, WorkspaceModuleItem, WorkspacePayload } from '../types';
import { RiskBadge } from './RiskBadge';

const POLYGLOT_ACCEPT =
  '.py,.c,.h,.cpp,.cc,.cxx,.hpp,.hh,.java,.ts,.tsx,.js,.jsx,.mjs,.go,.cs,.rs,.kt,.php,.rb,.zip';

interface AnalyzeViewProps {
  engine: EnginePayload | null;
  workspace: WorkspacePayload | null;
  loading: boolean;
  error: string | null;
  onScanCodeFiles: (files: File[]) => void;
  onScanGitTarget: (target: string) => void;
  onScanCsvFile: (file: File) => void;
  onLoadSamplePolyglot: () => void;
  onLoadSampleProject: () => void;
  onLoadSampleCsv: () => void;
  onResetWorkspace: () => void;
  onToggleLanguageNormalization: (enabled: boolean) => void;
  onInspectModule: (rowIndex: number) => void;
  onOpenModulesTab: () => void;
}

export function AnalyzeView({
  engine,
  workspace,
  loading,
  error,
  onScanCodeFiles,
  onScanGitTarget,
  onScanCsvFile,
  onLoadSamplePolyglot,
  onLoadSampleProject,
  onLoadSampleCsv,
  onResetWorkspace,
  onToggleLanguageNormalization,
  onInspectModule,
  onOpenModulesTab,
}: AnalyzeViewProps) {
  const [inputMode, setInputMode] = useState<'code' | 'git' | 'csv'>('code');
  const [gitInput, setGitInput] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const codeInputRef = useRef<HTMLInputElement | null>(null);
  const csvInputRef = useRef<HTMLInputElement | null>(null);

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    const dropped = Array.from(e.dataTransfer.files);
    if (!dropped.length) return;

    const first = dropped[0].name.toLowerCase();
    if (first.endsWith('.csv')) {
      setInputMode('csv');
      onScanCsvFile(dropped[0]);
    } else {
      setInputMode('code');
      onScanCodeFiles(dropped);
    }
  };

  const hasWs = Boolean(workspace?.has_workspace && workspace.modules);
  const modules: WorkspaceModuleItem[] = workspace?.modules ?? [];
  const topModules = modules.slice(0, 6);
  const langNormOn = workspace?.language_normalization ?? engine?.language_normalization ?? true;
  const langBreakdown = workspace?.language_breakdown ?? [];
  const isCodeWorkspace =
    workspace?.source_kind === 'python_code' || workspace?.source_kind === 'polyglot_code';

  const tierChartData = hasWs
    ? [
        { name: 'Yüksek Risk', count: workspace?.high_risk_count ?? 0, color: '#E11D48' },
        { name: 'Orta Risk', count: workspace?.medium_risk_count ?? 0, color: '#D97706' },
        { name: 'Düşük Risk', count: workspace?.low_risk_count ?? 0, color: '#059669' },
      ]
    : [];

  return (
    <div className="space-y-8">
      {/* Hero + Polyglot / Git / CSV Input Card */}
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: 'easeOut' }}
        className="relative overflow-hidden rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs sm:p-8"
      >
        <div className="pointer-events-none absolute -top-24 -right-24 h-64 w-64 rounded-full bg-gradient-to-br from-cyan-400/10 via-blue-500/10 to-violet-500/10 blur-2xl" />

        <div className="relative flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
          <div className="max-w-2xl space-y-2.5">
            <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-semibold text-slate-700">
              <img src="/revcode-mark.png" alt="" aria-hidden="true" className="h-3.5 w-3.5" />
              <span>Çok Dilli (Polyglot) Kod Kalitesi ve Git Süreç Zekâsı</span>
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Hata riskini yayından önce tespit edin, inceleme eforunu odaklayın.
            </h1>
            <p className="text-sm leading-relaxed text-slate-600 sm:text-base">
              Python, C/C++, TypeScript, Java, Go, C# kaynak kodlarınızı, Git deponuzu veya metrik tablolarınızı tarayın.{' '}
              <span className="font-semibold text-slate-800">
                {engine ? `${engine.total_training_modules.toLocaleString('tr-TR')} modüllük` : 'Hazır'}
              </span>{' '}
              motor, dil bazlı normalizasyon ve Git süreç metrikleriyle adil önceliklendirme üretir.
            </p>
          </div>

          {/* 3-Way Mode Switcher */}
          <div className="flex shrink-0 flex-wrap self-start rounded-xl border border-slate-200 bg-slate-100/80 p-1 lg:self-center">
            {[
              { id: 'code' as const, label: 'Çok Dilli Kod / ZIP', icon: Code2 },
              { id: 'git' as const, label: 'Git Repo / Klasör', icon: GitBranch },
              { id: 'csv' as const, label: 'Metrik CSV', icon: FileSpreadsheet },
            ].map((tab) => {
              const Icon = tab.icon;
              const active = inputMode === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setInputMode(tab.id)}
                  className={`relative flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-colors sm:text-sm ${
                    active ? 'text-slate-900' : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="analyze-mode-pill"
                      transition={{ type: 'spring', stiffness: 450, damping: 34 }}
                      className="absolute inset-0 rounded-lg border border-slate-200/80 bg-white shadow-2xs"
                    />
                  )}
                  <span className="relative z-10 flex items-center gap-1.5">
                    <Icon className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                    <span>{tab.label}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Mode 1 & 3: File Dropzone | Mode 2: Git URL / Local Repo Input */}
        {inputMode === 'git' ? (
          <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50/80 p-6 sm:p-7">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div className="flex items-start gap-3.5">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white shadow-2xs">
                  <GitBranch className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                </div>
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    GitHub / GitLab Depo Adresi veya Yerel Klasör Yolu
                  </h2>
                  <p className="mt-0.5 text-xs leading-relaxed text-slate-600 sm:text-sm">
                    Tüm dillerdeki kaynak dosyaları tarar ve <code className="rounded bg-slate-200/70 px-1 py-0.5 text-xs">git log</code>{' '}
                    üzerinden commit sıklığı, geliştirici sayısı ve kod sirkülasyonunu (churn) birleşik riske dahil eder.
                  </p>
                </div>
              </div>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (gitInput.trim()) onScanGitTarget(gitInput.trim());
              }}
              className="mt-4 flex flex-col gap-2.5 sm:flex-row"
            >
              <input
                type="text"
                value={gitInput}
                onChange={(e) => setGitInput(e.target.value)}
                placeholder="https://github.com/kullanici/proje  veya  C:\projeler\servis-adi"
                className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 font-mono-num text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={loading || !gitInput.trim()}
                className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition-all hover:bg-slate-800 disabled:opacity-50"
              >
                <GitBranch className="h-4 w-4" aria-hidden="true" />
                <span>{loading ? 'Depo Taranıyor...' : 'Git Deposunu Analiz Et'}</span>
              </button>
              <button
                type="button"
                disabled={loading}
                onClick={() => onScanGitTarget('.')}
                className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-2xs transition-all hover:border-slate-300 hover:bg-slate-50 disabled:opacity-50"
              >
                <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                <span>Bu Projeyi Tara (Revcode Git)</span>
              </button>
            </form>
          </div>
        ) : (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            className={`mt-6 rounded-xl border-2 border-dashed p-6 transition-all duration-200 sm:p-8 ${
              dragActive
                ? 'border-indigo-500 bg-indigo-50/50 scale-[1.005]'
                : 'border-slate-200 bg-slate-50/70 hover:border-slate-300 hover:bg-slate-50'
            }`}
          >
            <input
              ref={codeInputRef}
              type="file"
              accept={POLYGLOT_ACCEPT}
              multiple
              className="hidden"
              onChange={(e) => {
                const selected = Array.from(e.target.files ?? []);
                if (selected.length) onScanCodeFiles(selected);
                e.target.value = '';
              }}
            />
            <input
              ref={csvInputRef}
              type="file"
              accept=".csv"
              className="hidden"
              onChange={(e) => {
                const selected = e.target.files?.[0];
                if (selected) onScanCsvFile(selected);
                e.target.value = '';
              }}
            />

            <div className="flex flex-col items-center justify-between gap-6 lg:flex-row">
              <div className="flex items-start gap-4">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white shadow-2xs">
                  {inputMode === 'code' ? (
                    <FolderArchive className="h-6 w-6 text-indigo-600" aria-hidden="true" />
                  ) : (
                    <UploadCloud className="h-6 w-6 text-indigo-600" aria-hidden="true" />
                  )}
                </div>
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    {inputMode === 'code'
                      ? 'Kaynak kod dosyalarını veya çok dilli .zip arşivini sürükleyin'
                      : 'Modül metriklerini içeren .csv dosyasını sürükleyin'}
                  </h2>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600 sm:text-sm">
                    {inputMode === 'code'
                      ? 'Desteklenen diller: Python, C, C++, Java, TypeScript, JavaScript, Go, C#, Rust, Kotlin, PHP, Ruby (.git klasörlü ZIP arşivlerinde Git geçmişi otomatik okunur).'
                      : 'Etiketsiz veya etiketli PROMISE / SonarQube / Lizard metrik tabloları doğrudan analiz edilir.'}
                  </p>
                </div>
              </div>

              <div className="flex w-full flex-wrap items-center gap-2.5 lg:w-auto lg:justify-end">
                <button
                  type="button"
                  disabled={loading}
                  onClick={() =>
                    inputMode === 'code' ? codeInputRef.current?.click() : csvInputRef.current?.click()
                  }
                  className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition-all hover:bg-slate-800 disabled:opacity-50"
                >
                  <UploadCloud className="h-4 w-4" aria-hidden="true" />
                  <span>{loading ? 'Analiz Ediliyor...' : 'Dosya Seç'}</span>
                </button>

                {inputMode === 'code' ? (
                  <>
                    <button
                      type="button"
                      disabled={loading}
                      onClick={onLoadSamplePolyglot}
                      className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-2.5 text-sm font-semibold text-indigo-800 shadow-2xs transition-all hover:bg-indigo-100/70 disabled:opacity-50"
                    >
                      <Globe className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                      <span>Çok Dilli + Git Örneği</span>
                    </button>
                    <button
                      type="button"
                      disabled={loading}
                      onClick={onLoadSampleProject}
                      className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm font-semibold text-slate-700 shadow-2xs transition-all hover:border-slate-300 hover:bg-slate-50 disabled:opacity-50"
                    >
                      <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                      <span>Python Örneği</span>
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    disabled={loading}
                    onClick={onLoadSampleCsv}
                    className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-2xs transition-all hover:border-slate-300 hover:bg-slate-50 disabled:opacity-50"
                  >
                    <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                    <span>Örnek Metrik CSV Yükle</span>
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {error && (
          <div className="mt-4 flex items-center gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}
      </motion.section>

      {/* Active Workspace Analytics Overview */}
      {hasWs && workspace && (
        <motion.section
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="space-y-5"
        >
          {/* Workspace Metadata & Polyglot / Git Strip */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-3.5 shadow-2xs">
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <span className="inline-flex items-center gap-1.5 font-semibold text-slate-900">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                {workspace.source_label}
              </span>
              <span className="text-slate-300">•</span>
              <span className="text-xs text-slate-600">
                Motor:{' '}
                <strong className="font-semibold text-slate-800">
                  {workspace.engine_used_title} ({workspace.engine_used_model})
                </strong>
              </span>
              {workspace.has_git_metrics && (
                <>
                  <span className="text-slate-300">•</span>
                  <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                    <Flame className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                    <span>Git Süreç Füzyonu Aktif ({workspace.hotspot_count ?? 0} Hotspot)</span>
                  </span>
                </>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {isCodeWorkspace && (
                <button
                  type="button"
                  onClick={() => onToggleLanguageNormalization(!langNormOn)}
                  className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
                    langNormOn
                      ? 'border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100'
                      : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                  }`}
                  title="C++/Java gibi uzun söz dizimli dillerin satır ve hacim şişkinliğini dil katsayısına göre dengeler"
                >
                  <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Dil Normalizasyonu: {langNormOn ? 'Açık' : 'Kapalı'}</span>
                </button>
              )}

              <button
                type="button"
                onClick={onResetWorkspace}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Temizle</span>
              </button>
              <button
                type="button"
                onClick={onOpenModulesTab}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-2xs transition-colors hover:bg-indigo-700"
              >
                <span>Tüm Modülleri İncele</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          {/* Polyglot Language Breakdown Strip */}
          {langBreakdown.length > 0 && isCodeWorkspace && (
            <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200/80 bg-slate-50/80 px-4 py-2.5 text-xs">
              <span className="font-semibold text-slate-600">Dil Dağılımı &amp; Kalibrasyon:</span>
              {langBreakdown.map((lb) => (
                <span
                  key={lb.language}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-mono-num text-slate-700 shadow-2xs"
                >
                  <strong className="font-semibold text-slate-900">{lb.language}</strong>
                  <span className="text-slate-400">({lb.count})</span>
                  <span className="text-slate-500">Ort. %{lb.avg_risk_pct.toFixed(1)}</span>
                  {langNormOn && lb.verbosity_factor > 1.01 && (
                    <span className="rounded bg-indigo-50 px-1.5 py-0.2 text-[10px] font-semibold text-indigo-700">
                      ÷{lb.verbosity_factor.toFixed(2)}x
                    </span>
                  )}
                </span>
              ))}
            </div>
          )}

          {workspace.engine_fallback_notice && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-800">
              {workspace.engine_fallback_notice}
            </div>
          )}

          {/* 4 Bento KPI Tiles */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                label: 'Taranan Modül',
                value: `${workspace.total_modules ?? 0}`,
                sub:
                  workspace.source_kind === 'polyglot_code'
                    ? `${langBreakdown.length} Farklı Programlama Dili`
                    : workspace.source_kind === 'python_code'
                    ? 'Python AST + Radon'
                    : 'Tablosal Metrik',
                accent: 'border-t-slate-900',
              },
              {
                label: 'Yüksek Riskli Modül',
                value: `${workspace.high_risk_count ?? 0}`,
                sub: workspace.has_git_metrics
                  ? `${workspace.hotspot_count ?? 0} tanesi Git Hotspot`
                  : 'Olasılık ≥ %65',
                accent: 'border-t-rose-500',
              },
              {
                label: 'Eşik Üstü İnceleme',
                value: `${workspace.flagged_above_threshold_count ?? 0}`,
                sub: `Aktif Eşik ≥ %${((workspace.decision_threshold ?? 0.5) * 100).toFixed(0)}`,
                accent: 'border-t-indigo-600',
              },
              {
                label: 'Ortalama Risk Skoru',
                value: `%${(workspace.average_risk_pct ?? 0).toFixed(1)}`,
                sub: `${workspace.low_risk_count ?? 0} modül düşük riskte`,
                accent: 'border-t-emerald-500',
              },
            ].map((kpi, idx) => (
              <motion.div
                key={kpi.label}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.05, duration: 0.3 }}
                className={`rounded-xl border border-slate-200 border-t-2 ${kpi.accent} bg-white p-5 shadow-2xs`}
              >
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  {kpi.label}
                </div>
                <div className="mt-2 font-mono-num text-2xl font-bold text-slate-900">
                  {kpi.value}
                </div>
                <div className="mt-1 text-xs text-slate-500">{kpi.sub}</div>
              </motion.div>
            ))}
          </div>

          {/* Priority Top Modules + Risk Tier Chart */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-7">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-slate-900">Öncelikli İnceleme Listesi</h3>
                  <p className="text-xs text-slate-500">
                    SHAP kök neden analizi, Git geçmişi ve What-If simülasyonu için bir modüle tıklayın
                  </p>
                </div>
              </div>

              <div className="divide-y divide-slate-100">
                {topModules.map((mod) => (
                  <button
                    key={mod.row_index}
                    type="button"
                    onClick={() => onInspectModule(mod.row_index)}
                    className="group flex w-full cursor-pointer items-center justify-between gap-4 rounded-lg px-2 py-3 text-left transition-colors hover:bg-slate-50/90"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono-num text-xs font-semibold text-slate-400">
                          #{mod.rank}
                        </span>
                        <span className="truncate font-mono-num text-sm font-semibold text-slate-900 group-hover:text-indigo-600">
                          {mod.module_id}
                        </span>
                        {mod.language && mod.language !== 'Tablosal' && (
                          <span className="rounded-md border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono-num text-[10px] font-semibold text-slate-700">
                            {mod.language}
                          </span>
                        )}
                        {mod.is_hotspot && (
                          <span className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                            <Flame className="h-3 w-3 text-amber-600" aria-hidden="true" />
                            Hotspot
                          </span>
                        )}
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-3 font-mono-num text-xs text-slate-500">
                        {mod.loc !== null && <span>LOC: {mod.loc}</span>}
                        {mod.vg !== null && <span>v(g): {mod.vg}</span>}
                        {mod.code_meta && (
                          <span>
                            MI: {mod.code_meta.maintainability_index} ({mod.code_meta.maintainability_rank})
                          </span>
                        )}
                        {mod.git_meta && (
                          <span className="text-slate-600">
                            {mod.git_meta.commit_count} commit • {mod.git_meta.churn_lines} churn
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex shrink-0 items-center gap-3">
                      <div className="hidden w-24 sm:block">
                        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                          <div
                            className={`h-full rounded-full ${
                              mod.risk_tier === 'Yüksek'
                                ? 'bg-rose-500'
                                : mod.risk_tier === 'Orta'
                                ? 'bg-amber-500'
                                : 'bg-emerald-500'
                            }`}
                            style={{ width: `${Math.min(100, Math.max(4, mod.risk_pct))}%` }}
                          />
                        </div>
                      </div>
                      <span className="w-14 text-right font-mono-num text-sm font-bold text-slate-900">
                        %{mod.risk_pct.toFixed(1)}
                      </span>
                      <RiskBadge tier={mod.risk_tier} />
                    </div>
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs lg:col-span-5">
              <h3 className="text-base font-bold text-slate-900">Risk Seviyesi Dağılımı</h3>
              <p className="mb-4 text-xs text-slate-500">
                Taranan modüllerin risk sınıflarına göre yoğunluğu
              </p>

              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={tierChartData} margin={{ top: 12, right: 16, left: -12, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                    <XAxis
                      dataKey="name"
                      tick={{ fill: '#475569', fontSize: 12 }}
                      axisLine={{ stroke: '#CBD5E1' }}
                      tickLine={false}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fill: '#64748B', fontSize: 12 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      cursor={{ fill: '#F1F5F9' }}
                      contentStyle={{
                        backgroundColor: '#FFFFFF',
                        borderColor: '#E2E8F0',
                        borderRadius: '10px',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="count" name="Modül Sayısı" radius={[8, 8, 0, 0]} maxBarSize={54}>
                      {tierChartData.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </motion.section>
      )}
    </div>
  );
}
