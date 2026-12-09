import { FormEvent, useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { api } from '../../services/api';

interface CredentialSubject {
  id: number;
  username: string;
  display_name: string;
  role: string;
}

interface CredentialManagementResponse {
  self: CredentialSubject;
  can_manage_subordinates: boolean;
  subordinates: CredentialSubject[];
}

export default function CredentialManagement() {
  const [management, setManagement] = useState<CredentialManagementResponse | null>(null);
  const [username, setUsername] = useState('');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [passwordEditorOpen, setPasswordEditorOpen] = useState(false);
  const [resetPasswords, setResetPasswords] = useState<Record<number, string>>({});
  const [subordinateUsernames, setSubordinateUsernames] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get<CredentialManagementResponse>('/api/users/credential-management');
      setManagement(response.data);
      setUsername(response.data.self.username);
      setSubordinateUsernames(response.data.subordinates.reduce<Record<number, string>>((current, subject) => {
        current[subject.id] = subject.username;
        return current;
      }, {}));
    } catch (error: any) {
      toast.error(error.response?.data?.detail || 'Credential information could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const finishOwnUpdate = (sessionsInvalidated: boolean) => {
    if (!sessionsInvalidated) return;
    toast.success('Credentials updated. Please sign in again.');
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    window.location.assign('/login');
  };

  const saveUsername = async (event: FormEvent) => {
    event.preventDefault();
    if (!management || username.trim() === management.self.username) return;
    setSaving(true);
    try {
      const response = await api.put(`/api/users/${management.self.id}/credentials`, {
        username: username.trim(),
      });
      finishOwnUpdate(response.data.sessions_invalidated);
      if (!response.data.sessions_invalidated) {
        toast.success('Username updated.');
        await load();
      }
    } catch (error: any) {
      toast.error(error.response?.data?.detail || 'Username could not be updated.');
    } finally {
      setSaving(false);
    }
  };

  const changeOwnPassword = async (event: FormEvent) => {
    event.preventDefault();
    if (!management) return;
    if (newPassword !== confirmPassword) {
      toast.error('New password and confirmation must match.');
      return;
    }
    setSaving(true);
    try {
      const response = await api.put(`/api/users/${management.self.id}/credentials`, {
        current_password: currentPassword,
        password: newPassword,
      });
      finishOwnUpdate(response.data.sessions_invalidated);
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setPasswordEditorOpen(false);
    } catch (error: any) {
      const detail = error.response?.data?.detail;
      toast.error(Array.isArray(detail) ? detail.join(' ') : detail || 'Password could not be changed.');
    } finally {
      setSaving(false);
    }
  };

  const saveSubordinateCredentials = async (event: FormEvent, subject: CredentialSubject) => {
    event.preventDefault();
    const password = resetPasswords[subject.id] || '';
    const updatedUsername = (subordinateUsernames[subject.id] || '').trim();
    const payload: { username?: string; password?: string } = {};
    if (updatedUsername && updatedUsername !== subject.username) {
      payload.username = updatedUsername;
    }
    if (password) {
      payload.password = password;
    }
    if (!Object.keys(payload).length) return;
    setSaving(true);
    try {
      await api.put(`/api/users/${subject.id}/credentials`, payload);
      toast.success(`Credentials updated for ${subject.display_name}; their active sessions were invalidated.`);
      setResetPasswords((current) => ({ ...current, [subject.id]: '' }));
      await load();
    } catch (error: any) {
      const detail = error.response?.data?.detail;
      toast.error(Array.isArray(detail) ? detail.join(' ') : detail || 'Credentials could not be updated.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="exec-security-card security-management-card mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <header className="mb-5">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">Account protection</p>
        <h3 className="mt-1 text-lg font-bold text-slate-900">Credential Management</h3>
        <p className="mt-1 text-sm text-slate-600">Update your sign-in details and manage credentials within your authority scope.</p>
      </header>

      {loading ? <p className="text-sm text-slate-500">Loading credentials…</p> : null}
      {!loading && management ? (
        <>
          <form onSubmit={saveUsername} className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <label className="flex-1 text-sm font-medium text-slate-700">
              Username
              <input
                className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                minLength={3}
                maxLength={50}
                required
              />
            </label>
            <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50" disabled={saving || username.trim() === management.self.username}>
              Save username
            </button>
          </form>

          <div className="mt-4">
            <button type="button" className="text-sm font-semibold text-orange-700 hover:text-orange-800" onClick={() => setPasswordEditorOpen((open) => !open)}>
              {passwordEditorOpen ? 'Cancel password change' : 'Change Password'}
            </button>
            {passwordEditorOpen ? (
              <form onSubmit={changeOwnPassword} className="mt-3 grid gap-3 sm:grid-cols-2">
                <label className="text-sm font-medium text-slate-700">
                  Current password
                  <input type="password" autoComplete="current-password" className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} required />
                </label>
                <label className="text-sm font-medium text-slate-700">
                  New password
                  <input type="password" autoComplete="new-password" className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} minLength={12} maxLength={72} required />
                </label>
                <label className="text-sm font-medium text-slate-700">
                  Confirm password
                  <input type="password" autoComplete="new-password" className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2" value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} minLength={12} maxLength={72} required />
                </label>
                <div className="flex items-end">
                  <button type="submit" className="rounded-lg bg-orange-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50" disabled={saving}>
                    {saving ? 'Updating…' : 'Update password'}
                  </button>
                </div>
                <p className="text-xs text-slate-500 sm:col-span-2">Use at least 12 characters with uppercase, lowercase, a number, and a symbol. Password changes sign out existing sessions.</p>
              </form>
            ) : null}
          </div>

          {management.can_manage_subordinates ? (
            <div className="mt-6 border-t border-slate-200 pt-5">
              <h4 className="font-semibold text-slate-900">Subordinates</h4>
              <p className="mt-1 text-sm text-slate-600">Only accounts in your authorized company or outlet scope are listed.</p>
              {management.subordinates.length ? (
                <ul className="mt-3 divide-y divide-slate-100">
                  {management.subordinates.map((subject) => (
                    <li key={subject.id} className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between">
                      <div>
                        <p className="font-medium text-slate-900">{subject.display_name}</p>
                        <p className="text-sm text-slate-500">{subject.username} · {subject.role}</p>
                      </div>
                      <form onSubmit={(event) => void saveSubordinateCredentials(event, subject)} className="flex flex-col gap-2 sm:flex-row">
                        <label className="sr-only" htmlFor={`credential-username-${subject.id}`}>Username for {subject.display_name}</label>
                        <input
                          id={`credential-username-${subject.id}`}
                          type="text"
                          autoComplete="off"
                          aria-label={`Username for ${subject.display_name}`}
                          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                          value={subordinateUsernames[subject.id] ?? subject.username}
                          onChange={(event) => setSubordinateUsernames((current) => ({ ...current, [subject.id]: event.target.value }))}
                          minLength={3}
                          maxLength={50}
                          required
                        />
                        <label className="sr-only" htmlFor={`credential-password-${subject.id}`}>New password for {subject.display_name}</label>
                        <input
                          id={`credential-password-${subject.id}`}
                          type="password"
                          autoComplete="new-password"
                          aria-label={`New password for ${subject.display_name}`}
                          placeholder="New password"
                          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                          value={resetPasswords[subject.id] || ''}
                          onChange={(event) => setResetPasswords((current) => ({ ...current, [subject.id]: event.target.value }))}
                          minLength={12}
                          maxLength={72}
                          required
                        />
                        <button type="submit" className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50" disabled={saving}>
                          Update credentials
                        </button>
                      </form>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-3 text-sm text-slate-500">No subordinate accounts are currently in your scope.</p>
              )}
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
