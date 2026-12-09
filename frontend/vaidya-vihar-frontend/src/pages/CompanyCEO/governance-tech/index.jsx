import { Route, Routes } from 'react-router-dom';
import PlaceholderRoute from '../layout/PlaceholderRoute';
import CompanySettingsPage from './CompanySettingsPage';

export default function GovernanceTechGroup() {
  return (
    <Routes>
      <Route path="settings" element={<CompanySettingsPage />} />
      {['technology-it', 'board-governance', 'corporate-communications'].map((path) => <Route key={path} path={path} element={<PlaceholderRoute />} />)}
    </Routes>
  );
}
