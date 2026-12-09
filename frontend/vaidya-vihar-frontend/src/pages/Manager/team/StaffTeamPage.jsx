import { useCallback, useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import { Link, useOutletContext } from 'react-router-dom';
import EmptyState from '../../../components/SuperCEO/common/EmptyState';
import KpiCard from '../../../components/SuperCEO/common/KpiCard';
import {
  AuditTrailIcon,
  BriefingIcon,
  PortfolioIcon,
  PulseIcon,
} from '../../../components/SuperCEO/icons';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { staffApi, staffRoleLabel } from '../../../services/staffApi';
import '../../../styles/staff.css';
import {
  Avatar,
  LoadingBlock,
  PageHeader,
  RolePill,
  StatusPill,
  formatCount,
  formatDate,
  readCollection,
  readNumber,
  readRecord,
} from '../../Staff/shared/staffShared';

const WIZARD_STEPS = [
  { id: 'identity', title: 'Identity', hint: 'Names, role, code, and photo' },
  { id: 'personal', title: 'Personal Details', hint: 'Demographics and contact details' },
  { id: 'documents', title: 'Identity Documents', hint: 'Optional government IDs' },
  { id: 'employment', title: 'Bank & Employment', hint: 'Joining, salary, and shift setup' },
  { id: 'qualifications', title: 'Qualifications & Experience', hint: 'Education, skills, and history' },
  { id: 'credentials', title: 'Login Credentials', hint: 'Username and password' },
  { id: 'review', title: 'Review & Confirm', hint: 'Final verification before save' },
];

const createEmptyDraft = (outletCode = 'OUTLET') => ({
  first_name: '',
  last_name: '',
  phone: '+91 ',
  email: '',
  employee_code: `${outletCode}-EMP-${String(Math.floor(Math.random() * 900) + 100)}`,
  staff_role: 'waiter',
  photo_file: null,
  photo_preview: '',
  date_of_birth: '',
  gender: '',
  blood_group: '',
  marital_status: '',
  current_address: '',
  permanent_address: '',
  emergency_contact_name: '',
  emergency_contact_phone: '',
  emergency_contact_relation: '',
  aadhaar_number: '',
  pan_number: '',
  voter_id: '',
  driving_license: '',
  document_file: null,
  bank_account_name: '',
  bank_account_number: '',
  ifsc_code: '',
  bank_name: '',
  branch_name: '',
  upi_id: '',
  joining_date: '',
  employment_type: 'full_time',
  salary_type: 'monthly',
  salary_amount: '',
  pf_enabled: false,
  esi_enabled: false,
  tds_enabled: false,
  shift_preference: '',
  weekly_off_day: '',
  qualifications: [{ degree: '', institution: '', year: '' }],
  certifications: [{ name: '', issuer: '', year: '' }],
  years_of_experience: '',
  previous_employer: '',
  skill_input: '',
  skills: [],
  username: '',
  password: '',
  confirm_password: '',
  force_password_change: true,
});

const roleOptions = [
  'chef',
  'sous_chef',
  'kitchen_helper',
  'cashier',
  'waiter',
  'cleaner',
  'delivery_rider',
  'store_keeper',
  'shift_supervisor',
];

const employmentOptions = ['full_time', 'part_time', 'contract', 'intern', 'probation', 'trainee'];
const salaryOptions = ['monthly', 'daily', 'hourly'];
const genderOptions = ['male', 'female', 'other', 'prefer_not_to_say'];
const maritalOptions = ['single', 'married', 'separated', 'widowed'];
const bloodOptions = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];
const weeklyOffOptions = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

const aadhaarRegex = /^\d{4}\s?\d{4}\s?\d{4}$/;
const panRegex = /^[A-Z]{5}\d{4}[A-Z]$/;
const phoneRegex = /^(?:\+[1-9]\d{7,14}|(?:\+?91)?[6-9]\d{9})$/;
const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const ifscRegex = /^[A-Z]{4}0[A-Z0-9]{6}$/;
const PASSWORD_SYMBOLS = new Set([
  '!', '@', '#', '$', '%', '^', '&', '*', '(', ')', ',', '.', '?',
  '"', ':', '{', '}', '|', '<', '>', '_', '-', '+', '=', '[', ']',
  '\\', '/', '~', '`', ';', "'",
]);

const passwordStrength = (value) => {
  if (!value) return { label: 'Not set', score: 0.08 };
  const score = [
    value.length >= 12,
    /[A-Z]/.test(value),
    /[a-z]/.test(value),
    /\d/.test(value),
    [...value].some((character) => PASSWORD_SYMBOLS.has(character)),
  ].filter(Boolean).length;
  return {
    label: score <= 2 ? 'Needs work' : score === 3 ? 'Fair' : score === 4 ? 'Strong' : 'Very strong',
    score: Math.max(.08, score / 5),
  };
};

const meetsPasswordPolicy = (value) => (
  value.length >= 12
  && /[A-Z]/.test(value)
  && /[a-z]/.test(value)
  && /\d/.test(value)
  && [...value].some((character) => PASSWORD_SYMBOLS.has(character))
);

const secureRandomIndex = (length) => {
  const randomValues = new Uint32Array(1);
  window.crypto.getRandomValues(randomValues);
  return randomValues[0] % length;
};

const randomPassword = () => {
  const groups = [
    'ABCDEFGHJKLMNPQRSTUVWXYZ',
    'abcdefghijkmnopqrstuvwxyz',
    '23456789',
    '!@#$%^&*()-_=+',
  ];
  const alphabet = groups.join('');
  const password = groups.map((group) => group[secureRandomIndex(group.length)]);
  while (password.length < 20) {
    password.push(alphabet[secureRandomIndex(alphabet.length)]);
  }
  for (let index = password.length - 1; index > 0; index -= 1) {
    const swapIndex = secureRandomIndex(index + 1);
    [password[index], password[swapIndex]] = [password[swapIndex], password[index]];
  }
  return password.join('');
};

const suggestedStaffUsername = (draft) => (
  [draft.first_name, draft.last_name, draft.employee_code]
    .filter(Boolean)
    .join('_')
    .toLowerCase()
    .replace(/[^a-z0-9_]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 30) || 'staff_user'
);

const maskedAadhaarPreview = (value) => {
  const digits = String(value || '').replace(/\D/g, '');
  if (!digits) return '•••• •••• ••••';
  const visible = digits.slice(-4);
  return `•••• •••• ${visible.padStart(4, '•')}`;
};

