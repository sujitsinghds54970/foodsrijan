import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'react-hot-toast';
import EmptyState from '../../../components/SuperCEO/common/EmptyState';
import LoginCredentialsPanel from '../../../components/auth/LoginCredentialsPanel';
import LoadingSkeleton from '../../../components/SuperCEO/common/LoadingSkeleton';
import {
  BriefingIcon,
  EmpireIcon,
  IconBadge,
  LedgerIcon,
  OrbitIcon,
  PortfolioIcon,
  PulseIcon,
} from '../../../components/SuperCEO/icons';
import { apiErrorMessage, companyManagementApi } from '../../../services/companyManagementApi';
import '../../../styles/company-management.css';

const TABS = [
  { key: 'overview', label: 'Overview' },
  { key: 'details', label: 'Details' },
  { key: 'ceo', label: 'CEO & Team' },
  { key: 'financials', label: 'Financials' },
  { key: 'digital', label: 'Digital Reach' },
  { key: 'audit', label: 'Audit Log' },
];

const DETAIL_GROUPS = [
  {
    title: 'Basic Identity',
    fields: [
      ['Name', 'name'],
      ['Slug', 'slug'],
      ['Tagline', 'tagline'],
      ['Description', 'description'],
      ['Founded', 'founded_date'],
      ['Onboarding', 'onboarding_status'],
      ['Lifecycle status', 'status'],
      ['Logo URL', 'logo_url'],
    ],
  },
  {
    title: 'Legal & Financial',
    fields: [
      ['Legal name', 'legal_name'],
      ['Registration number', 'registration_number'],
      ['GSTIN', 'gstin'],
      ['PAN', 'pan_number'],
      ['FSSAI license', 'fssai_license'],
      ['CIN', 'cin_number'],
      ['Annual revenue range', 'annual_revenue_range'],
      ['Funding stage', 'funding_stage'],
    ],
  },
  {
    title: 'Location & Regions',
    fields: [
      ['Registered address', 'registered_address'],
      ['Corporate address', 'corporate_address'],
      ['Headquarters city', 'headquarters_city'],
      ['State / region', 'headquarters_state'],
      ['Country', 'headquarters_country'],
      ['Postal code', 'headquarters_pincode'],
      ['Operating regions', 'operating_regions'],
    ],
  },
  {
    title: 'Business Classification',
    fields: [
      ['Business domain', 'business_domain'],
      ['Business sub-domains', 'sub_domains'],
      ['Target market', 'target_market'],
      ['Estimated employees', 'employee_count_estimate'],
      ['Declared branches', 'number_of_branches'],
      ['Business description', 'business_description'],
    ],
  },
  {
    title: 'Bank Details',
    fields: [
      ['Account name', 'bank_account_name'],
      ['Account number', 'bank_account_number'],
      ['IFSC code', 'ifsc_code'],
      ['Bank name', 'bank_name'],
    ],
  },
];

const DIGITAL_LINKS = [
  ['Website', 'website_url', OrbitIcon],
  ['LinkedIn', 'linkedin_url', BriefingIcon],
  ['Instagram', 'instagram_url', PulseIcon],
  ['Facebook', 'facebook_url', EmpireIcon],
  ['X / Twitter', 'twitter_url', PortfolioIcon],
  ['YouTube', 'youtube_url', PulseIcon],
  ['Mobile app', 'mobile_app_url', OrbitIcon],
];

const DIGITAL_SECTIONS = [
  ['dashboard', 'Executive Dashboard'],
  ['accounts', 'Digital Accounts & Assets'],
  ['properties', 'Website & Digital Properties'],
  ['team', 'Digital Team & Ownership'],
  ['campaigns', 'Campaigns & Advertising'],
  ['content', 'Content Studio & Calendar'],
  ['analytics', 'Analytics & Performance'],
  ['budget', 'Budget, Investment & ROI'],
  ['reviews', 'Reviews & Reputation'],
  ['seo', 'SEO & Local Discovery'],
  ['competitors', 'Competitor & Market Intelligence'],
  ['strategy', 'Growth Strategy & Roadmap'],
  ['approvals', 'Approvals, Security & Audit'],
];

const DIGITAL_WORKFLOW_FIELDS = {
  properties: [
    { key: 'name', label: 'Property name', required: true },
    { key: 'type', label: 'Property type', required: true },
    { key: 'url', label: 'URL', type: 'url' },
    { key: 'status', label: 'Status', type: 'select', options: ['planned', 'active', 'paused', 'retired'] },
    { key: 'owner', label: 'Owner' },
  ],
  budget: [
    { key: 'campaign', label: 'Campaign / channel', required: true },
    { key: 'period', label: 'Budget period', required: true },
    { key: 'allocated_amount', label: 'Allocated amount', type: 'number', required: true },
    { key: 'spent_amount', label: 'Spent amount', type: 'number' },
    { key: 'revenue_amount', label: 'Attributable revenue', type: 'number' },
    { key: 'currency', label: 'Currency', type: 'select', options: ['INR', 'USD', 'EUR', 'GBP'], required: true },
  ],
  seo: [
    { key: 'keyword', label: 'Search keyword', required: true },
    { key: 'page_url', label: 'Page URL', type: 'url' },
    { key: 'search_volume', label: 'Search volume', type: 'number' },
    { key: 'rank', label: 'Current rank', type: 'number' },
    { key: 'impressions', label: 'Impressions', type: 'number' },
    { key: 'clicks', label: 'Clicks', type: 'number' },
    { key: 'notes', label: 'Notes', type: 'textarea' },
  ],
  competitors: [
    { key: 'name', label: 'Competitor name', required: true },
    { key: 'website', label: 'Website', type: 'url' },
    { key: 'observed_on', label: 'Observed on', type: 'date' },
    { key: 'strengths', label: 'Observed strengths', type: 'textarea' },
    { key: 'opportunities', label: 'Opportunities', type: 'textarea' },
  ],
  strategy: [
    { key: 'title', label: 'Initiative', required: true },
    { key: 'objective', label: 'Objective', required: true, type: 'textarea' },
    { key: 'owner', label: 'Owner' },
    { key: 'start_date', label: 'Start date', type: 'date' },
    { key: 'due_date', label: 'Target date', type: 'date' },
    { key: 'status', label: 'Status', type: 'select', options: ['planned', 'in_progress', 'blocked', 'complete'] },
    { key: 'success_measure', label: 'Success measure' },
  ],
};

const AUDIT_ACTIONS = [
  'company.created',
  'company.updated',
  'company.digital_reach.updated',
  'company.deleted',
  'company.restored',
  'ceo.assigned',
  'ceo.updated',
  'ceo.password_reset',
  'ceo.removed',
];

