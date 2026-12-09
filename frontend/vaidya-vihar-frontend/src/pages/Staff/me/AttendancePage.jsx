import { useCallback, useEffect, useRef, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import toast from 'react-hot-toast';
import { attendanceApi, attendanceTime, localDate, monthBounds } from '../../../services/attendanceApi';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { LoadingBlock, PageHeader, SectionEmpty, formatDate } from '../shared/staffShared';
import '../../../styles/attendance.css';

function distanceMeters(latitude, longitude, targetLatitude, targetLongitude) {
  const radians = (value) => (value * Math.PI) / 180;
  const latitudeDelta = radians(targetLatitude - latitude);
  const longitudeDelta = radians(targetLongitude - longitude);
  const value = Math.sin(latitudeDelta / 2) ** 2
    + Math.cos(radians(latitude)) * Math.cos(radians(targetLatitude))
    * Math.sin(longitudeDelta / 2) ** 2;
  return 6371000 * 2 * Math.asin(Math.min(1, Math.sqrt(value)));
}

async function watermarkSelfie(file, lines) {
  const sourceUrl = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = sourceUrl;
    await new Promise((resolve, reject) => {
      image.onload = resolve;
      image.onerror = () => reject(new Error('Could not prepare the selfie watermark.'));
    });
    const canvas = document.createElement('canvas');
    canvas.width = image.naturalWidth;
    canvas.height = image.naturalHeight;
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Could not prepare the selfie watermark.');
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    const fontSize = Math.max(14, Math.min(28, Math.round(canvas.width * 0.022)));
    const lineHeight = Math.round(fontSize * 1.4);
    const padding = Math.round(fontSize * 0.6);
    const margin = Math.round(fontSize * 0.65);
    context.font = `600 ${fontSize}px sans-serif`;
    const boxWidth = Math.min(
      canvas.width - margin * 2,
      Math.max(...lines.map((line) => context.measureText(line).width)) + padding * 2,
    );
    const boxHeight = lines.length * lineHeight + padding * 2;
    const boxX = margin;
    const boxY = canvas.height - margin - boxHeight;
    context.fillStyle = 'rgba(0, 0, 0, 0.72)';
    context.fillRect(boxX, boxY, boxWidth, boxHeight);
    context.fillStyle = '#fff';
    context.textBaseline = 'top';
    lines.forEach((line, index) => {
      context.fillText(line, boxX + padding, boxY + padding + index * lineHeight, boxWidth - padding * 2);
    });
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9));
    if (!blob) throw new Error('Could not create the watermarked selfie.');
    return {
      file: new File([blob], 'attendance-selfie-watermarked.jpg', { type: 'image/jpeg' }),
      preview: canvas.toDataURL('image/jpeg', 0.9),
    };
  } finally {
    URL.revokeObjectURL(sourceUrl);
  }
}

