import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { modernPayrollApi } from '../../../services/modernPayrollApi';
import { formatCurrency } from '../../Staff/shared/staffShared';
import '../../../styles/payroll-dashboard.css';

const currentMonth = new Date().getMonth() + 1;
const currentYear = new Date().getFullYear();
const showMoney = (value) => (value == null ? '—' : formatCurrency(value));

const formFromItem = (item) => ({
  basic_salary: item.basic_salary ?? '',
  hra: item.hra ?? 0,
  other_allowances: item.other_allowances ?? 0,
  pf_applicable: item.pf_applicable !== false,
  esi_applicable: item.esi_applicable !== false,
  pt_state: item.pt_state || '',
});

export default function PayrollPage() {
  const [month, setMonth] = useState(currentMonth);
  const [year, setYear] = useState(currentYear);
  const [items, setItems] = useState([]);
  const [forms, setForms] = useState({});
  const [laborCost, setLaborCost] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [savingId, setSavingId] = useState(null);
  const [running, setRunning] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [salaryResponse, laborResponse] = await Promise.all([
        modernPayrollApi.getSalaryStructures(),
        modernPayrollApi.getManagerLaborCost(month, year),
      ]);
      const salaryItems = Array.isArray(salaryResponse.items) ? salaryResponse.items : [];
      setItems(salaryItems);
      setForms(Object.fromEntries(salaryItems.map((item) => [item.user_id, formFromItem(item)])));
      setLaborCost(laborResponse.outlets?.[0] || null);
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'Payroll data could not be loaded.'));
    } finally {
      setLoading(false);
    }
  }, [month, year]);

  useEffect(() => { void load(); }, [load]);

  const setField = (userId, field, value) => {
    setForms((current) => ({
      ...current,
      [userId]: { ...current[userId], [field]: value },
    }));
  };

  const saveSalary = async (item) => {
    const form = forms[item.user_id] || formFromItem(item);
    setSavingId(item.user_id);
    try {
      await modernPayrollApi.saveSalaryStructure(item.user_id, {
        ...form,
        basic_salary: Number(form.basic_salary || 0),
        hra: Number(form.hra || 0),
        other_allowances: Number(form.other_allowances || 0),
      });
      toast.success(`Salary structure saved for ${item.name}.`);
      await load();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Salary structure could not be saved.'));
    } finally {
      setSavingId(null);
    }
  };

  const runPayroll = async (event) => {
    event.preventDefault();
    setRunning(true);
    try {
      const response = await modernPayrollApi.createRun(Number(month), Number(year));
      toast.success(`Payroll run created for ${response.payroll_run.staff_count} staff.`);
      await load();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Payroll run could not be created.'));
    } finally {
      setRunning(false);
    }
  };

  const missingStructures = items.filter((item) => !item.configured).length;

  return (
    <div className="manager-page payroll-page">
      <header className="manager-page-header">
        <p>Finance & Stock · Payroll</p>
        <div className="payroll-header-row">
          <div>
            <h1>Payroll</h1>
            <span>Review salary structures, run outlet payroll, and track fully burdened labor cost.</span>
          </div>
          <button type="button" className="manager-inline-action" onClick={() => void load()}>Refresh</button>
        </div>
      </header>

      <form className="manager-panel payroll-run-form" onSubmit={runPayroll}>
        <div>
          <p className="payroll-eyebrow">Monthly payroll</p>
          <h2>Run payroll for your outlet</h2>
          <p className="payroll-muted">Runs are created as drafts. Attendance must be approved and salary structures configured.</p>
        </div>
        <div className="payroll-run-controls">
          <label>
            <span>Month</span>
            <select value={month} onChange={(event) => setMonth(Number(event.target.value))}>
              {Array.from({ length: 12 }, (_, index) => (
                <option key={index + 1} value={index + 1}>
                  {new Date(2026, index, 1).toLocaleString('en-IN', { month: 'long' })}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Year</span>
            <input type="number" min="2000" max="2200" value={year} onChange={(event) => setYear(Number(event.target.value))} />
          </label>
          <button type="submit" className="payroll-primary-button" disabled={running || loading || !items.length || missingStructures > 0}>
            {running ? 'Creating run…' : 'Create payroll run'}
          </button>
        </div>
        {missingStructures > 0 ? (
          <p className="payroll-warning" role="status">
            Configure salary structures for {missingStructures} staff member{missingStructures === 1 ? '' : 's'} before creating a run.
          </p>
        ) : null}
      </form>

      {error ? <div className="manager-inline-state" role="alert">{error}</div> : null}

      <section className="payroll-overview-grid">
        <article className="payroll-metric-card"><span>Fully burdened CTC</span><strong>{laborCost?.payroll_run_id ? showMoney(laborCost.total_ctc) : '—'}</strong></article>
        <article className="payroll-metric-card"><span>Gross earnings</span><strong>{laborCost?.payroll_run_id ? showMoney(laborCost.total_gross) : '—'}</strong></article>
        <article className="payroll-metric-card"><span>Outlet revenue</span><strong>{showMoney(laborCost?.revenue)}</strong></article>
        <article className="payroll-metric-card payroll-metric-highlight"><span>Labor cost %</span><strong>{laborCost?.labor_cost_percent == null ? '—' : `${laborCost.labor_cost_percent.toFixed(2)}%`}</strong></article>
      </section>

      <section className="manager-panel">
        <div className="payroll-section-heading">
          <div><h2>Staff salary structures</h2><p>Confirm each employee’s basic salary, allowances, and statutory applicability.</p></div>
          <span className="payroll-count">{items.length} staff</span>
        </div>
        {loading ? <div className="payroll-empty-note" role="status">Loading staff salary data…</div> : null}
        {!loading && !items.length ? <div className="payroll-empty-note">No active staff are assigned to this outlet.</div> : null}
        <div className="payroll-staff-list">
          {items.map((item) => {
            const form = forms[item.user_id] || formFromItem(item);
            return (
              <article className="payroll-staff-card" key={item.user_id}>
                <div className="payroll-staff-heading">
                  <div><h3>{item.name}</h3><span>{item.employee_code || `Staff #${item.user_id}`}</span></div>
                  <span className={`payroll-status${item.configured ? ' is-configured' : ' is-unconfigured'}`}>
                    {item.configured ? 'Configured' : 'Needs setup'}
                  </span>
                </div>
                <div className="payroll-salary-fields">
                  <label><span>Basic salary (₹)</span><input type="number" min="0" step="0.01" value={form.basic_salary} onChange={(event) => setField(item.user_id, 'basic_salary', event.target.value)} /></label>
                  <label><span>HRA (₹)</span><input type="number" min="0" step="0.01" value={form.hra} onChange={(event) => setField(item.user_id, 'hra', event.target.value)} /></label>
                  <label><span>Other allowances (₹)</span><input type="number" min="0" step="0.01" value={form.other_allowances} onChange={(event) => setField(item.user_id, 'other_allowances', event.target.value)} /></label>
                  <label><span>PT state</span><input type="text" maxLength="64" value={form.pt_state} onChange={(event) => setField(item.user_id, 'pt_state', event.target.value)} /></label>
                </div>
                <div className="payroll-staff-actions">
                  <label className="payroll-checkbox"><input type="checkbox" checked={form.pf_applicable} onChange={(event) => setField(item.user_id, 'pf_applicable', event.target.checked)} /><span>PF applicable</span></label>
                  <label className="payroll-checkbox"><input type="checkbox" checked={form.esi_applicable} onChange={(event) => setField(item.user_id, 'esi_applicable', event.target.checked)} /><span>ESI applicable</span></label>
                  <button type="button" className="payroll-secondary-button" onClick={() => void saveSalary(item)} disabled={savingId === item.user_id}>
                    {savingId === item.user_id ? 'Saving…' : 'Save salary'}
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      <section className="manager-panel">
        <div className="payroll-section-heading"><div><h2>Run staff CTC</h2><p>Current period fully burdened cost by staff member.</p></div></div>
        <div className="payroll-table-wrap">
          <table className="payroll-table">
            <thead><tr><th>Staff</th><th>Gross</th><th>Net pay</th><th>Fully burdened CTC</th></tr></thead>
            <tbody>
              {(laborCost?.staff || []).map((staff) => (
                <tr key={staff.user_id}>
                  <td>{staff.name}<small>{staff.employee_code || `Staff #${staff.user_id}`}</small></td>
                  <td>{formatCurrency(staff.total_gross)}</td>
                  <td>{formatCurrency(staff.net_pay)}</td>
                  <td><strong>{formatCurrency(staff.total_ctc)}</strong></td>
                </tr>
              ))}
              {!loading && !laborCost?.staff?.length ? <tr><td colSpan={4}>No payroll run exists for this period.</td></tr> : null}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
