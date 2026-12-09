import api from './api';

export const modernPayrollApi = {
  getSalaryStructures: async () => (
    await api.get('/api/manager/payroll/salary-structures')
  ).data,

  saveSalaryStructure: async (userId, payload) => (
    await api.put(`/api/manager/payroll/staff/${userId}/salary-structure`, payload)
  ).data,

  createRun: async (month, year) => (
    await api.post('/api/manager/payroll/run', { month, year })
  ).data,

  getManagerLaborCost: async (month, year) => (
    await api.get('/api/manager/payroll/labor-cost', { params: { month, year } })
  ).data,

  getCompanyLaborCost: async (month, year) => (
    await api.get('/api/company-ceo/payroll/labor-cost', { params: { month, year } })
  ).data,
};
