import api from './api';

export type TrainingAnalyticsScope = 'company' | 'group';

export interface TrainingHeatmapCell {
  category: string;
  compliant_staff_count: number;
  non_compliant_staff_count: number;
  staff_count: number;
  completion_percent: number | null;
  expired_certification_count: number;
  status: 'compliant' | 'warning' | 'monitor' | 'critical' | 'no_data';
}

export interface TrainingHeatmapOutlet {
  outlet_id: number;
  outlet_name: string;
  company_id: number;
  company_name: string | null;
  staff_count: number;
  expired_certification_count: number;
  expiring_certification_count: number;
  risk_status: 'clear' | 'warning' | 'critical';
  cells: TrainingHeatmapCell[];
}

export interface TrainingHeatmap {
  scope: { level: TrainingAnalyticsScope; company_count: number };
  categories: string[];
  outlets: TrainingHeatmapOutlet[];
  summary: {
    outlet_count: number;
    outlets_at_risk: number;
    expiring_certification_count: number;
    expired_certification_count: number;
    total_expiring_certificates: number;
  };
}

export interface TrainingRoiMetrics {
  scope: { level: TrainingAnalyticsScope; company_count: number };
  mandatory_completion_rate_percent: number | null;
  mandatory_completed_count: number;
  mandatory_requirement_count: number;
  assessment_pass_rate_percent: number | null;
  assessment_passed_count: number;
  assessment_attempt_count: number;
  expired_certification_count: number;
  expiring_certification_count: number;
  total_training_hours: number;
  average_time_to_readiness_days: number | null;
  average_training_cost_per_employee: number;
  training_cost_per_employee_inr: number;
  training_cost_status: 'mocked' | 'not_tracked' | 'tracked';
  food_waste_reduction_percentage: number;
  staff_count: number;
  operational_linkage: { status: string; note: string };
}

export interface TrainingPipelineItem {
  user_id: number;
  staff_name: string;
  current_role: string;
  next_role: string;
  company_id: number;
  company_name: string | null;
  outlet_id: number | null;
  outlet_name: string | null;
  readiness_percent: number;
  competency_percent: number;
  training_percent: number;
  completed_prerequisite_count: number;
  total_prerequisite_count: number;
  status: 'ready' | 'in_training';
  readiness_days: number | null;
}

export interface TrainingTalentPipeline {
  scope: { level: TrainingAnalyticsScope; company_count: number };
  items: TrainingPipelineItem[];
  summary: { ready_count: number; in_training_count: number };
}

const endpoint = (scope: TrainingAnalyticsScope, resource: string) =>
  `/api/${scope === 'group' ? 'super-ceo' : 'company-ceo'}/training/${resource}`;

export const trainingAnalyticsApi = {
  heatmap: async (scope: TrainingAnalyticsScope) =>
    (await api.get<TrainingHeatmap>(endpoint(scope, 'heatmap'))).data,
  roiMetrics: async (scope: TrainingAnalyticsScope) =>
    (await api.get<TrainingRoiMetrics>(endpoint(scope, 'roi-metrics'))).data,
  talentPipeline: async (scope: TrainingAnalyticsScope) =>
    (await api.get<TrainingTalentPipeline>(endpoint(scope, 'talent-pipeline'))).data,
};
