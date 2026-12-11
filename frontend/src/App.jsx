import React, { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  CheckCircle2,
  Compass,
  Cpu,
  MapPin,
  PackageSearch,
  PlusCircle,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Tag,
  XCircle,
} from "lucide-react";
import { api, setAuthToken } from "./api";
import CampusMap from "./components/CampusMap";
import ClaimModal from "./components/ClaimModal";
import QrPassCard from "./components/QrPassCard";
import ReportModal from "./components/ReportModal";

export default function App() {
  const [tab, setTab] = useState("overview");
  const [user, setUser] = useState(null);
  const [meta, setMeta] = useState({ categories: [], zones: [] });
  const [analytics, setAnalytics] = useState(null);
  const [items, setItems] = useState([]);
  const [matches, setMatches] = useState([]);
  const [claims, setClaims] = useState([]);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState("");

  // Filters
  const [typeFilter, setTypeFilter] = useState("all");
  const [catFilter, setCatFilter] = useState("All");
  const [zoneFilter, setZoneFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");

  // Modals
  const [reportModalType, setReportModalType] = useState(null);
  const [claimTarget, setClaimTarget] = useState(null);
  const [selectedItem, setSelectedItem] = useState(null);

  function showToast(msg) {
    setToast(msg);
    setTimeout(() => setToast(""), 4200);
  }

  async function refreshAll(currentFilters = {}) {
    try {
      const [metaRes, analyticsRes, itemsRes, matchesRes, claimsRes] = await Promise.all([
        api.getMeta(),
        api.getAnalytics(),
        api.listItems({
          type: currentFilters.type ?? typeFilter,
          category: currentFilters.category ?? catFilter,
          zone_id: currentFilters.zone_id ?? zoneFilter,
          status: currentFilters.status ?? statusFilter,
          q: currentFilters.q ?? searchQuery,
        }),
        api.listMatches(),
        api.listClaims(),
      ]);
      setMeta(metaRes);
      setAnalytics(analyticsRes);
      setItems(itemsRes.items || []);
      setMatches(matchesRes.matches || []);
      setClaims(claimsRes.claims || []);
    } catch (err) {
      showToast(err.message || "Error loading campus data");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    async function boot() {
      try {
        const res = await api.demoSwitch("student");
        setAuthToken(res.access_token);
        setUser(res.user);
      } catch {
        // Fallback guest view
      }
      await refreshAll();
    }
    boot();
  }, []);

  useEffect(() => {
    if (!loading) {
      refreshAll();
    }
  }, [typeFilter, catFilter, zoneFilter, statusFilter]);

  async function switchRole(role) {
    try {
      const res = await api.demoSwitch(role);
      setAuthToken(res.access_token);
      setUser(res.user);
      showToast(`Switched active profile to ${res.user.name} (${res.user.role.replace("_", " ")})`);
    } catch (err) {
      showToast(err.message);
    }
  }

  async function handleSearchSubmit(e) {
    e.preventDefault();
    await refreshAll({ q: searchQuery });
  }

  async function handleConfirmMatch(matchId) {
    await api.confirmMatch(matchId);
    showToast("AI Match confirmed! Both items linked for verification.");
    await refreshAll();
  }

  async function handleDismissMatch(matchId) {
    await api.dismissMatch(matchId);
    showToast("Match dismissed from recommendations.");
    await refreshAll();
  }

  async function handleClaimDecision(claimId, status) {
    const note =
      status === "approved"
        ? "Verified ownership details; QR pickup pass issued."
        : status === "handed_over"
        ? "ID checked and item physically handed over."
        : "Verification answer did not match item records.";
    const res = await api.decideClaim(claimId, { status, reviewer_note: note });
    showToast(
      status === "approved"
        ? `Approved! Digital Pass ${res.claim.handover_code} issued.`
        : `Claim #${claimId} marked as ${status.replace("_", " ")}.`
    );
    await refreshAll();
  }

  const summary = analytics?.summary || {};
  const isStaff = user?.role === "security_staff" || user?.role === "admin";

  return (
    <div className="app-shell">
      {/* Top Bar */}
      <header className="topbar">
        <div className="brand">
          <div className="brand-logo">
            <Compass size={22} />
          </div>
          <div>
            <h1>CampusFind AI</h1>
            <p>AI-Based Smart Lost & Found System for College Campus</p>
          </div>
        </div>

        <div className="topbar-actions">
          <div className="role-switcher" title="Switch demo role to test Student vs Security workflows">
            {[
              { id: "student", label: "Student" },
              { id: "security_staff", label: "Security Desk" },
              { id: "admin", label: "Admin" },
            ].map((r) => (
              <button
                key={r.id}
                className={`role-btn ${user?.role === r.id ? "active" : ""}`}
                onClick={() => switchRole(r.id)}
              >
                {r.label}
              </button>
            ))}
          </div>

          <button className="btn btn-lost" onClick={() => setReportModalType("lost")}>
            <PlusCircle size={16} /> Report Lost
          </button>
          <button className="btn btn-found" onClick={() => setReportModalType("found")}>
            <PlusCircle size={16} /> Report Found
          </button>
        </div>
      </header>

      {/* Navigation Tabs */}
      <nav className="nav-tabs">
        <button className={`nav-tab ${tab === "overview" ? "active" : ""}`} onClick={() => setTab("overview")}>
          <Compass size={16} /> Campus Overview
        </button>
        <button className={`nav-tab ${tab === "matches" ? "active" : ""}`} onClick={() => setTab("matches")}>
          <Sparkles size={16} /> AI Match Engine <span className="tab-count">{matches.length}</span>
        </button>
        <button className={`nav-tab ${tab === "board" ? "active" : ""}`} onClick={() => setTab("board")}>
          <PackageSearch size={16} /> Lost & Found Feed <span className="tab-count">{items.length}</span>
        </button>
        <button className={`nav-tab ${tab === "claims" ? "active" : ""}`} onClick={() => setTab("claims")}>
          <ShieldCheck size={16} /> Claims & QR Passes <span className="tab-count">{claims.length}</span>
        </button>
        <button className={`nav-tab ${tab === "analytics" ? "active" : ""}`} onClick={() => setTab("analytics")}>
          <BarChart3 size={16} /> Campus Hotspots
        </button>
      </nav>

      {/* KPI Cards */}
      <section className="kpi-grid">
        <div className="kpi-card">
          <div>
            <div className="kpi-label">Active Lost Reports</div>
            <div className="kpi-value" style={{ color: "#fda4af" }}>{summary.lost_open ?? 0}</div>
            <div className="kpi-sub">Indexed for AI matching</div>
          </div>
          <div className="kpi-icon" style={{ background: "var(--lost-soft)", color: "#fda4af" }}>
            <PackageSearch size={22} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">Found Items Held</div>
            <div className="kpi-value" style={{ color: "#6ee7b7" }}>{summary.found_open ?? 0}</div>
            <div className="kpi-sub">At campus security desks</div>
          </div>
          <div className="kpi-icon" style={{ background: "var(--found-soft)", color: "#6ee7b7" }}>
            <MapPin size={22} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">AI Smart Matches</div>
            <div className="kpi-value" style={{ color: "#c7d2fe" }}>{summary.active_matches ?? 0}</div>
            <div className="kpi-sub">NLP + Vision + Campus Graph</div>
          </div>
          <div className="kpi-icon" style={{ background: "var(--primary-soft)", color: "#c7d2fe" }}>
            <Cpu size={22} />
          </div>
        </div>
        <div className="kpi-card">
          <div>
            <div className="kpi-label">Campus Recovery Rate</div>
            <div className="kpi-value" style={{ color: "#67e8f9" }}>{summary.recovery_rate ?? 0}%</div>
            <div className="kpi-sub">{summary.returned_count ?? 0} items returned / claimed</div>
          </div>
          <div className="kpi-icon" style={{ background: "rgba(6,182,212,0.16)", color: "#67e8f9" }}>
            <CheckCircle2 size={22} />
          </div>
        </div>
      </section>

      {/* TAB 1: OVERVIEW */}
      {tab === "overview" && (
        <div className="grid-2">
          <div className="panel">
            <div className="panel-header">
              <h2 className="panel-title">
                <MapPin size={18} color="#818cf8" /> Interactive Campus Hotspot Map
              </h2>
              {zoneFilter !== "all" && (
                <button className="btn btn-sm" onClick={() => setZoneFilter("all")}>
                  Clear Zone Filter
                </button>
              )}
            </div>
            <CampusMap
              zones={analytics?.zone_hotspots || []}
              selectedZone={zoneFilter}
              onSelectZone={(z) => {
                setZoneFilter(z);
                if (z !== "all") {
                  showToast(`Filtered campus feed by ${z}`);
                }
              }}
            />
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
            <div className="panel">
              <div className="panel-header">
                <h2 className="panel-title">
                  <Sparkles size={18} color="#06b6d4" /> Top AI Match Recommendations
                </h2>
                <button className="btn btn-sm" onClick={() => setTab("matches")}>
                  View All
                </button>
              </div>
              {matches.slice(0, 3).map((m) => (
                <div
                  key={m.id}
                  style={{
                    background: "var(--surface-2)",
                    borderRadius: 12,
                    padding: 12,
                    marginBottom: 10,
                    border: "1px solid var(--border)",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                    <strong style={{ fontSize: "0.88rem" }}>{m.lost_item?.title}</strong>
                    <span className="badge badge-ai">{m.score}% Match</span>
                  </div>
                  <div style={{ fontSize: "0.78rem", color: "#94a3b8", marginTop: 4 }}>
                    Matched with Found: <span style={{ color: "#6ee7b7" }}>{m.found_item?.title}</span>
                  </div>
                  <div className="reason-list">
                    {(m.reasons || []).slice(0, 2).map((r, i) => (
                      <span key={i} className="reason-pill">
                        {r}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
              {matches.length === 0 && (
                <p style={{ color: "var(--muted)", fontSize: "0.86rem" }}>No active matches yet. Report an item to run AI matching.</p>
              )}
            </div>

            <div className="panel">
              <div className="panel-header">
                <h2 className="panel-title">
                  <Activity size={18} color="#10b981" /> Live Campus Activity
                </h2>
              </div>
              {(analytics?.recent_activity || []).slice(0, 5).map((act) => (
                <div key={act.id} className="activity-item">
                  <div style={{ width: 8, height: 8, borderRadius: 99, background: "#818cf8", marginTop: 6, flexShrink: 0 }} />
                  <div>
                    <div style={{ color: "#e2e8f0" }}>{act.summary}</div>
                    <div style={{ fontSize: "0.73rem", color: "#94a3b8", marginTop: 2 }}>
                      {act.actor} • {new Date(act.created_at).toLocaleString()}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: AI MATCH ENGINE */}
      {tab === "matches" && (
        <div>
          <div className="panel-header" style={{ marginBottom: 14 }}>
            <div>
              <h2 className="panel-title">
                <Cpu size={18} color="#818cf8" /> Multi-Modal AI Match Inspector
              </h2>
              <p style={{ margin: "4px 0 0", fontSize: "0.82rem", color: "var(--muted)" }}>
                Scores combine TF-IDF & Fuzzy NLP (45%), Computer Vision dHash & Color Histogram (25%), Category (15%), Campus Graph Proximity (10%), and Time Window (5%).
              </p>
            </div>
            <button className="btn btn-sm" onClick={() => refreshAll()}>
              <RefreshCw size={14} /> Refresh
            </button>
          </div>

          {matches.map((m) => (
            <div key={m.id} className="match-card">
              <div className="match-pair">
                <div className="match-side">
                  {m.lost_item?.image_url && <img src={m.lost_item.image_url} alt={m.lost_item.title} />}
                  <div>
                    <span className="badge badge-lost">Lost Report</span>
                    <div style={{ fontWeight: 700, marginTop: 5 }}>{m.lost_item?.title}</div>
                    <div style={{ fontSize: "0.78rem", color: "#94a3b8", marginTop: 2 }}>
                      {m.lost_item?.zone_short} • {m.lost_item?.color || m.lost_item?.dominant_color} • By {m.lost_item?.reporter_name}
                    </div>
                  </div>
                </div>

                <div className="score-ring">
                  <strong>{m.score}%</strong>
                  <span>AI Confidence</span>
                </div>

                <div className="match-side">
                  {m.found_item?.image_url && <img src={m.found_item.image_url} alt={m.found_item.title} />}
                  <div>
                    <span className="badge badge-found">Found Item</span>
                    <div style={{ fontWeight: 700, marginTop: 5 }}>{m.found_item?.title}</div>
                    <div style={{ fontSize: "0.78rem", color: "#94a3b8", marginTop: 2 }}>
                      {m.found_item?.zone_short} • {m.found_item?.color || m.found_item?.dominant_color} • {m.found_item?.location_detail}
                    </div>
                  </div>
                </div>
              </div>

              <div className="score-bars">
                {[
                  { label: "NLP Text & Synonyms", val: m.text_score },
                  { label: "CV Color & dHash", val: m.visual_score },
                  { label: "Category Match", val: m.category_score },
                  { label: "Campus Proximity", val: m.location_score },
                  { label: "Time Window", val: m.temporal_score },
                ].map((bar) => (
                  <div key={bar.label} className="bar-box">
                    <div className="bar-label">
                      <span>{bar.label}</span>
                      <strong>{bar.val}%</strong>
                    </div>
                    <div className="bar-track">
                      <div className="bar-fill" style={{ width: `${Math.min(100, bar.val)}%` }} />
                    </div>
                  </div>
                ))}
              </div>

              <div className="reason-list">
                {(m.reasons || []).map((r, idx) => (
                  <span key={idx} className="reason-pill">
                    {r}
                  </span>
                ))}
              </div>

              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "flex-end", gap: 8, marginTop: 12 }}>
                <span className={`badge ${m.status === "confirmed" ? "badge-found" : "badge-amber"}`}>
                  Status: {m.status}
                </span>
                <button
                  className="btn btn-sm btn-found"
                  onClick={() => setClaimTarget({ item: m.found_item, matchedItemId: m.lost_item.id })}
                >
                  <ShieldCheck size={14} /> Claim Matched Item
                </button>
                {m.status !== "confirmed" && (
                  <button className="btn btn-sm btn-primary" onClick={() => handleConfirmMatch(m.id)}>
                    <CheckCircle2 size={14} /> Confirm Match
                  </button>
                )}
                <button className="btn btn-sm" onClick={() => handleDismissMatch(m.id)}>
                  <XCircle size={14} /> Dismiss
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* TAB 3: LOST & FOUND FEED */}
      {tab === "board" && (
        <div>
          <form className="filter-bar" onSubmit={handleSearchSubmit}>
            <div style={{ position: "relative", flex: "1 1 240px", display: "flex" }}>
              <input
                className="input"
                style={{ width: "100%", paddingLeft: 34 }}
                placeholder="Search items, brands, colors, tags..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
              <Search size={15} style={{ position: "absolute", left: 11, top: 11, color: "#94a3b8" }} />
            </div>

            <select className="select" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
              <option value="all">All Reports (Lost & Found)</option>
              <option value="lost">Lost Only</option>
              <option value="found">Found Only</option>
            </select>

            <select className="select" value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
              <option value="All">All Categories</option>
              {meta.categories.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>

            <select className="select" value={zoneFilter} onChange={(e) => setZoneFilter(e.target.value)}>
              <option value="all">All Campus Zones</option>
              {meta.zones.map((z) => (
                <option key={z.id} value={z.id}>{z.short}</option>
              ))}
            </select>

            <select className="select" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="all">All Statuses</option>
              <option value="open">Open</option>
              <option value="matched">Matched</option>
              <option value="claimed">Claimed</option>
              <option value="returned">Returned</option>
            </select>

            <button type="submit" className="btn btn-primary btn-sm">
              Search
            </button>
          </form>

          <div className="items-grid">
            {items.map((item) => (
              <div key={item.id} className="item-card">
                <div className="item-thumb">
                  {item.image_url ? (
                    <img src={item.image_url} alt={item.title} />
                  ) : (
                    <div style={{ height: "100%", display: "grid", placeItems: "center", color: "#64748b" }}>
                      No Image Uploaded
                    </div>
                  )}
                  <div className="item-thumb-badges">
                    <span className={`badge ${item.type === "lost" ? "badge-lost" : "badge-found"}`}>
                      {item.type}
                    </span>
                    <span className="badge badge-muted">{item.status}</span>
                  </div>
                </div>

                <div className="item-body">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                    <h3 className="item-title">{item.title}</h3>
                    {item.match_count > 0 && (
                      <span className="badge badge-ai" title="AI Matches Found">
                        {item.match_count} AI
                      </span>
                    )}
                  </div>
                  <p className="item-desc">{item.description}</p>

                  <div className="item-meta">
                    <span><MapPin size={13} /> {item.zone_short}</span>
                    <span><Tag size={13} /> {item.category}</span>
                    {(item.color || item.dominant_color) && (
                      <span>● {item.color || item.dominant_color}</span>
                    )}
                  </div>

                  <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                    <button
                      className="btn btn-sm"
                      style={{ flex: 1, justifyContent: "center" }}
                      onClick={async () => {
                        const detail = await api.getItem(item.id);
                        setSelectedItem(detail);
                      }}
                    >
                      Inspect AI & Details
                    </button>
                    {item.type === "found" && item.status !== "returned" && (
                      <button
                        className="btn btn-sm btn-found"
                        onClick={() => setClaimTarget({ item, matchedItemId: null })}
                      >
                        Claim
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: CLAIMS & QR PASSES */}
      {tab === "claims" && (
        <div className="panel">
          <div className="panel-header">
            <h2 className="panel-title">
              <ShieldCheck size={18} color="#10b981" /> Ownership Claims & Digital Handover Desk
            </h2>
            <span className="badge badge-ai">
              Active Role: {user?.role?.replace("_", " ") || "student"}
            </span>
          </div>

          {claims.map((c) => (
            <div
              key={c.id}
              style={{
                background: "var(--surface-2)",
                border: "1px solid var(--border)",
                borderRadius: 14,
                padding: 16,
                marginBottom: 12,
              }}
            >
              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 10 }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: "0.96rem" }}>
                    {c.item?.title || `Item #${c.item_id}`}
                  </div>
                  <div style={{ fontSize: "0.8rem", color: "#94a3b8", marginTop: 3 }}>
                    Claimant: <strong style={{ color: "#e2e8f0" }}>{c.claimant_name}</strong> • Zone:{" "}
                    {c.item?.zone_name}
                  </div>
                </div>
                <span
                  className={`badge ${
                    c.status === "handed_over" || c.status === "approved"
                      ? "badge-found"
                      : c.status === "rejected"
                      ? "badge-lost"
                      : "badge-amber"
                  }`}
                >
                  {c.status.replace("_", " ")}
                </span>
              </div>

              <div style={{ marginTop: 10, fontSize: "0.84rem", color: "#cbd5e1" }}>
                <strong>Verification Answer:</strong> {c.verification_answer}
              </div>
              {c.proof_note && (
                <div style={{ marginTop: 4, fontSize: "0.8rem", color: "#94a3b8" }}>
                  <strong>Proof Note:</strong> {c.proof_note}
                </div>
              )}

              {c.handover_code && (
                <QrPassCard
                  code={c.handover_code}
                  itemTitle={c.item?.title || "Campus Item"}
                  zoneName={c.item?.location_detail || c.item?.zone_name}
                />
              )}

              {isStaff && c.status === "pending" && (
                <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
                  <button className="btn btn-sm btn-found" onClick={() => handleClaimDecision(c.id, "approved")}>
                    <CheckCircle2 size={14} /> Approve & Issue QR Pass
                  </button>
                  <button className="btn btn-sm btn-lost" onClick={() => handleClaimDecision(c.id, "rejected")}>
                    <XCircle size={14} /> Reject
                  </button>
                </div>
              )}

              {isStaff && c.status === "approved" && (
                <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
                  <button className="btn btn-sm btn-primary" onClick={() => handleClaimDecision(c.id, "handed_over")}>
                    <CheckCircle2 size={14} /> Confirm Physical Handover
                  </button>
                </div>
              )}

              {!isStaff && c.status === "pending" && (
                <div style={{ fontSize: "0.76rem", color: "#fcd34d", marginTop: 10 }}>
                  Switch top role selector to "Security Desk" or "Admin" to review & approve this claim.
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* TAB 5: ANALYTICS */}
      {tab === "analytics" && (
        <div className="grid-2">
          <div className="panel">
            <div className="panel-header">
              <h2 className="panel-title">
                <MapPin size={18} color="#f43f5e" /> Zone-wise Lost & Found Hotspots
              </h2>
            </div>
            {(analytics?.zone_hotspots || []).map((z) => {
              const maxVal = Math.max(1, ...(analytics?.zone_hotspots || []).map((x) => x.total));
              return (
                <div key={z.zone_id} style={{ marginBottom: 12 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem", marginBottom: 4 }}>
                    <span>{z.name}</span>
                    <span style={{ color: "#94a3b8" }}>
                      <strong style={{ color: "#fda4af" }}>{z.lost}L</strong> /{" "}
                      <strong style={{ color: "#6ee7b7" }}>{z.found}F</strong>
                    </span>
                  </div>
                  <div className="bar-track" style={{ height: 8 }}>
                    <div
                      className="bar-fill"
                      style={{
                        width: `${(z.total / maxVal) * 100}%`,
                        background: "linear-gradient(90deg, #f43f5e, #10b981)",
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <div className="panel">
            <div className="panel-header">
              <h2 className="panel-title">
                <BarChart3 size={18} color="#818cf8" /> Category Breakdown
              </h2>
            </div>
            {(analytics?.category_breakdown || []).map((c) => {
              const total = Math.max(1, summary.total_items || 1);
              return (
                <div key={c.category} style={{ marginBottom: 12 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.83rem", marginBottom: 4 }}>
                    <span>{c.category}</span>
                    <strong>{c.count} items</strong>
                  </div>
                  <div className="bar-track" style={{ height: 8 }}>
                    <div className="bar-fill" style={{ width: `${(c.count / total) * 100}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Report Modal */}
      {reportModalType && (
        <ReportModal
          initialType={reportModalType}
          categories={meta.categories}
          zones={meta.zones}
          onClose={() => setReportModalType(null)}
          onCreated={async (res) => {
            setReportModalType(null);
            showToast(
              res.match_count > 0
                ? `Submitted! AI found ${res.match_count} potential match(es) right away.`
                : "Report submitted and indexed for AI matching."
            );
            await refreshAll();
            if (res.match_count > 0) setTab("matches");
          }}
        />
      )}

      {/* Claim Modal */}
      {claimTarget && (
        <ClaimModal
          item={claimTarget.item}
          matchedItemId={claimTarget.matchedItemId}
          onClose={() => setClaimTarget(null)}
          onSubmitted={async () => {
            setClaimTarget(null);
            showToast("Ownership claim submitted to Campus Security Desk!");
            await refreshAll();
            setTab("claims");
          }}
        />
      )}

      {/* Item Detail Modal */}
      {selectedItem && (
        <div className="modal-backdrop" onClick={() => setSelectedItem(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="panel-header">
              <h2 className="panel-title">{selectedItem.item.title}</h2>
              <button className="btn btn-sm" onClick={() => setSelectedItem(null)}>Close</button>
            </div>
            {selectedItem.item.image_url && (
              <img
                src={selectedItem.item.image_url}
                alt={selectedItem.item.title}
                style={{ width: "100%", maxHeight: 230, objectFit: "cover", borderRadius: 12, marginBottom: 12 }}
              />
            )}
            <p style={{ fontSize: "0.88rem", color: "#cbd5e1", lineHeight: 1.5 }}>
              {selectedItem.item.description}
            </p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8, margin: "10px 0" }}>
              <span className="badge badge-ai">Zone: {selectedItem.item.zone_name}</span>
              <span className="badge badge-muted">Color: {selectedItem.item.color || selectedItem.item.dominant_color}</span>
              {selectedItem.item.dhash && <span className="badge badge-muted">CV dHash: {selectedItem.item.dhash}</span>}
            </div>

            <h4 style={{ margin: "14px 0 8px" }}>AI Suggested Matches ({selectedItem.matches.length})</h4>
            {selectedItem.matches.map((m) => (
              <div
                key={m.id}
                style={{
                  background: "var(--surface-2)",
                  padding: 10,
                  borderRadius: 10,
                  marginBottom: 8,
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <div>
                  <div style={{ fontWeight: 700, fontSize: "0.86rem" }}>{m.other_item?.title}</div>
                  <div style={{ fontSize: "0.75rem", color: "#94a3b8" }}>{(m.reasons || [])[0]}</div>
                </div>
                <span className="badge badge-ai">{m.score}%</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
