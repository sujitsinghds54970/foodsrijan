import { useCallback, useEffect, useState } from 'react';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { staffApi } from '../../../services/staffApi';
import {
  LoadingBlock,
  PageHeader,
  SectionEmpty,
  formatCurrency,
  formatDateTime,
} from '../shared/staffShared';
import '../../../styles/payroll-dashboard.css';

const readData = (response) => response?.data || {};

export default function PayslipsPage() {
  const [items, setItems] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState('');
  const [detailError, setDetailError] = useState('');

  const loadPayslips = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await staffApi.getMyPayslips();
      const records = readData(response).items;
      const payslips = Array.isArray(records) ? records : [];
      setItems(payslips);
      setSelectedId((current) => (
        payslips.some((item) => item.id === current) ? current : payslips[0]?.id || null
      ));
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'Payslips could not be loaded.'));
      setItems([]);
      setSelectedId(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadPayslips(); }, [loadPayslips]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      setDetailError('');
      return;
    }
    let active = true;
    setDetailLoading(true);
    setDetailError('');
    staffApi.getMyPayslip(selectedId)
      .then((response) => {
        if (active) setDetail(readData(response));
      })
      .catch((requestError) => {
        if (active) {
          setDetail(null);
          setDetailError(apiErrorMessage(requestError, 'This payslip could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setDetailLoading(false);
      });
    return () => { active = false; };
  }, [selectedId]);

  const downloadPdf = async () => {
    if (!selectedId || downloading) return;
    setDownloading(true);
    try {
      const blob = await staffApi.downloadMyPayslip(selectedId);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `payslip_${detail?.year}_${String(detail?.month || '').padStart(2, '0')}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (requestError) {
      setDetailError(apiErrorMessage(requestError, 'Payslip PDF could not be downloaded.'));
    } finally {
      setDownloading(false);
    }
  };

  const earnings = Array.isArray(detail?.earnings) ? detail.earnings : [];
  const deductions = Array.isArray(detail?.deductions) ? detail.deductions : [];
  const attendance = detail?.attendance_summary || {};

  return (
    <div className="staff-page payroll-page">
      <PageHeader
        eyebrow="Staff · Money"
        title="Payslips"
        description="Review your earnings, deductions, attendance summary, and downloadable payroll statement."
        action={(
          <button type="button" className="manager-inline-action" onClick={() => void loadPayslips()}>
            Refresh
          </button>
        )}
      />

      {loading ? <LoadingBlock label="Loading your payslips" /> : null}
      {!loading && error ? <div className="manager-inline-state" role="alert">{error}</div> : null}
      {!loading && !error && !items.length ? (
        <section className="manager-panel">
          <SectionEmpty
            title="No payslips available"
            description="When a payroll run is created for your outlet, your own payslip will appear here."
          />
        </section>
      ) : null}

      {!loading && items.length ? (
        <div className="staff-payroll-layout">
          <section className="manager-panel staff-payroll-list" aria-label="Payslip history">
            <div className="payroll-section-heading">
              <div>
                <h2>Salary history</h2>
                <p>Select a period to view the full breakdown.</p>
              </div>
            </div>
            <div className="staff-payroll-periods">
              {items.map((item) => (
                <button
                  type="button"
                  key={item.id}
                  className={`staff-payroll-period${selectedId === item.id ? ' is-selected' : ''}`}
                  onClick={() => setSelectedId(item.id)}
                  aria-pressed={selectedId === item.id}
                >
                  <span className="staff-payroll-period-heading">
                    <strong>{item.label || `${item.month}/${item.year}`}</strong>
                    <span className="payroll-status">{item.status || 'Draft'}</span>
                  </span>
                  <span className="staff-payroll-period-net">{formatCurrency(item.net_pay)}</span>
                  <span className="staff-payroll-period-meta">
                    Gross {formatCurrency(item.total_gross)} · Deductions {formatCurrency(item.total_deductions)}
                  </span>
                </button>
              ))}
            </div>
          </section>

          <section className="staff-payroll-detail" aria-live="polite">
            {detailLoading ? <LoadingBlock label="Loading payslip details" /> : null}
            {!detailLoading && detailError ? <div className="manager-inline-state" role="alert">{detailError}</div> : null}
            {!detailLoading && detail && !detailError ? (
              <>
                <div className="manager-panel staff-payroll-detail-header">
                  <div>
                    <p className="payroll-eyebrow">Payslip · {detail.status || 'Draft'}</p>
                    <h2>{detail.label || `${detail.month}/${detail.year}`}</h2>
                    <p>Generated {formatDateTime(detail.generated_at)}</p>
                  </div>
                  <button type="button" className="payroll-primary-button" onClick={() => void downloadPdf()} disabled={downloading}>
                    {downloading ? 'Preparing PDF…' : 'Download PDF'}
                  </button>
                </div>

                <section className="payroll-overview-grid" aria-label="Salary overview">
                  <article className="payroll-metric-card"><span>Gross earnings</span><strong>{formatCurrency(detail.total_gross)}</strong></article>
                  <article className="payroll-metric-card"><span>Total deductions</span><strong>{formatCurrency(detail.total_deductions)}</strong></article>
                  <article className="payroll-metric-card payroll-metric-highlight"><span>Net pay</span><strong>{formatCurrency(detail.net_pay)}</strong></article>
                  <article className="payroll-metric-card"><span>Employer cost (CTC)</span><strong>{formatCurrency(detail.total_ctc)}</strong></article>
                </section>

                <div className="payroll-detail-grid">
                  <section className="manager-panel">
                    <div className="payroll-section-heading"><div><h3>Earnings</h3><p>Items included in gross pay.</p></div></div>
                    {earnings.length ? (
                      <dl className="payroll-breakdown-list">
                        {earnings.map((item, index) => (
                          <div key={`${item.type}-${index}`}>
                            <dt>{String(item.type || 'earning').replace(/_/g, ' ')}</dt>
                            <dd>{formatCurrency(item.amount)}</dd>
                          </div>
                        ))}
                      </dl>
                    ) : <p className="payroll-empty-note">No earning details were returned.</p>}
                  </section>

                  <section className="manager-panel">
                    <div className="payroll-section-heading"><div><h3>Deductions</h3><p>Configured statutory and other deductions.</p></div></div>
                    {deductions.length ? (
                      <dl className="payroll-breakdown-list">
                        {deductions.map((item, index) => (
                          <div key={`${item.type}-${index}`}>
                            <dt>{String(item.type || 'deduction').replace(/_/g, ' ')}</dt>
                            <dd>{formatCurrency(item.amount)}</dd>
                          </div>
                        ))}
                      </dl>
                    ) : <p className="payroll-empty-note">No deduction details were returned.</p>}
                  </section>
                </div>

                <section className="manager-panel">
                  <div className="payroll-section-heading"><div><h3>Attendance summary</h3><p>Approved attendance records used for payroll calculations.</p></div></div>
                  <div className="payroll-attendance-grid">
                    <div><span>Days worked</span><strong>{attendance.days_worked ?? '—'}</strong></div>
                    <div><span>Hours worked</span><strong>{attendance.hours_worked ?? '—'}</strong></div>
                    <div><span>Overtime hours</span><strong>{attendance.overtime_hours ?? '—'}</strong></div>
                  </div>
                </section>
              </>
            ) : null}
          </section>
        </div>
      ) : null}
    </div>
  );
}
