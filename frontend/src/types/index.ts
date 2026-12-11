export type NavSection =
  | 'overview'
  | 'upload'
  | 'datasets'
  | 'explorer'
  | 'quality'
  | 'analysis'
  | 'visualizations'
  | 'advanced'
  | 'chat'
  | 'reports'
  | 'history'
  | 'settings'

export interface User {
  id: string
  email: string
  full_name: string
  preferences: {
    theme?: 'dark' | 'light'
    ai_enabled?: boolean
    default_page_size?: number
  }
  created_at: string
}

export interface TokenOut {
  access_token: string
  token_type: string
  user: User
}

export interface FilterCondition {
  column: string
  operator:
    | 'eq'
    | 'neq'
    | 'gt'
    | 'gte'
    | 'lt'
    | 'lte'
    | 'contains'
    | 'not_contains'
    | 'between'
    | 'in'
    | 'is_null'
    | 'not_null'
  value?: any
  value_end?: any
}

export interface FilterGroup {
  logic: 'AND' | 'OR'
  conditions: FilterCondition[]
  search?: string
  sort_by?: string
  sort_dir?: 'asc' | 'desc'
}

export interface Dataset {
  id: string
  name: string
  description?: string | null
  original_filename: string
  file_format: string
  file_size_bytes: number
  is_cleaned_active: boolean
  selected_sheet?: string | null
  available_sheets?: string[] | null
  encoding?: string | null
  delimiter?: string | null
  header_row: number
  row_count: number
  column_count: number
  memory_usage_bytes: number
  is_sample: boolean
  active_filters?: FilterGroup | null
  status: string
  error_message?: string | null
  created_at: string
  updated_at: string
}

export interface ColumnProfile {
  name: string
  raw_dtype: string
  semantic_type: string
  is_identifier: boolean
  is_constant: boolean
  inconsistent_format: boolean
  missing_count: number
  missing_pct: number
  unique_count: number
  unique_pct: number
  sample_values: string[]
  numeric_summary?: {
    min: number | null
    max: number | null
    mean: number | null
    median: number | null
    std: number | null
  }
  top_categories?: { value: string; count: number; pct: number }[]
  date_range?: { min: string; max: string; span_days: number }
}

export interface DatasetProfile {
  row_count: number
  column_count: number
  memory_usage_bytes: number
  memory_usage_mb: number
  duplicate_rows: number
  duplicate_pct: number
  total_missing_cells: number
  missing_pct: number
  type_distribution: Record<string, number>
  identifier_columns: string[]
  constant_columns: string[]
  inconsistent_columns: string[]
  potential_targets: { column: string; task: string; reason: string }[]
  columns: ColumnProfile[]
  applied_filters?: string[]
}

export interface QualityIssue {
  issue_type: string
  issue_name: string
  affected_column: string
  affected_records: number
  affected_pct: number
  severity: 'high' | 'medium' | 'low'
  recommended_correction: string
  explanation: string
}

export interface QualityAssessment {
  quality_score: number
  grade: string
  score_breakdown: Record<string, { score: number; weight: string; detail: string }>
  formula_documentation: string
  total_issues: number
  severity_counts: { high: number; medium: number; low: number }
  issues: QualityIssue[]
}

export interface CleaningOpRecord {
  id: string
  step_order: number
  operation_type: string
  parameters: Record<string, any>
  rows_before: number
  rows_after: number
  cols_before: number
  cols_after: number
  summary: string
  is_reverted: boolean
  created_at: string
}

export interface DatasetInsight {
  id?: string
  category: string
  title: string
  finding: string
  supporting_metric?: string
  column_name?: string | null
  evidence?: any
  explanation: string
  implication?: string
  confidence: string
  limitation?: string
  source: string
}

export interface ChartPayload {
  chart_type: string
  title: string
  plotly_figure: { data: any[]; layout: any }
  explanation: string
  spec?: any
}

export interface ChatMessageItem {
  id: string
  conversation_id?: string
  role: 'user' | 'assistant'
  content: string
  operation_spec?: any
  computed_result?: any
  chart_spec?: ChartPayload | null
  applied_filters?: string[]
  created_at: string
}

export interface ReportItem {
  id: string
  dataset_id: string
  title: string
  report_format: 'pdf' | 'xlsx' | 'html' | 'csv'
  file_size_bytes: number
  sections_included?: string[]
  created_at: string
  download_url: string
}
