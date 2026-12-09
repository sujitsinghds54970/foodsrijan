import { useCallback, useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  FiActivity,
  FiArrowDownRight,
  FiArrowUpRight,
  FiAward,
  FiBarChart2,
  FiCheck,
  FiClock,
  FiMessageCircle,
  FiRefreshCw,
  FiTarget,
  FiTrendingUp,
} from 'react-icons/fi';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { staffApi, staffRoleLabel } from '../../../services/staffApi';
import { LoadingBlock } from '../shared/staffShared';
import '../../../styles/staff-performance.css';

const responseData = (response) => response?.data || response || {};
const EMPTY_LIST = [];

const clampPercent = (value) => Math.min(100, Math.max(0, Number(value) || 0));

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

const formatKpiValue = (value, unit) => {
  if (value == null || !Number.isFinite(Number(value))) return 'No data';
  if (String(unit || '').toLowerCase() === 'inr') return formatCurrency(value);
  return `${formatNumber(value)}${unit ? ` ${unit}` : ''}`;
};

const formatDate = (value) => {
  if (!value) return 'No date set';
  const parsed = new Date(`${value}T00:00:00`);
  return Number.isNaN(parsed.getTime())
    ? 'No date set'
    : parsed.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
};

const goalStatusLabel = (status) => ({
  pending: 'Not started',
  in_progress: 'In progress',
  achieved: 'Achieved',
  missed: 'Missed',
}[String(status || '').toLowerCase()] || 'In progress');

function PerformanceEmpty({ title, description }) {
  return (
    <div className="fpms-empty">
      <strong>{title}</strong>
      <p>{description}</p>
    </div>
  );
}

function ProductivityCard({ title, value, average, unit, icon: Icon }) {
  const numericValue = value == null ? null : Number(value);
  const numericAverage = average == null ? null : Number(average);
  const delta = numericValue == null || numericAverage == null ? null : numericValue - numericAverage;
  const comparison = delta == null
    ? 'Outlet benchmark unavailable'
    : Math.abs(delta) < 0.005
      ? 'At outlet average'
      : `${delta > 0 ? 'Above' : 'Below'} outlet average by ${unit === '₹' ? formatCurrency(Math.abs(delta)) : formatNumber(Math.abs(delta))}`;
  const DeltaIcon = delta != null && delta < 0 ? FiArrowDownRight : FiArrowUpRight;

  return (
    <article className="fpms-productivity-card">
      <div className="fpms-card-icon"><Icon aria-hidden="true" /></div>
      <div className="fpms-productivity-copy">
        <small>{title}</small>
        <strong>{unit === '₹' ? formatCurrency(numericValue) : formatNumber(numericValue)}</strong>
        <span className={delta == null ? '' : delta < 0 ? 'is-below' : 'is-above'}>
          {delta == null ? null : <DeltaIcon aria-hidden="true" />}
          {comparison}
        </span>
      </div>
      <div className="fpms-benchmark">
        <small>Outlet avg.</small>
        <strong>{unit === '₹' ? formatCurrency(numericAverage) : formatNumber(numericAverage)}</strong>
      </div>
    </article>
  );
}

