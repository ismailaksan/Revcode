import type {
  EnginePayload,
  ModuleDetailPayload,
  StudioInspectResponse,
  WhatIfResponse,
  WorkspacePayload,
} from './types';

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `İstek başarısız oldu (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) {
        message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // keep fallback status message
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function fetchEngine(): Promise<EnginePayload> {
  const res = await fetch('/api/engine');
  return handleJson<EnginePayload>(res);
}

export async function fetchWorkspace(): Promise<WorkspacePayload> {
  const res = await fetch('/api/workspace');
  return handleJson<WorkspacePayload>(res);
}

export async function resetWorkspace(): Promise<WorkspacePayload> {
  const res = await fetch('/api/workspace', { method: 'DELETE' });
  return handleJson<WorkspacePayload>(res);
}

export async function patchSettings(payload: {
  decision_threshold?: number;
  qa_budget_pct?: number;
  active_engine_mode?: 'nasa_core' | 'custom';
  selected_model?: string;
  language_normalization?: boolean;
  git_weight?: number;
}): Promise<{ engine: EnginePayload; workspace: WorkspacePayload }> {
  const res = await fetch('/api/settings', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}

export async function analyzeSampleProject(): Promise<WorkspacePayload> {
  const res = await fetch('/api/analyze/sample-project', { method: 'POST' });
  return handleJson<WorkspacePayload>(res);
}

export async function analyzeSamplePolyglot(): Promise<WorkspacePayload> {
  const res = await fetch('/api/analyze/sample-polyglot', { method: 'POST' });
  return handleJson<WorkspacePayload>(res);
}

export async function analyzeGitTarget(target: string): Promise<WorkspacePayload> {
  const res = await fetch('/api/analyze/git', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ target }),
  });
  return handleJson<WorkspacePayload>(res);
}

export async function analyzeSampleCsv(): Promise<WorkspacePayload> {
  const res = await fetch('/api/analyze/sample-csv', { method: 'POST' });
  return handleJson<WorkspacePayload>(res);
}

export async function analyzeCodeFiles(files: File[]): Promise<WorkspacePayload> {
  const form = new FormData();
  files.forEach((f) => form.append('files', f));
  const res = await fetch('/api/analyze/code', { method: 'POST', body: form });
  return handleJson<WorkspacePayload>(res);
}

export async function analyzeMetricsCsv(file: File): Promise<WorkspacePayload> {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch('/api/analyze/csv', { method: 'POST', body: form });
  return handleJson<WorkspacePayload>(res);
}

export async function fetchModuleDetail(rowIndex: number): Promise<ModuleDetailPayload> {
  const res = await fetch(`/api/workspace/modules/${rowIndex}`);
  return handleJson<ModuleDetailPayload>(res);
}

export async function simulateWhatIf(
  rowIndex: number,
  modifiedValues: Record<string, number>
): Promise<WhatIfResponse> {
  const res = await fetch('/api/workspace/what-if', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ row_index: rowIndex, modified_values: modifiedValues }),
  });
  return handleJson<WhatIfResponse>(res);
}

export async function studioInspectCsv(file: File): Promise<StudioInspectResponse> {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch('/api/studio/inspect-csv', { method: 'POST', body: form });
  return handleJson<StudioInspectResponse>(res);
}

export async function studioTrainEngine(payload: {
  engine_title: string;
  target_column: string;
  feature_columns: string[];
  imbalance_strategy: 'smote' | 'class_weight' | 'none';
  n_splits: number;
  activate_immediately: boolean;
}): Promise<{
  trained_engine: EnginePayload;
  active_engine: EnginePayload;
  workspace: WorkspacePayload;
}> {
  const res = await fetch('/api/studio/train', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleJson(res);
}
