import { FormEvent, useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import { api } from '../../services/api';
import { isPlatformAuthenticatorAvailable, registerBiometricCredential } from '../../services/webauthn';

interface RegisteredCredential {
  id: number;
  device_label: string;
  created_at: string | null;
  last_used_at: string | null;
}

export default function WebAuthnEnrollment() {
  const [credentials, setCredentials] = useState<RegisteredCredential[]>([]);
  const [deviceLabel, setDeviceLabel] = useState('');
  const [loading, setLoading] = useState(true);
  const [credentialsError, setCredentialsError] = useState('');
  const [registering, setRegistering] = useState(false);
  const [removingId, setRemovingId] = useState<number | null>(null);
  const [platformAvailable, setPlatformAvailable] = useState<boolean | null>(null);
  const [registrationError, setRegistrationError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await api.get<{ credentials: RegisteredCredential[] }>('/api/auth/webauthn/credentials');
      setCredentials(response.data.credentials || []);
      setCredentialsError('');
    } catch (error: any) {
      const message = error.response?.data?.detail || 'Registered biometric devices could not be loaded.';
      setCredentials([]);
      setCredentialsError(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    let active = true;
    void isPlatformAuthenticatorAvailable()
      .then((available) => {
        if (active) setPlatformAvailable(available);
      })
      .catch(() => {
        if (active) setPlatformAvailable(false);
      });
    return () => { active = false; };
  }, []);

  const register = async (event: FormEvent) => {
    event.preventDefault();
    setRegistering(true);
    setRegistrationError('');
    try {
      await registerBiometricCredential(deviceLabel || 'This device');
      toast.success('Biometric login registered for this device.');
      setDeviceLabel('');
      await load();
    } catch (error: any) {
      const errorName = error?.name;
      const message = error.response?.data?.detail || (
        errorName === 'NotAllowedError'
          ? 'Registration was canceled or no eligible device authenticator was available. Try again and complete the device prompt.'
          : errorName === 'InvalidStateError'
            ? 'This authenticator is already registered for your account.'
            : errorName === 'SecurityError'
              ? 'The site origin or HTTPS configuration does not match the WebAuthn settings.'
              : errorName === 'NotSupportedError'
                ? 'This browser or device does not support a platform authenticator.'
                : error.message || 'Biometric registration failed.'
      );
      setRegistrationError(message);
      toast.error(message);
    } finally {
      setRegistering(false);
    }
  };

  const remove = async (credential: RegisteredCredential) => {
    if (!window.confirm(`Remove biometric login for "${credential.device_label}"?`)) return;
    setRemovingId(credential.id);
    try {
      await api.delete(`/api/auth/webauthn/credentials/${credential.id}`);
      toast.success('Biometric device removed.');
      await load();
    } catch (error: any) {
      toast.error(error.response?.data?.detail || 'Biometric device could not be removed.');
    } finally {
      setRemovingId(null);
    }
  };

  return (
    <section className="exec-security-card security-management-card mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">Passwordless access</p>
        <h3 className="mt-1 text-lg font-bold text-slate-900">Biometric Login</h3>
        <p className="mt-1 text-sm text-slate-600">Set up this device’s secure sign-in. Your browser and operating system will use an available option such as Touch ID, Face ID, Windows Hello, or your device unlock.</p>
      </header>
      <form onSubmit={register} className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
        <label className="flex-1 text-sm font-medium text-slate-700">
          Device name (optional)
          <input className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2" value={deviceLabel} onChange={(event) => setDeviceLabel(event.target.value)} maxLength={255} placeholder="e.g. Work laptop" />
        </label>
        <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50" disabled={registering || platformAvailable === false || platformAvailable === null}>
          {registering ? 'Waiting for device…' : platformAvailable === false ? 'Device authentication unavailable' : 'Set up Face ID / Fingerprint'}
        </button>
      </form>
      {platformAvailable === false ? (
        <p className="mt-3 text-sm text-amber-700" role="status">
          Use HTTPS in a supported top-level browser with a device screen lock or platform authenticator enabled.
        </p>
      ) : null}
      {registrationError ? (
        <p className="mt-3 text-sm text-red-700" role="alert">{registrationError}</p>
      ) : null}
      <div className="mt-4">
        <h4 className="text-sm font-semibold text-slate-800">Registered devices</h4>
        {loading ? <p className="mt-2 text-sm text-slate-500">Loading registered devices…</p> : null}
        {!loading && credentialsError ? <p className="mt-2 text-sm text-red-700" role="alert">{credentialsError}</p> : null}
        {!loading && !credentialsError && credentials.length === 0 ? <p className="mt-2 text-sm text-slate-500">No biometric devices registered.</p> : null}
        {!loading && credentials.length > 0 ? (
          <ul className="mt-2 divide-y divide-slate-100">
            {credentials.map((credential) => (
              <li key={credential.id} className="flex items-center justify-between gap-4 py-2 text-sm text-slate-700">
                <div>
                  <strong>{credential.device_label}</strong>
                  <span className="ml-2 text-slate-500">
                    Added {credential.created_at ? new Date(credential.created_at).toLocaleDateString() : 'recently'}
                  </span>
                </div>
                <button type="button" className="text-sm font-semibold text-red-700 hover:text-red-800 disabled:opacity-50" onClick={() => void remove(credential)} disabled={removingId !== null}>
                  {removingId === credential.id ? 'Removing…' : 'Remove'}
                </button>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </section>
  );
}