function FieldLabel({ children, required = false }) {
  return (
    <span>
      {children}
      {required
        ? <span className="staff-required-indicator" aria-label="required"> *</span>
        : <span className="staff-optional-indicator"> (Optional)</span>}
    </span>
  );
}

function FieldError({ id, message }) {
  return message ? <small id={id} className="field-error" role="alert">{message}</small> : null;
}

const mapDraftFromStaff = (staff, outletCode) => {
  const draft = createEmptyDraft(outletCode);
  const qualificationRows = Array.isArray(staff.qualifications) && staff.qualifications.length
    ? staff.qualifications.map((item) => ({ degree: item.degree || item.title || '', institution: item.institution || '', year: item.year || '' }))
    : draft.qualifications;
  const certificationRows = Array.isArray(staff.certifications) && staff.certifications.length
    ? staff.certifications.map((item) => ({ name: item.name || item.title || '', issuer: item.issuer || '', year: item.year || '' }))
    : draft.certifications;

  return {
    ...draft,
    ...staff,
    phone: staff.phone || staff.mobile || draft.phone,
    employee_code: staff.employee_code || staff.staff_id || draft.employee_code,
    staff_role: staff.staff_role || staff.role || draft.staff_role,
    joining_date: staff.joining_date || staff.date_of_joining || '',
    qualifications: qualificationRows,
    certifications: certificationRows,
    skills: Array.isArray(staff.skills)
      ? staff.skills
      : typeof staff.skills === 'string'
        ? staff.skills.split(',').map((item) => item.trim()).filter(Boolean)
        : [],
    username: staff.username || staff.phone || staff.mobile || '',
    password: '',
    confirm_password: '',
  };
};

