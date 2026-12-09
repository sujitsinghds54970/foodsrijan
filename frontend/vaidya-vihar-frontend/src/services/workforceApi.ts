import api from './api';

export type TaskStatus = 'pending' | 'in_progress' | 'completed' | 'blocked';
export type TaskPriority = 'low' | 'medium' | 'high' | 'urgent';

export interface WorkforceTask {
  id: number;
  title: string;
  description: string | null;
  assigned_to: number;
  assignee_name?: string | null;
  due_date: string | null;
  priority: TaskPriority;
  status: TaskStatus;
  proof_required: boolean;
  proof_photo_url: string | null;
  blocked_reason: string | null;
  completed_at: string | null;
}

export interface GoalProgress {
  id: number;
  current_value: number;
  note: string | null;
  proof_photo_url: string | null;
  created_at: string;
}

export interface WorkforceGoal {
  id: number;
  assigned_to: number;
  manager_name: string | null;
  outlet_name: string | null;
  title: string;
  description: string | null;
  metric_type: 'sales' | 'waste' | 'customer_score' | 'other';
  target_value: number;
  current_value: number;
  deadline: string;
  status: 'active' | 'completed' | 'cancelled';
  progress_percent: number;
  updates: GoalProgress[];
}

export interface GoalManager {
  id: number;
  name: string;
  outlet_id: number;
  outlet_name: string;
}

export const workforceApi = {
  managerTasks: async () => (await api.get<{ tasks: WorkforceTask[] }>('/api/manager/tasks')).data,
  createTask: async (payload: {
    assigned_to: number;
    title: string;
    description?: string;
    due_date?: string;
    priority: TaskPriority;
    proof_required: boolean;
  }) => (await api.post<{ task: WorkforceTask }>('/api/manager/tasks', payload)).data,
  taskProof: async (id: number) =>
    (await api.get<Blob>(`/api/manager/tasks/${id}/proof`, { responseType: 'blob' })).data,
  updateTaskStatus: async (
    id: number,
    status: Exclude<TaskStatus, 'pending'>,
    options: { proof?: File; blockedReason?: string } = {},
  ) => {
    const form = new FormData();
    form.append('status', status);
    if (options.blockedReason) form.append('blocked_reason', options.blockedReason);
    if (options.proof) form.append('proof_photo', options.proof);
    return (await api.put(`/api/staff/me/tasks/${id}/status`, form)).data;
  },
  goalManagers: async () =>
    (await api.get<{ managers: GoalManager[] }>('/api/company-ceo/goals/managers')).data,
  companyGoals: async () =>
    (await api.get<{ goals: WorkforceGoal[] }>('/api/company-ceo/goals')).data,
  createGoal: async (payload: {
    assigned_to: number;
    title: string;
    description?: string;
    metric_type: WorkforceGoal['metric_type'];
    target_value: number;
    deadline: string;
  }) => (await api.post<{ goal: WorkforceGoal }>('/api/company-ceo/goals', payload)).data,
  managerGoals: async () =>
    (await api.get<{ goals: WorkforceGoal[] }>('/api/manager/me/goals')).data,
  updateGoalProgress: async (
    id: number,
    payload: { current_value: number; note?: string; proof?: File },
  ) => {
    const form = new FormData();
    form.append('current_value', String(payload.current_value));
    if (payload.note) form.append('note', payload.note);
    if (payload.proof) form.append('proof_photo', payload.proof);
    return (await api.put(`/api/manager/me/goals/${id}/progress`, form)).data;
  },
  managerGoalProof: async (goalId: number, updateId: number) =>
    (await api.get<Blob>(`/api/manager/me/goals/${goalId}/progress/${updateId}/proof`, { responseType: 'blob' })).data,
  companyGoalProof: async (goalId: number, updateId: number) =>
    (await api.get<Blob>(`/api/company-ceo/goals/${goalId}/proof`, {
      params: { update_id: updateId }, responseType: 'blob',
    })).data,
};
