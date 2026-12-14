import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { AlertBanner } from './AlertBanner';

const fields = [
  { key: 'first_name', label: 'First name', autocomplete: 'given-name' },
  { key: 'last_name', label: 'Last name', autocomplete: 'family-name' },
  { key: 'username', label: 'Username', autocomplete: 'username', required: true },
  { key: 'email', label: 'Email', autocomplete: 'email', type: 'email', required: true },
];

export function AccountDetails() {
  const { user, updateProfile } = useAuth();
  const [values, setValues] = useState(() => Object.fromEntries(fields.map(({ key }) => [key, user?.[key] || ''])));
  const [feedback, setFeedback] = useState(null);
  const [saving, setSaving] = useState(false);

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      await updateProfile(values);
      setFeedback({ type: 'success', message: 'Profile details saved.' });
    } catch (error) {
      const errors = error.response?.data;
      const fieldMessage = fields.flatMap(({ key }) => Array.isArray(errors?.[key]) ? errors[key] : [])[0];
      setFeedback({ type: 'error', message: fieldMessage || 'Could not save your details. Try again.' });
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="setup-panel account-details" aria-labelledby="account-details-heading">
      <h2 id="account-details-heading">Profile details</h2>
      {feedback && <AlertBanner {...feedback} />}
      <form onSubmit={save}>
        <div className="account-fields">
          {fields.map(({ key, label, autocomplete, type = 'text', required = false }) => (
            <div key={key}>
              <label htmlFor={`account-${key}`}>{label}</label>
              <input id={`account-${key}`} type={type} autoComplete={autocomplete} required={required}
                maxLength={type === 'email' ? 254 : 150} value={values[key]}
                onChange={event => setValues(previous => ({ ...previous, [key]: event.target.value }))} />
            </div>
          ))}
        </div>
        <button className="ui-button ui-primary" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save profile details'}</button>
      </form>
    </section>
  );
}
