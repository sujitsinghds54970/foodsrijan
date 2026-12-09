import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { trainingApi } from '../../../services/trainingApi';
import '../../../styles/manager-training.css';

const checklistForSkill = (skillName) => [
  `Demonstrates the required ${skillName} procedures`,
  'Follows applicable outlet safety and hygiene standards',
  `Applies ${skillName} consistently during service`,
];

const formatDate = (value) => {
  if (!value) return 'No expiry date';
  const date = new Date(`${value}T00:00:00`);
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' }).format(date);
};

function TrainingModal({ title, description, onClose, children }) {
  return (
    <div className="manager-training-modal-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose();
    }}>
      <section className="manager-training-modal" role="dialog" aria-modal="true" aria-labelledby="manager-training-modal-title">
        <header className="manager-training-modal-heading">
          <div>
            <p className="manager-training-eyebrow">Outlet control</p>
            <h2 id="manager-training-modal-title">{title}</h2>
            <p>{description}</p>
          </div>
          <button type="button" className="manager-training-icon-button" aria-label="Close dialog" onClick={onClose}>×</button>
        </header>
        {children}
      </section>
    </div>
  );
}

export default function TrainingCommandPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [assignmentOpen, setAssignmentOpen] = useState(false);
  const [assignment, setAssignment] = useState({ assignee: '', item: '', dueDate: '' });
  const [evaluation, setEvaluation] = useState(null);
  const [checklist, setChecklist] = useState([]);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setData(await trainingApi.managerCompliance());
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'Training compliance could not be loaded.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  useEffect(() => {
    if (!assignmentOpen && !evaluation) return undefined;
    const closeOnEscape = (event) => {
      if (event.key === 'Escape' && !saving) {
        setAssignmentOpen(false);
        setEvaluation(null);
      }
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [assignmentOpen, evaluation, saving]);

  const openAssignment = (assignee = '') => {
    setAssignment({ assignee, item: '', dueDate: '' });
    setAssignmentOpen(true);
  };

  const submitAssignment = async (event) => {
    event.preventDefault();
    if (saving || !assignment.item) return;
    const [contentType, rawId] = assignment.item.split(':');
    const payload = {
      whole_outlet: assignment.assignee === 'outlet',
      ...(assignment.assignee !== 'outlet' ? { user_id: Number(assignment.assignee) } : {}),
      ...(contentType === 'course' ? { course_id: Number(rawId) } : { program_id: Number(rawId) }),
      ...(assignment.dueDate ? { due_date: assignment.dueDate } : {}),
    };
    setSaving(true);
    try {
      const response = await trainingApi.assignTraining(payload);
      toast.success(`Training assigned to ${response.assigned_count} staff member${response.assigned_count === 1 ? '' : 's'}.`);
      setAssignmentOpen(false);
      await load();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Training could not be assigned.'));
    } finally {
      setSaving(false);
    }
  };

  const startEvaluation = (staff, skill) => {
    setEvaluation({ staff, skill });
    setChecklist(checklistForSkill(skill.skill_name).map((label) => ({ label, passed: null })));
  };

  const setChecklistResult = (index, passed) => {
    setChecklist((current) => current.map((item, itemIndex) => (
      itemIndex === index ? { ...item, passed } : item
    )));
  };

  const submitEvaluation = async (event) => {
    event.preventDefault();
    if (saving || checklist.some((item) => item.passed === null)) return;
    setSaving(true);
    try {
      const response = await trainingApi.practicalSignoff({
        user_id: evaluation.staff.user_id,
        skill_name: evaluation.skill.skill_name,
        checklist: checklist.map((item) => ({ label: item.label, passed: item.passed })),
      });
      toast.success(
        response.signed_off
          ? `${evaluation.skill.skill_name} signed off for ${evaluation.staff.name}.`
          : 'Assessment saved. The skill still needs follow-up before sign-off.',
      );
      setEvaluation(null);
      await load();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Practical assessment could not be saved.'));
    } finally {
      setSaving(false);
    }
  };

  const summary = data?.summary;
  const compliancePercent = summary?.staff_count
    ? Math.round((summary.compliant_staff_count / summary.staff_count) * 100)
    : 0;

  return (
    <main className="manager-training-page">
      <header className="manager-training-hero">
        <div className="manager-training-hero-copy">
          <p className="manager-training-eyebrow">Manager · Team control</p>
          <h1>Training Command Center</h1>
          <p>Keep mandatory learning, food-safety credentials, and practical capability visible across your outlet.</p>
        </div>
        <div className="manager-training-hero-actions">
          <button type="button" className="manager-training-button is-secondary" onClick={() => void load()} disabled={loading}>
            {loading ? 'Refreshing…' : 'Refresh'}
          </button>
          <button type="button" className="manager-training-button is-primary" onClick={() => openAssignment()}>
            Assign Training
          </button>
        </div>
      </header>

      {error ? <div className="manager-training-alert" role="alert">{error}</div> : null}
      {loading && !data ? <div className="manager-training-loading" role="status">Loading outlet compliance…</div> : null}
      {!loading && !error && !data?.staff.length ? (
        <div className="manager-training-empty">
          <strong>No active staff in this outlet</strong>
          <p>Training assignments and compliance appear here when active staff are assigned to your outlet.</p>
        </div>
      ) : null}

      {data ? <>
        <section className="manager-training-kpis" aria-label="Training overview">
          <article className="manager-training-kpi is-gold">
            <span>Mandatory compliance</span>
            <strong>{compliancePercent}%</strong>
            <small>{summary.compliant_staff_count} of {summary.staff_count} staff fully compliant</small>
            <div className="manager-training-meter" role="progressbar" aria-valuenow={compliancePercent} aria-valuemin={0} aria-valuemax={100}>
              <span style={{ width: `${compliancePercent}%` }} />
            </div>
          </article>
          <article className="manager-training-kpi is-risk">
            <span>Expired certifications</span>
            <strong>{summary.expired_certification_count}</strong>
            <small>Require immediate manager follow-up</small>
          </article>
          <article className="manager-training-kpi is-watch">
            <span>Expiring soon</span>
            <strong>{summary.expiring_certification_count}</strong>
            <small>Due within the next 30 days</small>
          </article>
          <article className="manager-training-kpi is-skill">
            <span>Staff with skill gaps</span>
            <strong>{summary.skill_gap_count}</strong>
            <small>Practical evaluations recommended</small>
          </article>
        </section>

        <section className="manager-training-section">
          <header className="manager-training-section-heading">
            <div>
              <p className="manager-training-eyebrow">Section A · Compliance & risk</p>
              <h2>Outlet compliance heatmap</h2>
              <p>Mandatory course completion and certificate expiry for every active outlet staff member.</p>
            </div>
            <span className="manager-training-count">{data.staff.length} staff</span>
          </header>
          {data.staff.length ? (
            <div className="manager-training-table-scroll">
              <table className="manager-training-table">
                <thead><tr>
                  <th scope="col">Staff member</th>
                  <th scope="col">Mandatory training</th>
                  <th scope="col">Certification status</th>
                  <th scope="col">Expiry date</th>
                </tr></thead>
                <tbody>{data.staff.map((member) => {
                  const fssaiExpired = member.certifications.some(
                    (certification) => certification.name.toLowerCase().includes('fssai')
                      && certification.status === 'expired',
                  );
                  const certification = member.certifications.find(
                    (item) => item.expiry_date === member.certification_expiry_date,
                  );
                  const status = member.certification_status;
                  const trainingStatusClass = member.compliance_percent === 100
                    ? 'is-compliant'
                    : member.compliance_percent === 0 && member.mandatory_total > 0
                      ? 'is-critical'
                      : 'is-warning';
                  return (
                    <tr key={member.user_id} className={fssaiExpired ? 'is-critical-row' : ''}>
                      <td data-label="Staff member">
                        <div className="manager-training-person">
                          <strong>{member.name}</strong>
                          <span>{member.role || 'Unassigned role'}</span>
                        </div>
                      </td>
                      <td data-label="Mandatory training">
                        <div className="manager-training-compliance">
                          <span className={`manager-training-status ${trainingStatusClass}`}>
                            {member.compliance_status === 'compliant'
                              ? 'COMPLIANT'
                              : member.mandatory_total > 0 && member.mandatory_completed === 0
                                ? 'NO TRAINING COMPLETE'
                                : 'ACTION NEEDED'}
                          </span>
                          <div className="manager-training-row-meter" role="progressbar" aria-valuenow={member.compliance_percent} aria-valuemin={0} aria-valuemax={100}>
                            <span style={{ width: `${member.compliance_percent}%` }} />
                          </div>
                          <small>{member.mandatory_completed}/{member.mandatory_total} courses · {member.compliance_percent}%</small>
                        </div>
                      </td>
                      <td data-label="Certification status">
                        <div className="manager-training-cert-stack">
                          <span className={`manager-training-status is-${status}${fssaiExpired ? ' is-critical' : ''}`}>
                            {fssaiExpired ? 'FSSAI EXPIRED' : status === 'missing' ? 'NO CERTIFICATE' : status.toUpperCase()}
                          </span>
                          {member.certifications.length ? (
                            <small>{member.certifications.map((item) => item.name).join(' · ')}</small>
                          ) : <small>No certificates recorded</small>}
                        </div>
                      </td>
                      <td data-label="Expiry date">
                        <div className="manager-training-expiry">
                          <strong>{formatDate(member.certification_expiry_date)}</strong>
                          {certification?.days_until_expiry !== null && certification?.days_until_expiry !== undefined ? (
                            <small>{certification.days_until_expiry < 0
                              ? `${Math.abs(certification.days_until_expiry)} days overdue`
                              : `${certification.days_until_expiry} days remaining`}</small>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  );
                })}</tbody>
              </table>
            </div>
          ) : <p className="manager-training-empty-note">There are no staff records to display.</p>}
        </section>

        <section className="manager-training-section">
          <header className="manager-training-section-heading">
            <div>
              <p className="manager-training-eyebrow">Section B · Assignment engine</p>
              <h2>Learning deployment</h2>
              <p>Assign a role-targeted course or structured program to one staff member or the entire outlet.</p>
            </div>
            <button type="button" className="manager-training-button is-outlet" onClick={() => openAssignment('outlet')}>
              Assign to Entire Outlet
            </button>
          </header>
          <div className="manager-training-assignment-callout">
            <div>
              <strong>Urgent SOP update?</strong>
              <p>Choose an outlet-wide course or program and apply a due date in one assignment.</p>
            </div>
            <span>{data.available_courses.length} courses · {data.available_programs.length} programs</span>
          </div>
        </section>

        <section className="manager-training-section">
          <header className="manager-training-section-heading">
            <div>
              <p className="manager-training-eyebrow">Section C · Capability & sign-off</p>
              <h2>Skill-gap watchlist</h2>
              <p>Use a practical checklist to record a staff member's latest skill level and manager sign-off.</p>
            </div>
            <span className="manager-training-count">{data.skill_gaps.length} skill areas</span>
          </header>
          {!data.skill_gaps.length ? (
            <div className="manager-training-empty-note">
              <strong>No open skill gaps</strong>
              <p>Team competencies currently meet the configured role frameworks.</p>
            </div>
          ) : (
            <div className="manager-training-gap-grid">
              {data.skill_gaps.map((gap) => (
                <article className="manager-training-gap-card" key={`${gap.role}-${gap.skill_name}`}>
                  <header>
                    <div>
                      <span className="manager-training-gap-role">{gap.role}</span>
                      <h3>{gap.skill_name}</h3>
                    </div>
                    <span className="manager-training-gap-count">{gap.staff_count} to coach</span>
                  </header>
                  <p>{gap.staff_count} {gap.role.toLowerCase()}{gap.staff_count === 1 ? ' needs' : 's need'} training · target level {gap.required_level}/5</p>
                  {gap.recommended_courses.length ? (
                    <div className="manager-training-recommendations">
                      <small>Recommended learning</small>
                      <span>{gap.recommended_courses.map((course) => course.title).join(' · ')}</span>
                    </div>
                  ) : null}
                  <ul className="manager-training-gap-staff">
                    {gap.staff.map((member) => (
                      <li key={member.user_id}>
                        <div>
                          <strong>{member.name}</strong>
                          <small>Level {member.current_level}/5 · {member.gap} level{member.gap === 1 ? '' : 's'} below target</small>
                        </div>
                        <button
                          type="button"
                          className="manager-training-button is-small"
                          onClick={() => startEvaluation(member, gap)}
                        >
                          Evaluate / Sign-off
                        </button>
                      </li>
                    ))}
                  </ul>
                </article>
              ))}
            </div>
          )}
        </section>
      </> : null}

      {assignmentOpen ? (
        <TrainingModal
          title="Assign training"
          description="Choose a course or program, audience, and target date. The server applies outlet and role scope."
          onClose={() => setAssignmentOpen(false)}
        >
          <form className="manager-training-form" onSubmit={(event) => void submitAssignment(event)}>
            <label className="manager-training-field">
              <span>Audience</span>
              <select required value={assignment.assignee} onChange={(event) => setAssignment({ ...assignment, assignee: event.target.value })}>
                <option value="">Select staff or outlet</option>
                <option value="outlet">Entire outlet · role eligible staff</option>
                {data?.staff.map((member) => <option key={member.user_id} value={member.user_id}>{member.name} · {member.role || 'Staff'}</option>)}
              </select>
            </label>
            <label className="manager-training-field">
              <span>Course or program</span>
              <select required value={assignment.item} onChange={(event) => setAssignment({ ...assignment, item: event.target.value })}>
                <option value="">Select training content</option>
                {data?.available_courses.length ? <optgroup label="Courses">
                  {data.available_courses.map((course) => (
                    <option key={course.id} value={`course:${course.id}`}>
                      {course.title}{course.target_role && course.target_role.toLowerCase() !== 'all' ? ` · ${course.target_role}` : ''}
                    </option>
                  ))}
                </optgroup> : null}
                {data?.available_programs.length ? <optgroup label="Programs">
                  {data.available_programs.map((program) => <option key={program.id} value={`program:${program.id}`}>{program.title}</option>)}
                </optgroup> : null}
              </select>
            </label>
            <label className="manager-training-field">
              <span>Due date</span>
              <input type="date" value={assignment.dueDate} onChange={(event) => setAssignment({ ...assignment, dueDate: event.target.value })} />
            </label>
            <footer className="manager-training-form-actions">
              <button type="button" className="manager-training-button is-secondary" onClick={() => setAssignmentOpen(false)} disabled={saving}>Cancel</button>
              <button type="submit" className="manager-training-button is-primary" disabled={saving || (!data?.available_courses.length && !data?.available_programs.length)}>
                {saving ? 'Assigning…' : 'Assign training'}
              </button>
            </footer>
          </form>
        </TrainingModal>
      ) : null}

      {evaluation ? (
        <TrainingModal
          title="Practical skill evaluation"
          description={`${evaluation.staff.name} · ${evaluation.skill.skill_name} · required level ${evaluation.skill.required_level}/5`}
          onClose={() => setEvaluation(null)}
        >
          <form className="manager-training-form" onSubmit={(event) => void submitEvaluation(event)}>
            <div className="manager-training-evaluation-summary">
              <span>Current level <strong>{evaluation.staff.current_level}/5</strong></span>
              <span>Target level <strong>{evaluation.skill.required_level}/5</strong></span>
            </div>
            <fieldset className="manager-training-checklist">
              <legend>Observed checklist</legend>
              {checklist.map((item, index) => (
                <div className="manager-training-check-row" key={item.label}>
                  <span>{item.label}</span>
                  <div role="group" aria-label={`Result for ${item.label}`}>
                    <button
                      type="button"
                      className={item.passed === true ? 'is-selected is-pass' : ''}
                      aria-pressed={item.passed === true}
                      onClick={() => setChecklistResult(index, true)}
                    >Pass</button>
                    <button
                      type="button"
                      className={item.passed === false ? 'is-selected is-fail' : ''}
                      aria-pressed={item.passed === false}
                      onClick={() => setChecklistResult(index, false)}
                    >Fail</button>
                  </div>
                </div>
              ))}
            </fieldset>
            <p className="manager-training-form-note">The system records the checklist, assessor, date, and a 1–5 competency score. Sign-off requires every checklist item to pass and the required level to be met.</p>
            <footer className="manager-training-form-actions">
              <button type="button" className="manager-training-button is-secondary" onClick={() => setEvaluation(null)} disabled={saving}>Cancel</button>
              <button type="submit" className="manager-training-button is-primary" disabled={saving || checklist.some((item) => item.passed === null)}>
                {saving ? 'Saving…' : 'Save evaluation'}
              </button>
            </footer>
          </form>
        </TrainingModal>
      ) : null}
    </main>
  );
}