export default function AttendancePage() {
  const { me } = useOutletContext();
  const videoRef = useRef(null);
  const [month, setMonth] = useState(localDate().slice(0, 7));
  const [state, setState] = useState({ loading: true, records: [], shifts: [], leaves: [], corrections: [], regularizations: [], error: '', extrasError: '' });
  const [clocking, setClocking] = useState(false);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [cameraSession, setCameraSession] = useState(0);
  const [cameraReady, setCameraReady] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [capturedSelfie, setCapturedSelfie] = useState(null);
  const [selfiePreview, setSelfiePreview] = useState('');
  const [saving, setSaving] = useState(false);
  const [leave, setLeave] = useState({ start_date: '', end_date: '', leave_type: 'annual', reason: '' });
  const [correction, setCorrection] = useState({ record_id: '', requested_clock_in: '', requested_clock_out: '', reason: '' });
  const [regularization, setRegularization] = useState({ work_date: localDate(), requested_clock_in: '', requested_clock_out: '', reason: '' });

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: '', extrasError: '' }));
    const bounds = monthBounds(month);
    const [records, shifts, leaves, corrections, regularizations] = await Promise.allSettled([
      attendanceApi.mine(bounds), attendanceApi.myShifts(bounds), attendanceApi.myLeaves(),
      attendanceApi.myCorrections(), attendanceApi.myRegularizations(),
    ]);
    setState({
      loading: false,
      records: records.status === 'fulfilled' ? records.value.data.records : [],
      shifts: shifts.status === 'fulfilled' ? shifts.value.data.assignments : [],
      leaves: leaves.status === 'fulfilled' ? leaves.value.data.leaves : [],
      corrections: corrections.status === 'fulfilled' ? corrections.value.data.corrections : [],
      regularizations: regularizations.status === 'fulfilled' ? regularizations.value.data.regularizations : [],
      error: records.status === 'rejected' ? apiErrorMessage(records.reason, 'Attendance could not be loaded.') : '',
      extrasError: [shifts, leaves, corrections, regularizations].filter((result) => result.status === 'rejected').map((result) => apiErrorMessage(result.reason, 'Related attendance information could not be loaded.')).join(' '),
    });
  }, [month]);
  useEffect(() => { void load(); }, [load]);

  useEffect(() => {
    if (!cameraOpen) return undefined;
    let active = true;
    let stream;
    const video = videoRef.current;
    setCameraError('');
    setCameraReady(false);
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError('Camera access is not available in this browser.');
      return () => {};
    }
    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' }, audio: false })
      .then((cameraStream) => {
        stream = cameraStream;
        if (!active) {
          cameraStream.getTracks().forEach((track) => track.stop());
          return;
        }
        if (video) {
          video.srcObject = cameraStream;
          video.onloadedmetadata = () => {
            if (active) setCameraReady(true);
          };
          void video.play().catch(() => {
            if (active) setCameraError('Camera preview could not start. Check browser camera permissions.');
          });
        }
      })
      .catch((error) => {
        if (active) setCameraError(error?.name === 'NotAllowedError'
          ? 'Camera permission was denied. Allow camera access and try again.'
          : 'Unable to open the camera. Check that it is connected and not in use by another app.');
      });
    return () => {
      active = false;
      stream?.getTracks().forEach((track) => track.stop());
      if (video) {
        video.onloadedmetadata = null;
        video.srcObject = null;
      }
    };
  }, [cameraOpen, cameraSession]);

  const today = localDate();
  const todayRecord = state.records.find((record) => record.work_date === today);
  const nextAction = !todayRecord ? 'in' : !todayRecord.clock_out ? 'out' : null;
  const openClockModal = () => {
    if (!nextAction || clocking) return;
    setCapturedSelfie(null);
    setSelfiePreview('');
    setCameraOpen(true);
  };

  const captureSelfie = () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth || !video.videoHeight) {
      setCameraError('Wait for the camera preview before taking a selfie.');
      return;
    }
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext('2d');
    if (!context) {
      setCameraError('Could not prepare the camera image. Please try again.');
      return;
    }
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (!blob) {
        setCameraError('Could not capture the selfie. Please try again.');
        return;
      }
      setCapturedSelfie(new File([blob], 'attendance-selfie.jpg', { type: 'image/jpeg' }));
      setSelfiePreview(canvas.toDataURL('image/jpeg', 0.85));
      setCameraError('');
      setCameraReady(false);
      video.srcObject?.getTracks().forEach((track) => track.stop());
      video.srcObject = null;
    }, 'image/jpeg', 0.85);
  };

  const submitClock = async () => {
    if (!nextAction || clocking || !capturedSelfie) return;
    setClocking(true);
    try {
      const [location, geofenceResponse] = await Promise.all([
        attendanceApi.currentLocation(),
        attendanceApi.myGeofence(),
      ]);
      const geofence = geofenceResponse.data.geofence;
      if (!geofence) throw new Error('Your outlet geofence is not configured. Contact your manager.');
      if (!geofence.enabled) throw new Error('Your outlet geofence is disabled. Contact your manager.');
      const distance = distanceMeters(location.latitude, location.longitude, geofence.latitude, geofence.longitude);
      const timestamp = new Date().toLocaleString(undefined, {
        month: '2-digit', day: '2-digit', year: 'numeric',
        hour: '2-digit', minute: '2-digit', hour12: true,
      });
      const watermarked = await watermarkSelfie(capturedSelfie, [
        timestamp,
        `Lat: ${location.latitude.toFixed(4)}, Long: ${location.longitude.toFixed(4)}`,
        `${Math.round(distance)}m from outlet`,
      ]);
      setCapturedSelfie(watermarked.file);
      setSelfiePreview(watermarked.preview);
      const result = await attendanceApi.clock(nextAction, watermarked.file, location);
      if (result.data.record.review_status === 'flagged') {
        toast.success(`Clocked ${nextAction} successfully. Location is outside the geofence; flagged for manager review.`);
      } else {
        toast.success(`Clock-${nextAction} recorded.`);
      }
      setCameraOpen(false);
      setCapturedSelfie(null);
      setSelfiePreview('');
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Could not record attendance. Verify location access and outlet geofence.'));
    } finally {
      setClocking(false);
    }
  };

  const submitLeave = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await attendanceApi.requestLeave(leave);
      toast.success('Leave requested.');
      setLeave({ start_date: '', end_date: '', leave_type: 'annual', reason: '' });
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Could not submit leave.'));
    } finally {
      setSaving(false);
    }
  };

  const submitCorrection = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await attendanceApi.requestCorrection({
        record_id: Number(correction.record_id),
        requested_clock_in: correction.requested_clock_in || undefined,
        requested_clock_out: correction.requested_clock_out || undefined,
        reason: correction.reason.trim(),
      });
      toast.success('Correction requested.');
      setCorrection({ record_id: '', requested_clock_in: '', requested_clock_out: '', reason: '' });
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Could not request a correction.'));
    } finally {
      setSaving(false);
    }
  };

  const submitRegularization = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await attendanceApi.requestRegularization({
        work_date: regularization.work_date,
        requested_clock_in: regularization.requested_clock_in || undefined,
        requested_clock_out: regularization.requested_clock_out || undefined,
        reason: regularization.reason.trim(),
      });
      toast.success('Regularization request sent to your manager.');
      setRegularization({ work_date: localDate(), requested_clock_in: '', requested_clock_out: '', reason: '' });
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Could not submit the regularization request.'));
    } finally {
      setSaving(false);
    }
  };

  return <div className="staff-page">
    <PageHeader eyebrow="Staff · Me" title="Attendance" description="Clock your shift using your current location, review records, and request leave or corrections." action={<input type="month" className="staff-month-input" value={month} onChange={(event) => setMonth(event.target.value)} aria-label="Attendance month" />} />
    <nav className="attendance-links" aria-label="Attendance sections"><a href="#clock">Clock</a><a href="#history">History</a><a href="#leave">Leave</a><a href="#corrections">Corrections</a><a href="#regularization">Regularization</a></nav>
    <section id="clock" className="manager-panel">
      <div className="manager-section-heading"><div><h2>Today's shift</h2><p>{formatDate(today)} · {me?.outlet_name || 'Your outlet'}</p></div><button type="button" className="manager-inline-action" onClick={() => void load()}>Refresh</button></div>
      {state.loading ? <LoadingBlock label="Checking clock status" /> : null}
      {!state.loading && state.error ? <div className="manager-inline-state" role="alert"><strong>Clock status unavailable.</strong><span>{state.error}</span></div> : null}
      {!state.loading && !state.error && month !== today.slice(0, 7) ? <p>Select the current month to clock your shift.</p> : null}
      {!state.loading && !state.error && month === today.slice(0, 7) ? <div className="attendance-clock-row">
        <dl className="manager-stat-list"><div><dt>Clock in</dt><dd>{attendanceTime(todayRecord?.clock_in)}</dd></div><div><dt>Clock out</dt><dd>{attendanceTime(todayRecord?.clock_out)}</dd></div><div><dt>Shift preference</dt><dd>{me?.shift_preference || 'Not set'}</dd></div></dl>
        {nextAction ? <button type="button" className="exec-button exec-button-primary" disabled={clocking} onClick={openClockModal}>{`Clock ${nextAction}`}</button> : <span role="status">Today's shift is complete.</span>}
        <small>A live selfie and location are required. Punches outside your outlet's configured radius are recorded and flagged for manager review.</small>
      </div> : null}
    </section>
    {cameraOpen ? <div className="attendance-camera-backdrop" role="presentation">
      <section className="attendance-camera-modal manager-panel" role="dialog" aria-modal="true" aria-labelledby="attendance-camera-title">
        <div className="manager-section-heading">
          <div><h2 id="attendance-camera-title">Clock {nextAction} · verify with a selfie</h2><p>Allow camera access, capture a current selfie, then confirm your location.</p></div>
          <button type="button" className="manager-inline-action" onClick={() => setCameraOpen(false)} disabled={clocking}>Close</button>
        </div>
        <div className="attendance-camera-preview">
          <video ref={videoRef} autoPlay playsInline muted hidden={Boolean(capturedSelfie)} />
          {selfiePreview ? <img src={selfiePreview} alt="Captured attendance selfie preview" /> : null}
          {!cameraReady && !capturedSelfie && !cameraError ? <p role="status">Waiting for camera permission…</p> : null}
        </div>
        {cameraError ? <p className="attendance-camera-error" role="alert">{cameraError}</p> : null}
        <div className="attendance-camera-actions">
          {!capturedSelfie ? <button type="button" className="exec-button exec-button-primary" onClick={captureSelfie} disabled={!cameraReady}>Capture selfie</button> : (
            <>
              <button type="button" className="exec-button exec-button-secondary" onClick={() => { setCapturedSelfie(null); setSelfiePreview(''); setCameraSession((value) => value + 1); }} disabled={clocking}>Retake</button>
              <button type="button" className="exec-button exec-button-primary" onClick={() => void submitClock()} disabled={clocking}>{clocking ? 'Verifying location…' : `Submit clock ${nextAction}`}</button>
            </>
          )}
        </div>
        <p className="attendance-camera-note">The submitted selfie includes a timestamp, coordinates, and calculated distance watermark.</p>
      </section>
    </div> : null}
    <section id="history" className="manager-panel">
      <div className="manager-section-heading"><div><h2>Attendance history</h2><p>Managed attendance entries for {month}.</p></div></div>
      {!state.loading && !state.error && !state.records.length ? <SectionEmpty title="No attendance records" description="No clock entries were recorded for this month." /> : null}
      {!state.loading && !state.error && state.records.length ? <ol className="staff-record-list">{state.records.map((record) => <li key={record.id}><div><strong>{record.work_date}</strong><span>{attendanceTime(record.clock_in)} → {attendanceTime(record.clock_out)}</span><small>{record.flags?.length ? `Flags: ${record.flags.join(', ')}` : ''}</small></div><div className="manager-list-meta"><b>{record.status}</b><small>{record.minutes_worked == null ? 'In progress' : `${record.minutes_worked} minutes`}</small></div></li>)}</ol> : null}
    </section>
    {state.extrasError ? <div className="manager-inline-state" role="alert">{state.extrasError}</div> : null}
    <section className="manager-panel"><div className="manager-section-heading"><div><h2>Assigned shifts</h2></div></div>
      {!state.loading && !state.shifts.length ? <SectionEmpty title="No shifts assigned" description="Your manager has not assigned shifts for this month." /> : null}
      <ol className="staff-record-list">{state.shifts.map((shift) => <li key={shift.id}><strong>{formatDate(shift.work_date)}</strong><span>Shift #{shift.shift_id}</span></li>)}</ol>
    </section>
    <section id="leave" className="manager-panel">
      <div className="manager-section-heading"><div><h2>Leave</h2><p>Submit a dated leave request to your manager.</p></div></div>
      <form className="manager-form-grid" onSubmit={submitLeave}>
        <label className="manager-form-field"><span>Start date</span><input type="date" required value={leave.start_date} onChange={(event) => setLeave({ ...leave, start_date: event.target.value })} /></label>
        <label className="manager-form-field"><span>End date</span><input type="date" required min={leave.start_date} value={leave.end_date} onChange={(event) => setLeave({ ...leave, end_date: event.target.value })} /></label>
        <label className="manager-form-field"><span>Leave type</span><select value={leave.leave_type} onChange={(event) => setLeave({ ...leave, leave_type: event.target.value })}><option value="annual">Annual</option><option value="sick">Sick</option><option value="unpaid">Unpaid</option></select></label>
        <label className="manager-form-field is-wide"><span>Reason</span><textarea required minLength={3} maxLength={2000} value={leave.reason} onChange={(event) => setLeave({ ...leave, reason: event.target.value })} /></label>
        <button type="submit" className="exec-button exec-button-primary" disabled={saving}>Request leave</button>
      </form>
      <ol className="staff-record-list">{state.leaves.map((item) => <li key={item.id}><div><strong>{item.leave_type} · {item.status}</strong><span>{formatDate(item.start_date)} → {formatDate(item.end_date)}</span></div><span>{item.reason}</span></li>)}</ol>
    </section>
    <section id="corrections" className="manager-panel">
      <div className="manager-section-heading"><div><h2>Corrections</h2><p>Request a change to one of your recorded shifts. Times are entered in UTC.</p></div></div>
      <form className="manager-form-grid" onSubmit={submitCorrection}>
        <label className="manager-form-field"><span>Record</span><select required value={correction.record_id} onChange={(event) => setCorrection({ ...correction, record_id: event.target.value })}><option value="">Select a record</option>{state.records.map((record) => <option key={record.id} value={record.id}>{record.work_date} · #{record.id}</option>)}</select></label>
        <label className="manager-form-field"><span>Corrected clock in (UTC)</span><input type="datetime-local" value={correction.requested_clock_in} onChange={(event) => setCorrection({ ...correction, requested_clock_in: event.target.value })} /></label>
        <label className="manager-form-field"><span>Corrected clock out (UTC)</span><input type="datetime-local" value={correction.requested_clock_out} onChange={(event) => setCorrection({ ...correction, requested_clock_out: event.target.value })} /></label>
        <label className="manager-form-field is-wide"><span>Reason</span><textarea required minLength={3} maxLength={2000} value={correction.reason} onChange={(event) => setCorrection({ ...correction, reason: event.target.value })} /></label>
        <button type="submit" className="exec-button exec-button-primary" disabled={saving || (!correction.requested_clock_in && !correction.requested_clock_out)}>Request correction</button>
      </form>
      <ol className="staff-record-list">{state.corrections.map((item) => <li key={item.id}><strong>Record #{item.record_id} · {item.status}</strong><span>{item.reason}</span></li>)}</ol>
    </section>
    <section id="regularization" className="manager-panel">
      <div className="manager-section-heading"><div><h2>Attendance regularization</h2><p>Request a missed clock-in or clock-out. Enter times in your outlet's local time; your manager must approve the change.</p></div></div>
      <form className="manager-form-grid" onSubmit={submitRegularization}>
        <label className="manager-form-field"><span>Work date</span><input type="date" required max={today} value={regularization.work_date} onChange={(event) => setRegularization({ ...regularization, work_date: event.target.value })} /></label>
        <label className="manager-form-field"><span>Requested clock in (optional)</span><input type="time" value={regularization.requested_clock_in} onChange={(event) => setRegularization({ ...regularization, requested_clock_in: event.target.value })} /></label>
        <label className="manager-form-field"><span>Requested clock out (optional)</span><input type="time" value={regularization.requested_clock_out} onChange={(event) => setRegularization({ ...regularization, requested_clock_out: event.target.value })} /></label>
        <label className="manager-form-field is-wide"><span>Reason</span><textarea required minLength={3} maxLength={2000} value={regularization.reason} onChange={(event) => setRegularization({ ...regularization, reason: event.target.value })} /></label>
        <button type="submit" className="exec-button exec-button-primary" disabled={saving || (!regularization.requested_clock_in && !regularization.requested_clock_out)}>Request regularization</button>
      </form>
      <ol className="staff-record-list">{state.regularizations.map((item) => <li key={item.id}><div><strong>{item.work_date} · {item.status}</strong><span>In {attendanceTime(item.requested_clock_in)} · Out {attendanceTime(item.requested_clock_out)}</span></div><span>{item.reason}</span></li>)}</ol>
    </section>
  </div>;
}
