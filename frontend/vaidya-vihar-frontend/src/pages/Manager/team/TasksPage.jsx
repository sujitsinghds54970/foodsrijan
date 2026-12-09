import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { staffApi } from '../../../services/staffApi';
import { workforceApi } from '../../../services/workforceApi';
import { LoadingBlock, PageHeader, SectionEmpty, formatDateTime, readCollection } from '../../Staff/shared/staffShared';
import '../../../styles/attendance.css';
import '../../../styles/staff.css';

function TaskProof({ taskId }) {
  const [image, setImage] = useState('');
  useEffect(() => {
    let active = true;
    let url = '';
    workforceApi.taskProof(taskId).then((blob) => {
      url = URL.createObjectURL(blob);
      if (active) setImage(url);
      else URL.revokeObjectURL(url);
    }).catch(() => {
      if (active) setImage('');
    });
    return () => {
      active = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [taskId]);
  return image ? <img className="attendance-review-selfie" src={image} alt="Task completion proof" /> : null;
}

const initialForm = {
  title: '',
  description: '',
  assigned_to: '',
  due_date: '',
  priority: 'medium',
  proof_required: false,
};

export default function TasksPage() {
  const [state, setState] = useState({ loading: true, tasks: [], team: [], error: '' });
  const [form, setForm] = useState(initialForm);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: '' }));
    try {
      const [tasksResponse, staffResponse] = await Promise.all([
        workforceApi.managerTasks(),
        staffApi.list({ page: 1, page_size: 100 }),
      ]);
      setState({
        loading: false,
        tasks: tasksResponse.tasks,
        team: readCollection(staffResponse.data, ['items', 'staff']),
        error: '',
      });
    } catch (error) {
      setState((current) => ({
        ...current, loading: false,
        error: apiErrorMessage(error, 'Outlet tasks could not be loaded.'),
      }));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const createTask = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await workforceApi.createTask({
        ...form,
        assigned_to: Number(form.assigned_to),
        description: form.description.trim() || undefined,
        due_date: form.due_date ? new Date(form.due_date).toISOString() : undefined,
      });
      toast.success('Task assigned.');
      setForm(initialForm);
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Task could not be assigned.'));
    } finally {
      setSaving(false);
    }
  };

  return <div className="staff-page">
    <PageHeader eyebrow="Manager · Team" title="Tasks" description="Assign accountable outlet work, set due times, and review staff progress." action={<button type="button" className="manager-inline-action" onClick={() => void load()}>Refresh</button>} />
    {state.loading ? <LoadingBlock label="Loading outlet tasks" /> : null}
    {!state.loading && state.error ? <div className="manager-inline-state" role="alert">{state.error}</div> : null}
    <section className="manager-panel">
      <div className="manager-section-heading"><div><h2>Assign a task</h2><p>Only active staff assigned to your outlet can be selected.</p></div></div>
      <form className="manager-form-grid" onSubmit={createTask}>
        <label className="manager-form-field"><span>Task title</span><input required minLength={2} maxLength={255} value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} /></label>
        <label className="manager-form-field"><span>Assign to</span><select required value={form.assigned_to} onChange={(event) => setForm({ ...form, assigned_to: event.target.value })}><option value="">Select staff member</option>{state.team.map((member) => <option key={member.id} value={member.id}>{member.full_name || member.display_name || member.username}</option>)}</select></label>
        <label className="manager-form-field"><span>Due date & time</span><input type="datetime-local" value={form.due_date} onChange={(event) => setForm({ ...form, due_date: event.target.value })} /></label>
        <label className="manager-form-field"><span>Priority</span><select value={form.priority} onChange={(event) => setForm({ ...form, priority: event.target.value })}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>
        <label className="manager-form-field is-wide"><span>Description / instructions</span><textarea maxLength={10000} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
        <label className="manager-form-field manager-checkbox-field"><span><input type="checkbox" checked={form.proof_required} onChange={(event) => setForm({ ...form, proof_required: event.target.checked })} /> Require photo proof for completion</span></label>
        <button type="submit" className="exec-button exec-button-primary" disabled={saving || !state.team.length}>{saving ? 'Assigning…' : 'Assign task'}</button>
      </form>
    </section>
    <section className="manager-panel">
      <div className="manager-section-heading"><div><h2>Outlet task board · {state.tasks.length}</h2><p>Live status for tasks assigned in this outlet.</p></div></div>
      {!state.loading && !state.tasks.length ? <SectionEmpty title="No tasks assigned" description="Create a task above to start tracking outlet work." /> : null}
      <ol className="staff-record-list">{state.tasks.map((task) => <li className="attendance-review-item" key={task.id}>
        {task.proof_photo_url ? <TaskProof taskId={task.id} /> : null}
        <div><strong>{task.title} · {task.assignee_name || `Staff #${task.assigned_to}`}</strong><span>{task.description || 'No additional instructions.'}</span>{task.blocked_reason ? <small>Blocked: {task.blocked_reason}</small> : null}</div>
        <div className="manager-list-meta"><b>{task.status.replace('_', ' ')}</b><small>{task.priority} priority{task.proof_required ? ' · Proof required' : ''}</small><small>{task.due_date ? formatDateTime(task.due_date) : 'No due time'}</small><small>{task.completed_at ? `Completed ${formatDateTime(task.completed_at)}` : ''}</small></div>
      </li>)}</ol>
    </section>
  </div>;
}
