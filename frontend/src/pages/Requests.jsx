import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';

const INITIAL_FORM = {
  room_number: '',
  category: 'plumbing',
  description: '',
  contact_phone: '',
  priority: 'medium',
};

export default function Requests() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [requests, setRequests] = useState([]);
  const [form, setForm] = useState(INITIAL_FORM);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadRequests = useCallback(async () => {
    setError('');
    try {
      const data = await api.listRequests();
      setRequests(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err.message || 'Failed to load maintenance requests.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRequests();
  }, [loadRequests]);

  function updateField(e) {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  }

  async function handleCreate(e) {
    e.preventDefault();
    setError('');
    setNotice('');
    setSubmitting(true);
    try {
      await api.createRequest({
        ...form,
        room_number: form.room_number.trim(),
        description: form.description.trim(),
        contact_phone: form.contact_phone.trim(),
      });
      setForm(INITIAL_FORM);
      setNotice('Maintenance request submitted.');
      await loadRequests();
    } catch (err) {
      setError(err.message || 'Could not submit request.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleStatusChange(id, status) {
    setError('');
    setNotice('');
    try {
      await api.updateStatus(id, status);
      setNotice(`Request #${id} marked as ${status.replace('_', ' ')}.`);
      await loadRequests();
    } catch (err) {
      setError(err.message || 'Failed to update status.');
    }
  }

  async function handleDelete(id) {
    setError('');
    setNotice('');
    try {
      await api.deleteRequest(id);
      setNotice(`Request #${id} deleted.`);
      await loadRequests();
    } catch (err) {
      setError(err.message || 'Failed to delete request.');
    }
  }

  return (
    <div className="page-stack">
      <section className="card">
        <h2>Submit Maintenance Request</h2>
        {error && <div className="alert error">{error}</div>}
        {notice && <div className="alert success">{notice}</div>}
        <form onSubmit={handleCreate} className="grid-form">
          <label>
            Room Number
            <input
              name="room_number"
              placeholder="e.g. B-204"
              value={form.room_number}
              onChange={updateField}
              required
            />
          </label>
          <label>
            Category
            <select name="category" value={form.category} onChange={updateField}>
              <option value="plumbing">Plumbing</option>
              <option value="electrical">Electrical</option>
              <option value="furniture">Furniture</option>
              <option value="hvac">HVAC / Cooling</option>
              <option value="other">Other</option>
            </select>
          </label>
          <label>
            Priority
            <select name="priority" value={form.priority} onChange={updateField}>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
            </select>
          </label>
          <label>
            Contact Phone
            <input
              name="contact_phone"
              placeholder="e.g. 03001234567"
              value={form.contact_phone}
              onChange={updateField}
              required
            />
          </label>
          <label className="full-span">
            Issue Description
            <textarea
              name="description"
              rows={3}
              placeholder="Describe the maintenance issue..."
              value={form.description}
              onChange={updateField}
              required
            />
          </label>
          <div className="full-span">
            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting ? 'Submitting...' : 'Submit Request'}
            </button>
          </div>
        </form>
      </section>

      <section className="card">
        <div className="section-header">
          <h2>{isAdmin ? 'All Hostel Requests (Admin)' : 'My Maintenance Requests'}</h2>
          <button type="button" onClick={loadRequests} className="btn-secondary">
            Refresh
          </button>
        </div>

        {loading ? (
          <p className="muted">Loading requests...</p>
        ) : requests.length === 0 ? (
          <p className="muted">No maintenance requests found.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Room</th>
                  <th>Category</th>
                  <th>Description</th>
                  <th>Priority</th>
                  <th>Status</th>
                  {isAdmin && <th>Student</th>}
                  {isAdmin && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {requests.map((req) => (
                  <tr key={req.id}>
                    <td>#{req.id}</td>
                    <td><strong>{req.room_number}</strong></td>
                    <td className="capitalize">{req.category}</td>
                    <td>
                      <div>{req.description}</div>
                      {req.contact_phone && (
                        <small className="muted">Phone: {req.contact_phone}</small>
                      )}
                    </td>
                    <td>
                      <span className={`pill priority-${req.priority}`}>
                        {req.priority}
                      </span>
                    </td>
                    <td>
                      <span className={`pill status-${req.status}`}>
                        {req.status.replace('_', ' ')}
                      </span>
                    </td>
                    {isAdmin && <td>{req.owner || '-'}</td>}
                    {isAdmin && (
                      <td className="actions-cell">
                        <select
                          aria-label={`Status for request ${req.id}`}
                          value={req.status}
                          onChange={(e) => handleStatusChange(req.id, e.target.value)}
                        >
                          <option value="pending">Pending</option>
                          <option value="in_progress">In Progress</option>
                          <option value="resolved">Resolved</option>
                        </select>
                        <button
                          type="button"
                          className="btn-danger"
                          onClick={() => handleDelete(req.id)}
                        >
                          Delete
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}