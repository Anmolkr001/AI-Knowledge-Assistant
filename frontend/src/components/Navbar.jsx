import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  BookOpenCheck,
  Moon,
  Sun,
  Activity,
  LayoutDashboard,
  FileText,
  MessageSquare,
  GraduationCap,
  ShieldCheck,
  LogOut,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useTheme } from '../hooks/useTheme';
import styles from './Navbar.module.css';

function Navbar() {
  const { theme, toggleTheme } = useTheme();
  const { isAuthenticated, isStaff, user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate('/login');
  }

  return (
    <header className={styles.header}>
      <div className={`container ${styles.inner}`}>
        <Link to="/" className={styles.brand}>
          <span className={styles.logoIcon}>
            <BookOpenCheck size={20} />
          </span>
          <span className={styles.brandText}>AI Knowledge Assistant</span>
        </Link>

        <nav className={styles.nav} aria-label="Primary navigation">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              isActive ? `${styles.link} ${styles.activeLink}` : styles.link
            }
          >
            Home
          </NavLink>
          {isAuthenticated && (
            <>
              <NavLink
                to="/dashboard"
                className={({ isActive }) =>
                  isActive ? `${styles.link} ${styles.activeLink}` : styles.link
                }
              >
                <LayoutDashboard size={16} />
                <span>Dashboard</span>
              </NavLink>
              <NavLink
                to="/documents"
                className={({ isActive }) =>
                  isActive ? `${styles.link} ${styles.activeLink}` : styles.link
                }
              >
                <FileText size={16} />
                <span>Documents</span>
              </NavLink>
              <NavLink
                to="/chat"
                className={({ isActive }) =>
                  isActive ? `${styles.link} ${styles.activeLink}` : styles.link
                }
              >
                <MessageSquare size={16} />
                <span>AI Chat</span>
              </NavLink>
              <NavLink
                to="/study"
                className={({ isActive }) =>
                  isActive ? `${styles.link} ${styles.activeLink}` : styles.link
                }
              >
                <GraduationCap size={16} />
                <span>Study Tools</span>
              </NavLink>
              {isStaff && (
                <NavLink
                  to="/admin"
                  className={({ isActive }) =>
                    isActive ? `${styles.link} ${styles.activeLink}` : styles.link
                  }
                >
                  <ShieldCheck size={16} />
                  <span>Admin</span>
                </NavLink>
              )}
            </>
          )}
          <NavLink
            to="/status"
            className={({ isActive }) =>
              isActive ? `${styles.link} ${styles.activeLink}` : styles.link
            }
          >
            <Activity size={16} />
            <span>API Status</span>
          </NavLink>
        </nav>

        <div className={styles.actions}>
          {isAuthenticated ? (
            <>
              <span className={styles.userPill}>
                {user?.full_name} · {user?.role}
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className={styles.ghostButton}
              >
                <LogOut size={15} />
                <span>Logout</span>
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className={styles.ghostButton}>
                Login
              </Link>
              <Link to="/register" className={styles.primaryButton}>
                Register
              </Link>
            </>
          )}

          <button
            type="button"
            onClick={toggleTheme}
            className={styles.themeButton}
            aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
            title={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
          >
            {theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}
          </button>
        </div>
      </div>
    </header>
  );
}

export default Navbar;