export default function PerformancePage() {
  const workspace = useOutletContext() || {};
  const staff = workspace.me || {};
  const [dashboard, setDashboard] = useState(null);
  const [scorecard, setScorecard] = useState(null);
  const [goals, setGoals] = useState([]);
  const [coaching, setCoaching] = useState([]);
  const [recognition, setRecognition] = useState([]);
  const [guestFeedback, setGuestFeedback] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadPerformance = useCallback(async () => {
    setLoading(true);
    setError('');
    const results = await Promise.allSettled([
      staffApi.getMyPerformanceDashboard(),
      staffApi.getMyPerformanceScorecard(),
      staffApi.getMyPerformanceGoals(),
      staffApi.getMyPerformanceCoaching(),
      staffApi.getMyPerformanceRecognition(),
      staffApi.getMyPerformanceGuestFeedback(),
    ]);
    const [dashboardResult, scorecardResult, goalsResult, coachingResult, recognitionResult, guestFeedbackResult] = results;
    setDashboard(dashboardResult.status === 'fulfilled' ? responseData(dashboardResult.value) : null);
    setScorecard(scorecardResult.status === 'fulfilled' ? responseData(scorecardResult.value) : null);
    setGoals(
      goalsResult.status === 'fulfilled' && Array.isArray(responseData(goalsResult.value).goals)
        ? responseData(goalsResult.value).goals
        : [],
    );
    setCoaching(coachingResult.status === 'fulfilled' ? responseData(coachingResult.value) : {});
    setRecognition(
      recognitionResult.status === 'fulfilled' && Array.isArray(responseData(recognitionResult.value).recognition)
        ? responseData(recognitionResult.value).recognition
        : [],
    );
    setGuestFeedback(
      guestFeedbackResult.status === 'fulfilled'
        ? responseData(guestFeedbackResult.value)
        : null,
    );

    const failedResult = results.find((result) => result.status === 'rejected');
    if (failedResult) {
      setError(apiErrorMessage(failedResult.reason, 'Some performance information could not be loaded.'));
    }
    setLoading(false);
  }, []);

  useEffect(() => { void loadPerformance(); }, [loadPerformance]);

  const name = staff.full_name
    || staff.display_name
    || [staff.first_name, staff.last_name].filter(Boolean).join(' ')
    || 'Team member';
  const role = staffRoleLabel(staff.staff_role || staff.designation || staff.role || 'staff');
  const cycle = scorecard?.cycle || dashboard?.cycle;
  const score = scorecard?.overall_score ?? dashboard?.overall_score ?? null;
  const scorePercent = clampPercent(score);
  const kpis = Array.isArray(scorecard?.kpi_breakdown) ? scorecard.kpi_breakdown : EMPTY_LIST;
  const visibleGoals = goals.length
    ? goals
    : Array.isArray(dashboard?.active_goals) ? dashboard.active_goals : EMPTY_LIST;
  const timeline = useMemo(() => {
    const coachingRecords = Array.isArray(coaching?.coaching_records) ? coaching.coaching_records : [];
    const peerFeedback = Array.isArray(coaching?.peer_feedback) ? coaching.peer_feedback : [];
    return [
      ...coachingRecords.map((item) => ({
        ...item,
        kind: 'coaching',
        content: item.notes,
        title: item.feedback_type === 'positive' ? 'Positive coaching' : 'Coaching note',
      })),
      ...peerFeedback.map((item) => ({
        ...item,
        kind: 'peer',
        content: item.feedback_text,
        title: 'Peer feedback',
      })),
    ].sort((first, second) => String(second.date).localeCompare(String(first.date)));
  }, [coaching]);
  const cycleProgress = cycle
    ? `${formatDate(cycle.start_date)} – ${formatDate(cycle.end_date)}`
    : 'No active performance cycle';

  return (
    <main className="staff-page fpms-page">
      <header className="fpms-hero">
        <div className="fpms-hero-copy">
          <p className="fpms-eyebrow">STAFF · PERFORMANCE & GROWTH</p>
          <h1>My Performance</h1>
          <p>Track your productivity, goals, coaching, and progress through the current performance cycle.</p>
          <div className="fpms-identity">
            <span className="fpms-avatar" aria-hidden="true">
              {name.split(/\s+/).map((part) => part[0]).join('').slice(0, 2).toUpperCase()}
            </span>
            <span><strong>{name}</strong><small>{role}</small></span>
          </div>
        </div>
        <section className="fpms-score-card" aria-label="Current performance score">
          <div className="fpms-score-heading">
            <span><FiBarChart2 aria-hidden="true" /> Overall score</span>
            <span className={`fpms-status-chip is-${scorecard?.status || 'draft'}`}>
              {scorecard?.status === 'finalized' ? 'Finalized' : 'Current'}
            </span>
          </div>
          <strong className="fpms-score-value">{score == null ? '—' : `${formatNumber(score, 1)}%`}</strong>
          <div
            className="fpms-score-track"
            role="progressbar"
            aria-label="Overall performance score"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={score == null ? 0 : scorePercent}
          >
            <span style={{ width: `${scorePercent}%` }} />
          </div>
          <p>{cycleProgress}</p>
        </section>
      </header>

      <div className="fpms-page-actions">
        <span><FiActivity aria-hidden="true" /> Personal scorecard and development view</span>
        <button type="button" onClick={() => void loadPerformance()} disabled={loading}>
          <FiRefreshCw aria-hidden="true" /> Refresh
        </button>
      </div>

      {error ? <div className="fpms-alert" role="alert">{error}</div> : null}
      {loading ? <LoadingBlock label="Loading your performance dashboard" /> : null}

      {!loading ? (
        <>
          <section className="fpms-productivity-grid" aria-label="Productivity benchmarks">
            <ProductivityCard
              title="Sales per labor hour"
              value={dashboard?.splh}
              average={dashboard?.outlet_average?.splh}
              unit="₹"
              icon={FiTrendingUp}
            />
            <ProductivityCard
              title="Covers per labor hour"
              value={dashboard?.cplh}
              average={dashboard?.outlet_average?.cplh}
              unit="covers"
              icon={FiTarget}
            />
          </section>

          <section className="fpms-panel fpms-guest-feedback-panel">
            <div className="fpms-section-heading">
              <div>
                <p className="fpms-eyebrow">GUEST SENTIMENT</p>
                <h2>Guest feedback</h2>
                <p>Recent guest ratings and comments linked to your service.</p>
              </div>
              <FiMessageCircle className="fpms-heading-icon" aria-hidden="true" />
            </div>
            <div className="fpms-guest-feedback-summary">
              <div>
                <strong>{guestFeedback?.average_csat == null ? '—' : `${formatNumber(guestFeedback.average_csat, 1)}/5`}</strong>
                <span>Average CSAT</span>
              </div>
              <small>
                {formatNumber(guestFeedback?.feedback_count || 0, 0)} guest
                {guestFeedback?.feedback_count === 1 ? '' : 's'} · recent 30 days
              </small>
            </div>
            {guestFeedback?.items?.length ? (
              <div className="fpms-guest-feedback-list">
                {guestFeedback.items.map((item) => (
                  <article className="fpms-guest-feedback-item" key={item.id}>
                    <span className="fpms-guest-feedback-rating">{formatNumber(item.csat_score, 0)}/5</span>
                    <div>
                      <strong>{item.comment || 'Guest rating received'}</strong>
                      <small>{formatDate(item.date)}</small>
                    </div>
                  </article>
                ))}
              </div>
            ) : (
              <PerformanceEmpty
                title="No recent guest comments"
                description="Guest ratings and comments from the last 30 days will appear here when available."
              />
            )}
          </section>

          <section className="fpms-panel">
            <div className="fpms-section-heading">
              <div>
                <p className="fpms-eyebrow">WEIGHTED SCORECARD</p>
                <h2>KPI breakdown</h2>
                <p>{cycle ? `${cycle.name} · Contribution of each role KPI to your total score.` : 'Role-based KPIs will appear when a performance cycle is configured.'}</p>
              </div>
              <FiBarChart2 className="fpms-heading-icon" aria-hidden="true" />
            </div>
            {kpis.length ? (
              <div className="fpms-kpi-list">
                {kpis.map((kpi) => {
                  const contributionPercent = kpi.contribution == null || !Number(kpi.weight_percentage)
                    ? 0
                    : clampPercent(Number(kpi.contribution) / Number(kpi.weight_percentage) * 100);
                  return (
                    <article className="fpms-kpi-row" key={kpi.kpi_name}>
                      <div className="fpms-kpi-main">
                        <div className="fpms-kpi-heading">
                          <strong>{kpi.kpi_name}</strong>
                          <span>{formatNumber(kpi.contribution, 1)} / {formatNumber(kpi.weight_percentage, 1)} pts</span>
                        </div>
                        <div className="fpms-kpi-track" aria-hidden="true">
                          <span style={{ width: `${contributionPercent}%` }} />
                        </div>
                        <small>
                          Actual {formatKpiValue(kpi.actual_value, kpi.unit)}
                          {' · '}Target {formatKpiValue(kpi.target_value, kpi.unit)}
                        </small>
                      </div>
                      <span className="fpms-kpi-weight">{formatNumber(kpi.weight_percentage, 1)}% weight</span>
                    </article>
                  );
                })}
              </div>
            ) : (
              <PerformanceEmpty
                title="Scorecard is not configured"
                description="Your weighted role KPIs will appear here after your company activates a performance cycle."
              />
            )}
            {scorecard?.manager_remarks ? (
              <blockquote className="fpms-manager-remarks">
                <span>Manager remarks</span>
                <p>{scorecard.manager_remarks}</p>
              </blockquote>
            ) : null}
          </section>

          <div className="fpms-content-grid">
            <section className="fpms-panel">
              <div className="fpms-section-heading">
                <div>
                  <p className="fpms-eyebrow">PERSONAL OBJECTIVES</p>
                  <h2>Goals</h2>
                  <p>Milestones assigned for your role and outlet.</p>
                </div>
                <FiTarget className="fpms-heading-icon" aria-hidden="true" />
              </div>
              {!visibleGoals.length ? (
                <PerformanceEmpty title="No goals assigned" description="Your manager’s goals and target dates will appear here." />
              ) : (
                <div className="fpms-goal-list">
                  {visibleGoals.map((goal) => {
                    const progress = clampPercent(goal.progress_percentage);
                    return (
                      <article className="fpms-goal-card" key={goal.id}>
                        <div className="fpms-goal-heading">
                          <div>
                            <strong>{goal.title}</strong>
                            <small>{goal.deadline ? `Due ${formatDate(goal.deadline)}` : 'No due date set'}</small>
                          </div>
                          <span className={`fpms-status-chip is-${goal.status}`}>{goalStatusLabel(goal.status)}</span>
                        </div>
                        {goal.description ? <p>{goal.description}</p> : null}
                        <div className="fpms-goal-progress-label">
                          <span>{formatNumber(goal.current_value)} / {formatNumber(goal.target_value)}</span>
                          <strong>{formatNumber(progress, 0)}%</strong>
                        </div>
                        <div className="fpms-goal-track" role="progressbar" aria-label={`${goal.title} progress`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}>
                          <span style={{ width: `${progress}%` }} />
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </section>

            <section className="fpms-panel">
              <div className="fpms-section-heading">
                <div>
                  <p className="fpms-eyebrow">GROWTH CONVERSATIONS</p>
                  <h2>Coaching & feedback</h2>
                  <p>Recent manager coaching and feedback from your peers.</p>
                </div>
                <FiMessageCircle className="fpms-heading-icon" aria-hidden="true" />
              </div>
              {!timeline.length ? (
                <PerformanceEmpty title="No feedback logged yet" description="Coaching notes and peer feedback will be added to your timeline when recorded." />
              ) : (
                <ol className="fpms-timeline">
                  {timeline.map((item) => (
                    <li key={`${item.kind}-${item.id}`}>
                      <span className={`fpms-timeline-icon is-${item.kind}`}>
                        {item.kind === 'coaching' ? <FiMessageCircle aria-hidden="true" /> : <FiCheck aria-hidden="true" />}
                      </span>
                      <div className="fpms-timeline-copy">
                        <div><strong>{item.title}</strong><small>{formatDate(item.date)}</small></div>
                        <p>{item.content}</p>
                        {item.follow_up_date ? <small className="fpms-follow-up"><FiClock aria-hidden="true" /> Follow-up {formatDate(item.follow_up_date)}</small> : null}
                      </div>
                    </li>
                  ))}
                </ol>
              )}
            </section>
          </div>

          <section className="fpms-panel fpms-recognition-panel">
            <div className="fpms-section-heading">
              <div>
                <p className="fpms-eyebrow">MILESTONES & WINS</p>
                <h2>Recognition</h2>
                <p>Achievements and awards recorded for your work.</p>
              </div>
              <FiAward className="fpms-heading-icon" aria-hidden="true" />
            </div>
            {!recognition.length ? (
              <PerformanceEmpty title="Your next achievement starts here" description="Recognition badges and award details will be saved here when your manager celebrates a milestone." />
            ) : (
              <div className="fpms-recognition-grid">
                {recognition.map((award) => (
                  <article className="fpms-award-card" key={award.id}>
                    <span className="fpms-award-icon"><FiAward aria-hidden="true" /></span>
                    <div>
                      <strong>{award.badge_name}</strong>
                      <small>{formatDate(award.date)}</small>
                      <p>{award.reason}</p>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        </>
      ) : null}
    </main>
  );
}
