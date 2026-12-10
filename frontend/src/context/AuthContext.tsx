import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import {
  ApiError,
  fetchMe,
  loginUser,
  logoutUser,
  registerUser,
  updateProfile,
  type AuthMessageResponse,
  type UserPublic,
} from "../api/client";

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

interface AuthContextValue {
  user: UserPublic | null;
  loading: boolean;
  authStatus: AuthStatus;
  backendUnavailable: boolean;
  justLoggedOut: boolean;
  clearJustLoggedOut: () => void;
  refreshSession: () => Promise<void>;
  login: (email: string, password: string) => Promise<UserPublic | null>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    campus_id?: string | null;
  }) => Promise<AuthMessageResponse>;
  logout: () => Promise<void>;
  saveProfile: (full_name: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserPublic | null>(null);
  const [authStatus, setAuthStatus] = useState<AuthStatus>("loading");
  const [backendUnavailable, setBackendUnavailable] = useState(false);
  const [justLoggedOut, setJustLoggedOut] = useState(false);

  const clearJustLoggedOut = useCallback(() => {
    setJustLoggedOut(false);
  }, []);

  const restoreSession = useCallback(async (isInitialMount: boolean) => {
    try {
      const me = await fetchMe();
      setUser(me);
      setAuthStatus("authenticated");
      setBackendUnavailable(false);
    } catch (err: unknown) {
      if (err instanceof ApiError && (err.statusCode === 401 || err.statusCode === 403)) {
        // Confirmed unauthenticated, expired, or revoked session
        setUser(null);
        setAuthStatus("unauthenticated");
        setBackendUnavailable(false);
      } else {
        // Network failure or transient 5xx: do not forcibly log out an already-authenticated user
        setBackendUnavailable(true);
        if (isInitialMount) {
          setUser((prev) => {
            if (prev) {
              setAuthStatus("authenticated");
              return prev;
            }
            setAuthStatus("unauthenticated");
            return null;
          });
        }
      }
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchMe()
      .then((me) => {
        if (!active) return;
        setUser(me);
        setAuthStatus("authenticated");
        setBackendUnavailable(false);
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiError && (err.statusCode === 401 || err.statusCode === 403)) {
          setUser(null);
          setAuthStatus("unauthenticated");
          setBackendUnavailable(false);
        } else {
          setBackendUnavailable(true);
          setUser(null);
          setAuthStatus("unauthenticated");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function refreshSession() {
    await restoreSession(false);
  }

  async function login(email: string, password: string): Promise<UserPublic | null> {
    const res = await loginUser({ email, password });
    setBackendUnavailable(false);
    setJustLoggedOut(false);
    if (res.user && res.user.status === "active") {
      setUser(res.user);
      setAuthStatus("authenticated");
      return res.user;
    }
    setUser(null);
    setAuthStatus("unauthenticated");
    return res.user;
  }

  async function register(payload: {
    full_name: string;
    email: string;
    password: string;
    campus_id?: string | null;
  }): Promise<AuthMessageResponse> {
    const res = await registerUser(payload);
    setBackendUnavailable(false);
    setJustLoggedOut(false);
    if (res.user && res.user.status === "active") {
      setUser(res.user);
      setAuthStatus("authenticated");
    } else {
      setUser(null);
      setAuthStatus("unauthenticated");
    }
    return res;
  }

  async function logout() {
    try {
      await logoutUser();
    } finally {
      setJustLoggedOut(true);
      setUser(null);
      setAuthStatus("unauthenticated");
    }
  }

  async function saveProfile(full_name: string) {
    const updated = await updateProfile(full_name);
    setUser(updated);
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        loading: authStatus === "loading",
        authStatus,
        backendUnavailable,
        justLoggedOut,
        clearJustLoggedOut,
        refreshSession,
        login,
        register,
        logout,
        saveProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}