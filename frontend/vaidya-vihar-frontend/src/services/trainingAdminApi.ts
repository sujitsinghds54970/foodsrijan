import api from './api';

export type TrainingAdminScope = 'company' | 'super';

export interface TrainingAdminCourse {
  id: number;
  title: string;
  description: string | null;
  category_id: number;
  category_name: string | null;
  is_mandatory: boolean;
  target_role: string;
  duration_minutes: number;
  modules: Array<{
    id: number;
    title: string;
    content_type: 'video' | 'pdf' | 'text';
    content_url: string | null;
    module_order: number;
  }>;
}

export interface TrainingAdminProgram {
  id: number;
  title: string;
  description: string | null;
  courses: Array<{ id: number; title: string; sequence: number }>;
}

export interface TrainingAdminCatalogue {
  company: { id: number; name: string } | null;
  companies: Array<{ id: number; name: string }>;
  categories: Array<{ id: number; name: string; description: string | null }>;
  courses: TrainingAdminCourse[];
  programs: TrainingAdminProgram[];
  automation_rules: Array<{
    id: number;
    role_name: string;
    program_id: number;
    program_title: string | null;
    due_days: number;
    is_active: boolean;
  }>;
  staff: Array<{ id: number; name: string; role: string; outlet_id: number }>;
}

export interface TrainingAutomationTriggerResult {
  event: 'employee_joined';
  assigned: boolean;
  already_assigned: boolean;
  assignment_id?: number;
  program_id?: number;
  program_title?: string;
  due_date?: string | null;
  message: string;
}

const queryConfig = (scope: TrainingAdminScope, companyId?: number | string) => (
  scope === 'super' && companyId
    ? { params: { company_id: companyId } }
    : {}
);

const collectionPath = '/api/company-ceo/training';

export const trainingAdminApi = {
  catalogue: async (scope: TrainingAdminScope, companyId?: number | string) =>
    (await api.get<TrainingAdminCatalogue>(
      `${collectionPath}/admin/catalogue`,
      queryConfig(scope, companyId),
    )).data,

  createCourse: async (
    scope: TrainingAdminScope,
    companyId: number | string | undefined,
    payload: {
      title: string;
      description: string;
      category_name: string;
      is_mandatory: boolean;
      target_role: string;
      duration_minutes: number;
    },
  ) => (await api.post<TrainingAdminCourse>(
    `${collectionPath}/courses`,
    payload,
    queryConfig(scope, companyId),
  )).data,

  addModule: async (
    scope: TrainingAdminScope,
    companyId: number | string | undefined,
    courseId: number,
    payload: {
      title: string;
      content_type: 'video' | 'pdf' | 'text';
      content_url: string;
    },
  ) => (await api.post<TrainingAdminCourse['modules'][number]>(
    `${collectionPath}/courses/${courseId}/modules`,
    payload,
    queryConfig(scope, companyId),
  )).data,

  createProgram: async (
    scope: TrainingAdminScope,
    companyId: number | string | undefined,
    payload: { title: string; description: string; course_ids: number[] },
  ) => (await api.post<TrainingAdminProgram>(
    `${collectionPath}/programs`,
    payload,
    queryConfig(scope, companyId),
  )).data,

  saveRule: async (
    scope: TrainingAdminScope,
    companyId: number | string | undefined,
    payload: { role_name: string; program_id: number; due_days: number },
  ) => (await api.post<TrainingAdminCatalogue['automation_rules'][number]>(
    `${collectionPath}/automation/rules`,
    payload,
    queryConfig(scope, companyId),
  )).data,

  deleteRule: async (
    scope: TrainingAdminScope,
    companyId: number | string | undefined,
    ruleId: number,
  ) => api.delete(
    `${collectionPath}/automation/rules/${ruleId}`,
    queryConfig(scope, companyId),
  ),

  simulateJoin: async (
    scope: TrainingAdminScope,
    companyId: number | string | undefined,
    payload: { event: 'employee_joined'; user_id: number; role: string },
  ) => (await api.post<TrainingAutomationTriggerResult>(
    `${collectionPath}/automation/trigger`,
    payload,
    queryConfig(scope, companyId),
  )).data,
};
