import api from './api';

export type CertificationStatus = 'valid' | 'expiring' | 'expired';

export interface ManagerTrainingCertification {
  id: number;
  name: string;
  expiry_date: string | null;
  days_until_expiry: number | null;
  status: CertificationStatus;
}

export interface ManagerTrainingStaff {
  user_id: number;
  name: string;
  role: string | null;
  mandatory_completed: number;
  mandatory_total: number;
  compliance_percent: number;
  compliance_status: 'compliant' | 'incomplete';
  certification_status: CertificationStatus | 'missing';
  certification_expiry_date: string | null;
  certifications: ManagerTrainingCertification[];
}

export interface ManagerTrainingCourse {
  id: number;
  title: string;
  target_role: string;
  is_mandatory: boolean;
}

export interface ManagerTrainingProgram {
  id: number;
  title: string;
}

export interface ManagerSkillGapStaff {
  user_id: number;
  name: string;
  current_level: number;
  required_level: number;
  gap: number;
}

export interface ManagerSkillGap {
  skill_name: string;
  role: string;
  required_level: number;
  staff_count: number;
  staff: ManagerSkillGapStaff[];
  recommended_courses: Array<{ id: number; title: string; is_mandatory: boolean }>;
}

export interface ManagerTrainingCompliance {
  staff: ManagerTrainingStaff[];
  available_courses: ManagerTrainingCourse[];
  available_programs: ManagerTrainingProgram[];
  skill_gaps: ManagerSkillGap[];
  summary: {
    staff_count: number;
    mandatory_course_count: number;
    compliant_staff_count: number;
    expiring_certification_count: number;
    expired_certification_count: number;
    skill_gap_count: number;
  };
}

export const trainingApi = {
  managerCompliance: async () =>
    (await api.get<ManagerTrainingCompliance>('/api/manager/training/team-compliance')).data,
  assignTraining: async (payload: {
    user_id?: number;
    whole_outlet: boolean;
    course_id?: number;
    program_id?: number;
    due_date?: string;
  }) => (await api.post<{ assigned_count: number }>('/api/manager/training/assign', payload)).data,
  practicalSignoff: async (payload: {
    user_id: number;
    skill_name: string;
    checklist: Array<{ label: string; passed: boolean }>;
  }) => (await api.post<{
    signed_off: boolean;
    current_level: number;
    required_level: number | null;
  }>('/api/manager/training/practical-signoff', payload)).data,
};
