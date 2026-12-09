import { useCallback, useEffect, useState } from 'react';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { modernPayrollApi } from '../../../services/modernPayrollApi';
import { formatCurrency } from '../../Staff/shared/staffShared';
import '../../../styles/payroll-dashboard.css';

const currentMonth = new Date().getMonth() + 1;
const currentYear = new Date().getFullYear();
const showMoney = (value) => (value == null ? '—' : formatCurrency(value));

export default function LaborCostDashboard() {
  const [month, setMonth] = useState(currentMonth);
  const [year, setYear] = useState(currentYear);
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setReport(await modernPayrollApi.getCompanyLaborCost(month, year));
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'Company labor-cost data could not be loaded.'));
      setReport(null);
    } finally {
      setLoading(false);
    }
  }, [month, year]);

  useEffect(() => { void load(); }, [load]);

  const outlets = Array.isArray(report?.outlets) ? report.outlets : [];
  const coverage = report?.revenue_coverage || { available_outlets: 0, total_outlets: outlets.length };
  const payrollCoverage = report?.payroll_coverage || { available_outlets: 0, total_outlets: outlets.length };

  return (
    <div className="company-ceo-page payroll-page">
      <header className="company-ceo-page-header">
        <p>Finance & Legal · Workforce</p>
        <div className="payroll-header-row">
          <div>
            <h1>Labor Cost</h1>
            <span>Compare fully burdened payroll cost with outlet revenue across your company.</span>
          </div>
          <div className="payroll-period-controls">
            <label>
              <span>Month</span>
              <select value={month} onChange={(event) => setMonth(Number(event.target.value))}>
                {Array.from({ length: 12 }, (_, index) => (
                  <option key={index + 1} value={index + 1}>
                    {new Date(2000, index, 1).toLocaleString('en-IN', { month: 'long' })}
                  </option>
                ))}
              </select>
            </label>
            <label><span>Year</span><input type="number" min="2000" max="2200" value={year} onChange={(event) => setYear(Number(event.target.value))} /></label>
            <button type="button" className="payroll-secondary-button" onClick={() => void load()}>Refresh</button>
          </div>
        </div>
      </header>

      {error ? <div className="company-ceo-error" role="alert">{error}</div> : null}
      {loading ? <div className="manager-inline-state" role="status">Loading company labor-cost report…</div> : null}

      {!loading && report ? (
        <>
          <section className="payroll-overview-grid">
            <article className="payroll-metric-card"><span>Fully burdened CTC</span><strong>{showMoney(payrollCoverage.available_outlets ? report.total_ctc : null)}</strong></article>
            <article className="payroll-metric-card"><span>Recorded outlet revenue</span><strong>{showMoney(report.revenue)}</strong></article>
            <article className="payroll-metric-card payroll-metric-highlight">
              <span>Labor cost %</span>
              <strong>{report.labor_cost_percent == null ? '—' : `${report.labor_cost_percent.toFixed(2)}%`}</strong>
            </article>
            <article className="payroll-metric-card"><span>Data coverage</span><strong>{payrollCoverage.available_outlets}/{payrollCoverage.total_outlets} payroll · {coverage.available_outlets}/{coverage.total_outlets} revenue</strong></article>
          </section>

          <section className="manager-panel">
            <div className="payroll-section-heading">
              <div><h2>Outlet comparison</h2><p>Labor cost percentage is CTC divided by recorded revenue for the selected period.</p></div>
              <span className="payroll-count">{outlets.length} outlets</span>
            </div>
            <div className="payroll-table-wrap">
              <table className="payroll-table payroll-outlet-table">
                <thead><tr><th>Outlet</th><th>Payroll status</th><th>Fully burdened CTC</th><th>Revenue</th><th>Labor cost %</th></tr></thead>
                <tbody>
                  {outlets.map((outlet) => (
                    <tr key={outlet.outlet_id}>
                      <td><strong>{outlet.outlet_name}</strong></td>
                      <td>{outlet.payroll_status || 'Not run'}</td>
                      <td>{showMoney(outlet.payroll_run_id ? outlet.total_ctc : null)}</td>
                      <td>{showMoney(outlet.revenue)}</td>
                      <td>
                        {outlet.labor_cost_percent == null ? (
                          <span className="payroll-empty-note">Unavailable</span>
                        ) : (
                          <div className="payroll-ratio">
                            <strong>{outlet.labor_cost_percent.toFixed(2)}%</strong>
                            <span className="payroll-ratio-track">
                              <span style={{ width: `${Math.min(outlet.labor_cost_percent, 100)}%` }} />
                            </span>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                  {!outlets.length ? <tr><td colSpan={5}>No active outlets are available.</td></tr> : null}
                </tbody>
              </table>
            </div>
            {coverage.available_outlets < coverage.total_outlets || payrollCoverage.available_outlets < payrollCoverage.total_outlets ? (
              <p className="payroll-data-note" role="note">Company labor cost % is withheld until payroll runs and revenue data are available for every outlet in the selected period.</p>
            ) : null}
          </section>
        </>
      ) : null}
    </div>
  );
}
