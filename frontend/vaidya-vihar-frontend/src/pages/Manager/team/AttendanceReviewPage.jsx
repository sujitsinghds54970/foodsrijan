import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { attendanceApi, localDate } from '../../../services/attendanceApi';
import useAttendanceEvents from '../../../hooks/useAttendanceEvents';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { LoadingBlock, PageHeader, SectionEmpty, formatDate, formatDateTime } from '../../Staff/shared/staffShared';
import '../../../styles/attendance.css';
import '../../../styles/staff.css';

function PunchSelfie({ punchId }) {
  const [image, setImage] = useState({ url: '', loading: true });
  useEffect(() => {
    let active = true;
    let objectUrl = '';
    attendanceApi.managerPunchSelfie(punchId).then((blob) => {
      objectUrl = URL.createObjectURL(blob);
      if (active) setImage({ url: objectUrl, loading: false });
      else URL.revokeObjectURL(objectUrl);
    }).catch(() => {
      if (active) setImage({ url: '', loading: false });
    });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [punchId]);
  return image.url
    ? <img className="attendance-review-selfie" src={image.url} alt="Watermarked attendance selfie" />
    : <span className="attendance-selfie-error">{image.loading ? 'Loading selfie…' : 'Selfie unavailable'}</span>;
}

export default function AttendanceReviewPage() {
  const [state, setState] = useState({ loading: true, records: [], punches: [], corrections: [], regularizations: [], leaves: [], error: '' });
  const [busy, setBusy] = useState('');
  const [note, setNote] = useState('');
  const [selected, setSelected] = useState('');
  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: '' }));
    try {
      const today = localDate();
      const [records, punches, corrections, regularizations, leaves] = await Promise.all([
        attendanceApi.managerRecords({ start: localDate(new Date(Date.now() - 30 * 86400000)), end: today }),
        attendanceApi.managerPunches('flagged'),
        attendanceApi.managerCorrections('pending'),
        attendanceApi.managerRegularizations('pending'),
        attendanceApi.managerLeaves('pending'),
      ]);
      setState({
        loading: false, records: records.data.records, punches: punches.data.punches,
        corrections: corrections.data.corrections, regularizations: regularizations.data.regularizations,
        leaves: leaves.data.leaves, error: '',
      });
    } catch (error) {
      setState({ loading: false, records: [], punches: [], corrections: [], regularizations: [], leaves: [], error: apiErrorMessage(error, 'Review queue could not be loaded.') });
    }
  }, []);
  useEffect(() => { void load(); }, [load]);
  useAttendanceEvents(load);

  const review = async (type, id, decision) => {
    if (!note.trim() || busy) return;
    setBusy(`${type}-${id}`);
    try {
      if (type === 'correction') await attendanceApi.reviewCorrection(id, decision, note.trim());
      else await attendanceApi.reviewLeave(id, decision, note.trim());
      toast.success(`${type === 'correction' ? 'Correction' : 'Leave'} ${decision}.`);
      setSelected('');
      setNote('');
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Review could not be saved.'));
    } finally {
      setBusy('');
    }
  };

  const reviewFlaggedPunch = async (punchId, decision) => {
    setBusy(`punch-${punchId}`);
    try {
      await attendanceApi.reviewPunch(
        punchId, decision,
        decision === 'approved' ? 'Approved by manager' : 'Rejected by manager',
      );
      toast.success(`Punch ${decision}.`);
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Punch review could not be saved.'));
    } finally {
      setBusy('');
    }
  };

  const reviewRegularization = async (requestId, decision) => {
    setBusy(`regularization-${requestId}`);
    try {
      await attendanceApi.reviewRegularization(
        requestId, decision,
        decision === 'approved' ? 'Approved by manager' : 'Rejected by manager',
      );
      toast.success(`Regularization ${decision}.`);
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Regularization review could not be saved.'));
    } finally {
      setBusy('');
    }
  };

  const flagged = state.records.filter((record) => record.flags?.length);
  return <div className="staff-page">
    <PageHeader eyebrow="Manager · Team" title="Attendance exceptions" description="Flagged entries and pending correction and leave decisions for your outlet." action={<button type="button" className="manager-inline-action" onClick={() => void load()}>Refresh</button>} />
    <nav className="attendance-links" aria-label="Attendance sections"><Link to="/manager/team/attendance">Live board</Link><Link to="/manager/team/attendance/suspicious">Review exceptions</Link></nav>
    {state.loading ? <LoadingBlock label="Loading review queue" /> : null}
    {!state.loading && state.error ? <div role="alert" className="manager-inline-state"><strong>Review unavailable.</strong><span>{state.error}</span></div> : null}
    {!state.loading && !state.error ? <>
      <section className="manager-panel"><div className="manager-section-heading"><div><h2>Flagged entries · {flagged.length}</h2><p>Attendance rows can include informational flags in addition to the punch review queue below.</p></div></div>
        {flagged.length ? <ol className="staff-record-list">{flagged.map((record) => <li key={record.id}><div><strong>Staff #{record.staff_id} · {formatDate(record.work_date)}</strong><span>{record.flags.join(', ')}</span></div><span className="staff-pill">{record.status}</span></li>)}</ol> : <SectionEmpty title="No flagged entries" description="No flagged attendance records were returned for the last 30 days." />}
      </section>
      <section className="manager-panel"><div className="manager-section-heading"><div><h2>Flagged punches · {state.punches.length}</h2><p>Review the watermarked selfie and recorded distance. Approval makes the punch count toward working time.</p></div></div>
        {!state.punches.length ? <SectionEmpty title="No flagged punches" description="Out-of-radius punches awaiting manager review will appear here." /> : <ol className="staff-record-list">{state.punches.map((punch) => <li className="attendance-review-item" key={punch.id}>
          <PunchSelfie punchId={punch.id} />
          <div><strong>Staff #{punch.user_id} · Clock {punch.punch_type}</strong><span>{formatDateTime(punch.timestamp)} · {Math.round(punch.distance_from_outlet)} m from outlet</span><small>{punch.rejection_reason || 'Outside configured geofence radius'}</small></div>
          <div className="attendance-review-actions"><button type="button" className="exec-button exec-button-primary" disabled={!!busy} onClick={() => void reviewFlaggedPunch(punch.id, 'approved')}>Approve</button><button type="button" className="manager-inline-action" disabled={!!busy} onClick={() => void reviewFlaggedPunch(punch.id, 'rejected')}>Reject</button></div>
        </li>)}</ol>}
      </section>
      <section className="manager-panel"><div className="manager-section-heading"><div><h2>Pending regularizations · {state.regularizations.length}</h2><p>Approving a request creates or updates the staff attendance record for that date.</p></div></div>
        {!state.regularizations.length ? <SectionEmpty title="No regularization requests" description="Staff requests for missed clock-ins or clock-outs will appear here." /> : <ol className="staff-record-list">{state.regularizations.map((item) => <li className="attendance-review-item" key={item.id}>
          <div><strong>Staff #{item.staff_id} · {formatDate(item.work_date)}</strong><span>Clock in {formatDateTime(item.requested_clock_in)} · Clock out {formatDateTime(item.requested_clock_out)}</span><small>{item.reason}</small></div>
          <div className="attendance-review-actions"><button type="button" className="exec-button exec-button-primary" disabled={!!busy} onClick={() => void reviewRegularization(item.id, 'approved')}>Approve</button><button type="button" className="manager-inline-action" disabled={!!busy} onClick={() => void reviewRegularization(item.id, 'rejected')}>Reject</button></div>
        </li>)}</ol>}
      </section>
      {[{ type: 'correction', title: 'Pending corrections', items: state.corrections }, { type: 'leave', title: 'Pending leave', items: state.leaves }].map(({ type, title, items }) => <section className="manager-panel" key={type}>
        <div className="manager-section-heading"><div><h2>{title} · {items.length}</h2>{type === 'correction' ? <p>Review the requested time changes before deciding.</p> : null}</div></div>
        {!items.length ? <SectionEmpty title={`No ${type} requests`} description="There are no pending requests to review." /> : <ol className="staff-record-list">{items.map((item) => {
          const key = `${type}-${item.id}`;
          return <li key={key} className="attendance-review-item">
            <div><strong>Staff #{item.staff_id} · {type === 'correction' ? `Record #${item.record_id}` : `${formatDate(item.start_date)} → ${formatDate(item.end_date)}`}</strong><span>{item.reason}</span>{type === 'correction' ? <small>Clock in {formatDateTime(item.requested_clock_in)} · Clock out {formatDateTime(item.requested_clock_out)}</small> : null}</div>
            {selected === key ? <div className="attendance-review-actions">
              <label className="manager-form-field"><span>Decision note</span><textarea required minLength={3} maxLength={2000} value={note} onChange={(event) => setNote(event.target.value)} /></label>
              <button type="button" className="exec-button exec-button-primary" disabled={note.trim().length < 3 || !!busy} onClick={() => void review(type, item.id, 'approved')}>Approve</button>
              <button type="button" className="manager-inline-action" disabled={note.trim().length < 3 || !!busy} onClick={() => void review(type, item.id, 'rejected')}>Reject</button>
              <button type="button" className="manager-inline-action" disabled={!!busy} onClick={() => { setSelected(''); setNote(''); }}>Cancel</button>
            </div> : <button type="button" className="manager-inline-action" onClick={() => { setSelected(key); setNote(''); }}>Review</button>}
          </li>;
        })}</ol>}
      </section>)}
    </> : null}
  </div>;
}
