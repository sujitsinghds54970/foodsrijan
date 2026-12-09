import { Route, Routes } from 'react-router-dom';
import CEOProfilePage from './CEOProfilePage';
import GoalsPage from './GoalsPage';
import AcademyAdminPage from './AcademyAdminPage';
import TrainingAnalyticsPage from './TrainingAnalyticsPage';
import PerformanceAdminPage from './PerformanceAdminPage';
import PerformanceAnalyticsPage from './PerformanceAnalyticsPage';
import PlaceholderRoute from '../layout/PlaceholderRoute';

export default function CommandGroup() {
  return (
    <Routes>
      <Route path="profile/:profileTab?" element={<CEOProfilePage />} />
      <Route path="overview" element={<PlaceholderRoute />} />
      <Route path="strategy" element={<GoalsPage />} />
      <Route path="training" element={<TrainingAnalyticsPage scope="company" />} />
      <Route path="academy-admin" element={<AcademyAdminPage scope="company" />} />
      <Route path="performance-admin" element={<PerformanceAdminPage scope="company" />} />
      <Route path="performance-analytics" element={<PerformanceAnalyticsPage scope="company" />} />
    </Routes>
  );
}
