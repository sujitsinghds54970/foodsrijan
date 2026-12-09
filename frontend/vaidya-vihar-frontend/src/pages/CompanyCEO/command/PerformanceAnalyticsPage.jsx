import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  FiActivity,
  FiAlertTriangle,
  FiAward,
  FiRefreshCw,
  FiTarget,
  FiTrendingUp,
  FiUsers,
} from 'react-icons/fi';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { performanceApi } from '../../../services/performanceApi';
import '../../../styles/performance-analytics.css';

const formatNumber = (value, digits = 1) => (
  value === null || value === undefined || !Number.isFinite(Number(value))
    ? '—'
    : Number(value).toLocaleString('en-IN', {
      minimumFractionDigits: 0,
      maximumFractionDigits: digits,
    })
);

const formatCurrency = (value) => (
  value === null || value === undefined
    ? '—'
    : `₹${Number(value).toLocaleString('en-IN')}`
);

const outletLevel = (score, highest) => {
  if (score === null || score === undefined) return 'no-data';
  if (score === highest && highest !== null) return 'leading';
  if (score < 70) return 'critical';
  if (score < 85) return 'watch';
  return 'steady';
};

function PerformanceAnalyticsPage({ scope = 'company' }) {
  const [analytics, setAnalytics] = useState(null);
  const [pipeline, setPipeline] = useState(null);
  const [roi, setRoi] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const isGroup = scope === 'group';

  const load = useCallback(async (refresh = false) => {
    if (refresh) setRefreshing(true);
    else setLoading(true);
    setError('');
    try {
      const [nextAnalytics, nextPipeline, nextRoi] = await Promise.all([
        performanceApi.getExecutiveAnalytics(scope),
        performanceApi.getTalentPipeline(scope),
        performanceApi.getLaborRoi(scope),
      ]);
      setAnalytics(nextAnalytics);
      setPipeline(nextPipeline);
      setRoi(nextRoi);
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'Performance analytics could not be loaded.'));
      setAnalytics(null);
      setPipeline(null);
      setRoi(null);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [scope]);

  useEffect(() => { void load(); }, [load]);

  const highestScore = useMemo(() => {
    const scores = (analytics?.outlet_comparison || [])
      .map((outlet) => outlet.avg_performance_score)
      .filter((score) => score !== null && score !== undefined);
    return scores.length ? Math.max(...scores) : null;
  }, [analytics?.outlet_comparison]);

  return (
    <main className="performance-analytics-page">
      <header className="performance-analytics-hero">
        <div>
          <p className="performance-analytics-eyebrow">
            {isGroup ? 'SUPER CEO · GROUP PERFORMANCE INTELLIGENCE' : 'COMPANY CEO · WORKFORCE INTELLIGENCE'}
          </p>
          <h1>Performance Analytics</h1>
          <p>
            Compare outlet productivity, identify promotion-ready talent, and review labor investment signals.
            {isGroup ? ' Data is aggregated across active companies.' : ' Data is scoped to your company.'}
          </p>
          {analytics?.period ? (
            <span className="performance-analytics-period">
              Productivity window: {analytics.period.start_date} – {analytics.period.end_date}
            </span>
          ) : null}
        </div>
        <button
          type="button"
          className="performance-analytics-refresh"
          onClick={() => void load(true)}
          disabled={loading || refreshing}
        >
          <FiRefreshCw aria-hidden="true" className={refreshing ? 'is-spinning' : ''} />
          {refreshing ? 'Refreshing…' : 'Refresh'}
        </button>
      </header>

      {error ? <div className="performance-analytics-alert" role="alert">{error}</div> : null}
      {loading ? <div className="performance-analytics-state" role="status">Loading executive performance data…</div> : null}

      {!loading && analytics && pipeline && roi ? (
        <>
          <section className="performance-analytics-kpis" aria-label="Performance overview">
            <article className="performance-analytics-kpi">
              <span className="performance-analytics-kpi-icon"><FiTarget aria-hidden="true" /></span>
              <small>Average Performance Score</small>
              <strong>{formatNumber(analytics.summary.avg_performance_score)}</strong>
              <span>{analytics.summary.scored_staff_count} scored staff</span>
            </article>
            <article className="performance-analytics-kpi">
              <span className="performance-analytics-kpi-icon"><FiUsers aria-hidden="true" /></span>
              <small>Workforce in Scope</small>
              <strong>{formatNumber(analytics.summary.staff_count, 0)}</strong>
              <span>{analytics.scope.company_count} active {isGroup ? 'companies' : 'company'}</span>
            </article>
            <article className="performance-analytics-kpi">
              <span className="performance-analytics-kpi-icon"><FiAward aria-hidden="true" /></span>
              <small>Ready-Now Talent</small>
              <strong>{formatNumber(pipeline.summary.ready_count, 0)}</strong>
              <span>Performance and training requirements met</span>
            </article>
            <article className="performance-analytics-kpi">
              <span className="performance-analytics-kpi-icon"><FiAlertTriangle aria-hidden="true" /></span>
              <small>Manager Succession Risks</small>
              <strong>{formatNumber(pipeline.summary.outlets_at_succession_risk, 0)}</strong>
              <span>Outlets without a ready manager successor</span>
            </article>
          </section>

          <section className="performance-analytics-panel">
            <header className="performance-analytics-section-heading">
              <div>
                <p className="performance-analytics-eyebrow">OUTLET COMPARISON</p>
                <h2>Performance heatmap</h2>
                <p>Outlet score uses current-cycle scorecards; SPLH and CPLH use the displayed 30-day window.</p>
              </div>
              <FiActivity className="performance-analytics-heading-icon" aria-hidden="true" />
            </header>
            {!analytics.outlet_comparison.length ? (
              <div className="performance-analytics-empty">No active outlets are available in this scope.</div>
            ) : (
              <div className="performance-analytics-table-wrap">
                <table className="performance-analytics-table">
                  <thead>
                    <tr>
                      {isGroup ? <th>Company</th> : null}
                      <th>Outlet</th>
                      <th>Staff</th>
                      <th>Avg Score</th>
                      <th>Avg SPLH</th>
                      <th>Avg CPLH</th>
                      <th>Signal</th>
                    </tr>
                  </thead>
                  <tbody>
                    {analytics.outlet_comparison.map((outlet) => {
                      const level = outletLevel(outlet.avg_performance_score, highestScore);
                      return (
                        <tr className={`is-${level}`} key={`${outlet.company_id}-${outlet.outlet_id}`}>
                          {isGroup ? <td>{outlet.company_name || 'Company'}</td> : null}
                          <td className="performance-analytics-outlet-name">{outlet.outlet_name}</td>
                          <td>{outlet.staff_count}</td>
                          <td>
                            <span className="performance-analytics-score">
                              {formatNumber(outlet.avg_performance_score)}
                            </span>
                            {outlet.avg_performance_score !== null ? (
                              <span className="performance-analytics-score-track">
                                <span style={{ width: `${Math.min(100, Math.max(0, outlet.avg_performance_score))}%` }} />
                              </span>
                            ) : null}
                          </td>
                          <td>{formatNumber(outlet.avg_splh, 2)}</td>
                          <td>{formatNumber(outlet.avg_cplh, 2)}</td>
                          <td>
                            <span className={`performance-analytics-status is-${level}`}>
                              {level === 'leading' ? 'Leading' : level === 'critical' ? 'At risk' : level === 'watch' ? 'Watch' : level === 'no-data' ? 'No data' : 'Stable'}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <div className="performance-analytics-grid">
            <section className="performance-analytics-panel">
              <header className="performance-analytics-section-heading">
                <div>
                  <p className="performance-analytics-eyebrow">SUCCESSION PLANNING</p>
                  <h2>Ready-now talent</h2>
                  <p>Staff meet the score threshold and configured competency and mandatory-training requirements.</p>
                </div>
                <FiAward className="performance-analytics-heading-icon" aria-hidden="true" />
              </header>
              {!pipeline.items.length ? (
                <div className="performance-analytics-empty">
                  No staff currently meet all promotion-readiness requirements.
                </div>
              ) : (
                <div className="performance-analytics-talent-list">
                  {pipeline.items.map((person) => (
                    <article className="performance-analytics-talent-card" key={`${person.company_name}-${person.user_id}-${person.next_role}`}>
                      <div className="performance-analytics-talent-mark"><FiAward aria-hidden="true" /></div>
                      <div className="performance-analytics-talent-copy">
                        <strong>{person.staff_name}</strong>
                        <span>{person.current_role} <b>→</b> {person.next_role}</span>
                        <small>{[person.company_name, person.outlet_name].filter(Boolean).join(' · ')}</small>
                      </div>
                      <div className="performance-analytics-readiness">
                        <strong>{formatNumber(person.performance_score)}%</strong>
                        <small>{person.competencies_met}/{person.required_competencies} skills · {person.training_completed}/{person.required_training} courses</small>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>

            <section className="performance-analytics-panel performance-analytics-succession">
              <header className="performance-analytics-section-heading">
                <div>
                  <p className="performance-analytics-eyebrow">LEADERSHIP COVERAGE</p>
                  <h2>Succession risks</h2>
                  <p>Outlets with no ready-now successor for a configured manager pathway.</p>
                </div>
                <FiAlertTriangle className="performance-analytics-heading-icon" aria-hidden="true" />
              </header>
              {!pipeline.succession_risk_outlets.length ? (
                <div className="performance-analytics-empty is-positive">
                  Every active outlet has at least one ready manager successor.
                </div>
              ) : (
                <div className="performance-analytics-risk-list">
                  {pipeline.succession_risk_outlets.map((outlet) => (
                    <article key={`${outlet.company_name}-${outlet.outlet_id}`}>
                      <span className="performance-analytics-risk-icon"><FiAlertTriangle aria-hidden="true" /></span>
                      <div>
                        <strong>{outlet.outlet_name}</strong>
                        <small>{outlet.company_name ? `${outlet.company_name} · ` : ''}No ready {outlet.successor_role} successor</small>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          </div>

          <section className="performance-analytics-panel">
            <header className="performance-analytics-section-heading">
              <div>
                <p className="performance-analytics-eyebrow">LABOR ROI</p>
                <h2>Productivity and investment signals</h2>
                <p>Observed productivity movement is calculated from performance snapshots. Savings are illustrative.</p>
              </div>
              <FiTrendingUp className="performance-analytics-heading-icon" aria-hidden="true" />
            </header>
            <div className="performance-analytics-roi-grid">
              <article className="performance-analytics-roi-card">
                <small>Company-wide SPLH change</small>
                <strong className={roi.splh_improvement_percentage > 0 ? 'is-positive' : roi.splh_improvement_percentage < 0 ? 'is-negative' : ''}>
                  {roi.splh_improvement_percentage === null ? '—' : `${roi.splh_improvement_percentage > 0 ? '+' : ''}${formatNumber(roi.splh_improvement_percentage)}%`}
                </strong>
                <span>Previous 30 days vs latest 30 days</span>
              </article>
              <article className="performance-analytics-roi-card">
                <small>Modeled turnover cost avoided</small>
                <strong>{formatCurrency(roi.estimated_turnover_cost_saved_inr)}</strong>
                <span>{roi.turnover_savings_basis}</span>
              </article>
              <article className="performance-analytics-roi-card">
                <small>Coaching / sales correlation</small>
                <strong>{roi.coaching_revenue_correlation === null ? 'Insufficient data' : formatNumber(roi.coaching_revenue_correlation, 3)}</strong>
                <span>{roi.coaching_revenue_correlation_status === 'measured_non_causal' ? 'Outlet-level Pearson r · not causal' : 'Requires at least two comparable outlets'}</span>
              </article>
            </div>
            <p className="performance-analytics-caveat">
              {roi.coaching_revenue_correlation_note} Turnover savings are a modeled estimate, not audited financial results.
            </p>
          </section>

          <div className="performance-analytics-grid">
            <section className="performance-analytics-panel">
              <header className="performance-analytics-section-heading">
                <div>
                  <p className="performance-analytics-eyebrow">TALENT DISTRIBUTION</p>
                  <h2>Department score averages</h2>
                </div>
              </header>
              {!analytics.department_averages.length ? (
                <div className="performance-analytics-empty">No current-cycle scorecards are available.</div>
              ) : (
                <div className="performance-analytics-compact-list">
                  {analytics.department_averages.map((department) => (
                    <div key={department.department}>
                      <span>{department.department}</span>
                      <strong>{formatNumber(department.avg_performance_score)}<small> · {department.scorecard_count} staff</small></strong>
                    </div>
                  ))}
                </div>
              )}
            </section>
            <section className="performance-analytics-panel">
              <header className="performance-analytics-section-heading">
                <div>
                  <p className="performance-analytics-eyebrow">PERFORMANCE DISTRIBUTION</p>
                  <h2>Top and bottom performers</h2>
                </div>
              </header>
              <div className="performance-analytics-performer-columns">
                <div>
                  <h3>Top 5</h3>
                  {(analytics.top_performers || []).map((person) => (
                    <div className="performance-analytics-performer-row" key={`top-${person.user_id}`}>
                      <span>{person.staff_name}<small>{person.role_name} · {person.outlet_name || person.company_name}</small></span>
                      <strong>{formatNumber(person.performance_score)}</strong>
                    </div>
                  ))}
                  {!analytics.top_performers.length ? <small>No scored staff available.</small> : null}
                </div>
                <div>
                  <h3>Bottom 5</h3>
                  {(analytics.bottom_performers || []).map((person) => (
                    <div className="performance-analytics-performer-row" key={`bottom-${person.user_id}`}>
                      <span>{person.staff_name}<small>{person.role_name} · {person.outlet_name || person.company_name}</small></span>
                      <strong>{formatNumber(person.performance_score)}</strong>
                    </div>
                  ))}
                  {!analytics.bottom_performers.length ? <small>No scored staff available.</small> : null}
                </div>
              </div>
            </section>
          </div>
        </>
      ) : null}
    </main>
  );
}

export default PerformanceAnalyticsPage;
