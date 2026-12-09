import { useCallback, useEffect, useMemo, useState } from 'react';
import { FiActivity, FiCalendar, FiCheck, FiEdit2, FiPlus, FiTarget } from 'react-icons/fi';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { performanceApi } from '../../../services/performanceApi';
import '../../../styles/performance-admin.css';

const EMPTY_KPI_FORM = {
  kpi_name: '',
  weight_percentage: '',
  target_value: '',
  unit: 'score',
};

const EMPTY_CYCLE_FORM = { name: '', start_date: '', end_date: '' };
const BASE_ROLES = [
  'chef',
  'sous_chef',
  'kitchen_helper',
  'cashier',
  'waiter',
  'cleaner',
  'delivery_rider',
  'store_keeper',
  'shift_supervisor',
];

const formatDate = (value) => {
  if (!value) return '—';
  const parsed = new Date(`${value}T00:00:00`);
  return Number.isNaN(parsed.getTime())
    ? '—'
    : parsed.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
};

const normalizeRole = (role) => String(role || '').toLowerCase().replace(/[-\s]+/g, '_');

const labelRole = (role) => String(role || '')
  .replace(/[_-]+/g, ' ')
  .replace(/\b\w/g, (letter) => letter.toUpperCase());

function PerformanceAdminPage({ scope = 'company' }) {
  const [companyId, setCompanyId] = useState('');
  const [companies, setCompanies] = useState([]);
  const [kpiData, setKpiData] = useState(null);
  const [cycleData, setCycleData] = useState(null);
  const [roleName, setRoleName] = useState('chef');
  const [kpiForm, setKpiForm] = useState(EMPTY_KPI_FORM);
  const [editingKpiId, setEditingKpiId] = useState(null);
  const [cycleForm, setCycleForm] = useState(EMPTY_CYCLE_FORM);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      if (scope === 'super') {
        const result = await performanceApi.listCompanies();
        setCompanies(result.companies || []);
        if (!companyId) {
          setKpiData(null);
          setCycleData(null);
          return;
        }
      }
      const [nextKpis, nextCycles] = await Promise.all([
        performanceApi.listKpis(scope, companyId || undefined),
        performanceApi.listCycles(scope, companyId || undefined),
      ]);
      setKpiData(nextKpis);
      setCycleData(nextCycles);
      if (nextKpis.roles?.length && !nextKpis.roles.some((role) => normalizeRole(role) === normalizeRole(roleName))) {
        setRoleName(nextKpis.roles[0]);
      }
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'Performance administration could not be loaded.'));
      setKpiData(null);
      setCycleData(null);
    } finally {
      setLoading(false);
    }
  }, [scope, companyId, roleName]);

  useEffect(() => { void load(); }, [load]);

  const roles = useMemo(() => {
    const roleMap = new Map();
    [...BASE_ROLES, ...(kpiData?.roles || [])].forEach((role) => {
      const key = normalizeRole(role);
      if (!roleMap.has(key)) roleMap.set(key, role);
    });
    return [...roleMap.values()].sort((first, second) => first.localeCompare(second));
  }, [kpiData?.roles]);
  const roleKpis = (kpiData?.kpis || []).filter(
    (item) => normalizeRole(item.role_name) === normalizeRole(roleName),
  );
  const totalWeight = roleKpis.reduce((sum, item) => sum + Number(item.weight_percentage), 0);
  const weightPercent = Math.min(100, Math.max(0, totalWeight));
  const selectedCompanyName = companies.find((company) => String(company.id) === String(companyId))?.name;
  const currentCycle = cycleData?.current_cycle;

  const submitKpi = async (event) => {
    event.preventDefault();
    if (busy) return;
    const newWeight = Number(kpiForm.weight_percentage);
    const target = Number(kpiForm.target_value);
    const baseWeight = editingKpiId
      ? roleKpis.reduce((sum, item) => sum + (item.id === editingKpiId ? 0 : Number(item.weight_percentage)), 0)
      : totalWeight;
    const proposedTotal = baseWeight + newWeight;
    if (proposedTotal > 100) {
      setError(`This KPI would take ${labelRole(roleName)} to ${proposedTotal}% weight. Reduce another KPI first.`);
      return;
    }
    if (!kpiForm.kpi_name.trim() || !Number.isFinite(target) || target <= 0 || !Number.isFinite(newWeight) || newWeight <= 0 || !kpiForm.unit.trim()) {
      setError('Enter a KPI name, positive target, positive weight, and unit.');
      return;
    }
    setBusy('kpi');
    setError('');
    setNotice('');
    try {
      await performanceApi.saveKpi(scope, companyId || undefined, {
        role_name: roleName,
        kpi_name: kpiForm.kpi_name.trim(),
        weight_percentage: newWeight,
        target_value: target,
        unit: kpiForm.unit.trim(),
      });
      setKpiForm(EMPTY_KPI_FORM);
      setEditingKpiId(null);
      await load();
      setNotice(`KPI saved. ${labelRole(roleName)} now has ${proposedTotal}% of 100% weight configured.`);
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'The role KPI could not be saved.'));
    } finally {
      setBusy('');
    }
  };

  const editKpi = (kpi) => {
    setEditingKpiId(kpi.id);
    setKpiForm({
      kpi_name: kpi.kpi_name,
      weight_percentage: String(kpi.weight_percentage),
      target_value: String(kpi.target_value),
      unit: kpi.unit,
    });
  };

  const submitCycle = async (event) => {
    event.preventDefault();
    if (busy) return;
    setBusy('cycle');
    setError('');
    setNotice('');
    try {
      await performanceApi.createCycle(scope, companyId || undefined, cycleForm);
      setCycleForm(EMPTY_CYCLE_FORM);
      await load();
      setNotice('Performance cycle created and activated.');
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'The performance cycle could not be created.'));
    } finally {
      setBusy('');
    }
  };

  const isSuperScope = scope === 'super';
  const selectedCompany = !isSuperScope || Boolean(companyId);

  return (
    <main className="performance-admin-page">
      <header className="performance-admin-hero">
        <div>
          <p className="performance-admin-eyebrow">{isSuperScope ? 'SUPER CEO · GROUP GOVERNANCE' : 'COMPANY CEO · PEOPLE GOVERNANCE'}</p>
          <h1>Performance Administration</h1>
          <p>Set measurable role expectations and open the performance cycles used by manager and staff scorecards.</p>
        </div>
        {selectedCompany ? (
          <span className="performance-admin-scope-chip">
            {isSuperScope ? selectedCompanyName || 'Selected company' : 'Company scope'}
          </span>
        ) : null}
      </header>

      {isSuperScope ? (
        <section className="performance-admin-company-select">
          <label htmlFor="performance-admin-company">Configure company</label>
          <select id="performance-admin-company" value={companyId} onChange={(event) => setCompanyId(event.target.value)}>
            <option value="">Select a company</option>
            {companies.map((company) => <option value={company.id} key={company.id}>{company.name}</option>)}
          </select>
        </section>
      ) : null}

      {error ? <div className="performance-admin-alert" role="alert">{error}</div> : null}
      {notice ? <div className="performance-admin-notice" role="status"><FiCheck aria-hidden="true" /> {notice}</div> : null}
      {loading ? <div className="performance-admin-loading" role="status">Loading performance configuration…</div> : null}

      {!loading && isSuperScope && !companyId ? (
        <div className="performance-admin-empty">
          <strong>Select a company to manage performance settings</strong>
          <p>Company-specific KPIs and cycles are isolated from the rest of the group.</p>
        </div>
      ) : null}

      {!loading && selectedCompany && kpiData && cycleData ? (
        <>
          <section className="performance-admin-panel">
            <header className="performance-admin-section-heading">
              <div>
                <p className="performance-admin-eyebrow">ROLE KPI BUILDER</p>
                <h2>Weighted role scorecard</h2>
                <p>Configure company-wide targets. A role is complete only when its weights total exactly 100%.</p>
              </div>
              <FiTarget className="performance-admin-heading-icon" aria-hidden="true" />
            </header>

            <div className="performance-admin-role-row">
              <label>
                <span>Staff role</span>
                <select
                  value={roles.find((role) => normalizeRole(role) === normalizeRole(roleName)) || roleName}
                  onChange={(event) => {
                    setRoleName(event.target.value);
                    setEditingKpiId(null);
                    setKpiForm(EMPTY_KPI_FORM);
                    setError('');
                  }}
                >
                  {roles.map((role) => <option key={role} value={role}>{labelRole(role)}</option>)}
                </select>
              </label>
              <div className={`performance-admin-weight-status${Math.abs(totalWeight - 100) < 0.001 ? ' is-complete' : ''}`}>
                <div><small>Configured weight</small><strong>{totalWeight}% <span>/ 100%</span></strong></div>
                <div className="performance-admin-weight-track" role="progressbar" aria-label="Role KPI weight total" aria-valuemin={0} aria-valuemax={100} aria-valuenow={weightPercent}>
                  <span style={{ width: `${weightPercent}%` }} />
                </div>
                <small>{Math.abs(totalWeight - 100) < 0.001 ? 'Weight complete' : `${Math.max(0, 100 - totalWeight)}% remaining`}</small>
              </div>
            </div>

            <div className="performance-admin-kpi-layout">
              <form className="performance-admin-form" onSubmit={(event) => void submitKpi(event)}>
                <h3>{editingKpiId ? 'Edit KPI' : 'Add role KPI'}</h3>
                <label>
                  <span>KPI name</span>
                  <input required maxLength={120} value={kpiForm.kpi_name} onChange={(event) => setKpiForm((current) => ({ ...current, kpi_name: event.target.value }))} placeholder="Food Quality" />
                </label>
                <div className="performance-admin-form-pair">
                  <label>
                    <span>Target value</span>
                    <input required type="number" min="0.01" step="0.01" value={kpiForm.target_value} onChange={(event) => setKpiForm((current) => ({ ...current, target_value: event.target.value }))} placeholder="95" />
                  </label>
                  <label>
                    <span>Unit</span>
                    <input required maxLength={40} value={kpiForm.unit} onChange={(event) => setKpiForm((current) => ({ ...current, unit: event.target.value }))} placeholder="percent" />
                  </label>
                </div>
                <label>
                  <span>Weight (%)</span>
                  <input required type="number" min="0.01" max="100" step="0.01" value={kpiForm.weight_percentage} onChange={(event) => setKpiForm((current) => ({ ...current, weight_percentage: event.target.value }))} placeholder="25" />
                </label>
                <div className="performance-admin-form-actions">
                  {editingKpiId ? <button type="button" className="performance-admin-button is-secondary" onClick={() => { setEditingKpiId(null); setKpiForm(EMPTY_KPI_FORM); }}>Cancel edit</button> : null}
                  <button type="submit" className="performance-admin-button is-primary" disabled={busy !== ''}>
                    <FiPlus aria-hidden="true" /> {busy === 'kpi' ? 'Saving…' : editingKpiId ? 'Update KPI' : 'Save KPI'}
                  </button>
                </div>
              </form>

              <div className="performance-admin-kpi-list">
                {!roleKpis.length ? (
                  <div className="performance-admin-empty">
                    <strong>No KPIs configured for {labelRole(roleName)}</strong>
                    <p>Add the role’s measurable outcomes and complete the full 100% weight allocation.</p>
                  </div>
                ) : roleKpis.map((kpi) => (
                  <article className="performance-admin-kpi-card" key={kpi.id}>
                    <span className="performance-admin-kpi-weight">{kpi.weight_percentage}%</span>
                    <div>
                      <strong>{kpi.kpi_name}</strong>
                      <small>Target {kpi.target_value} {kpi.unit}</small>
                    </div>
                    <button type="button" className="performance-admin-icon-button" onClick={() => editKpi(kpi)} aria-label={`Edit ${kpi.kpi_name}`}>
                      <FiEdit2 aria-hidden="true" />
                    </button>
                  </article>
                ))}
                {roleKpis.length && Math.abs(totalWeight - 100) < 0.001 ? (
                  <p className="performance-admin-complete"><FiCheck aria-hidden="true" /> This role’s scorecard is fully weighted.</p>
                ) : null}
              </div>
            </div>
          </section>

          <section className="performance-admin-panel">
            <header className="performance-admin-section-heading">
              <div>
                <p className="performance-admin-eyebrow">CYCLE CONTROL</p>
                <h2>Performance cycles</h2>
                <p>Create a company-wide cycle or review the active and historical periods.</p>
              </div>
              <FiActivity className="performance-admin-heading-icon" aria-hidden="true" />
            </header>

            <div className="performance-admin-cycle-layout">
              <article className="performance-admin-current-cycle">
                <div className="performance-admin-cycle-icon"><FiCalendar aria-hidden="true" /></div>
                <div>
                  <small>Current cycle</small>
                  <strong>{currentCycle?.name || 'No current cycle'}</strong>
                  <span>{currentCycle ? `${formatDate(currentCycle.start_date)} – ${formatDate(currentCycle.end_date)}` : 'Create a cycle to activate performance scorecards.'}</span>
                </div>
                {currentCycle ? <span className="performance-admin-cycle-status">ACTIVE</span> : null}
              </article>
              <form className="performance-admin-form performance-admin-cycle-form" onSubmit={(event) => void submitCycle(event)}>
                <h3>Start a performance cycle</h3>
                <label>
                  <span>Cycle name</span>
                  <input required minLength={2} maxLength={120} value={cycleForm.name} onChange={(event) => setCycleForm((current) => ({ ...current, name: event.target.value }))} placeholder="Q4 2026" />
                </label>
                <div className="performance-admin-form-pair">
                  <label>
                    <span>Start date</span>
                    <input required type="date" value={cycleForm.start_date} onChange={(event) => setCycleForm((current) => ({ ...current, start_date: event.target.value }))} />
                  </label>
                  <label>
                    <span>End date</span>
                    <input required type="date" min={cycleForm.start_date || undefined} value={cycleForm.end_date} onChange={(event) => setCycleForm((current) => ({ ...current, end_date: event.target.value }))} />
                  </label>
                </div>
                <div className="performance-admin-form-actions">
                  <button type="submit" className="performance-admin-button is-primary" disabled={busy !== ''}>
                    <FiCalendar aria-hidden="true" /> {busy === 'cycle' ? 'Starting…' : 'Create cycle'}
                  </button>
                </div>
              </form>
            </div>

            <div className="performance-admin-cycle-list">
              <h3>Company cycle history</h3>
              {!cycleData.cycles.length ? <p className="performance-admin-muted">No performance cycles have been created.</p> : null}
              {cycleData.cycles.map((cycle) => (
                <article className="performance-admin-cycle-row" key={cycle.id}>
                  <div>
                    <strong>{cycle.name}</strong>
                    <small>{formatDate(cycle.start_date)} – {formatDate(cycle.end_date)}</small>
                  </div>
                  <span className={`performance-admin-cycle-status${cycle.status === 'active' ? '' : ' is-closed'}`}>{cycle.status.toUpperCase()}</span>
                </article>
              ))}
            </div>
          </section>
        </>
      ) : null}
    </main>
  );
}

export default PerformanceAdminPage;
