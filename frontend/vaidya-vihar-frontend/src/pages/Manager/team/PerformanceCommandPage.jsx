import { useCallback, useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import {
  FiActivity,
  FiAlertTriangle,
  FiAward,
  FiBarChart2,
  FiCalendar,
  FiCheck,
  FiMessageCircle,
  FiRefreshCw,
  FiTarget,
  FiTrendingDown,
  FiTrendingUp,
} from 'react-icons/fi';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { performanceApi } from '../../../services/performanceApi';
import { staffRoleLabel } from '../../../services/staffApi';
import { LoadingBlock } from '../../Staff/shared/staffShared';
import '../../../styles/manager-performance.css';

const EMPTY_TEAM = [];
const emptyAction = { kind: '', member: null };
const emptyForm = {
  title: '',
  description: '',
  target_value: '',
  deadline: '',
  feedback_type: 'constructive',
  notes: '',
  follow_up_date: '',
};

const formatNumber = (value, digits = 2) => (
  value == null || !Number.isFinite(Number(value))
    ? '—'
    : Number(value).toLocaleString('en-IN', { maximumFractionDigits: digits })
);

const formatCurrency = (value) => (
  value == null || !Number.isFinite(Number(value))
    ? '—'
    : Number(value).toLocaleString('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 2,
    })
);

const formatDate = (value) => {
  if (!value) return '—';
  const parsed = new Date(`${value}T00:00:00`);
  return Number.isNaN(parsed.getTime())
    ? '—'
    : parsed.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
};

function PerformanceModal({ action, form, setForm, onClose, onSubmit, saving }) {
  const isGoal = action.kind === 'goal';
  const memberName = action.member?.name || 'team member';

  return (
    <div
      className="manager-performance-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !saving) onClose();
      }}
    >
      <section
        className="manager-performance-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="manager-performance-modal-title"
      >
        <header className="manager-performance-modal-header">
          <div>
            <p className="manager-performance-eyebrow">{isGoal ? 'Goal assignment' : action.alert ? 'Anomaly follow-up' : 'Coaching record'}</p>
            <h2 id="manager-performance-modal-title">{isGoal ? 'Assign a goal' : 'Log coaching'}</h2>
            <p>{memberName} · {staffRoleLabel(action.member?.role_name || 'staff')}</p>
          </div>
          <button type="button" className="manager-performance-close" onClick={onClose} disabled={saving} aria-label="Close dialog">×</button>
        </header>
        <form className="manager-performance-form" onSubmit={(event) => void onSubmit(event)}>
          {isGoal ? (
            <>
              <label className="manager-performance-field">
                <span>Goal title</span>
                <input
                  required
                  minLength={2}
                  maxLength={200}
                  value={form.title}
                  onChange={(event) => setForm((current) => ({ ...current, title: event.target.value }))}
                />
              </label>
              <label className="manager-performance-field">
                <span>Target value</span>
                <input
                  required
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={form.target_value}
                  onChange={(event) => setForm((current) => ({ ...current, target_value: event.target.value }))}
                />
              </label>
              <label className="manager-performance-field">
                <span>Deadline</span>
                <input
                  type="date"
                  value={form.deadline}
                  onChange={(event) => setForm((current) => ({ ...current, deadline: event.target.value }))}
                />
              </label>
              <label className="manager-performance-field is-wide">
                <span>Instructions (optional)</span>
                <textarea
                  maxLength={2000}
                  rows={3}
                  value={form.description}
                  onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))}
                />
              </label>
            </>
          ) : (
            <>
              {action.alert ? (
                <div className="manager-performance-alert-context">
                  <FiAlertTriangle aria-hidden="true" />
                  <span>
                    {action.alert.metric_name.toUpperCase()} dropped by {formatNumber(action.alert.drop_percentage, 1)}%
                    {' '}over the last 3 days.
                    {action.alert.source === 'simulated' ? ' This is a simulated alert.' : ''}
                  </span>
                </div>
              ) : null}
              <label className="manager-performance-field">
                <span>Feedback type</span>
                <select
                  value={form.feedback_type}
                  onChange={(event) => setForm((current) => ({ ...current, feedback_type: event.target.value }))}
                >
                  <option value="positive">Positive</option>
                  <option value="constructive">Constructive</option>
                </select>
              </label>
              <label className="manager-performance-field">
                <span>Follow-up date (optional)</span>
                <input
                  type="date"
                  value={form.follow_up_date}
                  onChange={(event) => setForm((current) => ({ ...current, follow_up_date: event.target.value }))}
                />
              </label>
              <label className="manager-performance-field is-wide">
                <span>Coaching notes</span>
                <textarea
                  required
                  minLength={2}
                  maxLength={5000}
                  rows={5}
                  value={form.notes}
                  onChange={(event) => setForm((current) => ({ ...current, notes: event.target.value }))}
                />
              </label>
            </>
          )}
          <footer className="manager-performance-form-actions">
            <button type="button" className="manager-performance-button is-secondary" onClick={onClose} disabled={saving}>Cancel</button>
            <button type="submit" className="manager-performance-button is-primary" disabled={saving}>
              {saving ? 'Saving…' : isGoal ? 'Assign goal' : 'Save coaching'}
            </button>
          </footer>
        </form>
      </section>
    </div>
  );
}

