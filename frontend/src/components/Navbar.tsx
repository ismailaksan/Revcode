import { motion } from 'framer-motion';
import {
  Cpu,
  Download,
  FolderSearch,
  Layers,
  SlidersHorizontal,
} from 'lucide-react';
import type { EnginePayload, NavTabId, WorkspacePayload } from '../types';

interface NavbarProps {
  activeTab: NavTabId;
  onSelectTab: (tab: NavTabId) => void;
  engine: EnginePayload | null;
  workspace: WorkspacePayload | null;
}

const NAV_ITEMS: Array<{ id: NavTabId; label: string; icon: typeof FolderSearch }> = [
  { id: 'analyze', label: 'Analiz', icon: FolderSearch },
  { id: 'modules', label: 'Modüller', icon: Layers },
  { id: 'engine', label: 'Model & Kalibrasyon', icon: SlidersHorizontal },
  { id: 'studio', label: 'Stüdyo', icon: Cpu },
];

export function Navbar({ activeTab, onSelectTab, engine, workspace }: NavbarProps) {
  const moduleCount = workspace?.has_workspace ? workspace.total_modules ?? 0 : 0;

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/85 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
        {/* Brand Lockup */}
        <button
          type="button"
          onClick={() => onSelectTab('analyze')}
          className="group flex cursor-pointer items-center gap-2.5 text-left focus:outline-none"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200/90 bg-white shadow-xs transition-transform duration-200 group-hover:scale-105">
            <img
              src="/revcode-mark.png"
              alt="Revcode logo"
              className="h-6 w-6 object-contain"
            />
          </div>
          <div className="flex items-center gap-2">
            <span className="text-lg font-bold tracking-tight text-slate-900">
              Revcode
            </span>
            <span className="hidden rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 font-mono-num text-[11px] font-medium text-slate-600 sm:inline-block">
              v2.0
            </span>
          </div>
        </button>

        {/* Animated Segmented Navigation */}
        <nav
          aria-label="Ana gezinme"
          className="flex items-center gap-1 rounded-xl border border-slate-200/90 bg-slate-100/80 p-1"
        >
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`relative flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors sm:px-3.5 sm:text-sm ${
                  isActive ? 'text-slate-900' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {isActive && (
                  <motion.span
                    layoutId="revcode-active-nav"
                    transition={{ type: 'spring', stiffness: 420, damping: 32 }}
                    className="absolute inset-0 rounded-lg border border-slate-200/80 bg-white shadow-xs"
                  />
                )}
                <span className="relative z-10 flex items-center gap-1.5">
                  <Icon className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  <span>{item.label}</span>
                  {item.id === 'modules' && moduleCount > 0 && (
                    <span className="rounded-full bg-indigo-50 px-1.5 py-0.2 font-mono-num text-[11px] font-semibold text-indigo-700">
                      {moduleCount}
                    </span>
                  )}
                </span>
              </button>
            );
          })}
        </nav>

        {/* Right Telemetry & Quick Export */}
        <div className="hidden items-center gap-2.5 md:flex">
          {engine && (
            <button
              type="button"
              onClick={() => onSelectTab('engine')}
              title="Aktif tahmin motoru ve karar eşiği"
              className="flex cursor-pointer items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-2xs transition-colors hover:border-slate-300"
            >
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              <span className="max-w-[190px] truncate font-semibold">
                {engine.active_engine_mode === 'custom' ? engine.engine_title : 'NASA Core'} •{' '}
                {engine.champion_model === 'Random Forest'
                  ? 'RF'
                  : engine.champion_model === 'Logistic Regression'
                  ? 'LogReg'
                  : engine.champion_model}
              </span>
              <span className="text-slate-300">|</span>
              <span className="font-mono-num text-slate-500">
                Eşik {(engine.decision_threshold * 100).toFixed(0)}%
              </span>
            </button>
          )}

          {workspace?.has_workspace && (
            <a
              href="/api/workspace/export-csv"
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-2xs transition-colors hover:border-slate-300 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
              <span>CSV</span>
            </a>
          )}
        </div>
      </div>
    </header>
  );
}