export default function StaffTeamPage() {
  const workspace = useOutletContext();
  const outletCode = workspace.outlet?.code || 'OUTLET';
  const [filters, setFilters] = useState({ search: '', role: '', status: '', shift: '' });
  const [state, setState] = useState({ loading: true, stats: null, items: [], error: '' });
  const [wizardOpen, setWizardOpen] = useState(false);
  const [wizardMode, setWizardMode] = useState('create');
  const [editingStaff, setEditingStaff] = useState(null);
  const [credentials, setCredentials] = useState(null);

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: '' }));
    const params = {};
    if (filters.search.trim()) params.search = filters.search.trim();
    if (filters.role) params.role = filters.role;
    if (filters.status) params.status = filters.status;
    if (filters.shift) params.shift = filters.shift;

    const [statsResult, listResult] = await Promise.allSettled([
      staffApi.getStats(),
      staffApi.list(params),
    ]);

    setState({
      loading: false,
      stats: statsResult.status === 'fulfilled' ? statsResult.value.data : null,
      items: listResult.status === 'fulfilled' ? readCollection(listResult.value.data, ['staff', 'items', 'results']) : [],
      error: listResult.status === 'rejected' ? apiErrorMessage(listResult.reason, 'Staff records could not be loaded.') : '',
    });
  }, [filters]);

  useEffect(() => { void load(); }, [load]);

  const staffMetrics = useMemo(() => {
    const activeCount = state.items.filter((item) => item.is_active !== false && String(item.status || '').toLowerCase() !== 'inactive').length;
    const onShiftCount = state.items.filter((item) => String(item.shift_status || item.on_shift || '').toLowerCase().includes('shift') || item.on_shift === true).length;
    return {
      total: readNumber(state.stats, ['total_staff', 'staff_count', 'total'], state.items.length) ?? state.items.length,
      activeToday: readNumber(state.stats, ['active_today', 'active_staff_today', 'active_staff'], activeCount) ?? activeCount,
      onShift: readNumber(state.stats, ['on_shift_now', 'staff_on_shift', 'on_shift'], onShiftCount) ?? onShiftCount,
      pendingRequests: readNumber(state.stats, ['pending_requests', 'requests_pending'], 0) ?? 0,
    };
  }, [state.items, state.stats]);

  const openCreate = () => {
    setWizardMode('create');
    setEditingStaff(null);
    setWizardOpen(true);
  };

  const openEdit = async (staff) => {
    setWizardMode('edit');
    setWizardOpen(true);
    setEditingStaff(null);
    try {
      const response = await staffApi.get(staff.id || staff.staff_profile_id || staff.user_id);
      setEditingStaff(readRecord(response.data, ['staff', 'member', 'employee']));
    } catch (error) {
      setWizardOpen(false);
      toast.error(apiErrorMessage(error, 'Unable to load this staff record for editing.'));
    }
  };

  const handleResetPassword = async (staff) => {
    if (!window.confirm(`Reset the password for ${staff.full_name || staff.first_name || 'this staff member'}?`)) return;
    try {
      const response = await staffApi.resetPassword(staff.id || staff.staff_profile_id || staff.user_id);
      const payload = response.data || {};
      const details = payload.credentials || payload.data?.credentials || payload;
      setCredentials({
        title: 'Save staff credentials now',
        username: details.username || staff.username || staff.phone || '',
        password: details.password || '',
        loginUrl: details.login_url || `${window.location.origin}/login`,
      });
      toast.success('Password reset complete.');
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Unable to reset this password.'));
    }
  };

  const handleDeactivate = async (staff) => {
    const active = staff.is_active !== false && String(staff.status || '').toLowerCase() !== 'inactive';
    const action = active ? 'deactivate' : 'restore';
    if (!window.confirm(`${action === 'deactivate' ? 'Deactivate' : 'Restore'} ${staff.full_name || staff.first_name || 'this staff member'}?`)) return;
    try {
      if (action === 'deactivate') {
        await staffApi.deactivate(staff.id || staff.staff_profile_id || staff.user_id, 'Manager action from Staff & Team page');
      } else {
        await staffApi.restore(staff.id || staff.staff_profile_id || staff.user_id);
      }
      toast.success(active ? 'Staff account deactivated.' : 'Staff account restored.');
      await load();
    } catch (error) {
      toast.error(apiErrorMessage(error, `Unable to ${action} this staff account.`));
    }
  };

  return (
    <div className="staff-team-page">
      <PageHeader
        eyebrow="Manager · Team"
        title="Staff & Team"
        description="Manage outlet staff records, monitor live staffing coverage, and onboard new team members without leaving the manager workspace."
        action={<button type="button" className="exec-button exec-button-primary" onClick={openCreate}>+ Add Staff</button>}
      />

      <section className="manager-kpi-grid" aria-label="Staff team KPIs">
        <KpiCard label="Total Staff" value={formatCount(staffMetrics.total)} tone="gold" icon={PortfolioIcon} source="Team registry" />
        <KpiCard label="Active Today" value={formatCount(staffMetrics.activeToday)} tone="teal" icon={PulseIcon} source="Attendance summary" />
        <KpiCard label="On Shift Now" value={formatCount(staffMetrics.onShift)} tone="violet" icon={BriefingIcon} source="Shift coverage" />
        <KpiCard label="Pending Requests" value={formatCount(staffMetrics.pendingRequests)} tone="sunset" icon={AuditTrailIcon} source="Self-service queue" />
      </section>

      <section className="manager-panel">
        <div className="manager-section-heading">
          <div>
            <h2>Filter the team directory</h2>
            <p>Search by name, phone, or code, then narrow the view by role, status, or shift.</p>
          </div>
          <button type="button" className="manager-inline-action" onClick={() => void load()}>Refresh</button>
        </div>
        <div className="staff-team-toolbar">
          <label className="staff-team-search">
            <span className="exec-eyebrow">Search</span>
            <input value={filters.search} onChange={(event) => setFilters((current) => ({ ...current, search: event.target.value }))} placeholder="Search name, phone, or employee code" />
          </label>
          <label className="staff-form-field">
            <span>Role</span>
            <select value={filters.role} onChange={(event) => setFilters((current) => ({ ...current, role: event.target.value }))}>
              <option value="">All roles</option>
              {roleOptions.map((role) => <option key={role} value={role}>{staffRoleLabel(role)}</option>)}
            </select>
          </label>
          <label className="staff-form-field">
            <span>Status</span>
            <select value={filters.status} onChange={(event) => setFilters((current) => ({ ...current, status: event.target.value }))}>
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </label>
          <label className="staff-form-field">
            <span>Shift</span>
            <input value={filters.shift} onChange={(event) => setFilters((current) => ({ ...current, shift: event.target.value }))} placeholder="Morning, evening…" />
          </label>
        </div>
      </section>

      {state.loading ? <LoadingBlock label="Loading staff directory" /> : null}
      {!state.loading && state.error ? <div className="manager-inline-state" role="alert"><strong>Staff directory unavailable.</strong><span>{state.error}</span></div> : null}
      {!state.loading && !state.error && !state.items.length ? (
        <section className="manager-panel staff-empty-panel">
          <EmptyState title="No staff added yet" description="Create the first staff record for this outlet to begin tracking roles, attendance, and self-service access." />
        </section>
      ) : null}
      {!state.loading && !state.error && state.items.length ? (
        <section className="staff-card-grid">
          {state.items.map((staff) => {
            const staffId = staff.id || staff.staff_profile_id || staff.user_id;
            const active = staff.is_active !== false && String(staff.status || '').toLowerCase() !== 'inactive';
            const displayName = staff.full_name || [staff.first_name, staff.last_name].filter(Boolean).join(' ') || staff.username || 'Staff';
            return (
              <article className="staff-team-card" key={staffId}>
                <div className="staff-card-header">
                  <div className="staff-card-identity">
                    <Avatar name={displayName} photoUrl={staff.photo_url || staff.profile_photo_url} />
                    <div className="staff-card-name">
                      <strong>{displayName}</strong>
                      <span className="staff-card-code">{staff.employee_code || staff.staff_id || 'Code pending'}</span>
                    </div>
                  </div>
                  <RolePill role={staff.staff_role || staff.role || 'staff'} />
                </div>

                <div className="staff-card-facts">
                  <div><span>Phone</span><strong>{staff.phone || staff.mobile || '—'}</strong></div>
                  <div><span>Email</span><strong>{staff.email || '—'}</strong></div>
                  <div><span>Joining date</span><strong>{formatDate(staff.joining_date || staff.date_of_joining || staff.joined_at)}</strong></div>
                  <div><span>Status</span><StatusPill active={active} label={active ? 'Active' : 'Inactive'} /></div>
                </div>

                <div className="staff-card-footer">
                  <div className="staff-card-actions">
                    <Link to={`/manager/team/staff/${staffId}`}>View</Link>
                    <button type="button" onClick={() => void openEdit(staff)}>Edit</button>
                    <Link to={`/manager/team/staff/${staffId}`}>Manage</Link>
                  </div>
                  <details className="staff-action-menu">
                    <summary>More</summary>
                    <div>
                      <button type="button" onClick={() => void handleResetPassword(staff)}>Reset password</button>
                      <button type="button" onClick={() => void handleDeactivate(staff)}>{active ? 'Deactivate' : 'Restore'}</button>
                    </div>
                  </details>
                </div>
              </article>
            );
          })}
        </section>
      ) : null}

      {wizardOpen ? (
        <StaffWizardModal
          mode={wizardMode}
          outletCode={outletCode}
          initialStaff={editingStaff}
          onClose={() => {
            setWizardOpen(false);
            setEditingStaff(null);
          }}
          onSaved={async ({ response, draft }) => {
            setWizardOpen(false);
            setEditingStaff(null);
            const savedStaff = readRecord(response.data, ['staff', 'member', 'employee']);
            const credentialsPayload = response.data?.credentials || response.data?.data?.credentials;
            if (wizardMode === 'create') {
              setCredentials({
                title: 'Save staff credentials now',
                username: credentialsPayload?.username || draft.username,
                password: credentialsPayload?.password || draft.password,
                loginUrl: credentialsPayload?.login_url || `${window.location.origin}/login`,
              });
            } else if (draft.photo_file && savedStaff.id) {
              await staffApi.uploadPhoto(savedStaff.id, draft.photo_file);
            }
            await load();
          }}
        />
      ) : null}

      {credentials ? <CredentialsModal credentials={credentials} onClose={() => setCredentials(null)} /> : null}
    </div>
  );
}

