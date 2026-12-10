import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { fetchHealth } from "./api/client";

describe("LostLens Stage 2 Frontend", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.history.pushState({}, "", "/");
  });

  function mockUnauthenticatedHealthOk() {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve({ ok: false, status: 401, json: async () => ({ detail: "Unauthorized" }) });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({
            status: "ok",
            service: "LostLens API",
            version: "0.1.0",
            environment: "development",
          }),
        });
      })
    );
  }

  it("renders LostLens branding and tagline", () => {
    mockUnauthenticatedHealthOk();
    render(<App />);
    expect(screen.getByRole("heading", { name: "LostLens" })).toBeInTheDocument();
    expect(screen.getAllByText("Lost less. Found faster.").length).toBeGreaterThan(0);
  });

  it("displays connected status when backend health succeeds", async () => {
    mockUnauthenticatedHealthOk();
    render(<App />);
    await waitFor(() => {
      expect(screen.getByTestId("backend-status")).toHaveTextContent("Backend: ok (v0.1.0)");
    });
  });

  it("handles backend unavailability gracefully", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("Network error")));
    render(<App />);
    await waitFor(() => {
      expect(screen.getByTestId("backend-status")).toHaveTextContent("Backend: unavailable");
    });
  });

  it("fetchHealth throws ApiError on non-ok response", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 503 }));
    await expect(fetchHealth("http://localhost:8000/api/v1")).rejects.toThrow(
      "Health check failed with status 503"
    );
  });

  it("redirects unauthenticated user from /profile to /login", async () => {
    mockUnauthenticatedHealthOk();
    window.history.pushState({}, "", "/profile");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign in to LostLens" })).toBeInTheDocument();
    });
  });

  it("validates login form before submitting", async () => {
    mockUnauthenticatedHealthOk();
    window.history.pushState({}, "", "/login");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Email and password are required.");
  });

  it("validates registration form password length", async () => {
    mockUnauthenticatedHealthOk();
    window.history.pushState({}, "", "/register");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByLabelText("Display name")).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText("Display name"), { target: { value: "Alex Rivera" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "alex@campus.edu" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "short" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Password must be at least 8 characters.");
  });

  it("renders My Ownership Claims empty state for authenticated user", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              id: "u1",
              email: "alex@campus.edu",
              full_name: "Alex Rivera",
              role: "student",
              campus_id: "north",
              status: "active",
              email_verified: true,
              created_at: new Date().toISOString(),
            }),
          });
        }
        if (url.endsWith("/claims")) {
          return Promise.resolve({ ok: true, json: async () => [] });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({
            status: "ok",
            service: "LostLens API",
            version: "0.1.0",
            environment: "development",
          }),
        });
      })
    );

    window.history.pushState({}, "", "/claims");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "My Ownership Claims" })).toBeInTheDocument();
      expect(screen.getByText(/have not submitted any ownership claims yet/i)).toBeInTheDocument();
    });
  });

  it("renders Item Recovery Coordination empty state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              id: "u1",
              email: "alex@campus.edu",
              full_name: "Alex Rivera",
              role: "student",
              campus_id: "north",
              status: "active",
              email_verified: true,
              created_at: new Date().toISOString(),
            }),
          });
        }
        if (url.endsWith("/recovery")) {
          return Promise.resolve({ ok: true, json: async () => [] });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({
            status: "ok",
            service: "LostLens API",
            version: "0.1.0",
            environment: "development",
          }),
        });
      })
    );

    window.history.pushState({}, "", "/recovery");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Item Recovery Coordination" })).toBeInTheDocument();
      expect(screen.getByText(/No active recovery cases yet/i)).toBeInTheDocument();
    });
  });

  it("renders 3-panel monochrome dashboard empty state cleanly", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              id: "u1",
              email: "alex@campus.edu",
              full_name: "Alex Rivera",
              role: "student",
              campus_id: "north",
              status: "active",
              email_verified: true,
              created_at: new Date().toISOString(),
            }),
          });
        }
        if (url.includes("/reports/lost") || url.includes("/reports/found")) {
          return Promise.resolve({ ok: true, json: async () => ({ items: [], total: 0, page: 1, page_size: 30 }) });
        }
        if (url.endsWith("/claims") || url.endsWith("/recovery")) {
          return Promise.resolve({ ok: true, json: async () => [] });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({ status: "ok", service: "LostLens API", version: "0.1.0", environment: "development" }),
        });
      })
    );

    window.history.pushState({}, "", "/dashboard");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Category Analytics" })).toBeInTheDocument();
      expect(screen.getByRole("heading", { name: "Active Reports" })).toBeInTheDocument();
      expect(screen.getByRole("heading", { name: "Distribution Analytics" })).toBeInTheDocument();
      expect(screen.getByText("No active reports found")).toBeInTheDocument();
    });
  });

  it("renders dashboard radar chart, donut charts, and filtered reports from API data", async () => {
    const now = new Date().toISOString();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              id: "u1",
              email: "alex@campus.edu",
              full_name: "Alex Rivera",
              role: "student",
              campus_id: "north",
              status: "active",
              email_verified: true,
              created_at: now,
            }),
          });
        }
        if (url.includes("/reports/lost")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              items: [
                {
                  id: "l1",
                  title: "Matte Laptop Sleeve",
                  category: "electronics",
                  status: "open",
                  last_seen_location: "Library 2F",
                  created_at: now,
                  is_owner: true,
                },
                {
                  id: "l2",
                  title: "Campus Keychain",
                  category: "keys",
                  status: "open",
                  last_seen_location: "Student Union",
                  created_at: now,
                  is_owner: false,
                },
              ],
              total: 2,
              page: 1,
              page_size: 30,
            }),
          });
        }
        if (url.includes("/reports/found")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              items: [
                {
                  id: "f1",
                  title: "Canvas Backpack",
                  category: "bags",
                  status: "resolved",
                  found_location: "Science Hall",
                  created_at: now,
                  is_owner: false,
                },
              ],
              total: 1,
              page: 1,
              page_size: 30,
            }),
          });
        }
        if (url.endsWith("/claims")) {
          return Promise.resolve({
            ok: true,
            json: async () => [
              {
                id: "c1",
                lost_report_id: "l1",
                found_report_id: "f1",
                status: "under_review",
              },
            ],
          });
        }
        if (url.endsWith("/recovery")) {
          return Promise.resolve({ ok: true, json: async () => [] });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({ status: "ok", service: "LostLens API", version: "0.1.0", environment: "development" }),
        });
      })
    );

    window.history.pushState({}, "", "/dashboard");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("img", { name: "Category analytics radar chart" })).toBeInTheDocument();
      expect(screen.getByRole("img", { name: "Report Status Distribution" })).toBeInTheDocument();
      expect(screen.getByRole("img", { name: "Claim Status Distribution" })).toBeInTheDocument();
      expect(screen.getByText("Matte Laptop Sleeve")).toBeInTheDocument();
      expect(screen.getAllByText("45%")).toHaveLength(2);
    });
  });

  it("Case 1 & 3: renders loading screen while checking auth, then animated landing page for unauthenticated or expired sessions", async () => {
    let resolveMe!: (val: unknown) => void;
    const mePromise = new Promise((res) => {
      resolveMe = res;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) return mePromise;
        return Promise.resolve({
          ok: true,
          json: async () => ({ status: "ok", service: "LostLens API", version: "0.1.0", environment: "development" }),
        });
      })
    );

    render(<App />);
    expect(screen.getByTestId("auth-loading-screen")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Get Started/i })).not.toBeInTheDocument();

    resolveMe({ ok: false, status: 401, json: async () => ({ detail: "Expired token" }) });
    await waitFor(() => {
      expect(screen.getByRole("link", { name: /Get Started/i })).toHaveAttribute("href", "/register");
      expect(screen.getByRole("link", { name: "Login" })).toHaveAttribute("href", "/login");
      expect(screen.getByRole("button", { name: /Explore How It Works/i })).toBeInTheDocument();
    });
  });

  it("Case 2: redirects returning authenticated user from / directly to /dashboard without flashing landing page", async () => {
    const now = new Date().toISOString();
    let resolveMe!: (val: unknown) => void;
    const mePromise = new Promise((res) => {
      resolveMe = res;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) return mePromise;
        if (url.includes("/reports/lost") || url.includes("/reports/found")) {
          return Promise.resolve({ ok: true, json: async () => ({ items: [], total: 0, page: 1, page_size: 30 }) });
        }
        if (url.endsWith("/claims") || url.endsWith("/recovery")) {
          return Promise.resolve({ ok: true, json: async () => [] });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({ status: "ok", service: "LostLens API", version: "0.1.0", environment: "development" }),
        });
      })
    );

    render(<App />);
    expect(screen.getByTestId("auth-loading-screen")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Get Started/i })).not.toBeInTheDocument();

    resolveMe({
      ok: true,
      json: async () => ({
        id: "u1",
        email: "alex@campus.edu",
        full_name: "Alex Rivera",
        role: "student",
        campus_id: "north",
        status: "active",
        email_verified: true,
        created_at: now,
      }),
    });

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Category Analytics" })).toBeInTheDocument();
      expect(window.location.pathname).toBe("/dashboard");
    });
  });

  it("Case 4: restores original protected route after login or defaults to /dashboard", async () => {
    const now = new Date().toISOString();
    let authed = false;
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve(
            authed
              ? {
                  ok: true,
                  json: async () => ({
                    id: "u1",
                    email: "alex@campus.edu",
                    full_name: "Alex Rivera",
                    role: "student",
                    campus_id: "north",
                    status: "active",
                    email_verified: true,
                    created_at: now,
                  }),
                }
              : { ok: false, status: 401, json: async () => ({ detail: "Unauthorized" }) }
          );
        }
        if (url.endsWith("/auth/login")) {
          authed = true;
          return Promise.resolve({
            ok: true,
            json: async () => ({
              message: "Login successful",
              user: {
                id: "u1",
                email: "alex@campus.edu",
                full_name: "Alex Rivera",
                role: "student",
                campus_id: "north",
                status: "active",
                email_verified: true,
                created_at: now,
              },
            }),
          });
        }
        if (url.endsWith("/claims")) {
          return Promise.resolve({ ok: true, json: async () => [] });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({ status: "ok", service: "LostLens API", version: "0.1.0", environment: "development" }),
        });
      })
    );

    window.history.pushState({}, "", "/claims");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Sign in to LostLens" })).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "alex@campus.edu" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "ValidPassword123!" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "My Ownership Claims" })).toBeInTheDocument();
      expect(window.location.pathname).toBe("/claims");
    });
  });

  it("Case 5: blocks dashboard redirect when registration requires pending verification", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve({ ok: false, status: 401, json: async () => ({ detail: "Unauthorized" }) });
        }
        if (url.endsWith("/auth/register")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              message: "Please verify your campus email before accessing the dashboard.",
              user: {
                id: "u2",
                email: "new@campus.edu",
                full_name: "New User",
                role: "student",
                campus_id: "north",
                status: "pending_verification",
                email_verified: false,
                created_at: new Date().toISOString(),
              },
            }),
          });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({ status: "ok", service: "LostLens API", version: "0.1.0", environment: "development" }),
        });
      })
    );

    window.history.pushState({}, "", "/register");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByLabelText("Display name")).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText("Display name"), { target: { value: "New User" } });
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "new@campus.edu" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "StrongPass123!" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/verify your campus email/i);
      expect(window.location.pathname).toBe("/register");
    });
  });

  it("Case 6: logs out to landing page and prevents browser back from exposing protected routes", async () => {
    const now = new Date().toISOString();
    let authed = true;
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve(
            authed
              ? {
                  ok: true,
                  json: async () => ({
                    id: "u1",
                    email: "alex@campus.edu",
                    full_name: "Alex Rivera",
                    role: "student",
                    campus_id: "north",
                    status: "active",
                    email_verified: true,
                    created_at: now,
                  }),
                }
              : { ok: false, status: 401, json: async () => ({ detail: "Unauthorized" }) }
          );
        }
        if (url.endsWith("/auth/logout")) {
          authed = false;
          return Promise.resolve({ ok: true, json: async () => ({ message: "Logged out", user: null }) });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({ status: "ok", service: "LostLens API", version: "0.1.0", environment: "development" }),
        });
      })
    );

    window.history.pushState({}, "", "/profile");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Your Profile" })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Log out" }));
    await waitFor(() => {
      expect(screen.getByRole("link", { name: /Get Started/i })).toBeInTheDocument();
      expect(window.location.pathname).toBe("/");
    });
  });

  it("provides accessible landmarks, skip link, aria-current, and dashboard filter controls", async () => {
    const now = new Date().toISOString();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              id: "u1",
              email: "alex@campus.edu",
              full_name: "Alex Rivera",
              role: "student",
              campus_id: "north",
              status: "active",
              email_verified: true,
              created_at: now,
            }),
          });
        }
        if (url.includes("/reports/lost")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              items: [
                {
                  id: "l1",
                  title: "Matte Laptop Sleeve",
                  category: "electronics",
                  status: "open",
                  last_seen_location: "Library 2F",
                  created_at: now,
                  is_owner: true,
                },
              ],
              total: 1,
              page: 1,
              page_size: 30,
            }),
          });
        }
        if (url.includes("/reports/found")) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              items: [
                {
                  id: "f1",
                  title: "Canvas Backpack",
                  category: "bags_backpacks",
                  status: "available",
                  found_location: "Science Hall",
                  created_at: now,
                  is_owner: false,
                },
              ],
              total: 1,
              page: 1,
              page_size: 30,
            }),
          });
        }
        if (url.endsWith("/claims") || url.endsWith("/recovery")) {
          return Promise.resolve({ ok: true, json: async () => [] });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({ status: "ok", service: "LostLens API", version: "0.1.0", environment: "development" }),
        });
      })
    );

    window.history.pushState({}, "", "/dashboard");
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("link", { name: "Skip to main content" })).toHaveAttribute("href", "#main-content");
      expect(screen.getByRole("navigation", { name: "Primary navigation" })).toBeInTheDocument();
      expect(screen.getByRole("link", { name: /Dashboard/i })).toHaveAttribute("aria-current", "page");
      expect(screen.getByRole("searchbox", { name: "Filter active reports" })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "lost" })).toHaveAttribute("aria-pressed", "false");
    });

    fireEvent.click(screen.getByRole("button", { name: "lost" }));
    expect(screen.getByRole("button", { name: "lost" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("Matte Laptop Sleeve")).toBeInTheDocument();
    expect(screen.queryByText("Canvas Backpack")).not.toBeInTheDocument();
  });

  it("supports Explore How It Works smooth scroll and main landmark on auth routes", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((url: string) => {
        if (url.endsWith("/auth/me")) {
          return Promise.resolve({ ok: false, status: 401, json: async () => ({ detail: "Unauthorized" }) });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({ status: "ok", service: "LostLens API", version: "0.1.0", environment: "development" }),
        });
      })
    );

    const scrollMock = vi.fn();
    Element.prototype.scrollIntoView = scrollMock;

    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Explore How It Works/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Explore How It Works/i }));
    expect(scrollMock).toHaveBeenCalledWith({ behavior: "smooth" });

    fireEvent.click(screen.getByRole("link", { name: "Login" }));
    await waitFor(() => {
      expect(screen.getByRole("main")).toHaveAttribute("id", "main-content");
    });
  });
});