const emptyCeoForm = {
  first_name: '',
  last_name: '',
  email: '',
  phone: '',
  username: '',
  password: '',
  password_confirm: '',
};

const emptyCEOProfile = { first_name: '', last_name: '', email: '', phone: '' };
const emptyLoginTest = { username: '', password: '' };

const formatDateTime = (value) => {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString();
};

const displayValue = (value) => {
  if (Array.isArray(value)) return value.length ? value.join(', ') : 'Not provided';
  if (value === null || value === undefined || value === '') return 'Not provided';
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  return String(value);
};

const isHttpUrl = (value) => {
  try {
    return ['http:', 'https:'].includes(new URL(value).protocol);
  } catch {
    return false;
  }
};

function SectionHeader({ eyebrow, title, action }) {
  return (
    <div className="panel-header">
      <div><p className="eyebrow">{eyebrow}</p><h3>{title}</h3></div>
      {action}
    </div>
  );
}

function FactGrid({ company, fields }) {
  return (
    <dl className="company-facts">
      {fields.map(([label, key]) => (
        <div key={key}>
          <dt>{label}</dt>
          <dd>{displayValue(company[key])}</dd>
        </div>
      ))}
    </dl>
  );
}

function CredentialsPanel({ credentials, onClose }) {
  const copyPassword = async () => {
    try {
      await navigator.clipboard.writeText(credentials.password);
      toast.success('Temporary password copied');
    } catch {
      toast.error('Clipboard access is unavailable. Select and copy the password manually.');
    }
  };

  return (
    <div className="company-credentials" role="status">
      <div>
        <strong>Temporary credentials — save them now</strong>
        <p>The password is shown only in this response and will not be available again.</p>
      </div>
      <dl>
        <div><dt>Username</dt><dd>{credentials.username}</dd></div>
        <div><dt>Login</dt><dd>{credentials.login_url}</dd></div>
        <div><dt>Password</dt><dd><code>{credentials.password}</code></dd></div>
      </dl>
      <div className="company-edit-actions">
        <button type="button" className="ghost-button" onClick={copyPassword}>Copy password</button>
        <button type="button" className="primary-button" onClick={onClose}>I’ve saved these credentials</button>
      </div>
    </div>
  );
}

function AuditList({ events, showChanges = false }) {
  if (!events.length) {
    return <EmptyState title="No audit events" description="Company changes and executive actions will be recorded here." />;
  }
  return (
    <ol className="company-audit-list">
      {events.map((event) => (
        <li key={event.id}>
          <span className="company-audit-marker" aria-hidden="true" />
          <div>
            <strong>{event.action.replace(/\./g, ' ')}</strong>
            <small>Actor #{event.actor_id ?? '—'} · {formatDateTime(event.created_at)}</small>
            {showChanges && Object.keys(event.changes || {}).length > 0 && (
              <pre className="company-audit-changes">{JSON.stringify(event.changes, null, 2)}</pre>
            )}
          </div>
          <span className="company-audit-resource">Record #{event.resource_id ?? '—'}</span>
        </li>
      ))}
    </ol>
  );
}

