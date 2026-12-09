import api from './api';

export type PerformanceAdminScope = 'company' | 'super';

export interface PerformanceTeamMember {
  user_id: number;
  name: string;
  role_name: string;
  cycle: {
    id: number;
    name: string;
    start_date: string;
    end_date: string;
    status: string;
  } | null;
  splh: number | null;
  cplh: number | null;
  overall_score: number | null;
  performance_dropping: boolean | null;
  trend_basis: 'score' | 'splh' | null;
  trend_change: number | null;
  recent_trend_score: number | null;
  previous_trend_score: number | null;
}

export interface RoleKpiRecord {
  id: number;
  role_name: string;
  kpi_name: string;
  weight_percentage: number;
  target_value: number;
  unit: string;
}

export interface PerformanceCycleRecord {
  id: number;
  name: string;
  start_date: string;
  end_date: string;
  status: 'active' | 'closed' | string;
}

export interface PerformanceCoachingAlert {
  id: number;
  user_id: number;
  staff_name: string;
  role_name: string;
  metric_name: 'splh' | 'cplh';
  drop_percentage: number;
  baseline_value: number;
  recent_value: number;
  baseline_start_date: string;
  baseline_end_date: string;
  recent_start_date: string;
  recent_end_date: string;
  source: 'detected' | 'simulated' | string;
  status: 'pending' | 'resolved' | string;
}

export interface PerformanceAnalytics {
  scope: { level: 'company' | 'group'; company_count: number; company_names?: string[] };
  period: { start_date: string; end_date: string; performance_cycle: string };
  outlet_comparison: Array<{
    outlet_id: number;
    outlet_name: string;
    company_id: number;
    company_name?: string;
    staff_count: number;
    avg_splh: number | null;
    avg_cplh: number | null;
    avg_performance_score: number | null;
    scorecard_count: number;
  }>;
  top_performers: Array<{
    user_id: number;
    staff_name: string;
    role_name: string;
    company_name?: string;
    outlet_name?: string;
    performance_score: number | null;
    splh?: number | null;
    cplh?: number | null;
  }>;
  bottom_performers: Array<{
    user_id: number;
    staff_name: string;
    role_name: string;
    company_name?: string;
    outlet_name?: string;
    performance_score: number | null;
    splh?: number | null;
    cplh?: number | null;
  }>;
  department_averages: Array<{
    department: string;
    avg_performance_score: number | null;
    scorecard_count: number;
  }>;
  summary: {
    outlet_count: number;
    staff_count: number;
    scored_staff_count: number;
    avg_performance_score: number | null;
  };
}

export interface PerformanceTalentPipeline {
  scope: { level: 'company' | 'group'; company_count: number };
  items: Array<{
    user_id: number;
    staff_name: string;
    current_role: string;
    next_role: string;
    company_name?: string;
    outlet_name?: string;
    performance_score: number;
    cycle_name: string;
    competencies_met: number;
    required_competencies: number;
    training_completed: number;
    required_training: number;
    status: 'ready';
  }>;
  succession_risk_outlets: Array<{
    outlet_id: number;
    outlet_name: string;
    company_name?: string;
    successor_role: string;
    ready_successor_count: number;
    risk_status: string;
  }>;
  summary: {
    ready_count: number;
    outlets_at_succession_risk: number;
    high_potential_score_threshold: number;
  };
}

export interface PerformanceLaborRoi {
  scope: { level: 'company' | 'group'; company_count: number };
  splh_improvement_percentage: number | null;
  current_period_splh?: number | null;
  previous_period_splh?: number | null;
  estimated_turnover_cost_saved_inr: number;
  turnover_savings_status: 'illustrative_mock' | string;
  turnover_savings_basis: string;
  coaching_revenue_correlation: number | null;
  coaching_revenue_correlation_status: 'measured_non_causal' | 'insufficient_data' | string;
  coaching_revenue_correlation_note: string;
}

