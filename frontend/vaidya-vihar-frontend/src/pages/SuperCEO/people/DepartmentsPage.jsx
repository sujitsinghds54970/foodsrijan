import { useCallback, useEffect, useMemo, useState } from 'react';
import { toast } from 'react-hot-toast';
import EmptyState from '../../../components/SuperCEO/common/EmptyState';
import LoadingSkeleton from '../../../components/SuperCEO/common/LoadingSkeleton';
import { apiErrorMessage, companyManagementApi } from '../../../services/companyManagementApi';

const emptyForm = { name: '', code: '', description: '', is_active: true };

export default function DepartmentsPage() {
  const [companies, setCompanies] = useState([]);
  const [companyId, setCompanyId] = useState('');
  const [departments, setDepartments] = useState([]);
  const [search, setSearch] = useState('');
  const [activeOnly, setActiveOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);

  const loadCompanies = useCallback(async () => {
    setLoading(true);
    try {
      const response = await companyManagementApi.list({ page: 1, page_size: 100, include_deleted: false });
      const rows = response.data.companies || [];
      setCompanies(rows);
      if (!companyId && rows.length) setCompanyId(String(rows[0].id));
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Unable to load companies.'));
    } finally {
      setLoading(false);
    }
  }, [companyId]);

  const loadDepartments = useCallback(async () => {
    if (!companyId) return;
    setLoading(true);
    try {
      const response = await companyManagementApi.departments(Number(companyId), { search: search || undefined, active_only: activeOnly });
      setDepartments(response.data.departments || []);
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Unable to load departments.'));
    } finally {
      setLoading(false);
    }
  }, [companyId, search, activeOnly]);

  useEffect(() => { void loadCompanies(); }, [loadCompanies]);
  useEffect(() => { void loadDepartments(); }, [loadDepartments]);

  const filteredDepartments = useMemo(() => departments.filter((department) => (
    !search.trim()
    || `${department.name} ${department.code || ''} ${department.description || ''}`.toLowerCase().includes(search.trim().toLowerCase())
  )).sort((left, right) => left.name.localeCompare(right.name)), [departments, search]);

  const submit = async (event) => {
    event.preventDefault();
    if (!companyId) {
      toast.error('Select a company first.');
      return;
    }
    if (!form.name.trim()) {
      toast.error('Department name is required.');
      return;
    }
    setSaving(true);
    try {
      const payload = {
        name: form.name.trim(),
        code: form.code.trim() || null,
        description: form.description.trim() || null,
        is_active: Boolean(form.is_active),
      };
      if (editingId === null) {
        await companyManagementApi.createDepartment(Number(companyId), payload);
        toast.success('Department created');
      } else {
        await companyManagementApi.updateDepartment(Number(companyId), editingId, payload);
        toast.success('Department updated');
      }
      setForm(emptyForm);
      setEditingId(null);
      await loadDepartments();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Unable to save department.'));
    } finally {
      setSaving(false);
    }
  };

  const editDepartment = (department) => {
    setEditingId(department.id);
    setForm({
      name: department.name || '',
      code: department.code || '',
      description: department.description || '',
      is_active: Boolean(department.is_active),
    });
  };

  const deleteDepartment = async (department) => {
    if (!window.confirm(`Delete department "${department.name}"?`)) return;
    setSaving(true);
    try {
      await companyManagementApi.deleteDepartment(Number(companyId), department.id);
      toast.success('Department deleted');
      setEditingId(null);
      setForm(emptyForm);
      await loadDepartments();
    } catch (error) {
      toast.error(apiErrorMessage(error, 'Unable to delete department.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <section>
      <header className="exec-hero">
        <div>
          <p className="eyebrow">People</p>
          <h2>Departments</h2>
          <p className="page-subtitle">Company-scoped organizational departments and status.</p>
        </div>
      </header>

      <article className="panel">
        <div className="panel-header"><h3>Department register</h3></div>
        <div className="digital-reach-toolbar">
          <label>
            <span>Company</span>
            <select value={companyId} onChange={(event) => setCompanyId(event.target.value)}>
              {companies.map((company) => <option key={company.id} value={company.id}>{company.name}</option>)}
            </select>
          </label>
          <label>
            <span>Search</span>
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Name, code, or description" />
          </label>
          <label>
            <span>Active only</span>
            <select value={activeOnly ? 'yes' : 'no'} onChange={(event) => setActiveOnly(event.target.value === 'yes')}>
              <option value="no">All statuses</option>
              <option value="yes">Active departments</option>
            </select>
          </label>
          <button className="ghost-button compact" type="button" onClick={() => void loadDepartments()} disabled={loading}>Refresh</button>
        </div>

        <form className="digital-operational-form" onSubmit={submit}>
          <label><span>Name *</span><input value={form.name} onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))} required /></label>
          <label><span>Code</span><input value={form.code} onChange={(event) => setForm((current) => ({ ...current, code: event.target.value }))} /></label>
          <label><span>Description</span><textarea value={form.description} onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))} rows={3} /></label>
          <label><span>Status</span><select value={form.is_active ? 'active' : 'inactive'} onChange={(event) => setForm((current) => ({ ...current, is_active: event.target.value === 'active' }))}><option value="active">Active</option><option value="inactive">Inactive</option></select></label>
          <div className="digital-operational-actions">
            <button className="primary-button" type="submit" disabled={saving || loading}>{editingId === null ? 'Create department' : 'Save changes'}</button>
            {editingId !== null && <button className="ghost-button" type="button" disabled={saving} onClick={() => { setEditingId(null); setForm(emptyForm); }}>Cancel edit</button>}
          </div>
        </form>

        {loading ? <LoadingSkeleton /> : filteredDepartments.length ? (
          <div className="digital-operational-list">
            {filteredDepartments.map((department) => (
              <article className="digital-operational-card" key={department.id}>
                <div className="digital-operational-card-header">
                  <div><strong>{department.name}</strong>{department.code && <small> · {department.code}</small>}</div>
                  <div>
                    <button className="ghost-button compact" type="button" disabled={saving} onClick={() => editDepartment(department)}>Edit</button>
                    <button className="ghost-button compact" type="button" disabled={saving} onClick={() => deleteDepartment(department)}>Delete</button>
                  </div>
                </div>
                {department.description && <p>{department.description}</p>}
                <span className={`status-chip ${department.is_active ? 'stable' : 'watchlist'}`}>{department.is_active ? 'Active' : 'Inactive'}</span>
              </article>
            ))}
          </div>
        ) : <EmptyState title="No departments found" description="Create the first department for the selected company." />}
      </article>
    </section>
  );
}
