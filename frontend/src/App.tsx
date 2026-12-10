import { useEffect, useState, type ReactNode } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import {
  Bell,
  FileText,
  LayoutDashboard,
  PackageCheck,
  Search,
  ShieldCheck,
  User as UserIcon,
} from "lucide-react";
import { fetchHealth, type HealthResponse } from "./api/client";
import { AuthLoadingScreen } from "./components/AuthLoadingScreen";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RegisterPage } from "./pages/RegisterPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ReportFormPage } from "./pages/ReportFormPage";
import { BrowseReportsPage } from "./pages/BrowseReportsPage";
import { ReportDetailPage } from "./pages/ReportDetailPage";
import { MyReportsPage } from "./pages/MyReportsPage";
import { ClaimsPage } from "./pages/ClaimsPage";
import { AdminClaimsPage } from "./pages/AdminClaimsPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { RecoveryPage } from "./pages/RecoveryPage";
import { AdminRecoveryPage } from "./pages/AdminRecoveryPage";

type ConnectionState =
  | { status: "loading" }
  | { status: "connected"; data: HealthResponse }
  | { status: "error"; message: string };

export function AppShell({ children }: { children?: ReactNode }) {
  const [conn, setConn] = useState<ConnectionState>({ status: "loading" });
  const { user, authStatus } = useAuth();
  const location = useLocation();

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((data) => {
        if (active) setConn({ status: "connected", data });
      })
      .catch((err: unknown) => {
        if (active) {
          const message = err instanceof Error ? err.message : "Backend unavailable";
          setConn({ status: "error", message });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const navLinkClass = (path: string) =>
    `inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
      location.pathname === path || (path !== "/" && location.pathname.startsWith(path))
        ? "bg-[#161616] text-[#F5F5F5] border border-[#262626]"
        : "text-[#A1A1AA] hover:text-[#F5F5F5] hover:bg-[#111111]"
    }`;

  return (
    <div className="min-h-screen bg-[#050505] text-[#F5F5F5] flex flex-col">
      <header className="border-b border-[#1D1D1D] bg-[#090909] px-4 py-3 sm:px-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link to={user ? "/dashboard" : "/"} className="text-base font-semibold tracking-tight text-[#F5F5F5]">
            LostLens
          </Link>
          <span className="hidden md:inline text-xs text-[#71717A]">Lost less. Found faster.</span>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <nav className="flex flex-wrap items-center gap-1">
            {authStatus === "loading" ? null : user ? (
              <>
                <Link to="/dashboard" className={navLinkClass("/dashboard")}>
                  <LayoutDashboard className="h-3.5 w-3.5" /> Dashboard
                </Link>
                <Link to="/browse/lost" className={navLinkClass("/browse/lost")}>
                  <Search className="h-3.5 w-3.5" /> Lost
                </Link>
                <Link to="/browse/found" className={navLinkClass("/browse/found")}>
                  <Search className="h-3.5 w-3.5" /> Found
                </Link>
                <Link to="/my-reports" className={navLinkClass("/my-reports")}>
                  <FileText className="h-3.5 w-3.5" /> My Reports
                </Link>
                <Link to="/claims" className={navLinkClass("/claims")}>
                  <ShieldCheck className="h-3.5 w-3.5" /> Claims
                </Link>
                <Link to="/recovery" className={navLinkClass("/recovery")}>
                  <PackageCheck className="h-3.5 w-3.5" /> Recovery
                </Link>
                <Link to="/notifications" className={navLinkClass("/notifications")}>
                  <Bell className="h-3.5 w-3.5" /> Alerts
                </Link>
                {(user.role === "campus_admin" || user.role === "platform_admin") && (
                  <>
                    <Link to="/admin/claims" className={navLinkClass("/admin/claims")}>
                      Admin Claims
                    </Link>
                    <Link to="/admin/recovery" className={navLinkClass("/admin/recovery")}>
                      Admin Recovery
                    </Link>
                  </>
                )}
                <Link to="/profile" className={navLinkClass("/profile")}>
                  <UserIcon className="h-3.5 w-3.5" /> {user.full_name}
                </Link>
              </>
            ) : (
              <>
                <Link to="/login" className={navLinkClass("/login")}>
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-[#F5F5F5] px-3 py-1.5 text-xs font-medium text-[#050505] hover:bg-[#E5E5E5] transition"
                >
                  Register
                </Link>
              </>
            )}
          </nav>

          <div
            data-testid="backend-status"
            className="text-[11px] px-2.5 py-1 rounded-lg border border-[#262626] bg-[#111111]"
          >
            {conn.status === "loading" && <span className="text-[#A1A1AA]">Checking backend...</span>}
            {conn.status === "connected" && (
              <span className="text-emerald-400">
                Backend: {conn.data.status} (v{conn.data.version})
              </span>
            )}
            {conn.status === "error" && (
              <span className="text-rose-400">Backend: unavailable ({conn.message})</span>
            )}
          </div>
        </div>
      </header>
      {children ?? (
        <main className="flex-1 flex items-center justify-center p-8">
          <div className="max-w-lg text-center space-y-3">
            <h1 className="text-3xl font-semibold tracking-tight text-[#F5F5F5]">LostLens</h1>
            <p className="text-[#A1A1AA]">Lost less. Found faster.</p>
            <p className="text-sm text-[#71717A]">
              AI-powered Lost &amp; Found intelligence platform.
            </p>
          </div>
        </main>
      )}
    </div>
  );
}

function RootEntryRoute() {
  const { authStatus, user } = useAuth();

  if (authStatus === "loading") {
    return <AuthLoadingScreen />;
  }
  if (authStatus === "authenticated" && user) {
    return <Navigate to="/dashboard" replace />;
  }
  return <LandingPage />;
}

export default function App() {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <BrowserRouter>
          <AppShell>
            <Routes>
              <Route path="/" element={<RootEntryRoute />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route
                path="/profile"
                element={
                  <ProtectedRoute>
                    <ProfilePage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute>
                    <DashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/report-lost"
                element={
                  <ProtectedRoute>
                    <ReportFormPage mode="lost" />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/report-found"
                element={
                  <ProtectedRoute>
                    <ReportFormPage mode="found" />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/browse/lost"
                element={
                  <ProtectedRoute>
                    <BrowseReportsPage mode="lost" />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/browse/found"
                element={
                  <ProtectedRoute>
                    <BrowseReportsPage mode="found" />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/reports/:type/:id"
                element={
                  <ProtectedRoute>
                    <ReportDetailPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/my-reports"
                element={
                  <ProtectedRoute>
                    <MyReportsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/claims"
                element={
                  <ProtectedRoute>
                    <ClaimsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/claims"
                element={
                  <ProtectedRoute>
                    <AdminClaimsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/notifications"
                element={
                  <ProtectedRoute>
                    <NotificationsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/recovery"
                element={
                  <ProtectedRoute>
                    <RecoveryPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/recovery/:id"
                element={
                  <ProtectedRoute>
                    <RecoveryPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/recovery"
                element={
                  <ProtectedRoute>
                    <AdminRecoveryPage />
                  </ProtectedRoute>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </AppShell>
        </BrowserRouter>
      </AuthProvider>
    </ErrorBoundary>
  );
}
