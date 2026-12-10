import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, Plus, RefreshCw, Search } from "lucide-react";
import {
  listFoundReports,
  listLostReports,
  listMyClaims,
  listMyRecoveries,
  type ClaimPublic,
  type FoundReportPublic,
  type LostReportPublic,
  type RecoveryCasePublic,
} from "../api/client";
import {
  MonochromeDonutChart,
  MonochromeRadarChart,
  type CategoryMetric,
} from "../components/MonochromeCharts";
import { categoryLabel } from "../constants/categories";
import { useAuth } from "../context/AuthContext";

type UnifiedReport = {
  id: string;
  type: "lost" | "found";
  title: string;
  category: string;
  status: string;
  location: string;
  created_at: string;
  is_owner: boolean;
};

export function DashboardPage() {
  const { user } = useAuth();
  const [lost, setLost] = useState<LostReportPublic[]>([]);
  const [found, setFound] = useState<FoundReportPublic[]>([]);
  const [claims, setClaims] = useState<ClaimPublic[]>([]);
  const [recoveries, setRecoveries] = useState<RecoveryCasePublic[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState<"all" | "lost" | "found">("all");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [lostRes, foundRes, claimsRes, recRes] = await Promise.all([
        listLostReports({ page_size: 30 }),
        listFoundReports({ page_size: 30 }),
        listMyClaims().catch(() => [] as ClaimPublic[]),
        listMyRecoveries().catch(() => [] as RecoveryCasePublic[]),
      ]);
      setLost(lostRes.items);
      setFound(foundRes.items);
      setClaims(claimsRes);
      setRecoveries(recRes);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const unifiedReports = useMemo<UnifiedReport[]>(() => {
    const l: UnifiedReport[] = lost.map((r) => ({
      id: r.id,
      type: "lost",
      title: r.title,
      category: r.category,
      status: r.status,
      location: r.last_seen_location,
      created_at: r.created_at,
      is_owner: r.is_owner,
    }));
    const f: UnifiedReport[] = found.map((r) => ({
      id: r.id,
      type: "found",
      title: r.title,
      category: r.category,
      status: r.status,
      location: r.found_location,
      created_at: r.created_at,
      is_owner: r.is_owner,
    }));
    return [...l, ...f].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
  }, [lost, found]);

  const filteredReports = useMemo(() => {
    return unifiedReports.filter((r) => {
      if (typeFilter !== "all" && r.type !== typeFilter) return false;
      if (query.trim()) {
        const q = query.trim().toLowerCase();
        return r.title.toLowerCase().includes(q) || r.location.toLowerCase().includes(q) || r.category.toLowerCase().includes(q);
      }
      return true;
    });
  }, [unifiedReports, typeFilter, query]);

  const categoryMetrics = useMemo<CategoryMetric[]>(() => {
    const map = new Map<string, { lost: number; found: number }>();
    for (const r of lost) {
      const curr = map.get(r.category) ?? { lost: 0, found: 0 };
      curr.lost += 1;
      map.set(r.category, curr);
    }
    for (const r of found) {
      const curr = map.get(r.category) ?? { lost: 0, found: 0 };
      curr.found += 1;
      map.set(r.category, curr);
    }
    return Array.from(map.entries())
      .map(([cat, counts]) => ({ label: categoryLabel(cat), ...counts }))
      .sort((a, b) => b.lost + b.found - (a.lost + a.found))
      .slice(0, 6);
  }, [lost, found]);

  const statusSegments = useMemo(() => {
    const counts = new Map<string, number>();
    for (const r of unifiedReports) {
      counts.set(r.status, (counts.get(r.status) ?? 0) + 1);
    }
    return Array.from(counts.entries()).map(([label, value]) => ({ label, value }));
  }, [unifiedReports]);

  const secondarySegments = useMemo(() => {
    if (claims.length > 0) {
      const counts = new Map<string, number>();
      for (const c of claims) {
        counts.set(c.status, (counts.get(c.status) ?? 0) + 1);
      }
      return {
        title: "Claim Status Distribution",
        segments: Array.from(counts.entries()).map(([label, value]) => ({ label, value })),
      };
    }
    return {
      title: "Category Distribution",
      segments: categoryMetrics.map((c) => ({ label: c.label, value: c.lost + c.found })),
    };
  }, [claims, categoryMetrics]);

  const resolvedCount = unifiedReports.filter((r) => ["resolved", "recovered", "handed_over", "closed"].includes(r.status)).length;

  function progressForReport(report: UnifiedReport): number | null {
    const rec = recoveries.find((rc) => rc.lost_report_id === report.id || rc.found_report_id === report.id);
    if (rec) {
      if (rec.status === "completed") return 100;
      if (rec.status === "handover_in_progress") return 85;
      if (rec.status === "handover_scheduled") return 75;
      return 65;
    }
    const cl = claims.find((c) => c.lost_report_id === report.id || c.found_report_id === report.id);
    if (cl) {
      if (cl.status === "approved") return 60;
      if (cl.status === "under_review") return 45;
      return 30;
    }
    return null;
  }

  return (
    <main id="main-content" className="mx-auto w-full max-w-[1400px] px-4 py-6 sm:px-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#1D1D1D] pb-4">
        <div>
          <h1 className="text-lg font-medium tracking-tight text-[#F5F5F5]">
            Operations Overview{user ? ` · ${user.full_name}` : ""}
          </h1>
          <p className="text-xs text-[#71717A]">
            Live campus lost &amp; found telemetry, active reports, and recovery progress.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/report-lost"
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#F5F5F5] px-3 py-1.5 text-xs font-medium text-[#050505] hover:bg-[#E5E5E5] transition"
          >
            <Plus className="h-3.5 w-3.5" /> Report Lost
          </Link>
          <Link
            to="/report-found"
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#262626] bg-[#111111] px-3 py-1.5 text-xs font-medium text-[#F5F5F5] hover:bg-[#161616] transition"
          >
            <Plus className="h-3.5 w-3.5" /> Report Found
          </Link>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/30 bg-rose-950/20 px-4 py-3 text-xs text-rose-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* LEFT PANEL — Category Analytics */}
        <section className="lg:col-span-4 rounded-2xl border border-[#262626] bg-[#090909] p-5 space-y-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-sm font-medium text-[#F5F5F5]">Category Analytics</h2>
              <p className="text-xs text-[#71717A]">Lost vs. found volume by category</p>
            </div>
            <span className="rounded-md border border-[#262626] bg-[#111111] px-2 py-0.5 text-[11px] tabular-nums text-[#A1A1AA]">
              {unifiedReports.length} total
            </span>
          </div>

          <MonochromeRadarChart data={categoryMetrics} />

          <div className="grid grid-cols-3 gap-2 border-t border-[#1D1D1D] pt-4 text-center">
            <div className="rounded-xl border border-[#1D1D1D] bg-[#111111] p-3">
              <p className="text-base font-semibold tabular-nums text-[#F5F5F5]">{lost.length}</p>
              <p className="text-[11px] text-[#71717A]">Lost</p>
            </div>
            <div className="rounded-xl border border-[#1D1D1D] bg-[#111111] p-3">
              <p className="text-base font-semibold tabular-nums text-[#F5F5F5]">{found.length}</p>
              <p className="text-[11px] text-[#71717A]">Found</p>
            </div>
            <div className="rounded-xl border border-[#1D1D1D] bg-[#111111] p-3">
              <p className="text-base font-semibold tabular-nums text-[#F5F5F5]">{resolvedCount}</p>
              <p className="text-[11px] text-[#71717A]">Resolved</p>
            </div>
          </div>

          {categoryMetrics.length > 0 && (
            <div className="space-y-2 border-t border-[#1D1D1D] pt-4">
              {categoryMetrics.map((c) => (
                <div key={c.label} className="flex items-center justify-between text-xs">
                  <span className="truncate text-[#A1A1AA]">{c.label}</span>
                  <span className="tabular-nums text-[#71717A]">
                    <span className="text-[#F5F5F5]">{c.lost}L</span> / {c.found}F
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* CENTER PANEL — Active Reports */}
        <section className="lg:col-span-5 rounded-2xl border border-[#262626] bg-[#090909] p-5 flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <h2 className="text-sm font-medium text-[#F5F5F5]">Active Reports</h2>
              <span className="rounded-md border border-[#262626] bg-[#111111] px-2 py-0.5 text-[11px] tabular-nums text-[#A1A1AA]">
                {filteredReports.length}
              </span>
            </div>
            <button
              type="button"
              aria-label="Refresh active reports"
              onClick={() => void loadData()}
              className="inline-flex items-center gap-1 rounded-lg border border-[#262626] bg-[#111111] px-2.5 py-1 text-xs text-[#A1A1AA] hover:bg-[#161616] hover:text-[#F5F5F5] transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F5F5F5]/70"
            >
              <RefreshCw className={`h-3 w-3 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
              Refresh
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative flex-1 min-w-[180px]">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#71717A]" aria-hidden="true" />
              <input
                type="search"
                aria-label="Filter active reports"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Filter by title, location, or category..."
                className="w-full rounded-lg border border-[#262626] bg-[#111111] pl-8 pr-3 py-1.5 text-xs text-[#F5F5F5] placeholder-[#71717A] focus:border-[#52525B] focus:outline-none"
              />
            </div>
            <div role="group" aria-label="Filter by report type" className="flex rounded-lg border border-[#262626] bg-[#111111] p-0.5 text-xs">
              {(["all", "lost", "found"] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  aria-pressed={typeFilter === t}
                  onClick={() => setTypeFilter(t)}
                  className={`rounded-md px-2.5 py-1 capitalize transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F5F5F5]/70 ${
                    typeFilter === t ? "bg-[#262626] text-[#F5F5F5]" : "text-[#71717A] hover:text-[#A1A1AA]"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>

          {loading ? (
            <div className="space-y-2.5">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-20 animate-pulse rounded-xl border border-[#1D1D1D] bg-[#111111]" />
              ))}
            </div>
          ) : filteredReports.length === 0 ? (
            <div className="flex flex-1 min-h-[220px] flex-col items-center justify-center rounded-xl border border-[#1D1D1D] bg-[#0B0B0B] p-6 text-center">
              <p className="text-sm text-[#A1A1AA]">No active reports found</p>
              <p className="mt-1 text-xs text-[#71717A]">
                Create a lost or found report to start tracking items and matches.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5 max-h-[540px] overflow-y-auto pr-1">
              {filteredReports.slice(0, 20).map((r) => {
                const progress = progressForReport(r);
                return (
                  <Link
                    key={`${r.type}-${r.id}`}
                    to={`/reports/${r.type}/${r.id}`}
                    className="block rounded-xl border border-[#262626] bg-[#111111] p-3.5 hover:bg-[#161616] hover:border-[#3F3F46] transition group"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 text-[11px] text-[#71717A]">
                          <span className="uppercase tracking-wider text-[#A1A1AA]">{r.type}</span>
                          <span>·</span>
                          <span className="truncate">{categoryLabel(r.category)}</span>
                        </div>
                        <h3 className="mt-0.5 truncate text-sm font-medium text-[#F5F5F5] group-hover:text-white">
                          {r.title}
                        </h3>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <span className="rounded-md border border-[#262626] bg-[#090909] px-2 py-0.5 text-[11px] capitalize text-[#A1A1AA]">
                          {r.status.replace(/_/g, " ")}
                        </span>
                        <ArrowUpRight className="h-3.5 w-3.5 text-[#71717A] group-hover:text-[#F5F5F5]" />
                      </div>
                    </div>

                    <div className="mt-2 flex items-center justify-between text-[11px] text-[#71717A]">
                      <span className="truncate">{r.location}</span>
                      <span className="tabular-nums shrink-0">{new Date(r.created_at).toLocaleDateString()}</span>
                    </div>

                    {progress !== null && (
                      <div className="mt-2.5 space-y-1">
                        <div className="flex justify-between text-[10px] text-[#71717A]">
                          <span>Claim / Recovery progress</span>
                          <span className="tabular-nums text-[#A1A1AA]">{progress}%</span>
                        </div>
                        <div className="h-1 w-full overflow-hidden rounded-full bg-[#292929]">
                          <div className="h-full bg-[#E5E5E5]" style={{ width: `${progress}%` }} />
                        </div>
                      </div>
                    )}
                  </Link>
                );
              })}
            </div>
          )}
        </section>

        {/* RIGHT PANEL — Distribution Analytics */}
        <section className="lg:col-span-3 rounded-2xl border border-[#262626] bg-[#090909] p-5 space-y-4">
          <div>
            <h2 className="text-sm font-medium text-[#F5F5F5]">Distribution Analytics</h2>
            <p className="text-xs text-[#71717A]">Status &amp; pipeline breakdown</p>
          </div>

          <MonochromeDonutChart
            title="Report Status Distribution"
            segments={statusSegments}
            emptyLabel="No report statuses yet"
          />

          <MonochromeDonutChart
            title={secondarySegments.title}
            segments={secondarySegments.segments}
            emptyLabel="No category or claim data yet"
          />

          <div className="rounded-xl border border-[#1D1D1D] bg-[#0B0B0B] p-4 space-y-2 text-xs">
            <p className="font-medium text-[#A1A1AA]">Your Workspace</p>
            <div className="flex justify-between text-[#71717A]">
              <span>Active claims</span>
              <span className="tabular-nums text-[#F5F5F5]">{claims.length}</span>
            </div>
            <div className="flex justify-between text-[#71717A]">
              <span>Recovery cases</span>
              <span className="tabular-nums text-[#F5F5F5]">{recoveries.length}</span>
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
