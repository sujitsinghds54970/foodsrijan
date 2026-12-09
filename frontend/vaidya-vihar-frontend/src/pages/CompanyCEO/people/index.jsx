import { Route, Routes } from 'react-router-dom';
import PlaceholderRoute from '../layout/PlaceholderRoute';
import AttendanceOverviewPage from './AttendanceOverviewPage';
import EmployeeDirectoryPage from './EmployeeDirectoryPage';

export default function PeopleGroup() {
  return <Routes>
    <Route path="attendance" element={<AttendanceOverviewPage />} />
    <Route path="employees" element={<EmployeeDirectoryPage />} />
    {['department-head', 'executive-team', 'talent'].map((path) => <Route key={path} path={path} element={<PlaceholderRoute />} />)}
  </Routes>;
}