function StaffWizardModal({ mode, outletCode, initialStaff, onClose, onSaved }) {
  const [step, setStep] = useState(0);
  const [saving, setSaving] = useState(false);
  const [draft, setDraft] = useState(() => initialStaff ? mapDraftFromStaff(initialStaff, outletCode) : createEmptyDraft(outletCode));
  const [errors, setErrors] = useState({});

  useEffect(() => {
    setDraft(initialStaff ? mapDraftFromStaff(initialStaff, outletCode) : createEmptyDraft(outletCode));
  }, [initialStaff, outletCode]);

  useEffect(() => {
    if (step === 5 && !initialStaff && !draft.username) {
      setDraft((current) => ({
        ...current,
        username: current.username || suggestedStaffUsername(current),
      }));
    }
  }, [step, draft.username, initialStaff]);

  const strength = passwordStrength(draft.password);

  const updateDraft = (field, value) => {
    setDraft((current) => ({ ...current, [field]: value }));
    setErrors((current) => current[field] ? { ...current, [field]: '' } : current);
  };

  const fieldAttributes = (field) => ({
    'aria-invalid': Boolean(errors[field]),
    'aria-describedby': errors[field] ? `staff-${field}-error` : undefined,
  });

  const fieldError = (field) => (
    <FieldError id={`staff-${field}-error`} message={errors[field]} />
  );

  const addSkill = () => {
    const next = draft.skill_input.trim();
    if (!next || draft.skills.includes(next)) return;
    setDraft((current) => ({ ...current, skills: [...current.skills, next], skill_input: '' }));
  };

  const validateStep = (stepToValidate = step) => {
    const nextErrors = {};
    const normalizedPhone = draft.phone.replace(/[\s()-]/g, '');

    if (stepToValidate === 0) {
      if (!draft.first_name.trim()) nextErrors.first_name = 'First name is required.';
      if (!draft.last_name.trim()) nextErrors.last_name = 'Last name is required.';
      if (!draft.phone.trim() || normalizedPhone === '+91') {
        nextErrors.phone = 'Phone is required.';
      } else if (!phoneRegex.test(normalizedPhone)) {
        nextErrors.phone = 'Enter a valid phone number.';
      }
      if (draft.email.trim() && !emailRegex.test(draft.email.trim())) {
        nextErrors.email = 'Enter a valid email address.';
      }
      if (draft.employee_code.trim().length < 2 || draft.employee_code.trim().length > 40) {
        nextErrors.employee_code = 'Employee code must be 2–40 characters.';
      }
      if (!draft.staff_role) nextErrors.staff_role = 'Staff role is required.';
    }

    if (stepToValidate === 1 && draft.emergency_contact_phone.trim()
      && !phoneRegex.test(draft.emergency_contact_phone.replace(/[\s()-]/g, ''))) {
      nextErrors.emergency_contact_phone = 'Enter a valid phone number.';
    }

    if (stepToValidate === 2) {
      if (draft.aadhaar_number && !aadhaarRegex.test(draft.aadhaar_number.replace(/\s+/g, ' '))) {
        nextErrors.aadhaar_number = 'Aadhaar format should be 12 digits.';
      }
      if (draft.pan_number && !panRegex.test(draft.pan_number.toUpperCase())) {
        nextErrors.pan_number = 'PAN format should look like ABCDE1234F.';
      }
    }

    if (stepToValidate === 3) {
      if (draft.ifsc_code.trim() && !ifscRegex.test(draft.ifsc_code.trim().toUpperCase())) {
        nextErrors.ifsc_code = 'Enter a valid 11-character IFSC code.';
      }
      if (draft.upi_id.trim() && !/^[A-Za-z0-9._-]{2,256}@[A-Za-z][A-Za-z0-9]{1,64}$/.test(draft.upi_id.trim())) {
        nextErrors.upi_id = 'Enter a valid UPI ID.';
      }
      if (draft.salary_amount && (!Number.isFinite(Number(draft.salary_amount)) || Number(draft.salary_amount) < 0)) {
        nextErrors.salary_amount = 'Salary must be zero or a positive amount.';
      }
    }

    if (stepToValidate === 4 && draft.years_of_experience
      && (!Number.isFinite(Number(draft.years_of_experience)) || Number(draft.years_of_experience) < 0)) {
      nextErrors.years_of_experience = 'Experience must be zero or a positive number.';
    }

    if (stepToValidate === 5) {
      if (draft.username.trim() && !/^[A-Za-z0-9_]{4,30}$/.test(draft.username.trim())) {
        nextErrors.username = 'Username must be 4–30 letters, numbers, or underscores.';
      }
      if (draft.password && !meetsPasswordPolicy(draft.password)) {
        nextErrors.password = 'Use at least 12 characters with uppercase, lowercase, a number, and a symbol.';
      }
      if (draft.password !== draft.confirm_password) {
        nextErrors.confirm_password = 'Password confirmation does not match.';
      }
      if (!draft.password && draft.confirm_password) {
        nextErrors.confirm_password = 'Remove the confirmation or enter a password.';
      }
    }

    setErrors((current) => ({
      ...Object.fromEntries(Object.keys(current).map((field) => [field, ''])),
      ...nextErrors,
    }));
    return Object.keys(nextErrors).length === 0;
  };

  const next = () => {
    if (!validateStep(step)) return;
    setStep((current) => Math.min(WIZARD_STEPS.length - 1, current + 1));
  };

  const previous = () => setStep((current) => Math.max(0, current - 1));

  const updateRepeatRow = (field, index, key, value) => {
    setDraft((current) => ({
      ...current,
      [field]: current[field].map((item, itemIndex) => (itemIndex === index ? { ...item, [key]: value } : item)),
    }));
  };

  const addRepeatRow = (field, template) => {
    setDraft((current) => ({ ...current, [field]: [...current[field], template] }));
  };

  const removeRepeatRow = (field, index) => {
    setDraft((current) => ({ ...current, [field]: current[field].filter((_, itemIndex) => itemIndex !== index) }));
  };

  const submit = async () => {
    for (let stepToValidate = 0; stepToValidate < WIZARD_STEPS.length - 1; stepToValidate += 1) {
      if (!validateStep(stepToValidate)) {
        setStep(stepToValidate);
        return;
      }
    }
    setSaving(true);
    try {
      const salaryAmount = draft.salary_amount ? Number(draft.salary_amount) : null;
      const optionalValue = (value) => (mode === 'create' ? value ?? null : value ?? undefined);
      const payload = {
        first_name: draft.first_name.trim(),
        last_name: draft.last_name.trim(),
        phone: draft.phone.replace(/[\s()-]/g, ''),
        email: optionalValue(draft.email.trim() || null),
        employee_code: draft.employee_code.trim(),
        staff_role: draft.staff_role,
        date_of_birth: optionalValue(draft.date_of_birth || null),
        gender: optionalValue(draft.gender || null),
        blood_group: optionalValue(draft.blood_group || null),
        marital_status: optionalValue(draft.marital_status || null),
        current_address: optionalValue(draft.current_address.trim() || null),
        permanent_address: optionalValue(draft.permanent_address.trim() || null),
        emergency_contact_name: optionalValue(draft.emergency_contact_name.trim() || null),
        emergency_contact_phone: optionalValue(draft.emergency_contact_phone.replace(/[\s()-]/g, '') || null),
        emergency_contact_relation: optionalValue(draft.emergency_contact_relation.trim() || null),
        aadhaar_number: optionalValue(draft.aadhaar_number.replace(/\s+/g, '') || null),
        pan_number: optionalValue(draft.pan_number.toUpperCase() || null),
        voter_id: optionalValue(draft.voter_id.trim() || null),
        driving_license: optionalValue(draft.driving_license.trim() || null),
        bank_account_name: optionalValue(draft.bank_account_name.trim() || null),
        bank_account_number: optionalValue(draft.bank_account_number.trim() || null),
        ifsc_code: optionalValue(draft.ifsc_code.trim() || null),
        bank_name: optionalValue(draft.bank_name.trim() || null),
        branch_name: optionalValue(draft.branch_name.trim() || null),
        upi_id: optionalValue(draft.upi_id.trim() || null),
        joining_date: optionalValue(draft.joining_date || null),
        employment_type: optionalValue(draft.employment_type || null),
        salary_type: optionalValue(draft.salary_type || null),
        monthly_salary: optionalValue(draft.salary_type === 'monthly' ? salaryAmount : null),
        daily_wage: optionalValue(draft.salary_type === 'daily' ? salaryAmount : null),
        hourly_rate: optionalValue(draft.salary_type === 'hourly' ? salaryAmount : null),
        pf_applicable: draft.pf_enabled,
        esi_applicable: draft.esi_enabled,
        tds_applicable: draft.tds_enabled,
        shift_preference: optionalValue(draft.shift_preference.trim() || null),
        weekly_off_day: optionalValue(draft.weekly_off_day || null),
        qualifications: draft.qualifications.filter((item) => item.degree || item.institution || item.year),
        certifications: draft.certifications.filter((item) => item.name || item.issuer || item.year),
        experience_years: optionalValue(draft.years_of_experience ? Number(draft.years_of_experience) : null),
        previous_employer: optionalValue(draft.previous_employer.trim() || null),
        skills: draft.skills,
        username: optionalValue(draft.username.trim() || null),
        password: optionalValue(draft.password || null),
      };
      const response = mode === 'edit' && initialStaff?.id
        ? await staffApi.update(initialStaff.id, payload)
        : await staffApi.create(payload);
      const saved = readRecord(response.data, ['staff', 'member', 'employee']);
      if (draft.photo_file && saved.id) {
        await staffApi.uploadPhoto(saved.id, draft.photo_file);
      }
      toast.success(mode === 'edit' ? 'Staff record updated.' : 'Staff record created.');
      onSaved({ response, draft });
    } catch (error) {
      toast.error(apiErrorMessage(error, mode === 'edit' ? 'Unable to update this staff record.' : 'Unable to create this staff record.'));
    } finally {
      setSaving(false);
    }
  };

  const reviewCards = [
    {
      title: 'Identity',
      items: [
        ['Name', `${draft.first_name} ${draft.last_name}`.trim() || '—'],
        ['Phone', draft.phone || '—'],
        ['Email', draft.email || '—'],
        ['Employee code', draft.employee_code || '—'],
        ['Role', staffRoleLabel(draft.staff_role)],
      ],
    },
    {
      title: 'Employment',
      items: [
        ['Joining date', draft.joining_date || '—'],
        ['Employment type', draft.employment_type || '—'],
        ['Salary', draft.salary_amount ? `₹${draft.salary_amount}` : '—'],
        ['Shift preference', draft.shift_preference || '—'],
        ['Weekly off', draft.weekly_off_day || '—'],
      ],
    },
    {
      title: 'Login',
      items: [
        ['Username', draft.username || '—'],
        ['Password', draft.password ? 'Ready to issue' : 'Server-generated or not changed'],
        ['Force password change', 'Enabled'],
      ],
    },
    {
      title: 'Qualifications',
      items: [
        ['Experience', draft.years_of_experience || '—'],
        ['Previous employer', draft.previous_employer || '—'],
        ['Skills', draft.skills.join(', ') || '—'],
      ],
    },
  ];

  return (
    <div className="staff-modal-backdrop" role="presentation" onClick={onClose}>
      <section className="staff-modal" role="dialog" aria-modal="true" aria-labelledby="staff-wizard-title" onClick={(event) => event.stopPropagation()}>
        <header className="staff-modal-header">
          <div>
            <h2 id="staff-wizard-title">{mode === 'edit' ? 'Edit staff record' : 'Create a staff record'}</h2>
            <p>{mode === 'edit' ? 'Update the existing staff record through the guided workflow.' : 'Guide onboarding through identity, compliance, payroll, and login setup before the account goes live.'}</p>
          </div>
          <button type="button" className="exec-button exec-button-secondary" onClick={onClose}>Close</button>
        </header>

        <div className="staff-wizard-layout">
          <aside className="staff-wizard-steps" aria-label="Staff creation steps">
            {WIZARD_STEPS.map((item, index) => (
              <div key={item.id} className={`staff-wizard-step${step === index ? ' is-active' : ''}${step > index ? ' is-complete' : ''}`} aria-current={step === index ? 'step' : undefined}>
                <span>{step > index ? '✓' : String(index + 1).padStart(2, '0')}</span>
                <div>
                  <strong>{item.title}</strong>
                  <small>{item.hint}</small>
                </div>
              </div>
            ))}
          </aside>

          <div className="staff-wizard-panel">
            <header>
              <h3>{WIZARD_STEPS[step].title}</h3>
              <p>{WIZARD_STEPS[step].hint}</p>
            </header>

            {step === 0 ? (
              <div className="staff-form-grid">
                <label className="staff-form-field">
                  <FieldLabel required>First name</FieldLabel>
                  <input {...fieldAttributes('first_name')} value={draft.first_name} onChange={(event) => updateDraft('first_name', event.target.value)} />
                  {fieldError('first_name')}
                </label>
                <label className="staff-form-field">
                  <FieldLabel required>Last name</FieldLabel>
                  <input {...fieldAttributes('last_name')} value={draft.last_name} onChange={(event) => updateDraft('last_name', event.target.value)} />
                  {fieldError('last_name')}
                </label>
                <label className="staff-form-field">
                  <FieldLabel required>Phone</FieldLabel>
                  <input {...fieldAttributes('phone')} value={draft.phone} onChange={(event) => updateDraft('phone', event.target.value)} placeholder="+91 9876543210" />
                  {fieldError('phone')}
                </label>
                <label className="staff-form-field">
                  <FieldLabel>Email</FieldLabel>
                  <input {...fieldAttributes('email')} type="email" value={draft.email} onChange={(event) => updateDraft('email', event.target.value)} />
                  {fieldError('email')}
                </label>
                <label className="staff-form-field">
                  <FieldLabel required>Employee code</FieldLabel>
                  <input {...fieldAttributes('employee_code')} value={draft.employee_code} onChange={(event) => updateDraft('employee_code', event.target.value)} />
                  {fieldError('employee_code')}
                  <small>Suggested from outlet code; uniqueness is enforced server-side.</small>
                </label>
                <label className="staff-form-field">
                  <FieldLabel required>Staff role</FieldLabel>
                  <select {...fieldAttributes('staff_role')} value={draft.staff_role} onChange={(event) => updateDraft('staff_role', event.target.value)}>
                    {roleOptions.map((role) => <option key={role} value={role}>{staffRoleLabel(role)}</option>)}
                  </select>
                  {fieldError('staff_role')}
                </label>
                <label className="staff-form-field is-wide">
                  <FieldLabel>Profile photo</FieldLabel>
                  <div className="staff-upload-dropzone">
                    {draft.photo_preview ? <img src={draft.photo_preview} alt="Preview" /> : <Avatar name={`${draft.first_name} ${draft.last_name}`} photoUrl="" className="manager-avatar large" />}
                    <p>Choose a PNG, JPG, or WebP portrait.</p>
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      onChange={(event) => {
                        const file = event.target.files?.[0] || null;
                        updateDraft('photo_file', file);
                        updateDraft('photo_preview', file ? URL.createObjectURL(file) : '');
                      }}
                    />
                  </div>
                </label>
              </div>
            ) : null}

            {step === 1 ? (
              <div className="staff-form-grid">
                <label className="staff-form-field"><FieldLabel>Date of birth</FieldLabel><input type="date" value={draft.date_of_birth} onChange={(event) => updateDraft('date_of_birth', event.target.value)} /></label>
                <label className="staff-form-field"><FieldLabel>Gender</FieldLabel><select value={draft.gender} onChange={(event) => updateDraft('gender', event.target.value)}><option value="">Select gender</option>{genderOptions.map((item) => <option key={item} value={item}>{staffRoleLabel(item)}</option>)}</select></label>
                <label className="staff-form-field"><FieldLabel>Blood group</FieldLabel><select value={draft.blood_group} onChange={(event) => updateDraft('blood_group', event.target.value)}><option value="">Select blood group</option>{bloodOptions.map((item) => <option key={item} value={item}>{item}</option>)}</select></label>
                <label className="staff-form-field"><FieldLabel>Marital status</FieldLabel><select value={draft.marital_status} onChange={(event) => updateDraft('marital_status', event.target.value)}><option value="">Select status</option>{maritalOptions.map((item) => <option key={item} value={item}>{staffRoleLabel(item)}</option>)}</select></label>
                <label className="staff-form-field is-wide"><FieldLabel>Current address</FieldLabel><textarea value={draft.current_address} onChange={(event) => updateDraft('current_address', event.target.value)} /></label>
                <label className="staff-form-field is-wide"><FieldLabel>Permanent address</FieldLabel><textarea value={draft.permanent_address} onChange={(event) => updateDraft('permanent_address', event.target.value)} /></label>
                <label className="staff-form-field"><FieldLabel>Emergency contact name</FieldLabel><input value={draft.emergency_contact_name} onChange={(event) => updateDraft('emergency_contact_name', event.target.value)} /></label>
                <label className="staff-form-field"><FieldLabel>Emergency contact phone</FieldLabel><input {...fieldAttributes('emergency_contact_phone')} value={draft.emergency_contact_phone} onChange={(event) => updateDraft('emergency_contact_phone', event.target.value)} />{fieldError('emergency_contact_phone')}</label>
                <label className="staff-form-field is-wide"><FieldLabel>Relation</FieldLabel><input value={draft.emergency_contact_relation} onChange={(event) => updateDraft('emergency_contact_relation', event.target.value)} /></label>
              </div>
            ) : null}

            {step === 2 ? (
              <div className="staff-form-grid">
                <label className="staff-form-field">
                  <FieldLabel>Aadhaar</FieldLabel>
                  <input {...fieldAttributes('aadhaar_number')} value={draft.aadhaar_number} onChange={(event) => updateDraft('aadhaar_number', event.target.value.replace(/[^\d\s]/g, '').slice(0, 14))} placeholder="1234 5678 9012" />
                  {fieldError('aadhaar_number')}
                  <small>Preview: {maskedAadhaarPreview(draft.aadhaar_number)}</small>
                </label>
                <label className="staff-form-field">
                  <FieldLabel>PAN</FieldLabel>
                  <input {...fieldAttributes('pan_number')} value={draft.pan_number} onChange={(event) => updateDraft('pan_number', event.target.value.toUpperCase())} placeholder="ABCDE1234F" />
                  {fieldError('pan_number')}
                </label>
                <label className="staff-form-field"><FieldLabel>Voter ID</FieldLabel><input value={draft.voter_id} onChange={(event) => updateDraft('voter_id', event.target.value)} /></label>
                <label className="staff-form-field"><FieldLabel>Driving licence</FieldLabel><input value={draft.driving_license} onChange={(event) => updateDraft('driving_license', event.target.value)} /></label>
                <label className="staff-form-field is-wide">
                  <FieldLabel>Supporting document upload</FieldLabel>
                  <input type="file" accept="image/png,image/jpeg,image/webp,application/pdf" onChange={(event) => updateDraft('document_file', event.target.files?.[0] || null)} />
                  <small>{draft.document_file ? draft.document_file.name : 'Upload image or PDF if available.'}</small>
                </label>
              </div>
            ) : null}

            {step === 3 ? (
              <div className="staff-form-grid">
                <label className="staff-form-field"><FieldLabel>Bank account name</FieldLabel><input value={draft.bank_account_name} onChange={(event) => updateDraft('bank_account_name', event.target.value)} /></label>
                <label className="staff-form-field"><FieldLabel>Bank account number</FieldLabel><input value={draft.bank_account_number} onChange={(event) => updateDraft('bank_account_number', event.target.value)} /></label>
                <label className="staff-form-field"><FieldLabel>IFSC</FieldLabel><input {...fieldAttributes('ifsc_code')} value={draft.ifsc_code} onChange={(event) => updateDraft('ifsc_code', event.target.value.toUpperCase())} />{fieldError('ifsc_code')}</label>
                <label className="staff-form-field"><FieldLabel>Bank name</FieldLabel><input value={draft.bank_name} onChange={(event) => updateDraft('bank_name', event.target.value)} /></label>
                <label className="staff-form-field"><FieldLabel>Branch</FieldLabel><input value={draft.branch_name} onChange={(event) => updateDraft('branch_name', event.target.value)} /></label>
                <label className="staff-form-field"><FieldLabel>UPI ID</FieldLabel><input {...fieldAttributes('upi_id')} value={draft.upi_id} onChange={(event) => updateDraft('upi_id', event.target.value)} />{fieldError('upi_id')}</label>
                <label className="staff-form-field"><FieldLabel>Joining date</FieldLabel><input type="date" value={draft.joining_date} onChange={(event) => updateDraft('joining_date', event.target.value)} /></label>
                <label className="staff-form-field"><FieldLabel>Employment type</FieldLabel><select value={draft.employment_type} onChange={(event) => updateDraft('employment_type', event.target.value)}>{employmentOptions.map((item) => <option key={item} value={item}>{staffRoleLabel(item)}</option>)}</select></label>
                <label className="staff-form-field"><FieldLabel>Salary type</FieldLabel><select value={draft.salary_type} onChange={(event) => updateDraft('salary_type', event.target.value)}>{salaryOptions.map((item) => <option key={item} value={item}>{staffRoleLabel(item)}</option>)}</select></label>
                <label className="staff-form-field"><FieldLabel>Salary amount</FieldLabel><input {...fieldAttributes('salary_amount')} type="number" min="0" step="0.01" value={draft.salary_amount} onChange={(event) => updateDraft('salary_amount', event.target.value)} />{fieldError('salary_amount')}</label>
                <label className="staff-form-field"><FieldLabel>Shift preference</FieldLabel><input value={draft.shift_preference} onChange={(event) => updateDraft('shift_preference', event.target.value)} placeholder="Morning, mid, closing…" /></label>
                <label className="staff-form-field"><FieldLabel>Weekly off day</FieldLabel><select value={draft.weekly_off_day} onChange={(event) => updateDraft('weekly_off_day', event.target.value)}><option value="">Select day</option>{weeklyOffOptions.map((item) => <option key={item} value={item}>{item}</option>)}</select></label>
                <div className="staff-form-field is-wide">
                  <FieldLabel>PF / ESI / TDS</FieldLabel>
                  <div className="staff-toggle-row">
                    <label className="staff-skill-chip"><input type="checkbox" checked={draft.pf_enabled} onChange={(event) => updateDraft('pf_enabled', event.target.checked)} /> PF</label>
                    <label className="staff-skill-chip"><input type="checkbox" checked={draft.esi_enabled} onChange={(event) => updateDraft('esi_enabled', event.target.checked)} /> ESI</label>
                    <label className="staff-skill-chip"><input type="checkbox" checked={draft.tds_enabled} onChange={(event) => updateDraft('tds_enabled', event.target.checked)} /> TDS</label>
                  </div>
                </div>
              </div>
            ) : null}

            {step === 4 ? (
              <div className="staff-repeat-list">
                <section className="staff-repeat-card">
                  <header>
                    <strong>Qualifications</strong>
                    <button type="button" className="staff-inline-button" onClick={() => addRepeatRow('qualifications', { degree: '', institution: '', year: '' })}>Add qualification</button>
                  </header>
                  {draft.qualifications.map((item, index) => (
                    <div className="staff-form-grid" key={`qualification-row-${index}`}>
                      <label className="staff-form-field"><FieldLabel>Degree</FieldLabel><input value={item.degree} onChange={(event) => updateRepeatRow('qualifications', index, 'degree', event.target.value)} /></label>
                      <label className="staff-form-field"><FieldLabel>Institution</FieldLabel><input value={item.institution} onChange={(event) => updateRepeatRow('qualifications', index, 'institution', event.target.value)} /></label>
                      <label className="staff-form-field"><FieldLabel>Year</FieldLabel><input value={item.year} onChange={(event) => updateRepeatRow('qualifications', index, 'year', event.target.value)} /></label>
                      <button type="button" className="staff-inline-button" onClick={() => removeRepeatRow('qualifications', index)} disabled={draft.qualifications.length === 1}>Remove</button>
                    </div>
                  ))}
                </section>

                <section className="staff-repeat-card">
                  <header>
                    <strong>Certifications</strong>
                    <button type="button" className="staff-inline-button" onClick={() => addRepeatRow('certifications', { name: '', issuer: '', year: '' })}>Add certification</button>
                  </header>
                  {draft.certifications.map((item, index) => (
                    <div className="staff-form-grid" key={`certification-row-${index}`}>
                      <label className="staff-form-field"><FieldLabel>Name</FieldLabel><input value={item.name} onChange={(event) => updateRepeatRow('certifications', index, 'name', event.target.value)} /></label>
                      <label className="staff-form-field"><FieldLabel>Issuer</FieldLabel><input value={item.issuer} onChange={(event) => updateRepeatRow('certifications', index, 'issuer', event.target.value)} /></label>
                      <label className="staff-form-field"><FieldLabel>Year</FieldLabel><input value={item.year} onChange={(event) => updateRepeatRow('certifications', index, 'year', event.target.value)} /></label>
                      <button type="button" className="staff-inline-button" onClick={() => removeRepeatRow('certifications', index)} disabled={draft.certifications.length === 1}>Remove</button>
                    </div>
                  ))}
                </section>

                <div className="staff-form-grid">
                  <label className="staff-form-field"><FieldLabel>Years of experience</FieldLabel><input {...fieldAttributes('years_of_experience')} type="number" min="0" step="0.1" value={draft.years_of_experience} onChange={(event) => updateDraft('years_of_experience', event.target.value)} />{fieldError('years_of_experience')}</label>
                  <label className="staff-form-field"><FieldLabel>Previous employer</FieldLabel><input value={draft.previous_employer} onChange={(event) => updateDraft('previous_employer', event.target.value)} /></label>
                  <label className="staff-form-field is-wide">
                    <FieldLabel>Skills</FieldLabel>
                    <div className="staff-inline-actions">
                      <input value={draft.skill_input} onChange={(event) => updateDraft('skill_input', event.target.value)} placeholder="Add a skill and press Add" />
                      <button type="button" className="staff-inline-button" onClick={addSkill}>Add</button>
                    </div>
                    <div className="staff-chip-row">
                      {draft.skills.map((skill) => (
                        <span className="staff-skill-chip" key={skill}>{skill}<button type="button" onClick={() => updateDraft('skills', draft.skills.filter((item) => item !== skill))}>×</button></span>
                      ))}
                    </div>
                  </label>
                </div>
              </div>
            ) : null}

            {step === 5 ? (
              <div className="staff-form-grid">
                <label className="staff-form-field"><FieldLabel>Username</FieldLabel><input {...fieldAttributes('username')} value={draft.username} onChange={(event) => updateDraft('username', event.target.value)} />{fieldError('username')}</label>
                <label className="staff-form-field">
                  <FieldLabel>Password</FieldLabel>
                  <div className="staff-inline-actions">
                    <input {...fieldAttributes('password')} type="password" value={draft.password} onChange={(event) => updateDraft('password', event.target.value)} />
                    <button type="button" className="staff-inline-button" onClick={() => { const generated = randomPassword(); updateDraft('password', generated); updateDraft('confirm_password', generated); }}>Auto-generate</button>
                  </div>
                  {fieldError('password')}
                </label>
                <label className="staff-form-field"><FieldLabel>Confirm password</FieldLabel><input {...fieldAttributes('confirm_password')} type="password" value={draft.confirm_password} onChange={(event) => updateDraft('confirm_password', event.target.value)} />{fieldError('confirm_password')}</label>
                <label className="staff-form-field">
                  <span>Force password change</span>
                  <input type="text" value="Enabled on first login" disabled readOnly />
                </label>
                <div className="staff-form-field is-wide staff-password-meter">
                  <span>Password strength</span>
                  <div className="staff-password-meter-bar" style={{ '--password-strength': `${Math.round(strength.score * 100)}%` }}><i aria-hidden="true" /></div>
                  <small>
                    {draft.password
                      ? `${strength.label}. Staff can sign in with this password.`
                      : 'Leave blank to have the server generate a secure password.'}
                  </small>
                </div>
              </div>
            ) : null}

            {step === 6 ? (
              <div className="staff-repeat-list">
                <div className="staff-warning-banner">Staff will be able to log in immediately with these credentials.</div>
                <div className="staff-review-grid">
                  {reviewCards.map((card) => (
                    <section className="staff-review-card" key={card.title}>
                      <h4>{card.title}</h4>
                      <dl>
                        {card.items.map(([label, value]) => (
                          <div key={label}>
                            <dt>{label}</dt>
                            <dd>{value || '—'}</dd>
                          </div>
                        ))}
                      </dl>
                    </section>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        </div>

        <footer className="staff-modal-footer">
          <span>Step {step + 1} of {WIZARD_STEPS.length}</span>
          <div className="staff-inline-actions">
            <button type="button" className="exec-button exec-button-secondary" onClick={previous} disabled={step === 0 || saving}>Back</button>
            {step < WIZARD_STEPS.length - 1 ? (
              <button type="button" className="exec-button exec-button-primary" onClick={next} disabled={saving}>Continue</button>
            ) : (
              <button type="button" className="exec-button exec-button-primary" onClick={() => void submit()} disabled={saving}>{saving ? 'Saving…' : mode === 'edit' ? 'Save Staff' : 'Create Staff'}</button>
            )}
          </div>
        </footer>
      </section>
    </div>
  );
}

function CredentialsModal({ credentials, onClose }) {
  const copy = async (text, label) => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success(`${label} copied.`);
    } catch {
      toast.error('Clipboard access is unavailable. Copy the credentials manually.');
    }
  };

  const download = () => {
    const content = `Login URL: ${credentials.loginUrl}\nUsername: ${credentials.username}\nPassword: ${credentials.password}\n\nSave these credentials. Password will not be shown again.`;
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = 'staff-credentials.txt';
    anchor.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="staff-modal-backdrop" role="presentation" onClick={onClose}>
      <section className="staff-modal staff-modal-compact" role="dialog" aria-modal="true" aria-labelledby="staff-credentials-title" onClick={(event) => event.stopPropagation()}>
        <header className="staff-modal-header">
          <div>
            <h3 id="staff-credentials-title">{credentials.title}</h3>
            <p>Save these credentials. Password will not be shown again.</p>
          </div>
          <button type="button" className="exec-button exec-button-secondary" onClick={onClose}>Close</button>
        </header>
        <div className="staff-wizard-panel" style={{ padding: '0 24px 24px' }}>
          <div className="staff-warning-banner">Save these credentials. Password will not be shown again.</div>
          <div className="staff-credentials-grid">
            <div className="staff-credentials-card"><span>Login URL</span><code>{credentials.loginUrl}</code></div>
            <div className="staff-credentials-card"><span>Username</span><code>{credentials.username}</code></div>
            <div className="staff-credentials-card"><span>Password</span><code>{credentials.password || 'Password returned without a visible one-time value.'}</code></div>
          </div>
          <div className="staff-copy-actions">
            <button type="button" className="exec-button exec-button-secondary" onClick={() => void copy(credentials.username, 'Username')}>Copy username</button>
            <button type="button" className="exec-button exec-button-secondary" onClick={() => void copy(credentials.password, 'Password')}>Copy password</button>
            <button type="button" className="exec-button exec-button-secondary" onClick={() => void copy(`Login URL: ${credentials.loginUrl}\nUsername: ${credentials.username}\nPassword: ${credentials.password}`, 'Credentials')}>Copy all</button>
            <button type="button" className="exec-button exec-button-secondary" onClick={download}>Download as text</button>
          </div>
        </div>
        <footer className="staff-modal-footer">
          <span>PDF and SMS delivery remain out of scope for this phase.</span>
          <button type="button" className="exec-button exec-button-primary" onClick={onClose}>Done</button>
        </footer>
      </section>
    </div>
  );
}
