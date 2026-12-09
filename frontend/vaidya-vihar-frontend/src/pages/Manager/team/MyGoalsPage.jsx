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
    workforceApi.managerGoalProof(goalId, updateId).then((blob) => {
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
  return url ? <img className="attendance-review-selfie" src={url} alt="Goal progress proof" /> : null;
}

export default function MyGoalsPage() {
  const [state, setState] = useState({ loading: true, goals: [], error: '' });
  const [busy, setBusy] = useState(null);

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: '' }));
    try {
      const response = await workforceApi.managerGoals();
      setState({ loading: false, goals: response.goals, error: '' });
    } catch (error) {
      setState((current) => ({ ...current, loading: false, error: apiErrorMessage(error, 'Goals could not be loaded.') }));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const submitProgress = async (event, goal) => {
    event.preventDefault();
    if (busy) return;
    const formData = new FormData(event.currentTarget);
    const proofFile = formData.get('proof_photo');
    setBusy(goal.id);
    try {
      await workforceApi.updateGoalProgress(goal.id, {
        current_value: Number(formData.get('current_value')),
        note: String(formData.get('note') || ''),
        proof: proofFile instanceof File && proofFile.size ? proofFile : undefined,
      });
      toast.success('Goal progress updated.');
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Progress could not be saved.'));
    } finally {
      setBusy(null);
    }
  };

  return <div className="staff-page">
    <PageHeader eyebrow="Manager · Goals" title="My Goals" description="Track CEO-assigned targets, report measurable progress, and attach supporting proof." action={<button type="button" className="manager-inline-action" onClick={() => void load()}>Refresh</button>} />
    {state.loading ? <LoadingBlock label="Loading goals" /> : null}
    {!state.loading && state.error ? <div className="manager-inline-state" role="alert">{state.error}</div> : null}
    {!state.loading && !state.error && !state.goals.length ? <section className="manager-panel"><SectionEmpty title="No goals assigned" description="Company leadership goals assigned to your outlet will appear here." /></section> : null}
    {state.goals.map((goal) => {
      return <section className="manager-panel" key={goal.id}>
        <div className="manager-section-heading"><div><h2>{goal.title}</h2><p>{goal.description || `${goal.metric_type.replace('_', ' ')} target`} · Due {goal.deadline}</p></div><b className="staff-pill">{goal.status}</b></div>
        <div className="staff-summary-strip"><div><span>Progress</span><strong>{goal.current_value} / {goal.target_value}</strong></div><div><span>Completion</span><strong>{goal.progress_percent}%</strong></div><div><span>Metric</span><strong>{goal.metric_type.replace('_', ' ')}</strong></div></div>
        <div className="workforce-progress-track" role="progressbar" aria-valuenow={goal.progress_percent} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${goal.progress_percent}%` }} /></div>
        {goal.status !== 'cancelled' ? <form className="manager-form-grid" onSubmit={(event) => void submitProgress(event, goal)}>
          <label className="manager-form-field"><span>Current value</span><input name="current_value" type="number" min="0" step="any" required defaultValue={goal.current_value} /></label>
          <label className="manager-form-field"><span>Progress note</span><input name="note" maxLength={4000} placeholder="What changed since the last update?" /></label>
          <label className="manager-form-field"><span>Proof photo (optional)</span><input name="proof_photo" type="file" accept="image/jpeg,image/png,image/webp" /></label>
          <button type="submit" className="exec-button exec-button-primary" disabled={busy !== null}>{busy === goal.id ? 'Saving…' : 'Log progress'}</button>
        </form> : null}
        {goal.updates.length ? <div><h3>Progress history</h3><ol className="staff-record-list">{goal.updates.map((update) => <li key={update.id}>
          <div><strong>{update.current_value} · {formatDateTime(update.created_at)}</strong><span>{update.note || 'Progress value recorded.'}</span></div>
          {update.proof_photo_url ? <GoalProof goalId={goal.id} updateId={update.id} /> : null}
        </li>)}</ol></div> : null}
      </section>;
    })}
  </div>;
}
