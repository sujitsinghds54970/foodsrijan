import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../../../services/api';
import { apiErrorMessage } from '../../../services/companyManagementApi';
import { resolveAssetUrl } from '../../../services/superCeoProfileApi';

const EMPTY_SETTINGS = {
  name: '',
  tagline: '',
  description: '',
  logo_url: '',
  banner_url: '',
  website_url: '',
  linkedin_url: '',
  instagram_url: '',
  facebook_url: '',
  twitter_url: '',
  youtube_url: '',
};

const textFields = [
  { name: 'name', label: 'Company name', required: true },
  { name: 'tagline', label: 'Tagline' },
  { name: 'website_url', label: 'Website', type: 'url' },
  { name: 'linkedin_url', label: 'LinkedIn', type: 'url' },
  { name: 'instagram_url', label: 'Instagram', type: 'url' },
  { name: 'facebook_url', label: 'Facebook', type: 'url' },
  { name: 'twitter_url', label: 'X / Twitter', type: 'url' },
  { name: 'youtube_url', label: 'YouTube', type: 'url' },
];

export default function CompanySettingsPage() {
  const [settings, setSettings] = useState(EMPTY_SETTINGS);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await api.get('/api/company-ceo/settings');
      setSettings({ ...EMPTY_SETTINGS, ...response.data.company });
    } catch (requestError) {
      setError(apiErrorMessage(requestError, 'Company settings could not be loaded.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const change = (field, value) => setSettings((current) => ({ ...current, [field]: value }));

  const uploadAsset = async (field, file) => {
    if (!file) return;
    const type = field === 'logo_url' ? 'logo' : 'banner';
    const body = new FormData();
    body.append('file', file);
    setUploading(field);
    try {
      const response = await api.post(`/api/company-ceo/settings/${type}`, body);
      change(field, response.data.asset.url);
      toast.success(`${field === 'logo_url' ? 'Logo' : 'Banner'} uploaded. Save settings to publish it.`);
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Image upload failed.'));
    } finally {
      setUploading('');
    }
  };

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const response = await api.put('/api/company-ceo/settings', settings);
      setSettings({ ...EMPTY_SETTINGS, ...response.data.company });
      toast.success('Company settings saved.');
    } catch (requestError) {
      toast.error(apiErrorMessage(requestError, 'Company settings could not be saved.'));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <main className="company-settings-page" role="status">Loading company settings…</main>;
  if (error) {
    return (
      <main className="company-settings-page">
        <section className="company-settings-error" role="alert">
          <strong>Company settings unavailable</strong>
          <p>{error}</p>
          <button type="button" onClick={() => void load()}>Try again</button>
        </section>
      </main>
    );
  }

  return (
    <main className="company-settings-page">
      <header className="company-settings-heading">
        <p className="eyebrow">Governance · Company identity</p>
        <h1>Company Settings</h1>
        <p>Manage your company’s public identity and contact links. These settings apply only to your company.</p>
      </header>
      <form className="company-settings-form" onSubmit={save}>
        <div className="company-settings-fields">
          {textFields.map((field) => (
            <label className="company-settings-field" key={field.name}>
              <span>{field.label}{field.required ? ' *' : ''}</span>
              <input
                type={field.type || 'text'}
                required={field.required}
                maxLength={field.name === 'name' ? 150 : field.name === 'tagline' ? 255 : 2048}
                value={settings[field.name] || ''}
                onChange={(event) => change(field.name, event.target.value)}
              />
            </label>
          ))}
          <label className="company-settings-field company-settings-description">
            <span>Description</span>
            <textarea rows={5} maxLength={10000} value={settings.description || ''} onChange={(event) => change('description', event.target.value)} />
          </label>
        </div>

        <div className="company-settings-assets">
          {[
            { field: 'logo_url', label: 'Company logo', accept: 'image/png,image/jpeg,image/webp' },
            { field: 'banner_url', label: 'Company banner', accept: 'image/png,image/jpeg,image/webp' },
          ].map(({ field, label, accept }) => (
            <section className="company-settings-asset" key={field}>
              <h2>{label}</h2>
              {settings[field] ? <img src={resolveAssetUrl(settings[field])} alt={`${label} preview`} /> : <div className="company-settings-image-empty">No image uploaded</div>}
              <label>
                <span className="sr-only">Upload {label.toLowerCase()}</span>
                <input type="file" accept={accept} disabled={Boolean(uploading)} onChange={(event) => void uploadAsset(field, event.target.files?.[0])} />
              </label>
              {uploading === field ? <small>Uploading…</small> : null}
            </section>
          ))}
        </div>
        <div className="company-settings-actions">
          <button className="primary-button" type="submit" disabled={saving || Boolean(uploading)}>
            {saving ? 'Saving…' : 'Save company settings'}
          </button>
        </div>
      </form>
    </main>
  );
}
