import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import ProtectedRoute from '../components/ProtectedRoute';
import { AuthContext } from '../context/AuthContext';
import { ThemeProvider } from '../context/ThemeContext';
import LandingPage from '../pages/LandingPage';

vi.mock('../services/healthService', () => ({
  checkBackendHealth: vi.fn().mockResolvedValue({
    status: 'healthy',
    environment: 'test',
    latencyMs: 12,
  }),
}));

describe('ProtectedRoute & LandingPage', () => {
  it('redirects unauthenticated users to /login', () => {
    render(
      <AuthContext.Provider
        value={{ isAuthenticated: false, user: null, loading: false }}
      >
        <MemoryRouter initialEntries={['/dashboard']}>
          <Routes>
            <Route path="/login" element={<div>Login Screen</div>} />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <div>Secret Dashboard</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(screen.getByText('Login Screen')).toBeTruthy();
  });

  it('blocks student role from staff-only /admin route', () => {
    render(
      <AuthContext.Provider
        value={{
          isAuthenticated: true,
          user: { role: 'student' },
          loading: false,
        }}
      >
        <MemoryRouter initialEntries={['/admin']}>
          <Routes>
            <Route path="/dashboard" element={<div>Student Dashboard</div>} />
            <Route
              path="/admin"
              element={
                <ProtectedRoute requiredRole="staff">
                  <div>Admin Only</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    );

    expect(screen.getByText('Student Dashboard')).toBeTruthy();
  });

  it('renders LandingPage hero title and login/register CTAs', async () => {
    render(
      <ThemeProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </ThemeProvider>
    );

    expect(
      screen.getByText(/Study Smarter with Verified, Citation-Backed AI Answers/i)
    ).toBeTruthy();
    expect(screen.getByText('Get Started')).toBeTruthy();
    expect(screen.getByText('Student / Faculty Login')).toBeTruthy();
  });
});
