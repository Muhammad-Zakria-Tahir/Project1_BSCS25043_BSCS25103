import { Link } from 'react-router-dom';

export default function NotFound() {
  return (
    <div className="auth-card">
      <h2>404 — Page Not Found</h2>
      <p className="muted">The page you requested does not exist.</p>
      <p className="auth-footer">
        <Link to="/requests">Return to Maintenance Requests</Link>
      </p>
    </div>
  );
}