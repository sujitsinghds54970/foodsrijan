import { useCallback, useEffect, useMemo, useState } from 'react';
import { toast } from 'react-hot-toast';
import EmptyState from '../../../components/SuperCEO/common/EmptyState';
import LoadingSkeleton from '../../../components/SuperCEO/common/LoadingSkeleton';
import { apiErrorMessage, companyManagementApi } from '../../../services/companyManagementApi';

export default function TalentPage() {
  const [companies, setCompanies] = useState([]);
  const [companyId, setCompanyId] = useState('');
  const [search, setSearch] = useState('');
  const [department, setDepartment] = useState('');
  const [page, setPage] = useState(1);
  const [summary, setSummary] = useState(null);
  const [employees, setEmployees] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, page_size: 25, total: 0 });
  const [loading, setLoading] = useState(true);
  const [selectedEmployee, setSelectedEmployee] = useState(null);

  const loadCompanies = useCallback(async () => {
    try {
      const response = await companyManagementApi.list({ page: 1, page_size: 100, include_deleted: false });
      const rows = response.data.companies || [];
      setCompanies(rows);
      if (!companyId && rows.length) setCompanyId(String(rows[0].id));
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Unable to load companies.'));
    }
  }, [companyId]);

  const loadTalent = useCallback(async () => {
    setLoading(true);
    try {
      const params = {
        company_id: companyId ? Number(companyId) : undefined,
        department: department || undefined,
        search: search || undefined,
        page,
        page_size: 25,
      };
      const [summaryResponse, employeeResponse] = await Promise.all([
        companyManagementApi.talentSummary(params),
        companyManagementApi.talentEmployees(params),
      ]);
      setSummary(summaryResponse.data);
      setEmployees(employeeResponse.data.employees || []);
      setPagination(employeeResponse.data.pagination || { page, page_size: 25, total: 0 });
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Unable to load Talent & HR data.'));
      setSummary(null);
      setEmployees([]);
    } finally {
      setLoading(false);
    }
  }, [companyId, department, search, page]);

  useEffect(() => { void loadCompanies(); }, [loadCompanies]);
  useEffect(() => { void loadTalent(); }, [loadTalent]);

  const departmentOptions = useMemo(
    () => (summary?.departments || []).map((item) => item.name).filter((name) => name !== 'Unassigned'),
    [summary],
  );

  const pageCount = Math.max(1, Math.ceil(pagination.total / pagination.page_size));

  return (
    <section>
      <header className="exec-hero">
        <div>
          <p className="eyebrow">People</p>
          <h2>Talent &amp; HR command</h2>
          <p className="page-subtitle">Authorized workforce visibility from persisted employee and organizational records.</p>
        </div>
      </header>

      <article className="panel">
        <div className="digital-reach-toolbar">
          <label>
            <span>Company</span>
            <select value={companyId} onChange={(event) => { setCompanyId(event.target.value); setPage(1); setSelectedEmployee(null); }}>
              <option value="">Group scope</option>
              {companies.map((company) => <option key={company.id} value={company.id}>{company.name}</option>)}
            </select>
          </label>
          <label>
            <span>Department</span>
            <select value={department} onChange={(event) => { setDepartment(event.target.value); setPage(1); }}>
              <option value="">All departments</option>
              {departmentOptions.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
          </label>
          <label>
            <span>Search personnel</span>
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Name, email, or employee code" />
          </label>
          <button className="ghost-button compact" type="button" onClick={() => void loadTalent()} disabled={loading}>Refresh</button>
        </div>

        {loading ? <LoadingSkeleton /> : (
          <>
            <div className="metric-grid four-up">
              <article className="metric-card"><span>Total workforce</span><strong>{summary?.total_workforce ?? 0}</strong></article>
              <article className="metric-card"><span>Active employees</span><strong>{summary?.active_employees ?? 0}</strong></article>
              <article className="metric-card"><span>Inactive employees</span><strong>{summary?.inactive_employees ?? 0}</strong></article>
              <article className="metric-card"><span>Departments</span><strong>{summary?.departments?.length ?? 0}</strong></article>
            </div>

            {summary?.payroll_summary?.available === false && (
              <p className="digital-reach-empty-note">{summary.payroll_summary.reason}</p>
            )}

            {employees.length ? (
              <div className="table-shell">
                <div className="table-header department-head-row">
                  <span>Employee</span>
                  <span>Assignment</span>
                  <span>Status</span>
                  <span>Action</span>
                </div>
                {employees.map((employee) => (
                  <div className="table-row department-head-row" key={employee.id}>
                    <div>
                      <strong>{employee.name}</strong>
                      <div className="mini-meta">{employee.employee_code || employee.staff_employee_id || employee.username}</div>
                    </div>
                    <div>
                      <strong>{employee.department || 'Unassigned department'}</strong>
                      <div className="mini-meta">{employee.branch?.name || 'No branch'} · {employee.designation || 'No designation'}</div>
                    </div>
                    <span className={`status-chip ${employee.is_active ? 'stable' : 'watchlist'}`}>{employee.is_active ? 'Active' : 'Inactive'}</span>
                    <button className="ghost-button compact" type="button" onClick={() => setSelectedEmployee(employee)}>View</button>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState title="No personnel records found" description="No staff identities match the selected scope and filters." />
            )}

            <div className="digital-operational-actions">
              <button className="ghost-button" type="button" disabled={page <= 1} onClick={() => setPage((current) => Math.max(1, current - 1))}>Previous</button>
              <span className="mini-meta">Page {pagination.page} of {pageCount} · {pagination.total} employees</span>
              <button className="ghost-button" type="button" disabled={page >= pageCount} onClick={() => setPage((current) => current + 1)}>Next</button>
            </div>

            {selectedEmployee && (
              <article className="panel" aria-label="Employee detail">
                <div className="panel-header">
                  <h3>{selectedEmployee.name}</h3>
                  <button className="ghost-button compact" type="button" onClick={() => setSelectedEmployee(null)}>Close</button>
                </div>
                <dl className="company-facts">
                  <div><dt>Employee ID</dt><dd>{selectedEmployee.employee_code || selectedEmployee.staff_employee_id || 'Not assigned'}</dd></div>
                  <div><dt>Company</dt><dd>{selectedEmployee.company?.name || 'Not assigned'}</dd></div>
                  <div><dt>Brand</dt><dd>{selectedEmployee.brand?.name || 'Not assigned'}</dd></div>
                  <div><dt>Branch</dt><dd>{selectedEmployee.branch?.name || 'Not assigned'}</dd></div>
                  <div><dt>Department</dt><dd>{selectedEmployee.department || 'Unassigned'}</dd></div>
                  <div><dt>Designation</dt><dd>{selectedEmployee.designation || 'Not assigned'}</dd></div>
                  <div><dt>Employment type</dt><dd>{selectedEmployee.employment_type || 'Not assigned'}</dd></div>
                  <div><dt>Joining date</dt><dd>{selectedEmployee.joining_date || 'Not assigned'}</dd></div>
                  <div><dt>Probation end</dt><dd>{selectedEmployee.probation_end_date || 'Not assigned'}</dd></div>
                  <div><dt>Reporting manager</dt><dd>{selectedEmployee.manager?.name || 'Not assigned'}</dd></div>
                </dl>
              </article>
            )}
          </>
        )}
      </article>
    </section>
  );
}