export default function CompanyDetailPage() {
  const { companyId, companyTab } = useParams();
  const navigate = useNavigate();
  const id = Number(companyId);
  const requestedTab = companyTab || 'overview';
  const activeTab = TABS.some(({ key }) => key === requestedTab) ? requestedTab : 'overview';
  const [company, setCompany] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [audit, setAudit] = useState([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [auditPage, setAuditPage] = useState(1);
  const [auditAction, setAuditAction] = useState('');
  const [loading, setLoading] = useState(true);
  const [auditLoading, setAuditLoading] = useState(true);
  const [error, setError] = useState('');
  const [auxiliaryError, setAuxiliaryError] = useState('');
  const [addingCEO, setAddingCEO] = useState(false);
  const [editingCEO, setEditingCEO] = useState(false);
  const [testingLogin, setTestingLogin] = useState(false);
  const [loginTest, setLoginTest] = useState(emptyLoginTest);
  const [ceoProfile, setCeoProfile] = useState(emptyCEOProfile);
  const [ceoForm, setCeoForm] = useState(emptyCeoForm);
  const [ceoSaving, setCeoSaving] = useState(false);
  const [credentials, setCredentials] = useState(null);
  const [digitalReach, setDigitalReach] = useState({ accounts: [], properties: [], team: [], campaigns: [], content: [], analytics: [], budget: [], reviews: [], seo: [], competitors: [], strategy: [], approvals: [] });
  const [digitalSection, setDigitalSection] = useState('dashboard');
  const [digitalLoading, setDigitalLoading] = useState(false);
  const [digitalSaving, setDigitalSaving] = useState(false);
  const [digitalScopeOptions, setDigitalScopeOptions] = useState({ brands: [], branches: [] });
  const [accountDraft, setAccountDraft] = useState({ category: 'Social', platform: '', name: '', url: '', status: 'not_connected', brand: '', owner: '' });
  const [editingAccountId, setEditingAccountId] = useState(null);
  const [digitalRecords, setDigitalRecords] = useState({});
  const [recordDraft, setRecordDraft] = useState('{}');
  const [editingNormalizedId, setEditingNormalizedId] = useState(null);
  const [digitalSearch, setDigitalSearch] = useState('');
  const [digitalSort, setDigitalSort] = useState('newest');
  const [operationalDraft, setOperationalDraft] = useState({});
  const [editingOperationalIndex, setEditingOperationalIndex] = useState(null);
  const ceo = company?.ceo;
  const auditPageCount = Math.max(1, Math.ceil(auditTotal / 20));

  const filterAndSortDigitalRecords = (records) => {
    const needle = digitalSearch.trim().toLowerCase();
    const filtered = (Array.isArray(records) ? records : []).filter((record) => (
      !needle
      || JSON.stringify(record).toLowerCase().includes(needle)
    ));
    return filtered.slice().sort((left, right) => {
      if (digitalSort === 'name') {
        const leftName = String(left.name || left.title || left.keyword || left.campaign || '').toLowerCase();
        const rightName = String(right.name || right.title || right.keyword || right.campaign || '').toLowerCase();
        return leftName.localeCompare(rightName);
      }
      const leftId = Number(left.id) || 0;
      const rightId = Number(right.id) || 0;
      return digitalSort === 'oldest' ? leftId - rightId : rightId - leftId;
    });
  };

  useEffect(() => {
    if (!Number.isInteger(id) || id < 1) return;
    if (!companyTab || companyTab !== activeTab) {
      navigate(`/super-ceo/business/companies/${id}/${activeTab}`, { replace: true });
    }
  }, [activeTab, companyTab, id, navigate]);

  const loadCompany = useCallback(async () => {
    if (!Number.isInteger(id) || id < 1) {
      setError('The company identifier is invalid.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setError('');
    try {
      const [companyResult, metricsResult] = await Promise.allSettled([
        companyManagementApi.get(id),
        companyManagementApi.metrics(id),
      ]);
      if (companyResult.status === 'rejected') throw companyResult.reason;
      setCompany(companyResult.value.data.company);
      setMetrics(metricsResult.status === 'fulfilled' ? metricsResult.value.data.metrics : null);
      setAuxiliaryError(metricsResult.status === 'rejected' ? 'Company metrics are unavailable.' : '');
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'Unable to load this company.'));
    } finally {
      setLoading(false);
    }
  }, [id]);

  const loadAudit = useCallback(async () => {
    if (!Number.isInteger(id) || id < 1) return;
    setAuditLoading(true);
    try {
      const response = await companyManagementApi.audit(id, {
        page: auditPage,
        page_size: 20,
        action: auditAction || undefined,
      });
      setAudit(response.data.events);
      setAuditTotal(response.data.total);
    } catch (requestError) {
      setAuxiliaryError(apiErrorMessage(requestError, 'The audit history is unavailable.'));
      setAudit([]);
      setAuditTotal(0);
    } finally {
      setAuditLoading(false);
    }
  }, [auditAction, auditPage, id]);

  useEffect(() => { void loadCompany(); }, [loadCompany]);
  useEffect(() => { void loadAudit(); }, [loadAudit]);
  useEffect(() => {
    if (activeTab !== 'digital' || !Number.isInteger(id) || id < 1) return;
    let cancelled = false;
    setDigitalLoading(true);
    const operationalSections = ['properties', 'budget', 'seo', 'competitors', 'strategy'];
    const normalizedSections = ['team', 'campaigns', 'content', 'metrics', 'reviews', 'websites', 'approvals'];
    Promise.allSettled([
      companyManagementApi.digitalReach(id),
      companyManagementApi.digitalReachAccounts(id),
      companyManagementApi.digitalReachWorkflowScopes(id),
      ...normalizedSections.map((section) =>
        companyManagementApi.digitalReachSection(id, section),
      ),
      ...operationalSections.map((section) =>
        companyManagementApi.digitalReachWorkflowSection(id, section),
      ),
    ]).then((results) => {
      if (cancelled) return;
      const legacy = results[0].status === 'fulfilled' ? results[0].value.data.digital_reach || {} : {};
      const accounts = results[1].status === 'fulfilled' ? results[1].value.data.accounts || [] : [];
      const scopes = results[2];
      setDigitalScopeOptions(scopes.status === 'fulfilled'
        ? scopes.value.data
        : { brands: [], branches: [] });
      const records = {};
      normalizedSections.forEach((section, index) => {
        const result = results[index + 3];
        records[section] = result.status === 'fulfilled' ? (result.value.data[section] || []) : [];
      });
      const workflowRecords = {};
      operationalSections.forEach((section, index) => {
        const result = results[index + normalizedSections.length + 3];
        workflowRecords[section] = result.status === 'fulfilled' ? (result.value.data[section] || []) : [];
      });
      setDigitalReach({
        properties: [], team: [], campaigns: [], content: [], analytics: [],
        budget: [], reviews: [], seo: [], competitors: [], strategy: [], approvals: [],
        ...legacy,
        ...workflowRecords,
        accounts,
      });
      setDigitalRecords(records);
      if (results.some((result) => result.status === 'rejected')) {
        toast.error('Some Digital Reach sections could not be loaded. Refresh the page to retry.');
      }
    }).catch((requestError) => toast.error(apiErrorMessage(requestError, 'Unable to load Digital Reach data.')))
      .finally(() => { if (!cancelled) setDigitalLoading(false); });
    return () => { cancelled = true; };
  }, [activeTab, id]);

  const saveOperationalRecord = async (event) => {
    event.preventDefault();
    const fields = DIGITAL_WORKFLOW_FIELDS[digitalSection];
    if (!fields) return;
    const existing = Array.isArray(digitalReach[digitalSection]) ? digitalReach[digitalSection] : [];
    const current = editingOperationalIndex === null ? {} : (existing[editingOperationalIndex] || {});
    const record = {};
    for (const key of ['brand_id', 'branch_id']) {
      const rawValue = operationalDraft[key] ?? '';
      if (rawValue && (!Number.isInteger(Number(rawValue)) || Number(rawValue) < 1)) {
        toast.error(`${key === 'brand_id' ? 'Brand' : 'Branch'} must be selected from this Company.`);
        return;
      }
      if (rawValue) record[key] = Number(rawValue);
    }
    for (const field of fields) {
      const rawValue = operationalDraft[field.key] ?? '';
      if (field.required && !String(rawValue).trim()) {
        toast.error(`${field.label} is required.`);
        return;
      }
      if (field.type === 'number') {
        if (rawValue === '') {
          record[field.key] = null;
        } else {
          const value = Number(rawValue);
          if (!Number.isFinite(value) || value < 0) {
            toast.error(`${field.label} must be a non-negative number.`);
            return;
          }
          record[field.key] = String(rawValue).trim();
        }
      } else {
        const value = String(rawValue).trim();
        if (field.type === 'url' && value && !isHttpUrl(value)) {
          toast.error(`${field.label} must be an HTTP or HTTPS URL.`);
          return;
        }
        record[field.key] = value || null;
      }
    }

    setDigitalSaving(true);
    try {
      if (editingOperationalIndex === null) {
        await companyManagementApi.createDigitalReachWorkflowRecord(id, digitalSection, record);
      } else {
        if (!current.id) {
          toast.error('This record cannot be identified for editing. Refresh the section and try again.');
          return;
        }
        await companyManagementApi.updateDigitalReachWorkflowRecord(
          id,
          digitalSection,
          String(current.id),
          record,
        );
      }
      const response = await companyManagementApi.digitalReachWorkflowSection(id, digitalSection);
      const savedRecords = response.data[digitalSection] || [];
      setDigitalReach((currentReach) => ({ ...currentReach, [digitalSection]: savedRecords }));
      setOperationalDraft({});
      setEditingOperationalIndex(null);
      toast.success(`${DIGITAL_SECTIONS.find(([key]) => key === digitalSection)?.[1]} record saved`);
      await loadAudit();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to save this Digital Reach record.'));
    } finally {
      setDigitalSaving(false);
    }
  };

  const editOperationalRecord = (record, index) => {
    setOperationalDraft({ ...record });
    setEditingOperationalIndex(index);
  };

  const removeOperationalRecord = async (index) => {
    const existing = Array.isArray(digitalReach[digitalSection]) ? digitalReach[digitalSection] : [];
    if (!window.confirm('Delete this Digital Reach record?')) return;
    const record = existing[index];
    if (!record?.id) {
      toast.error('This record cannot be identified for deletion. Refresh the section and try again.');
      return;
    }
    setDigitalSaving(true);
    try {
      await companyManagementApi.deleteDigitalReachWorkflowRecord(id, digitalSection, String(record.id));
      const response = await companyManagementApi.digitalReachWorkflowSection(id, digitalSection);
      setDigitalReach((current) => ({ ...current, [digitalSection]: response.data[digitalSection] || [] }));
      setOperationalDraft({});
      setEditingOperationalIndex(null);
      toast.success('Digital Reach record deleted');
      await loadAudit();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to delete this Digital Reach record.'));
    } finally {
      setDigitalSaving(false);
    }
  };

  const addDigitalAccount = async (event) => {
    event.preventDefault();
    if (!accountDraft.platform.trim() || !accountDraft.name.trim()) {
      toast.error('Platform and account name are required.');
      return;
    }
    setDigitalSaving(true);
    try {
      const data = {
        category: accountDraft.category,
        platform: accountDraft.platform.trim(),
        name: accountDraft.name.trim(),
        official_url: accountDraft.url.trim() || null,
        status: accountDraft.status,
      };
      if (editingAccountId === null) {
        await companyManagementApi.createDigitalReachAccount(id, data);
      } else {
        await companyManagementApi.updateDigitalReachAccount(id, editingAccountId, data);
      }
      const response = await companyManagementApi.digitalReachAccounts(id);
      setDigitalReach((current) => ({ ...current, accounts: response.data.accounts || [] }));
      toast.success(editingAccountId === null ? 'Digital account registered' : 'Digital account updated');
      await loadAudit();
      setAccountDraft({ category: 'Social', platform: '', name: '', url: '', status: 'not_connected', brand: '', owner: '' });
      setEditingAccountId(null);
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to register this digital account.'));
    } finally {
      setDigitalSaving(false);
    }
  };

  const removeDigitalAccount = async (accountId) => {
    if (!window.confirm('Remove this digital account from the registry?')) return;
    setDigitalSaving(true);
    try {
      await companyManagementApi.deleteDigitalReachAccount(id, accountId);
      setDigitalReach((current) => ({ ...current, accounts: (current.accounts || []).filter((account) => account.id !== accountId) }));
      toast.success('Digital account removed');
      await loadAudit();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to remove this digital account.'));
    } finally {
      setDigitalSaving(false);
    }
  };

  const editDigitalAccount = (account) => {
    setEditingAccountId(Number(account.id));
    setAccountDraft({
      category: account.category || 'Social',
      platform: account.platform || '',
      name: account.name || '',
      url: account.official_url || account.url || '',
      status: account.status || 'not_connected',
      brand: '',
      owner: '',
    });
  };

  const addDigitalRecord = async (event) => {
    event.preventDefault();
    if (!['team', 'campaigns', 'content', 'metrics', 'reviews', 'websites', 'approvals'].includes(digitalSection)) return;
    let data;
    try {
      data = JSON.parse(recordDraft);
      if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('Record must be an object');
    } catch (requestError) {
      toast.error(requestError instanceof Error ? requestError.message : 'Enter valid JSON.');
      return;
    }
    setDigitalSaving(true);
    try {
      if (editingNormalizedId === null) {
        await companyManagementApi.createDigitalReachSection(id, digitalSection, data);
      } else {
        await companyManagementApi.updateDigitalReachSection(id, digitalSection, editingNormalizedId, data);
      }
      const response = await companyManagementApi.digitalReachSection(id, digitalSection);
      setDigitalRecords((current) => ({ ...current, [digitalSection]: response.data[digitalSection] || [] }));
      setRecordDraft('{}');
      setEditingNormalizedId(null);
      toast.success(`${DIGITAL_SECTIONS.find(([key]) => key === digitalSection)?.[1]} record saved`);
      await loadAudit();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to save this Digital Reach record.'));
    } finally {
      setDigitalSaving(false);
    }
  };

  const editDigitalRecord = (record) => {
    setEditingNormalizedId(Number(record.id));
    setRecordDraft(JSON.stringify(record, null, 2));
  };

  const deleteDigitalRecord = async (record) => {
    if (!window.confirm('Delete this normalized Digital Reach record?')) return;
    setDigitalSaving(true);
    try {
      await companyManagementApi.deleteDigitalReachSection(id, digitalSection, Number(record.id));
      const response = await companyManagementApi.digitalReachSection(id, digitalSection);
      setDigitalRecords((current) => ({ ...current, [digitalSection]: response.data[digitalSection] || [] }));
      setRecordDraft('{}');
      setEditingNormalizedId(null);
      toast.success('Digital Reach record deleted');
      await loadAudit();
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to delete this Digital Reach record.'));
    } finally {
      setDigitalSaving(false);
    }
  };

  const handleCeoSubmit = async (event) => {
    event.preventDefault();
    setCeoSaving(true);
    try {
      const response = await companyManagementApi.createCEO(id, ceoForm);
      if (response.data.credentials) setCredentials(response.data.credentials);
      setCeoForm(emptyCeoForm);
      setAddingCEO(false);
      toast.success('Company CEO assigned');
      await Promise.all([loadCompany(), loadAudit()]);
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to assign this CEO.'));
    } finally {
      setCeoSaving(false);
    }
  };

  const handleResetPassword = async () => {
    if (!window.confirm('Reset this CEO’s password? The temporary password will be shown once.')) return;
    try {
      const response = await companyManagementApi.resetCEOPassword(id);
      if (response.data.credentials) setCredentials(response.data.credentials);
      toast.success('CEO password reset');
      await Promise.all([loadCompany(), loadAudit()]);
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to reset the CEO password.'));
    }
  };

  const handleRemoveCEO = async () => {
    if (!window.confirm('Remove this CEO assignment? The account will lose this company assignment.')) return;
    try {
      await companyManagementApi.removeCEO(id);
      toast.success('CEO assignment removed');
      await Promise.all([loadCompany(), loadAudit()]);
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to remove the CEO assignment.'));
    }
  };

  const handleEditCEO = () => {
    setCeoProfile({
      first_name: ceo?.first_name || '',
      last_name: ceo?.last_name || '',
      email: ceo?.email || '',
      phone: ceo?.phone || '',
    });
    setEditingCEO(true);
  };

  const handleCEOProfileSubmit = async (event) => {
    event.preventDefault();
    try {
      await companyManagementApi.updateCEO(id, ceoProfile);
      setEditingCEO(false);
      toast.success('CEO profile updated');
      await Promise.all([loadCompany(), loadAudit()]);
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to update the CEO profile.'));
    }
  };

  const handleLoginTest = async (event) => {
    event.preventDefault();
    try {
      const response = await companyManagementApi.testCEOLogin(id, loginTest);
      response.data.valid ? toast.success('CEO credentials are valid') : toast.error('CEO credentials are not valid');
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Unable to test the CEO login.'));
    }
  };

  const socialLinks = useMemo(
    () => DIGITAL_LINKS.filter(([, key]) => company?.[key]),
    [company],
  );

  if (loading) return <section className="company-admin"><LoadingSkeleton /></section>;
  if (error || !company) {
    return (
      <section className="company-admin">
        <div className="company-inline-error" role="alert">
          <strong>Company details unavailable</strong><p>{error || 'Company not found.'}</p>
          <Link className="ghost-button compact" to="/super-ceo/business/companies">Back to companies</Link>
        </div>
      </section>
    );
  }

  const headquarters = [
    company.headquarters_city,
    company.headquarters_state,
    company.headquarters_country,
  ].filter(Boolean).join(', ') || 'Headquarters not provided';

  return (
    <section className="company-admin company-detail-page">
      <div className="company-detail-breadcrumb">
        <Link to="/super-ceo/business/companies">← Back to Companies</Link>
      </div>

      <header className="exec-hero company-admin-hero company-detail-hero">
        <div className="company-detail-title">
          {company.logo_url && isHttpUrl(company.logo_url)
            ? <img className="company-logo" src={company.logo_url} alt="" />
            : <span className="company-avatar company-avatar-large" aria-hidden="true">{company.name.slice(0, 1).toUpperCase()}</span>}
          <div>
            <p className="eyebrow">{company.business_domain || 'Company'} · {company.status} · {headquarters}</p>
            <h2>{company.name}</h2>
            <p className="page-subtitle">{company.tagline || company.legal_name || 'Company profile and executive controls.'}</p>
          </div>
        </div>
        <div className="company-detail-actions">
          <span className={`company-status status-${company.status}`}>{company.status}</span>
          <Link className="ghost-button" to={`/super-ceo/business/companies/${id}/edit`}>Edit</Link>
          <button type="button" className="ghost-button compact" aria-label="Refresh company data" onClick={() => { void loadCompany(); void loadAudit(); }}>↻</button>
        </div>
      </header>

      <nav className="company-tab-strip" aria-label="Company sections">
        {TABS.map((tab) => (
          <Link
            className={activeTab === tab.key ? 'active' : ''}
            aria-current={activeTab === tab.key ? 'page' : undefined}
            to={`/super-ceo/business/companies/${id}/${tab.key}`}
            key={tab.key}
          >
            {tab.label}
          </Link>
        ))}
      </nav>

      {auxiliaryError && <p className="company-inline-note" role="status">{auxiliaryError}</p>}

      {activeTab === 'overview' && (
        <div className="company-tab-content">
          <section className="company-stat-grid" aria-label="Company metrics">
            {[
              ['Active branches', metrics?.branches, OrbitIcon],
              ['Employees', metrics?.employees, PulseIcon],
              ['Customers', metrics?.customers, EmpireIcon],
              ['Recorded revenue', metrics?.revenue == null ? null : new Intl.NumberFormat(undefined, { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(metrics.revenue), LedgerIcon],
            ].map(([label, value, Icon]) => (
              <article className="company-stat-card" key={label}>
                <IconBadge tone="gold"><Icon size={18} /></IconBadge>
                <span>{label}</span>
                <strong>{value == null ? '—' : typeof value === 'number' ? value.toLocaleString() : value}</strong>
              </article>
            ))}
          </section>
          <div className="company-detail-grid">
            <section className="panel">
              <SectionHeader eyebrow="Company narrative" title="About the business" />
              <p className="company-bio">{company.description || company.business_description || 'No company biography has been provided yet.'}</p>
              <div className="company-digital-compact">
                {socialLinks.length ? socialLinks.map(([label, key, Icon]) => (
                  <a href={company[key]} target="_blank" rel="noreferrer" key={key}><Icon size={17} />{label}</a>
                )) : <span>No digital channels recorded</span>}
              </div>
            </section>
            <section className="panel company-audit-panel">
              <SectionHeader eyebrow="Governance" title="Recent activity" action={<Link className="ghost-button compact" to={`/super-ceo/business/companies/${id}/audit`}>View all</Link>} />
              {auditLoading ? <LoadingSkeleton /> : <AuditList events={audit.slice(0, 5)} />}
            </section>
          </div>
        </div>
      )}

      {activeTab === 'details' && (
        <div className="company-tab-content company-detail-sections">
          {DETAIL_GROUPS.map((group) => (
            <section className="panel" key={group.title}>
              <SectionHeader
                eyebrow="Company record"
                title={group.title}
                action={group.title === 'Basic Identity' ? <Link className="ghost-button compact" to={`/super-ceo/business/companies/${id}/edit`}>Edit in wizard</Link> : null}
              />
              <FactGrid company={company} fields={group.fields} />
            </section>
          ))}
        </div>
      )}

      {activeTab === 'ceo' && (
        <div className="company-tab-content company-detail-grid">
          <section className="panel company-ceo-panel">
            <SectionHeader eyebrow="Leadership & access" title="Company CEO" />
            {ceo ? (
              <>
                <div className="company-ceo-card">
                  <span className="company-avatar" aria-hidden="true">{(ceo.first_name || ceo.username).slice(0, 1).toUpperCase()}</span>
                  <div>
                    <strong>{`${ceo.first_name || ''} ${ceo.last_name || ''}`.trim() || ceo.username}</strong>
                    <small>{ceo.email}</small>
                    <small>{ceo.phone || 'Phone not provided'} · @{ceo.username}</small>
                  </div>
                  <span className={`company-status ${ceo.is_active ? 'status-active' : 'status-inactive'}`}>{ceo.is_active ? 'Active' : 'Inactive'}</span>
                </div>
                <p className="company-ceo-meta">
                  Assigned {formatDateTime(ceo.ceo_assigned_at)} · {ceo.force_password_change ? 'Force password change enabled' : 'Password current'}
                </p>
                <div className="company-ceo-actions">
                  <button type="button" className="ghost-button compact" onClick={handleEditCEO}>Edit Profile</button>
                  <button type="button" className="ghost-button compact" onClick={handleResetPassword}>Reset Password</button>
                  <button type="button" className="ghost-button compact company-danger-action" onClick={handleRemoveCEO}>Remove Assignment</button>
                  <button type="button" className="ghost-button compact" onClick={() => { setLoginTest({ username: ceo.username, password: '' }); setTestingLogin(true); }}>Test Login</button>
                </div>
                <LoginCredentialsPanel endpoint={`/api/super-ceo/companies/${id}/ceo/credentials`} onUpdated={(login) => setCompany((current) => ({ ...current, ceo: { ...current.ceo, ...login } }))} />
              </>
            ) : (
              <>
                <EmptyState title="No company CEO assigned" description="Create an executive account to give this company an assigned leader." />
                {!addingCEO && <button type="button" className="primary-button company-action-button" onClick={() => setAddingCEO(true)}>Assign CEO</button>}
              </>
            )}

            {editingCEO && ceo && (
              <form className="company-ceo-form" onSubmit={handleCEOProfileSubmit}>
                <SectionHeader eyebrow="Secure profile update" title="Edit CEO profile" action={<button type="button" className="ghost-button compact" onClick={() => setEditingCEO(false)}>Cancel</button>} />
                <div className="company-form-grid">
                  {[
                    ['first_name', 'First name', 'text'],
                    ['last_name', 'Last name', 'text'],
                    ['email', 'Email', 'email'],
                    ['phone', 'Phone', 'tel'],
                  ].map(([name, label, type]) => (
                    <label className="company-form-field" key={name}><span>{label}</span><input name={name} type={type} value={ceoProfile[name]} onChange={(event) => setCeoProfile((current) => ({ ...current, [name]: event.target.value }))} required /></label>
                  ))}
                </div>
                <button type="submit" className="primary-button">Save CEO profile</button>
              </form>
            )}

            {addingCEO && (
              <form className="company-ceo-form" onSubmit={handleCeoSubmit}>
                <SectionHeader eyebrow="Leadership access" title="New CEO credentials" action={<button type="button" className="ghost-button compact" onClick={() => setAddingCEO(false)}>Cancel</button>} />
                <div className="company-form-grid">
                  {[
                    ['first_name', 'First name', 'text'],
                    ['last_name', 'Last name', 'text'],
                    ['email', 'Email', 'email'],
                    ['phone', 'Phone', 'tel'],
                    ['username', 'Username', 'text'],
                    ['password', 'Temporary password', 'password'],
                    ['password_confirm', 'Confirm password', 'password'],
                  ].map(([name, label, type]) => (
                    <label className="company-form-field" key={name}><span>{label}</span><input name={name} type={type} value={ceoForm[name]} onChange={(event) => setCeoForm((current) => ({ ...current, [name]: event.target.value }))} required minLength={name.startsWith('password') ? 12 : undefined} autoComplete={name.startsWith('password') ? 'new-password' : undefined} /></label>
                  ))}
                </div>
                <p className="company-form-footnote">The temporary password is returned once. Store it securely and ask the CEO to change it after sign-in.</p>
                <button type="submit" className="primary-button" disabled={ceoSaving}>{ceoSaving ? 'Assigning…' : 'Create CEO account'}</button>
              </form>
            )}

            {testingLogin && ceo && (
              <form className="company-ceo-form" onSubmit={handleLoginTest}>
                <SectionHeader eyebrow="Credential verification" title="Test CEO login" action={<button type="button" className="ghost-button compact" onClick={() => setTestingLogin(false)}>Cancel</button>} />
                <div className="company-form-grid">
                  <label className="company-form-field"><span>Username</span><input value={loginTest.username} onChange={(event) => setLoginTest((current) => ({ ...current, username: event.target.value }))} required /></label>
                  <label className="company-form-field"><span>Password</span><input type="password" value={loginTest.password} onChange={(event) => setLoginTest((current) => ({ ...current, password: event.target.value }))} required /></label>
                </div>
                <button type="submit" className="primary-button">Verify credentials</button>
              </form>
            )}
          </section>

          <section className="panel company-team-placeholder">
            <SectionHeader eyebrow="Leadership pipeline" title="Executive team" />
            <IconBadge tone="violet"><EmpireIcon size={22} /></IconBadge>
            <h4>Department Heads will appear here</h4>
            <p>This leadership layer is planned for Phase 4.</p>
          </section>
          {credentials && <section className="panel company-credential-panel company-detail-span"><CredentialsPanel credentials={credentials} onClose={() => setCredentials(null)} /></section>}
        </div>
      )}

      {activeTab === 'financials' && (
        <div className="company-tab-content company-detail-grid">
          <section className="panel">
            <SectionHeader eyebrow="Financial identity" title="Compliance & capital" />
            <FactGrid company={company} fields={[
              ['GSTIN', 'gstin'],
              ['PAN', 'pan_number'],
              ['FSSAI license', 'fssai_license'],
              ['Annual revenue range', 'annual_revenue_range'],
              ['Funding stage', 'funding_stage'],
            ]} />
          </section>
          <section className="panel">
            <SectionHeader eyebrow="Banking" title="Settlement account" />
            <FactGrid company={company} fields={[
              ['Account name', 'bank_account_name'],
              ['Account number', 'bank_account_number'],
              ['IFSC code', 'ifsc_code'],
              ['Bank name', 'bank_name'],
            ]} />
          </section>
          <section className="panel company-phase-placeholder company-detail-span">
            <IconBadge tone="gold"><LedgerIcon size={22} /></IconBadge>
            <div><h4>Revenue charts coming in Phase 2</h4><p>Trend and reconciliation views will appear after the approved finance integration.</p></div>
          </section>
        </div>
      )}

      {activeTab === 'digital' && (
        <div className="company-tab-content digital-reach-layout">
          <aside className="digital-reach-nav" aria-label="Digital Reach sections">
            {DIGITAL_SECTIONS.map(([key, label]) => (
              <button type="button" className={digitalSection === key ? 'active' : ''} key={key} onClick={() => {
                setDigitalSection(key);
                setOperationalDraft({});
                setEditingOperationalIndex(null);
              }}>{label}</button>
            ))}
          </aside>
          <div className="digital-reach-content">
            {digitalLoading ? <LoadingSkeleton /> : (
              <>
                {digitalSection === 'dashboard' && (
                  <section className="panel">
                    <SectionHeader eyebrow="Company digital command" title="Executive Dashboard" />
                    <div className="digital-reach-kpis">
                      {[
                        ['Registered accounts', Array.isArray(digitalReach.accounts) ? digitalReach.accounts.length : 0, 'Account registry'],
                        ['Connected accounts', Array.isArray(digitalReach.accounts) ? digitalReach.accounts.filter((item) => item.status === 'connected').length : 0, 'Verified status'],
                        ['Active properties', Array.isArray(digitalReach.properties) ? digitalReach.properties.filter((item) => ['active', 'live'].includes(item.status)).length : 0, 'Live websites/assets'],
                        ['Open approvals', Array.isArray(digitalReach.approvals) ? digitalReach.approvals.filter((item) => item.status !== 'approved').length : 0, 'Pending governance'],
                      ].map(([label, value, caption]) => (
                        <article className="digital-reach-kpi" key={label}><span>{label}</span><strong>{value}</strong><small>{caption}</small></article>
                      ))}
                    </div>
                    <p className="digital-reach-empty-note">Metrics are reported only after a verified source or authorized manual report is added. No integration values are fabricated.</p>
                  </section>
                )}
                {digitalSection === 'accounts' && (
                  <section className="panel">
                    <SectionHeader eyebrow="Asset registry" title="Digital Accounts & Assets" />
                    <div className="digital-reach-toolbar">
                      <label><span>Search</span><input value={digitalSearch} onChange={(event) => setDigitalSearch(event.target.value)} placeholder="Search accounts" /></label>
                      <label><span>Sort</span><select value={digitalSort} onChange={(event) => setDigitalSort(event.target.value)}><option value="newest">Newest</option><option value="oldest">Oldest</option><option value="name">Name A-Z</option></select></label>
                    </div>
                    <form className="digital-account-form" onSubmit={addDigitalAccount}>
                      <label><span>Category</span><select value={accountDraft.category} onChange={(event) => setAccountDraft((current) => ({ ...current, category: event.target.value }))}><option>Social</option><option>Commerce</option><option>Marketing</option><option>Analytics</option><option>Website</option><option>Support</option><option>Other</option></select></label>
                      <label><span>Platform</span><input value={accountDraft.platform} onChange={(event) => setAccountDraft((current) => ({ ...current, platform: event.target.value }))} placeholder="Instagram, Google..." /></label>
                      <label><span>Account name</span><input value={accountDraft.name} onChange={(event) => setAccountDraft((current) => ({ ...current, name: event.target.value }))} placeholder="Brand or account name" /></label>
                      <label><span>URL / handle</span><input value={accountDraft.url} onChange={(event) => setAccountDraft((current) => ({ ...current, url: event.target.value }))} placeholder="https://... or @handle" /></label>
                      <label><span>Status</span><select value={accountDraft.status} onChange={(event) => setAccountDraft((current) => ({ ...current, status: event.target.value }))}><option value="not_connected">Not connected</option><option value="connected">Connected</option><option value="data_delayed">Data delayed</option><option value="permission_denied">Permission denied</option><option value="integration_error">Integration error</option><option value="manual">Manual reporting</option></select></label>
                      <label><span>Brand / scope</span><input value={accountDraft.brand} onChange={(event) => setAccountDraft((current) => ({ ...current, brand: event.target.value }))} placeholder="Company or Brand" /></label>
                      <label><span>Owner</span><input value={accountDraft.owner} onChange={(event) => setAccountDraft((current) => ({ ...current, owner: event.target.value }))} placeholder="Named owner" /></label>
                      <button className="primary-button" type="submit" disabled={digitalSaving}>{editingAccountId === null ? 'Add account' : 'Update account'}</button>
                      {editingAccountId !== null && (
                        <button className="ghost-button" type="button" disabled={digitalSaving} onClick={() => {
                          setEditingAccountId(null);
                          setAccountDraft({ category: 'Social', platform: '', name: '', url: '', status: 'not_connected', brand: '', owner: '' });
                        }}>Cancel edit</button>
                      )}
                    </form>
                    <div className="digital-account-list">
                      {filterAndSortDigitalRecords(digitalReach.accounts).length ? filterAndSortDigitalRecords(digitalReach.accounts).map((account) => (
                        <article className="digital-account-row" key={account.id}>
                          <div><strong>{account.name}</strong><span>{account.platform} · {account.category}</span></div>
                          <div><small>{account.brand || 'Company-wide'}</small><small>{account.owner || 'Owner not assigned'}</small></div>
                          <span className={`digital-status status-${account.status}`}>{account.status.replace(/_/g, ' ')}</span>
                          {(account.official_url || account.url) && <a href={isHttpUrl(account.official_url || account.url) ? (account.official_url || account.url) : '#'} target="_blank" rel="noreferrer">Open</a>}
                          <button className="ghost-button compact" type="button" onClick={() => editDigitalAccount(account)} disabled={digitalSaving}>Edit</button>
                          <button className="ghost-button compact" type="button" onClick={() => removeDigitalAccount(account.id)} disabled={digitalSaving}>Remove</button>
                        </article>
                      )) : <EmptyState title="No digital accounts registered" description="Add the Company website, social accounts, analytics, commerce and support assets here." />}
                    </div>
                  </section>
                )}
                {digitalSection !== 'dashboard' && digitalSection !== 'accounts' && (
                  <section className="panel">
                    <SectionHeader eyebrow="Digital command center" title={DIGITAL_SECTIONS.find(([key]) => key === digitalSection)?.[1]} />
                    <div className="digital-reach-toolbar">
                      <label>
                        <span>Search</span>
                        <input value={digitalSearch} onChange={(event) => setDigitalSearch(event.target.value)} placeholder="Search records" />
                      </label>
                      <label>
                        <span>Sort</span>
                        <select value={digitalSort} onChange={(event) => setDigitalSort(event.target.value)}>
                          <option value="newest">Newest</option>
                          <option value="oldest">Oldest</option>
                          <option value="name">Name A-Z</option>
                        </select>
                      </label>
                    </div>
                    {DIGITAL_WORKFLOW_FIELDS[digitalSection] ? (
                      <>
                        <p className="digital-reach-empty-note">Company-scoped records are validated and audited on save. External provider data is not fabricated or synchronized without an integration.</p>
                        <form className="digital-operational-form" onSubmit={saveOperationalRecord}>
                          <label>
                            <span>Brand scope</span>
                            <select
                              value={operationalDraft.brand_id || ''}
                              onChange={(event) => setOperationalDraft((current) => ({
                                ...current,
                                brand_id: event.target.value,
                                branch_id: digitalScopeOptions.branches.some(
                                  (branch) => String(branch.id) === String(current.branch_id)
                                    && (!event.target.value || String(branch.brand_id) === event.target.value),
                                ) ? current.branch_id : '',
                              }))}
                            >
                              <option value="">Company-wide</option>
                              {digitalScopeOptions.brands.map((brand) => (
                                <option key={brand.id} value={brand.id}>{brand.name}</option>
                              ))}
                            </select>
                          </label>
                          <label>
                            <span>Branch scope</span>
                            <select
                              value={operationalDraft.branch_id || ''}
                              onChange={(event) => setOperationalDraft((current) => ({ ...current, branch_id: event.target.value }))}
                            >
                              <option value="">All branches</option>
                              {digitalScopeOptions.branches
                                .filter((branch) => !operationalDraft.brand_id
                                  || String(branch.brand_id) === String(operationalDraft.brand_id))
                                .map((branch) => (
                                  <option key={branch.id} value={branch.id}>{branch.name}</option>
                                ))}
                            </select>
                          </label>
                          {DIGITAL_WORKFLOW_FIELDS[digitalSection].map((field) => (
                            <label key={field.key}>
                              <span>{field.label}{field.required ? ' *' : ''}</span>
                              {field.type === 'select' ? (
                                <select value={operationalDraft[field.key] || ''} onChange={(event) => setOperationalDraft((current) => ({ ...current, [field.key]: event.target.value }))} required={field.required}>
                                  <option value="">Choose</option>
                                  {field.options.map((option) => <option value={option} key={option}>{option.replace(/_/g, ' ')}</option>)}
                                </select>
                              ) : field.type === 'textarea' ? (
                                <textarea value={operationalDraft[field.key] || ''} onChange={(event) => setOperationalDraft((current) => ({ ...current, [field.key]: event.target.value }))} rows={3} required={field.required} />
                              ) : (
                                <input type={field.type || 'text'} min={field.type === 'number' ? '0' : undefined} step={field.type === 'number' ? 'any' : undefined} value={operationalDraft[field.key] ?? ''} onChange={(event) => setOperationalDraft((current) => ({ ...current, [field.key]: event.target.value }))} required={field.required} />
                              )}
                            </label>
                          ))}
                          <div className="digital-operational-actions">
                            <button className="primary-button" type="submit" disabled={digitalSaving}>{editingOperationalIndex === null ? 'Add record' : 'Save changes'}</button>
                            {editingOperationalIndex !== null && <button className="ghost-button" type="button" onClick={() => { setOperationalDraft({}); setEditingOperationalIndex(null); }}>Cancel edit</button>}
                          </div>
                        </form>
                        {filterAndSortDigitalRecords(digitalReach[digitalSection]).length ? (
                          <div className="digital-operational-list">
                            {filterAndSortDigitalRecords(digitalReach[digitalSection]).map((record) => {
                              const originalIndex = (digitalReach[digitalSection] || []).findIndex((item) => item.id === record.id);
                              return (
                              <article className="digital-operational-card" key={`${digitalSection}-${record.id ?? originalIndex}`}>
                                <div className="digital-operational-card-header">
                                  <strong>{record.name || record.campaign || record.keyword || record.title || 'Digital Reach record'}</strong>
                                  <div>
                                    <button className="ghost-button compact" type="button" onClick={() => editOperationalRecord(record, originalIndex)} disabled={digitalSaving}>Edit</button>
                                    <button className="ghost-button compact" type="button" onClick={() => removeOperationalRecord(originalIndex)} disabled={digitalSaving}>Delete</button>
                                  </div>
                                </div>
                                <dl>
                                  {DIGITAL_WORKFLOW_FIELDS[digitalSection].filter((field) => record[field.key] !== null && record[field.key] !== undefined && record[field.key] !== '').map((field) => (
                                    <div key={field.key}><dt>{field.label}</dt><dd>{String(record[field.key])}</dd></div>
                                  ))}
                                </dl>
                              </article>
                              );
                            })}
                          </div>
                        ) : <EmptyState title="No records yet" description="Add the first record for this Digital Reach workflow." />}
                      </>
                    ) : (
                      <>
                        <div className="digital-section-placeholder">
                          <OrbitIcon size={28} />
                          <div><strong>Operational workspace</strong><p>External provider data is only accepted after a verified source or authorized manual report.</p></div>
                        </div>
                        <form className="digital-record-form" onSubmit={addDigitalRecord}>
                          <label><span>Record JSON</span><textarea value={recordDraft} onChange={(event) => setRecordDraft(event.target.value)} rows={7} /></label>
                          <button className="primary-button" type="submit" disabled={digitalSaving}>{editingNormalizedId === null ? 'Save record' : 'Update record'}</button>
                          {editingNormalizedId !== null && (
                            <button className="ghost-button" type="button" disabled={digitalSaving} onClick={() => { setEditingNormalizedId(null); setRecordDraft('{}'); }}>Cancel edit</button>
                          )}
                        </form>
                        {filterAndSortDigitalRecords(digitalRecords[digitalSection]).length > 0 ? (
                          <div className="digital-record-preview">
                            {filterAndSortDigitalRecords(digitalRecords[digitalSection]).map((record) => (
                              <article key={record.id} className="digital-operational-card">
                                <div className="digital-operational-card-header">
                                  <strong>{record.name || record.title || record.platform || `Record ${record.id}`}</strong>
                                  <div>
                                    <button className="ghost-button compact" type="button" disabled={digitalSaving} onClick={() => editDigitalRecord(record)}>Edit</button>
                                    <button className="ghost-button compact" type="button" disabled={digitalSaving} onClick={() => deleteDigitalRecord(record)}>Delete</button>
                                  </div>
                                </div>
                                <pre>{JSON.stringify(record, null, 2)}</pre>
                              </article>
                            ))}
                          </div>
                        ) : <EmptyState title="No records yet" description="Create the first authorized record for this operational section." />}
                      </>
                    )}
                  </section>
                )}
              </>
            )}
          </div>
        </div>
      )}

      {activeTab === 'audit' && (
        <section className="panel company-tab-content company-audit-panel">
          <SectionHeader eyebrow="Governance" title="Full audit history" action={<span className="company-register-total">{auditTotal} events</span>} />
          <div className="company-audit-toolbar">
            <label className="company-filter-field">
              <span>Action type</span>
              <select value={auditAction} onChange={(event) => { setAuditAction(event.target.value); setAuditPage(1); }}>
                <option value="">All actions</option>
                {AUDIT_ACTIONS.map((action) => <option value={action} key={action}>{action.replace(/\./g, ' ')}</option>)}
              </select>
            </label>
          </div>
          {auditLoading ? <LoadingSkeleton /> : <AuditList events={audit} showChanges />}
          <div className="company-pagination">
            <span>Showing page {auditPage} of {auditPageCount}</span>
            <div>
              <button type="button" className="ghost-button compact" disabled={auditPage <= 1 || auditLoading} onClick={() => setAuditPage((page) => page - 1)}>Previous</button>
              <span>{auditTotal.toLocaleString()} total</span>
              <button type="button" className="ghost-button compact" disabled={auditPage >= auditPageCount || auditLoading} onClick={() => setAuditPage((page) => page + 1)}>Next</button>
            </div>
          </div>
        </section>
      )}
    </section>
  );
}
