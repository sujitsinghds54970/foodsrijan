import api from './api';
import type { ApiEnvelope } from './companyManagementApi';
import type { StaffListData, StaffListParams } from './staffApi';

export const companyCeoStaffApi = {
  list: async (params: StaffListParams & { outlet_id?: number } = {}) => (
    await api.get<ApiEnvelope<StaffListData>>('/api/company-ceo/staff', { params })
  ).data,
};
