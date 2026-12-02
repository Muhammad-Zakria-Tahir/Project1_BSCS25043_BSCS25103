import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    navigate('/login');
  }

  return (
    <nav className="navbar">
      <strong>FixFit Hostel Maintenance</strong>
      <div className="nav-links">
        {user ? (
          <>
            <Link to="/requests">Requests</Link>
            <Link to="/password">Change password</Link>
            <span className="badge">
              {user.username} ({user.role})
            </span>
            <button onClick={handleLogout}>Log out</button>
          </>
        ) : (
          <>
            <Link to="/login">Log in</Link>
            <Link to="/register">Register</Link>
          </>
        )}
      </div>
    </nav>
  );
}