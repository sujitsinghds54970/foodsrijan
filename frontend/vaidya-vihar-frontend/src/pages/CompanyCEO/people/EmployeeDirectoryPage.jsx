import { useCallback, useEffect, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { companyCeoStaffApi } from '../../../services/companyCeoStaffApi';
import { staffRoleLabel } from '../../../services/staffApi';
import {
  Avatar,
  LoadingBlock,
  PageHeader,
  RolePill,
  SectionEmpty,
  StatusPill,
  formatDate,
  readCollection,
} from '../../Staff/shared/staffShared';
import '../../../styles/staff.css';

export default function EmployeeDirectoryPage() {
  const workspace = useOutletContext();
  const [filters, setFilters] = useState({ search: '', outlet_id: '', status: '' });
  const [state, setState] = useState({ loading: true, items: [], error: '' });

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: '' }));
    try {
      const response = await companyCeoStaffApi.list({
        search: filters.search.trim() || undefined,
        outlet_id: filters.outlet_id ? Number(filters.outlet_id) : undefined,
        status: filters.status || undefined,
        page: 1,
        page_size: 100,
      });
      setState({
        loading: false,
        items: readCollection(response, ['items']),
        error: '',
      });
    } catch (error) {
      setState({ loading: false, items: [], error: apiErrorMessage(error, 'Employee directory could not be loaded.') });
    }
  }, [filters]);

  useEffect(() => { void load(); }, [load]);

  return (
    <div className="staff-page">
      <PageHeader
        eyebrow="Company CEO · People"
        title="Employee directory"
        description={`Staff records across ${workspace?.company?.name || 'your company'}, refreshed from the live staff registry.`}
        action={<button type="button" className="manager-inline-action" onClick={() => void load()}>Refresh</button>}
      />
      <section className="manager-panel">
        <div className="staff-team-toolbar">
          <label className="staff-team-search">
            <span className="exec-eyebrow">Search</span>
            <input value={filters.search} onChange={(event) => setFilters((current) => ({ ...current, search: event.target.value }))} placeholder="Name, phone, or employee code" />
          </label>
          <label className="staff-form-field">
            <span>Outlet</span>
            <select value={filters.outlet_id} onChange={(event) => setFilters((current) => ({ ...current, outlet_id: event.target.value }))}>
              <option value="">All outlets</option>
              {(workspace?.branches || []).map((branch) => <option value={branch.id} key={branch.id}>{branch.name}</option>)}
            </select>
          </label>
          <label className="staff-form-field">
            <span>Status</span>
            <select value={filters.status} onChange={(event) => setFilters((current) => ({ ...current, status: event.target.value }))}>
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </label>
        </div>
      </section>
      {state.loading ? <LoadingBlock label="Loading employee directory" /> : null}
      {!state.loading && state.error ? <div className="manager-inline-state" role="alert"><strong>Directory unavailable.</strong><span>{state.error}</span><button type="button" className="manager-inline-action" onClick={() => void load()}>Retry</button></div> : null}
      {!state.loading && !state.error && !state.items.length ? <section className="manager-panel"><SectionEmpty title="No employees found" description="No staff records match this company and filter." /></section> : null}
      {!state.loading && !state.error && state.items.length ? (
        <section className="staff-card-grid" aria-label="Company employee directory">
          {state.items.map((staff) => {
            const name = staff.full_name || [staff.first_name, staff.last_name].filter(Boolean).join(' ') || staff.username || 'Staff';
            const active = staff.is_active !== false;
            return (
              <article className="staff-team-card" key={staff.id}>
                <div className="staff-card-header">
                  <div className="staff-card-identity">
                    <Avatar name={name} photoUrl={staff.photo_url || staff.profile_photo_url} />
                    <div className="staff-card-name"><strong>{name}</strong><span className="staff-card-code">{staff.employee_code || 'Code pending'}</span></div>
                  </div>
                  <RolePill role={staff.staff_role || staff.role || 'staff'} />
                </div>
                <div className="staff-card-facts">
                  <div><span>Outlet</span><strong>{staff.outlet?.name || workspace?.branches?.find((branch) => branch.id === staff.outlet_id)?.name || '—'}</strong></div>
                  <div><span>Phone</span><strong>{staff.phone || '—'}</strong></div>
                  <div><span>Joining date</span><strong>{formatDate(staff.joining_date)}</strong></div>
                  <div><span>Status</span><StatusPill active={active} label={active ? 'Active' : 'Inactive'} /></div>
                </div>
                <div className="staff-card-footer"><span>{staffRoleLabel(staff.staff_role || staff.role || 'staff')}</span></div>
              </article>
            );
          })}
        </section>
      ) : null}
    </div>
  );
}
