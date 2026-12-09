import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { workforceApi } from '../../../services/workforceApi';
import { LoadingBlock, PageHeader, SectionEmpty, formatDateTime } from '../../Staff/shared/staffShared';
import '../../../styles/attendance.css';
import '../../../styles/staff.css';

function GoalProof({ goalId, updateId }) {
  const [url, setUrl] = useState('');
  useEffect(() => {
    let active = true;
    let objectUrl = '';
    workforceApi.companyGoalProof(goalId, updateId).then((blob) => {
      objectUrl = URL.createObjectURL(blob);
      if (active) setUrl(objectUrl);
      else URL.revokeObjectURL(objectUrl);
    }).catch(() => {
      if (active) setUrl('');
    });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [goalId, updateId]);
  return url ? <img className="attendance-review-selfie" src={url} alt="Manager goal progress proof" /> : null;
}

const initialForm = {
  assigned_to: '',
  title: '',
  description: '',
  metric_type: 'sales',
  target_value: '',
  deadline: '',
};

export default function GoalsPage() {
  const [state, setState] = useState({ loading: true, goals: [], managers: [], error: '' });
  const [form, setForm] = useState(initialForm);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: '' }));
    try {
      const [goals, managers] = await Promise.all([
        workforceApi.companyGoals(),
        workforceApi.goalManagers(),
      ]);
      setState({ loading: false, goals: goals.goals, managers: managers.managers, error: '' });
    } catch (error) {
      setState((current) => ({ ...current, loading: false, error: apiErrorMessage(error, 'Company goals could not be loaded.') }));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const createGoal = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await workforceApi.createGoal({
        ...form,
        assigned_to: Number(form.assigned_to),
        target_value: Number(form.target_value),
        description: form.description.trim() || undefined,
      });
      toast.success('Goal assigned to the manager.');
      setForm(initialForm);
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Goal could not be assigned.'));
    } finally {
      setSaving(false);
    }
  };

  return <div className="staff-page">
    <PageHeader eyebrow="Company CEO · Strategy" title="Goals & OKRs" description="Set measurable targets for outlet managers and review their progress updates." action={<button type="button" className="manager-inline-action" onClick={() => void load()}>Refresh</button>} />
    {state.loading ? <LoadingBlock label="Loading company goals" /> : null}
    {!state.loading && state.error ? <div className="manager-inline-state" role="alert">{state.error}</div> : null}
    <section className="manager-panel">
      <div className="manager-section-heading"><div><h2>Assign a manager goal</h2><p>Goals can only be assigned to an active manager in your company.</p></div></div>
      <form className="manager-form-grid" onSubmit={createGoal}>
        <label className="manager-form-field"><span>Manager</span><select required value={form.assigned_to} onChange={(event) => setForm({ ...form, assigned_to: event.target.value })}><option value="">Select manager</option>{state.managers.map((manager) => <option key={manager.id} value={manager.id}>{manager.name} · {manager.outlet_name}</option>)}</select></label>
        <label className="manager-form-field"><span>Goal title</span><input required minLength={2} maxLength={255} value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} /></label>
        <label className="manager-form-field"><span>Metric</span><select value={form.metric_type} onChange={(event) => setForm({ ...form, metric_type: event.target.value })}><option value="sales">Sales</option><option value="waste">Food waste</option><option value="customer_score">Customer score</option><option value="other">Other</option></select></label>
        <label className="manager-form-field"><span>Target value</span><input type="number" min="0.01" step="any" required value={form.target_value} onChange={(event) => setForm({ ...form, target_value: event.target.value })} /></label>
        <label className="manager-form-field"><span>Deadline</span><input type="date" required min={new Date().toISOString().slice(0, 10)} value={form.deadline} onChange={(event) => setForm({ ...form, deadline: event.target.value })} /></label>
        <label className="manager-form-field is-wide"><span>Description / measurement notes</span><textarea maxLength={10000} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
        <button type="submit" className="exec-button exec-button-primary" disabled={saving || !state.managers.length}>{saving ? 'Assigning…' : 'Assign goal'}</button>
      </form>
    </section>
    <section className="manager-panel">
      <div className="manager-section-heading"><div><h2>Company goal portfolio · {state.goals.length}</h2><p>Progress and supporting updates across your active managers.</p></div></div>
      {!state.loading && !state.goals.length ? <SectionEmpty title="No goals assigned" description="Create a goal above to start cascading measurable targets." /> : null}
      {state.goals.map((goal) => <article className="workforce-goal-card" key={goal.id}>
        <div className="manager-section-heading"><div><h3>{goal.title}</h3><p>{goal.manager_name || `Manager #${goal.assigned_to}`} · {goal.outlet_name || 'Outlet'} · Due {goal.deadline}</p></div><b className="staff-pill">{goal.status}</b></div>
        <p>{goal.description || `${goal.metric_type.replace('_', ' ')} target`}</p>
        <div className="staff-summary-strip"><div><span>Current</span><strong>{goal.current_value}</strong></div><div><span>Target</span><strong>{goal.target_value}</strong></div><div><span>Progress</span><strong>{goal.progress_percent}%</strong></div></div>
        <div className="workforce-progress-track" role="progressbar" aria-valuenow={goal.progress_percent} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${goal.progress_percent}%` }} /></div>
        {goal.updates.length ? <ol className="staff-record-list">{goal.updates.map((update) => <li key={update.id}>
          <div><strong>{update.current_value} · {formatDateTime(update.created_at)}</strong><span>{update.note || 'Progress value recorded.'}</span></div>
          {update.proof_photo_url ? <GoalProof goalId={goal.id} updateId={update.id} /> : null}
        </li>)}</ol> : <p>No manager updates yet.</p>}
      </article>)}
    </section>
  </div>;
}