function trendLabel(member) {
  if (member.performance_dropping == null) return 'Not enough data';
  if (!member.performance_dropping) return 'Stable or improving';
  if (member.trend_basis === 'score') {
    return `Score down ${formatNumber(Math.abs(member.trend_change), 1)} pts`;
  }
  if (member.trend_basis === 'splh') {
    return `SPLH down ${formatCurrency(Math.abs(member.trend_change))}`;
  }
  return 'Recent decline';
}

export default function PerformanceCommandPage() {
  const [team, setTeam] = useState(EMPTY_TEAM);
  const [alerts, setAlerts] = useState([]);
  const [period, setPeriod] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [action, setAction] = useState(emptyAction);
  const [form, setForm] = useState(emptyForm);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [teamResult, alertResult] = await Promise.allSettled([
        performanceApi.getManagerTeam(),
        performanceApi.getManagerAlerts(),
      ]);
      if (teamResult.status === 'rejected') throw teamResult.reason;
      const result = teamResult.value;
      setTeam(Array.isArray(result.staff) ? result.staff : []);
      if (alertResult.status === 'fulfilled') {
        setAlerts(Array.isArray(alertResult.value.alerts) ? alertResult.value.alerts : []);
      } else {
        setAlerts([]);
        setError(apiErrorMessage(alertResult.reason, 'Anomaly alerts could not be loaded.'));
      }
      setPeriod(result.period || null);
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'Outlet performance could not be loaded.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  useEffect(() => {
    if (!action.kind) return undefined;
    const closeOnEscape = (event) => {
      if (event.key === 'Escape' && !saving) setAction(emptyAction);
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [action.kind, saving]);

  const sortedTeam = useMemo(() => [...team].sort((first, second) => {
    if (first.overall_score == null && second.overall_score != null) return 1;
    if (second.overall_score == null && first.overall_score != null) return -1;
    return (Number(second.overall_score) - Number(first.overall_score))
      || (Number(second.splh) - Number(first.splh))
      || first.name.localeCompare(second.name);
  }), [team]);
  const topPerformerId = sortedTeam.find((member) => member.overall_score != null)?.user_id;
  const coachingCount = team.filter((member) => member.performance_dropping === true).length;
  const averageScore = team.filter((member) => member.overall_score != null).length
    ? team.filter((member) => member.overall_score != null)
      .reduce((sum, member) => sum + Number(member.overall_score), 0)
      / team.filter((member) => member.overall_score != null).length
    : null;

  const openAction = (kind, member, alert = null) => {
    const alertNotes = alert
      ? `${alert.metric_name.toUpperCase()} declined ${formatNumber(alert.drop_percentage, 1)}% over the last 3 days (baseline ${formatNumber(alert.baseline_value)}; recent ${formatNumber(alert.recent_value)}). Review the trend and agree on a follow-up action.`
      : '';
    setForm({ ...emptyForm, notes: alertNotes });
    setAction({ kind, member, alert });
  };

  const submitAction = async (event) => {
    event.preventDefault();
    if (!action.member || saving) return;
    setSaving(true);
    try {
      if (action.kind === 'goal') {
        await performanceApi.assignGoal({
          user_id: action.member.user_id,
          title: form.title.trim(),
          description: form.description.trim() || undefined,
          target_value: Number(form.target_value),
          deadline: form.deadline || undefined,
        });
        toast.success(`Goal assigned to ${action.member.name}.`);
      } else {
        await performanceApi.logCoaching({
          user_id: action.member.user_id,
          feedback_type: form.feedback_type,
          notes: form.notes.trim(),
          follow_up_date: form.follow_up_date || undefined,
        });
        toast.success(`Coaching saved for ${action.member.name}.`);
        if (action.alert) {
          try {
            await performanceApi.resolveManagerAlert(action.alert.id);
          } catch (resolveError) {
            toast.error(apiErrorMessage(resolveError, 'Coaching was saved, but the alert could not be resolved.'));
          }
        }
      }
      setAction(emptyAction);
      setForm(emptyForm);
      await load();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Performance action could not be saved.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <main className="staff-page manager-performance-page">
      <header className="manager-performance-hero">
        <div>
          <p className="manager-performance-eyebrow">MANAGER · OUTLET PEOPLE CONTROL</p>
          <h1>Performance Command Center</h1>
          <p>Recognize strong performance, identify recent declines, and intervene with clear goals and coaching.</p>
        </div>
        <button type="button" className="manager-performance-button is-secondary" onClick={() => void load()} disabled={loading}>
          <FiRefreshCw aria-hidden="true" /> {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </header>

      <div className="manager-performance-period">
        <span><FiCalendar aria-hidden="true" /> Reporting period</span>
        <strong>{period ? `${formatDate(period.start_date)} – ${formatDate(period.end_date)}` : 'Last 30 days'}</strong>
        <small>Trend compares the latest 14 days with the preceding 14 days.</small>
      </div>

      {error ? <div className="manager-performance-alert" role="alert">{error}</div> : null}
      {loading ? <LoadingBlock label="Loading outlet performance" /> : null}

      {!loading ? (
        <>
          <section className="manager-performance-panel manager-performance-alerts-panel" aria-labelledby="manager-performance-alert-title">
            <header className="manager-performance-section-heading">
              <div>
                <p className="manager-performance-eyebrow">ACTION REQUIRED</p>
                <h2 id="manager-performance-alert-title">Anomaly alerts</h2>
                <p>Productivity drops greater than 15% are flagged for manager review.</p>
              </div>
              <span className="manager-performance-count">{alerts.length} pending</span>
            </header>
            {!alerts.length ? (
              <div className="manager-performance-empty">
                <strong>No pending anomaly alerts</strong>
                <p>New alerts will appear here when recent productivity falls below the 30-day baseline.</p>
              </div>
            ) : (
              <div className="manager-performance-alert-list">
                {alerts.map((alert) => {
                  const member = team.find((item) => item.user_id === alert.user_id) || {
                    user_id: alert.user_id,
                    name: alert.staff_name,
                    role_name: alert.role_name,
                  };
                  return (
                    <article className="manager-performance-alert-card" key={alert.id}>
                      <span className="manager-performance-alert-icon"><FiAlertTriangle aria-hidden="true" /></span>
                      <div className="manager-performance-alert-copy">
                        <strong>
                          {alert.staff_name}&apos;s {alert.metric_name.toUpperCase()} dropped by {formatNumber(alert.drop_percentage, 1)}% in the last 3 days.
                        </strong>
                        <small>
                          30-day baseline {formatNumber(alert.baseline_value)} · recent {formatNumber(alert.recent_value)}
                          {alert.source === 'simulated' ? ' · SIMULATED' : ''}
                        </small>
                      </div>
                      <button
                        type="button"
                        className="manager-performance-button is-small is-coaching"
                        onClick={() => openAction('coaching', member, alert)}
                      >
                        <FiMessageCircle aria-hidden="true" /> Schedule Coaching
                      </button>
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          <section className="manager-performance-summary" aria-label="Team performance summary">
            <article className="manager-performance-summary-card">
              <span className="manager-performance-summary-icon"><FiActivity aria-hidden="true" /></span>
              <div><small>Active staff</small><strong>{team.length}</strong></div>
            </article>
            <article className="manager-performance-summary-card">
              <span className="manager-performance-summary-icon is-gold"><FiBarChart2 aria-hidden="true" /></span>
              <div><small>Average score</small><strong>{averageScore == null ? '—' : `${formatNumber(averageScore, 1)} / 100`}</strong></div>
            </article>
            <article className={`manager-performance-summary-card${coachingCount ? ' is-risk' : ''}`}>
              <span className="manager-performance-summary-icon is-risk"><FiAlertTriangle aria-hidden="true" /></span>
              <div><small>Coaching needed</small><strong>{coachingCount}</strong></div>
            </article>
            <article className="manager-performance-summary-card">
              <span className="manager-performance-summary-icon is-teal"><FiAward aria-hidden="true" /></span>
              <div>
                <small>Top performer</small>
                <strong className="manager-performance-top-name">
                  {sortedTeam.find((member) => member.user_id === topPerformerId)?.name || '—'}
                </strong>
              </div>
            </article>
          </section>

          <section className="manager-performance-panel">
            <header className="manager-performance-section-heading">
              <div>
                <p className="manager-performance-eyebrow">TEAM LEADERBOARD</p>
                <h2>Outlet scorecards</h2>
                <p>Scores use the configured weighted role KPIs. Decline alerts compare consecutive 14-day windows.</p>
              </div>
              <span className="manager-performance-count">{team.length} staff</span>
            </header>

            {coachingCount ? (
              <div className="manager-performance-coaching-banner" role="status">
                <FiAlertTriangle aria-hidden="true" />
                <div>
                  <strong>{coachingCount} staff member{coachingCount === 1 ? '' : 's'} may need coaching</strong>
                  <span>Recent score is below the preceding 14-day period. Review the trend and follow up with the team member.</span>
                </div>
              </div>
            ) : null}

            {!team.length ? (
              <div className="manager-performance-empty">
                <strong>No outlet staff found</strong>
                <p>Active staff scorecards appear here when the outlet has team members and configured performance data.</p>
              </div>
            ) : (
              <div className="manager-performance-table-wrap">
                <table className="manager-performance-table">
                  <thead>
                    <tr>
                      <th scope="col">Rank · Staff member</th>
                      <th scope="col">Overall score</th>
                      <th scope="col">SPLH</th>
                      <th scope="col">CPLH</th>
                      <th scope="col">Recent trend</th>
                      <th scope="col">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sortedTeam.map((member, index) => {
                      const topPerformer = member.user_id === topPerformerId;
                      const dropping = member.performance_dropping === true;
                      return (
                        <tr className={topPerformer ? 'is-top-performer' : ''} key={member.user_id}>
                          <td data-label="Rank · Staff member">
                            <div className="manager-performance-person">
                              <span className="manager-performance-rank">{topPerformer ? <FiAward aria-label="Top performer" /> : index + 1}</span>
                              <div>
                                <strong>{member.name}</strong>
                                <small>{staffRoleLabel(member.role_name || 'staff')}{topPerformer ? ' · TOP PERFORMER' : ''}</small>
                              </div>
                            </div>
                          </td>
                          <td data-label="Overall score">
                            <strong className="manager-performance-score">{member.overall_score == null ? '—' : `${formatNumber(member.overall_score, 1)} / 100`}</strong>
                          </td>
                          <td data-label="SPLH">{formatCurrency(member.splh)}</td>
                          <td data-label="CPLH">{formatNumber(member.cplh)}</td>
                          <td data-label="Recent trend">
                            <span className={`manager-performance-trend${dropping ? ' is-dropping' : member.performance_dropping === false ? ' is-stable' : ''}`}>
                              {dropping ? <FiTrendingDown aria-hidden="true" /> : member.performance_dropping === false ? <FiTrendingUp aria-hidden="true" /> : null}
                              {dropping ? 'COACHING NEEDED' : member.performance_dropping === false ? 'STABLE' : 'NO COMPARISON'}
                            </span>
                            <small className="manager-performance-trend-detail">{trendLabel(member)}</small>
                          </td>
                          <td data-label="Actions">
                            <div className="manager-performance-row-actions">
                              <button type="button" className="manager-performance-button is-small is-goal" onClick={() => openAction('goal', member)}>
                                <FiTarget aria-hidden="true" /> Assign Goal
                              </button>
                              <button type="button" className="manager-performance-button is-small is-coaching" onClick={() => openAction('coaching', member)}>
                                <FiMessageCircle aria-hidden="true" /> Log Coaching
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
          <p className="manager-performance-note"><FiCheck aria-hidden="true" /> Trend alerts require comparable KPI data in both 14-day windows; they are signals for manager review, not automatic performance decisions.</p>
        </>
      ) : null}

      {action.kind ? (
        <PerformanceModal
          action={action}
          form={form}
          setForm={setForm}
          onClose={() => setAction(emptyAction)}
          onSubmit={submitAction}
          saving={saving}
        />
      ) : null}
    </main>
  );
}
