import { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { UserPlus, Eye, EyeOff, AlertCircle } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import styles from './AuthPages.module.css';

function RegisterPage() {
  const { isAuthenticated, register } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [role, setRole] = useState('student');
  const [staffInviteCode, setStaffInviteCode] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');

    if (password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }

    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    if (role === 'staff' && !staffInviteCode.trim()) {
      setError('Please enter the faculty/staff invite code.');
      return;
    }

    setSubmitting(true);
    try {
      await register({
        full_name: fullName,
        email,
        password,
        role,
        staff_invite_code: role === 'staff' ? staffInviteCode : null,
      });
      navigate('/login', { replace: true, state: { registered: true } });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="container">
      <div className={styles.wrapper}>
        <section className={styles.card}>
          <div className={styles.header}>
            <div className={styles.iconWrap}>
              <UserPlus size={22} />
            </div>
            <h1 className={styles.title}>Create Account</h1>
            <p className={styles.subtitle}>
              Register as a student or faculty member
            </p>
          </div>

          <form onSubmit={handleSubmit} className={styles.form}>
            {error && (
              <div className={styles.errorBox} role="alert">
                <AlertCircle size={18} />
                <span>{error}</span>
              </div>
            )}

            <div className={styles.field}>
              <label htmlFor="reg-name" className={styles.label}>
                Full Name
              </label>
              <input
                id="reg-name"
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g., Ananya Verma"
                className={styles.input}
              />
            </div>

            <div className={styles.field}>
              <label htmlFor="reg-email" className={styles.label}>
                Email Address
              </label>
              <input
                id="reg-email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="ananya@university.edu"
                className={styles.input}
              />
            </div>

            <div className={styles.field}>
              <label htmlFor="reg-role" className={styles.label}>
                Account Role
              </label>
              <select
                id="reg-role"
                value={role}
                onChange={(e) => setRole(e.target.value)}
                className={styles.select}
              >
                <option value="student">Student</option>
                <option value="staff">Faculty / Staff</option>
              </select>
            </div>

            {role === 'staff' && (
              <div className={styles.field}>
                <label htmlFor="reg-invite" className={styles.label}>
                  Staff Invite Code
                </label>
                <input
                  id="reg-invite"
                  type="text"
                  required
                  value={staffInviteCode}
                  onChange={(e) => setStaffInviteCode(e.target.value)}
                  placeholder="Enter STAFF_INVITE_CODE from backend .env"
                  className={styles.input}
                />
                <span className={styles.hint}>
                  Required to prevent unauthorized staff account creation.
                </span>
              </div>
            )}

            <div className={styles.field}>
              <label htmlFor="reg-password" className={styles.label}>
                Password
              </label>
              <div className={styles.passwordWrap}>
                <input
                  id="reg-password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  minLength={8}
                  maxLength={72}
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                  className={styles.input}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className={styles.eyeButton}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            <div className={styles.field}>
              <label htmlFor="reg-confirm" className={styles.label}>
                Confirm Password
              </label>
              <input
                id="reg-confirm"
                type={showPassword ? 'text' : 'password'}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter your password"
                className={styles.input}
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className={styles.submitButton}
            >
              {submitting ? 'Creating account...' : 'Create Account'}
            </button>
          </form>

          <p className={styles.footerText}>
            Already have an account?{' '}
            <Link to="/login" className={styles.footerLink}>
              Sign in
            </Link>
          </p>
        </section>
      </div>
    </div>
  );
}

export default RegisterPage;
