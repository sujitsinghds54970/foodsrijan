import { Navigate, Route, Routes } from 'react-router-dom';
import StaffDetailPage from './StaffDetailPage';
import StaffTeamPage from './StaffTeamPage';
import AttendanceBoardPage from './AttendanceBoardPage';
import AttendanceReviewPage from './AttendanceReviewPage';
import TasksPage from './TasksPage';
import MyGoalsPage from './MyGoalsPage';
import TrainingCommandPage from './TrainingCommandPage';
import PerformanceCommandPage from './PerformanceCommandPage';

export default function TeamGroup() {
  return (
    <Routes>
      <Route index element={<Navigate to="/manager/team/staff" replace />} />
      <Route path="staff" element={<StaffTeamPage />} />
      <Route path="staff/:staffId" element={<StaffDetailPage />} />
      <Route path="attendance" element={<AttendanceBoardPage />} />
      <Route path="attendance/suspicious" element={<AttendanceReviewPage />} />
      <Route path="tasks" element={<TasksPage />} />
      <Route path="goals" element={<MyGoalsPage />} />
      <Route path="performance" element={<PerformanceCommandPage />} />
      <Route path="training" element={<TrainingCommandPage />} />
      <Route path="*" element={<Navigate to="/manager/team/staff" replace />} />
    </Routes>
  );
}
