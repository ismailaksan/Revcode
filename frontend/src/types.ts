export type NavTabId = 'analyze' | 'modules' | 'engine' | 'studio';

export type RiskTier = 'Yüksek' | 'Orta' | 'Düşük';

export interface CorpusRepo {
  name: string;
  description_tr: string;
  raw_rows: number;
  clean_rows: number;
  defect_count: number;
  defect_rate: number;
}

export interface ModelBenchmarkRow {
  Model: string;
  Recall: number;
  Precision: number;
  'F1-Score': number;
  'ROC-AUC': number;
  'PR-AUC': number;
  Accuracy: number;
}

export interface ThresholdMetrics {
  threshold: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  roc_auc: number;
  pr_auc: number;
  tn: number;
  fp: number;
  fn: number;
  tp: number;
}

export interface ThresholdTradeoffPoint {
  threshold: number;
  recall: number;
  precision: number;
  f1: number;
  fp: number;
  fn: number;
  tp: number;
}

export interface EffortCurvePoint {
  inspected_pct: number;
  captured_pct: number;
  random_pct: number;
  ideal_pct: number;
  lift: number;
}

export interface GlobalShapItem {
  feature: string;
  description_tr: string;
  mean_abs_shap: number;
  mean_signed_shap: number;
  direction: string;
}

export interface EnginePayload {
  engine_id: string;
  engine_title: string;
  is_pretrained: boolean;
  active_engine_mode: 'nasa_core' | 'custom';
  has_custom_engine: boolean;
  custom_engine_title: string | null;
  trained_at_utc: string;
  champion_model: string;
  cv_winner_model?: string;
  available_models?: string[];
  imbalance_strategy: string;
  n_splits: number;
  feature_columns: string[];
  total_training_modules: number;
  total_defective_modules: number;
  base_defect_rate: number;
  decision_threshold: number;
  qa_budget_pct: number;
  language_normalization?: boolean;
  git_weight?: number;
  supported_extensions?: string[];
  corpus_repos: CorpusRepo[];
  comparison: ModelBenchmarkRow[];
  threshold_metrics: ThresholdMetrics;
  threshold_tradeoff: ThresholdTradeoffPoint[];
  effort_aware: {
    capture_at_10_pct: number;
    capture_at_20_pct: number;
    capture_at_30_pct: number;
    capture_at_budget: number;
    lift_at_20_pct: number;
    lift_at_budget: number;
    curve: EffortCurvePoint[];
  };
  roc_curves: Array<{ model: string; points: Array<{ fpr: number; tpr: number }> }>;
  pr_curves: Array<{ model: string; points: Array<{ recall: number; precision: number }> }>;
  global_shap: GlobalShapItem[];
}

export interface CodeMetaSummary {
  maintainability_index: number;
  maintainability_rank: string;
  max_function_cc: number;
  function_count: number;
  static_rule_risk_pct: number;
}

export interface GitProcessMeta {
  commit_count: number;
  unique_authors: number;
  added_lines: number;
  deleted_lines: number;
  churn_lines: number;
  recent_commits_30d: number;
  days_since_last_commit: number;
  is_hotspot: boolean;
  process_risk_pct: number;
}

export interface LanguageBreakdownItem {
  language: string;
  count: number;
  avg_risk_pct: number;
  verbosity_factor: number;
}

export interface WorkspaceModuleItem {
  rank: number;
  row_index: number;
  module_id: string;
  language?: string;
  language_verbosity?: number;
  language_percentile?: number | null;
  risk_pct: number;
  static_risk_pct?: number;
  git_risk_pct?: number | null;
  is_hotspot?: boolean;
  risk_probability: number;
  risk_tier: RiskTier;
  flagged_at_threshold: boolean;
  actual_defect: boolean | null;
  loc: number | null;
  vg: number | null;
  effort: number | null;
  metrics: Record<string, number>;
  code_meta?: CodeMetaSummary;
  git_meta?: GitProcessMeta | null;
}

export interface WorkspacePayload {
  has_workspace: boolean;
  source_label?: string;
  source_kind?: 'python_code' | 'polyglot_code' | 'metrics_csv';
  engine_used_title?: string;
  engine_used_model?: string;
  engine_fallback_notice?: string | null;
  decision_threshold?: number;
  language_normalization?: boolean;
  git_weight?: number;
  has_git_metrics?: boolean;
  hotspot_count?: number;
  language_breakdown?: LanguageBreakdownItem[];
  total_modules?: number;
  high_risk_count?: number;
  medium_risk_count?: number;
  low_risk_count?: number;
  flagged_above_threshold_count?: number;
  average_risk_pct?: number;
  matched_feature_count?: number;
  total_feature_count?: number;
  imputed_features?: string[];
  skipped_files?: string[];
  has_ground_truth?: boolean;
  modules?: WorkspaceModuleItem[];
}

export interface LocalShapContribution {
  feature: string;
  description_tr: string;
  raw_value: number;
  shap_value: number;
  abs_shap: number;
  impact_label: string;
}

export interface SliderSpec {
  feature: string;
  description_tr: string;
  current_value: number;
  min_value: number;
  max_value: number;
  clean_median: number;
  step: number;
  is_integer: boolean;
}

export interface FunctionComplexityRow {
  'Fonksiyon / Metot': string;
  'Başlangıç Satırı': number;
  'Satır Uzunluğu': number;
  'Karmaşıklık v(g)': number;
  'Risk Sınıfı (A-F)': string;
}

export interface ModuleDetailPayload {
  row_index: number;
  module_id: string;
  language?: string;
  language_verbosity?: number;
  language_percentile?: number | null;
  language_normalization_active?: boolean;
  risk_pct: number;
  static_risk_pct?: number;
  git_risk_pct?: number | null;
  git_meta?: GitProcessMeta | null;
  risk_tier: RiskTier;
  base_value: number;
  local_shap: LocalShapContribution[];
  what_if_sliders: SliderSpec[];
  all_metrics: Array<{
    feature: string;
    description_tr: string;
    value: number;
    raw_value?: number;
    clean_median: number;
  }>;
  code_detail: {
    language?: string;
    language_verbosity?: number;
    maintainability_index: number;
    maintainability_rank: string;
    max_function_cc: number;
    avg_function_cc: number;
    function_count: number;
    static_rule_risk_pct: number;
    functions: FunctionComplexityRow[];
    recommendations: string[];
    source_code: string;
  } | null;
}

export interface WhatIfResponse {
  original_pct: number;
  simulated_pct: number;
  delta_pct_pts: number;
  relative_delta_pct: number;
  original_tier: RiskTier;
  simulated_tier: RiskTier;
  comparison: Array<{
    Metrik: string;
    Açıklama: string;
    'Mevcut Değer': number;
    'Simüle Edilen Değer': number;
    'Değişim (%)': number;
  }>;
}

export interface StudioInspectResponse {
  filename: string;
  row_count: number;
  columns: string[];
  suggested_target: string;
  suggested_features: string[];
  detected_id_column: string | null;
  preview: Array<Record<string, string>>;
}
