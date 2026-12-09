import { Route, Routes } from 'react-router-dom';
import PlaceholderRoute from '../layout/PlaceholderRoute';
import LaborCostDashboard from './LaborCostDashboard';

export default function FinanceLegalGroup() {
  return (
    <Routes>
      <Route path="labor-cost" element={<LaborCostDashboard />} />
      {['accounts-finance', 'legal-compliances', 'risk-security-sustainability'].map((path) => <Route key={path} path={path} element={<PlaceholderRoute />} />)}
    </Routes>
  );
}
