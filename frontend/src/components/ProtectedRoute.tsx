import { Navigate, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { useAuth } from "../context/AuthContext";
import { AuthLoadingScreen } from "./AuthLoadingScreen";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, authStatus, justLoggedOut } = useAuth();
  const location = useLocation();

  if (authStatus === "loading") {
    return <AuthLoadingScreen />;
  }

  if (authStatus === "unauthenticated" || !user) {
    if (justLoggedOut) {
      return <Navigate to="/" replace />;
    }
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
}