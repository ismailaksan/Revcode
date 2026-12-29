import { useCallback, useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  analyzeCodeFiles,
  analyzeGitTarget,
  analyzeMetricsCsv,
  analyzeSampleCsv,
  analyzeSamplePolyglot,
  analyzeSampleProject,
  fetchEngine,
  fetchWorkspace,
  patchSettings,
  resetWorkspace,
} from './api';
import { AnalyzeView } from './components/AnalyzeView';
import { EngineView } from './components/EngineView';
import { ModulesView } from './components/ModulesView';
import { Navbar } from './components/Navbar';
import { StudioView } from './components/StudioView';
import type { EnginePayload, NavTabId, WorkspacePayload } from './types';

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTabId>('analyze');
  const [engine, setEngine] = useState<EnginePayload | null>(null);
  const [workspace, setWorkspace] = useState<WorkspacePayload | null>(null);
  const [selectedRowIndex, setSelectedRowIndex] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([fetchEngine(), fetchWorkspace()])
      .then(([eng, ws]) => {
        setEngine(eng);
        setWorkspace(ws);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Sunucu bağlantısı kurulamadı.');
      });
  }, []);

  const runWorkspaceAction = useCallback(async (action: () => Promise<WorkspacePayload>) => {
    setLoading(true);
    setError(null);
    try {
      const ws = await action();
      setWorkspace(ws);
      if (ws.modules && ws.modules.length > 0) {
        setSelectedRowIndex(ws.modules[0].row_index);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analiz sırasında bir hata oluştu.');
    } finally {
      setLoading(false);
    }
  }, []);

  const handleUpdateSettings = useCallback(
    async (patch: {
      decision_threshold?: number;
      qa_budget_pct?: number;
      active_engine_mode?: 'nasa_core' | 'custom';
      selected_model?: string;
      language_normalization?: boolean;
      git_weight?: number;
    }) => {
      try {
        const res = await patchSettings(patch);
        setEngine(res.engine);
        setWorkspace(res.workspace);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Ayarlar güncellenemedi.');
      }
    },
    []
  );

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        engine={engine}
        workspace={workspace}
      />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        <AnimatePresence mode="wait">
          <motion.div
            key={activeTab}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.2, ease: 'easeOut' }}
          >
            {activeTab === 'analyze' && (
              <AnalyzeView
                engine={engine}
                workspace={workspace}
                loading={loading}
                error={error}
                onScanCodeFiles={(files) => runWorkspaceAction(() => analyzeCodeFiles(files))}
                onScanGitTarget={(target) => runWorkspaceAction(() => analyzeGitTarget(target))}
                onScanCsvFile={(file) => runWorkspaceAction(() => analyzeMetricsCsv(file))}
                onLoadSamplePolyglot={() => runWorkspaceAction(analyzeSamplePolyglot)}
                onLoadSampleProject={() => runWorkspaceAction(analyzeSampleProject)}
                onLoadSampleCsv={() => runWorkspaceAction(analyzeSampleCsv)}
                onResetWorkspace={() => runWorkspaceAction(resetWorkspace)}
                onToggleLanguageNormalization={(enabled) =>
                  handleUpdateSettings({ language_normalization: enabled })
                }
                onInspectModule={(rowIdx) => {
                  setSelectedRowIndex(rowIdx);
                  setActiveTab('modules');
                }}
                onOpenModulesTab={() => setActiveTab('modules')}
              />
            )}

            {activeTab === 'modules' && (
              <ModulesView
                workspace={workspace}
                selectedRowIndex={selectedRowIndex}
                onSelectRowIndex={setSelectedRowIndex}
                onGoToAnalyze={() => setActiveTab('analyze')}
                onToggleLanguageNormalization={(enabled) =>
                  handleUpdateSettings({ language_normalization: enabled })
                }
              />
            )}

            {activeTab === 'engine' && (
              <EngineView engine={engine} onUpdateSettings={handleUpdateSettings} />
            )}

            {activeTab === 'studio' && (
              <StudioView
                engine={engine}
                onEngineUpdated={(nextEng, nextWs) => {
                  setEngine(nextEng);
                  setWorkspace(nextWs);
                }}
                onSwitchMode={(mode) => handleUpdateSettings({ active_engine_mode: mode })}
              />
            )}
          </motion.div>
        </AnimatePresence>
      </main>

      <footer className="border-t border-slate-200/70 bg-white/60 py-4">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 text-xs text-slate-500 sm:px-6 lg:px-8">
          <div className="flex items-center gap-2">
            <img src="/revcode-mark.png" alt="" aria-hidden="true" className="h-4 w-4" />
            <span className="font-semibold text-slate-700">Revcode</span>
            <span>• Polyglot Code Risk &amp; Git Process Intelligence</span>
          </div>
          <span className="font-mono-num text-slate-400">
            12+ Dil AST • Dil Kalibrasyonu • Git Hotspot • SHAP
          </span>
        </div>
      </footer>
    </div>
  );
}
