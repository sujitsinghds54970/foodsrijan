import React, { useEffect, useState } from 'react';
import { trainingAnalyticsApi } from '../../../services/trainingAnalyticsApi';
import '../../../styles/ceo-training-analytics.css';

const formatPercent = (value) => (
  value === null || value === undefined ? '—' : `${value}%`
);

const formatCurrency = (value) => (
  value === null || value === undefined
    ? 'Not tracked'
    : new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0,
    }).format(value)
);

const statusLabel = {
  compliant: 'Compliant',
  clear: 'Clear',
  warning: 'Warning',
  monitor: 'Near target',
  critical: 'Critical',
  no_data: 'No data',
};

function TrainingAnalyticsPage({ scope = 'company' }) {
  const [snapshot, setSnapshot] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    Promise.all([
      trainingAnalyticsApi.heatmap(scope),
      trainingAnalyticsApi.roiMetrics(scope),
      trainingAnalyticsApi.talentPipeline(scope),
    ])
      .then(([heatmap, roi, pipeline]) => {
        if (active) setSnapshot({ heatmap, roi, pipeline });
      })
      .catch(() => {
        if (active) setError('Training analytics could not be loaded. Please try again.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [scope]);

  if (loading) {
    return (
      <main className="ceo-training-page" aria-live="polite">
        <div className="ceo-training-state">Loading training intelligence…</div>
      </main>
    );
  }

  if (error || !snapshot) {
    return (
      <main className="ceo-training-page">
        <div className="ceo-training-state ceo-training-state-error" role="alert">
          {error || 'Training analytics are unavailable.'}
        </div>
      </main>
    );
  }

  const { heatmap, roi, pipeline } = snapshot;
  const groupView = scope === 'group';

  return (
    <main className="ceo-training-page">
      <header className="ceo-training-header">
        <div>
          <span className="ceo-training-eyebrow">
            {groupView ? 'Group workforce intelligence' : 'Company workforce intelligence'}
          </span>
          <h1>Training &amp; Talent</h1>
          <p>
            Monitor mandatory readiness, compliance exposure, and the next generation of leaders.
          </p>
        </div>
        <span className="ceo-training-scope">
          {groupView ? `${heatmap.scope.company_count} companies` : 'Company view'}
        </span>
      </header>

      <section className="ceo-training-section" aria-labelledby="training-risk-title">
        <div className="ceo-training-section-heading">
          <div>
            <span className="ceo-training-eyebrow">Board-level view</span>
            <h2 id="training-risk-title">Compliance risk heatmap</h2>
          </div>
          <div className="ceo-training-risk-summary">
            <div className="ceo-training-risk-stat">
              <span>Total expiring certificates</span>
              <strong>{heatmap.summary.total_expiring_certificates}</strong>
            </div>
            <div className="ceo-training-risk-stat is-critical">
              <span>Outlets at risk</span>
              <strong>{heatmap.summary.outlets_at_risk}</strong>
            </div>
            <div className="ceo-training-risk-stat is-critical">
              <span>Expired certificates</span>
              <strong>{heatmap.summary.expired_certification_count}</strong>
            </div>
          </div>
        </div>

        <div className="ceo-training-table-wrap">
          <table className="ceo-training-heatmap">
            <thead>
              <tr>
                <th scope="col">Outlet</th>
                {heatmap.categories.length > 0 ? heatmap.categories.map((category) => (
                  <th scope="col" key={category}>{category}</th>
                )) : <th scope="col">Compliance</th>}
              </tr>
            </thead>
            <tbody>
              {heatmap.outlets.map((outlet) => (
                <tr key={outlet.outlet_id}>
                  <th scope="row">
                    <span className="ceo-training-outlet-name">{outlet.outlet_name}</span>
                    {groupView && <small>{outlet.company_name}</small>}
                    <span className={`ceo-training-status is-${outlet.risk_status}`}>
                      {statusLabel[outlet.risk_status]}
                    </span>
                  </th>
                  {heatmap.categories.map((category) => {
                    const cell = outlet.cells.find((item) => item.category === category);
                    return (
                      <td key={category}>
                        {cell ? (
                          <div className={`ceo-training-heat-cell is-${cell.status}`}>
                            <span className="ceo-training-status">
                              {statusLabel[cell.status]}
                            </span>
                            <strong>{formatPercent(cell.completion_percent)}</strong>
                            <small>
                              {cell.compliant_staff_count}/{cell.staff_count} compliant
                            </small>
                            {cell.expired_certification_count > 0 && (
                              <small className="ceo-training-expired">
                                {cell.expired_certification_count} expired certificate
                                {cell.expired_certification_count === 1 ? '' : 's'}
                              </small>
                            )}
                          </div>
                        ) : (
                          <span className="ceo-training-no-data">—</span>
                        )}
                      </td>
                    );
                  })}
                  {heatmap.categories.length === 0 && (
                    <td><span className="ceo-training-no-data">No mandatory categories</span></td>
                  )}
                </tr>
              ))}
              {heatmap.outlets.length === 0 && (
                <tr>
                  <td colSpan={Math.max(1, heatmap.categories.length + 1)}>
                    <div className="ceo-training-empty">
                      No active outlets are available in this scope.
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="ceo-training-legend" aria-label="Heatmap thresholds">
          <span className="is-compliant">100% compliant</span>
          <span className="is-warning">Below 90%</span>
          <span className="is-monitor">90-99%</span>
          <span className="is-critical">Below 75% or expired certification</span>
        </div>
      </section>

      <section className="ceo-training-section" aria-labelledby="training-roi-title">
        <div className="ceo-training-section-heading">
          <div>
            <span className="ceo-training-eyebrow">Capability investment</span>
            <h2 id="training-roi-title">Training ROI &amp; efficiency</h2>
          </div>
          <span className="ceo-training-inline-stat">
            {roi.staff_count} active employees in scope
          </span>
        </div>
        <div className="ceo-training-kpi-grid">
          <article className="ceo-training-kpi">
            <span>Mandatory completion rate</span>
            <strong>{formatPercent(roi.mandatory_completion_rate_percent)}</strong>
            <small>
              {roi.mandatory_completed_count} of {roi.mandatory_requirement_count} assignments
            </small>
          </article>
          <article className="ceo-training-kpi">
            <span>Assessment pass rate</span>
            <strong>{formatPercent(roi.assessment_pass_rate_percent)}</strong>
            <small>{roi.assessment_attempt_count} assessment attempts</small>
          </article>
          <article className="ceo-training-kpi">
            <span>Avg. time to job readiness</span>
            <strong>
              {roi.average_time_to_readiness_days === null
                ? '—'
                : `${roi.average_time_to_readiness_days} days`}
            </strong>
            <small>Based on completed readiness journeys</small>
          </article>
          <article className="ceo-training-kpi">
            <span>Training cost per employee</span>
            <strong>{formatCurrency(roi.average_training_cost_per_employee)}</strong>
            <small>
              {roi.training_cost_status === 'mocked'
                ? 'Illustrative mock estimate'
                : 'Average recorded training cost'}
            </small>
          </article>
        </div>
        <div className="ceo-training-operations-row">
          <div className="ceo-training-hours">
            <span>Training hours delivered</span>
            <strong>{roi.total_training_hours.toLocaleString('en-IN')} hrs</strong>
          </div>
          <div className="ceo-training-hours">
            <span>Modeled food-waste reduction</span>
            <strong>{roi.food_waste_reduction_percentage}%</strong>
          </div>
          <div className="ceo-training-operations-note">
            <span>Operational impact · mock estimate</span>
            <p>{roi.operational_linkage.note}</p>
          </div>
        </div>
      </section>

      <section className="ceo-training-section" aria-labelledby="training-pipeline-title">
        <div className="ceo-training-section-heading">
          <div>
            <span className="ceo-training-eyebrow">Succession &amp; mobility</span>
            <h2 id="training-pipeline-title">Promotion readiness</h2>
          </div>
          <div className="ceo-training-pipeline-summary">
            <span><strong>{pipeline.summary.ready_count}</strong> ready</span>
            <span><strong>{pipeline.summary.in_training_count}</strong> in training</span>
          </div>
        </div>
        {pipeline.items.length > 0 ? (
          <div className="ceo-training-pipeline-list">
            {pipeline.items.map((item) => (
              <article className="ceo-training-pipeline-item" key={item.user_id}>
                <div className="ceo-training-person">
                  <span className="ceo-training-avatar" aria-hidden="true">
                    {item.staff_name.trim().charAt(0).toUpperCase()}
                  </span>
                  <div>
                    <strong>{item.staff_name}</strong>
                    <span>
                      {item.current_role} <span aria-hidden="true">-&gt;</span> {item.next_role}
                    </span>
                    <small>
                      {groupView && item.company_name ? `${item.company_name} · ` : ''}
                      {item.outlet_name || 'Outlet not assigned'}
                    </small>
                  </div>
                </div>
                <div className="ceo-training-readiness">
                  <div className="ceo-training-readiness-label">
                    <span>
                      {item.status === 'ready' ? 'Ready for progression' : 'In development'}
                    </span>
                    <strong>{item.readiness_percent}%</strong>
                  </div>
                  <div
                    className="ceo-training-progress"
                    role="progressbar"
                    aria-label={`${item.staff_name} readiness`}
                    aria-valuemin="0"
                    aria-valuemax="100"
                    aria-valuenow={item.readiness_percent}
                  >
                    <span style={{ width: `${item.readiness_percent}%` }} />
                  </div>
                  <small>
                    {item.completed_prerequisite_count}/{item.total_prerequisite_count} prerequisites
                    {item.readiness_days !== null
                      ? ` · ${item.readiness_days} days to readiness`
                      : ''}
                  </small>
                </div>
                <span className={`ceo-training-status is-${item.status}`}>
                  {item.status === 'ready' ? 'Ready' : 'In training'}
                </span>
              </article>
            ))}
          </div>
        ) : (
          <div className="ceo-training-empty">
            No staff have a configured next-role competency or training pathway yet.
          </div>
        )}
      </section>
    </main>
  );
}

export default TrainingAnalyticsPage;