const scopedConfig = (
  scope: PerformanceAdminScope,
  companyId?: number | string,
) => (scope === 'super' && companyId ? { params: { company_id: companyId } } : {});

const adminPath = (scope: PerformanceAdminScope, resource: string) => (
  `/api/${scope === 'super' ? 'super-ceo' : 'company-ceo'}/performance/${resource}`
);

export const performanceApi = {
  getExecutiveAnalytics: async (scope: 'company' | 'group') => (
    await api.get<PerformanceAnalytics>(
      `/api/${scope === 'company' ? 'company-ceo' : 'super-ceo'}/performance/analytics`,
    )
  ).data,

  getTalentPipeline: async (scope: 'company' | 'group') => (
    await api.get<PerformanceTalentPipeline>(
      `/api/${scope === 'company' ? 'company-ceo' : 'super-ceo'}/performance/talent-pipeline`,
    )
  ).data,

  getLaborRoi: async (scope: 'company' | 'group') => (
    await api.get<PerformanceLaborRoi>(
      `/api/${scope === 'company' ? 'company-ceo' : 'super-ceo'}/performance/labor-roi`,
    )
  ).data,

  getManagerTeam: async () => (
    await api.get<{
      outlet_id: number;
      company_id: number;
      period: { start_date: string; end_date: string };
      staff: PerformanceTeamMember[];
    }>('/api/manager/performance/team')
  ).data,

  getManagerAlerts: async () => (
    await api.get<{ alerts: PerformanceCoachingAlert[] }>('/api/manager/performance/alerts')
  ).data,

  simulateManagerAnomaly: async (payload: {
    user_id: number;
    metric_name: 'splh' | 'cplh';
    drop_percentage?: number;
  }) => (await api.post<{ alert: PerformanceCoachingAlert; simulated: boolean }>(
    '/api/manager/performance/simulate-anomaly',
    payload,
  )).data,

  resolveManagerAlert: async (alertId: number) => (
    await api.put<{ alert: PerformanceCoachingAlert }>(
      `/api/manager/performance/alerts/${alertId}/resolve`,
    )
  ).data,

  assignGoal: async (payload: {
    user_id: number;
    title: string;
    description?: string;
    target_value: number;
    deadline?: string;
  }) => (await api.post('/api/manager/performance/goals', payload)).data,

  logCoaching: async (payload: {
    user_id: number;
    feedback_type: 'positive' | 'constructive';
    notes: string;
    follow_up_date?: string;
  }) => (await api.post('/api/manager/performance/coaching', payload)).data,

  listCompanies: async () => (
    await api.get<{ companies: Array<{ id: number; name: string }> }>(
      '/api/super-ceo/performance/companies',
    )
  ).data,

  listKpis: async (scope: PerformanceAdminScope, companyId?: number | string) => (
    await api.get<{
      company_id: number;
      company_name?: string;
      roles: string[];
      kpis: RoleKpiRecord[];
    }>(adminPath(scope, 'kpis'), scopedConfig(scope, companyId))
  ).data,

  saveKpi: async (
    scope: PerformanceAdminScope,
    companyId: number | string | undefined,
    payload: {
      role_name: string;
      kpi_name: string;
      weight_percentage: number;
      target_value: number;
      unit: string;
    },
  ) => (await api.post(
    adminPath(scope, 'kpis'),
    payload,
    scopedConfig(scope, companyId),
  )).data,

  listCycles: async (scope: PerformanceAdminScope, companyId?: number | string) => (
    await api.get<{
      company_id: number;
      company_name?: string;
      current_cycle: PerformanceCycleRecord | null;
      cycles: PerformanceCycleRecord[];
    }>(adminPath(scope, 'cycles'), scopedConfig(scope, companyId))
  ).data,

  createCycle: async (
    scope: PerformanceAdminScope,
    companyId: number | string | undefined,
    payload: { name: string; start_date: string; end_date: string },
  ) => (await api.post(
    adminPath(scope, 'cycles'),
    payload,
    scopedConfig(scope, companyId),
  )).data,
};
