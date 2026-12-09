import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { staffApi } from '../../../services/staffApi';
import { workforceApi } from '../../../services/workforceApi';
import { LoadingBlock, PageHeader, SectionEmpty, formatDateTime, readCollection } from '../shared/staffShared';

export default function MyTasksPage() {
  const [state, setState] = useState({ loading: true, items: [], error: '', unavailable: false });
  const [proofs, setProofs] = useState({});
  const [busy, setBusy] = useState(null);

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: '', unavailable: false }));
    try {
      const response = await staffApi.getMyTasks();
      setState({ loading: false, items: readCollection(response.data, ['tasks', 'items', 'results']), error: '', unavailable: false });
    } catch (error) {
      const status = error?.response?.status;
      if (status === 404 || status === 405 || status === 501) {
        setState({ loading: false, items: [], error: '', unavailable: true });
        return;
      }
      setState({ loading: false, items: [], error: apiErrorMessage(error, 'Tasks could not be loaded.'), unavailable: false });
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const updateStatus = async (task, status) => {
    if (busy) return;
    let blockedReason;
    if (status === 'blocked') {
      blockedReason = window.prompt('Why is this task blocked?');
      if (!blockedReason || blockedReason.trim().length < 3) return;
    }
    const proof = proofs[task.id];
    if (status === 'completed' && task.proof_required && !proof) {
      toast.error('Upload a proof photo before completing this task.');
      return;
    }
    setBusy(task.id);
    try {
      await workforceApi.updateTaskStatus(task.id, status, { proof, blockedReason });
      setProofs((current) => {
        const next = { ...current };
        delete next[task.id];
        return next;
      });
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Task status could not be updated.'));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="staff-page">
      <PageHeader eyebrow="Staff · My work" title="My tasks" description="Track assigned tasks, deadlines, and completion status from the staff task feed." action={<button type="button" className="manager-inline-action" onClick={() => void load()}>Refresh</button>} />
      {state.loading ? <LoadingBlock label="Loading tasks" /> : null}
      {!state.loading && state.error ? <div className="manager-inline-state" role="alert"><strong>Task feed unavailable.</strong><span>{state.error}</span></div> : null}
      {!state.loading && (state.unavailable || !state.items.length) ? (
        <section className="manager-panel"><SectionEmpty title={state.unavailable ? 'Task endpoint not available yet' : 'No tasks assigned right now'} description={state.unavailable ? 'This phase wires the task page to the documented endpoint; once the backend exposes it, your task list will appear here automatically.' : 'You are clear for the moment. New tasks will appear here when assigned.'} /></section>
      ) : null}
      {!state.loading && !state.error && state.items.length ? (
        <section className="manager-panel">
          <ol className="staff-task-list">
            {state.items.map((task, index) => (
              <li key={task.id || `task-row-${index}`}>
                <div>
                  <strong>{task.title || task.task_name || `Task ${index + 1}`}</strong>
                  <span>{task.description || task.detail || 'No additional detail available for this task yet.'}</span>
                  {task.blocked_reason ? <small>Blocked: {task.blocked_reason}</small> : null}
                </div>
                <div className="manager-list-meta">
                  <b>{(task.status || 'pending').replace('_', ' ')}</b>
                  <small>{task.deadline || task.due_date ? formatDateTime(task.deadline || task.due_date) : 'No deadline'}</small>
                  <small>{task.priority} priority{task.proof_required ? ' · Proof required' : ''}</small>
                  {task.status !== 'completed' ? (
                    <div className="attendance-review-actions">
                      {task.status !== 'completed' ? (
                        <label className="manager-inline-action">
                          {proofs[task.id] ? proofs[task.id].name : 'Choose proof photo'}
                          <input
                            type="file"
                            accept="image/jpeg,image/png,image/webp"
                            hidden
                            onChange={(event) => {
                              const file = event.target.files?.[0];
                              if (file) setProofs((current) => ({ ...current, [task.id]: file }));
                            }}
                          />
                        </label>
                      ) : null}
                      {task.status === 'pending' ? <button type="button" className="exec-button exec-button-secondary" disabled={busy !== null} onClick={() => void updateStatus(task, 'in_progress')}>Start</button> : null}
                      <button type="button" className="exec-button exec-button-primary" disabled={busy !== null || (task.proof_required && !proofs[task.id])} onClick={() => void updateStatus(task, 'completed')}>{busy === task.id ? 'Saving…' : 'Complete'}</button>
                      <button type="button" className="manager-inline-action" disabled={busy !== null} onClick={() => void updateStatus(task, 'blocked')}>Report blocked</button>
                    </div>
                  ) : null}
                </div>
              </li>
            ))}
          </ol>
          <footer className="staff-task-footer"><Link to="/staff/activity">See activity log</Link></footer>
        </section>
      ) : null}
    </div>
  );
}
