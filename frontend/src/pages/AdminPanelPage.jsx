import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Check, X } from "lucide-react";
import { api, extractErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useRealtime } from "../context/WebSocketContext";
import { EmptyState, ErrorState, LoadingState } from "../components/EmptyErrorState";
import { StatusBadge } from "../components/StatusBadge";

export function AdminPanelPage() {
  const { isAdmin } = useAuth();
  const { addToast } = useToast();
  const { refreshTick } = useRealtime();

  const [tab, setTab] = useState("queue");
  const [queueImages, setQueueImages] = useState([]);
  const [allImages, setAllImages] = useState([]);
  const [users, setUsers] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const [qRes, allRes] = await Promise.all([
        api.get("/images", { params: { status: "pending", page_size: 50 } }),
        api.get("/images", { params: { page_size: 50 } }),
      ]);
      setQueueImages(qRes.data.items || []);
      setAllImages(allRes.data.items || []);

      if (isAdmin) {
        const [uRes, aRes] = await Promise.all([api.get("/users"), api.get("/audit")]);
        setUsers(uRes.data || []);
        setAuditLogs(aRes.data.items || []);
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to load admin console data."));
    } finally {
      setLoading(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const reviewImage = async (id, action) => {
    try {
      await api.put(`/${action}/${id}`, {});
      addToast({ title: `Image ${action}d`, message: "Moderation queue updated.", type: "success" });
      load();
    } catch (err) {
      addToast({ title: "Action failed", message: extractErrorMessage(err), type: "error" });
    }
  };

  const changeRole = async (userId, role) => {
    try {
      await api.put(`/users/${userId}/role`, { role });
      addToast({ title: "Role updated", message: `User assigned '${role}'.`, type: "success" });
      load();
    } catch (err) {
      addToast({ title: "Role change failed", message: extractErrorMessage(err), type: "error" });
    }
  };

  const tabs = [
    { id: "queue", label: `Review Queue (${queueImages.length})` },
    { id: "all", label: `All Images (${allImages.length})` },
    ...(isAdmin
      ? [
          { id: "users", label: `Users (${users.length})` },
          { id: "audit", label: "Audit Logs" },
        ]
      : []),
  ];

  if (loading) return <LoadingState label="Loading moderation & admin console..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Moderation &amp; Admin Panel</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Review flagged assets, manage user RBAC roles, and inspect DynamoDB audit trails.
        </p>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-2">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-3.5 py-2 rounded-lg text-sm font-semibold transition-colors ${
              tab === t.id
                ? "bg-aws-orange text-slate-950"
                : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "queue" && (
        <div className="space-y-3">
          {queueImages.length === 0 ? (
            <EmptyState
              title="Manual review queue is clear"
              description="Images scoring 70-90% confidence or hitting service outages appear here."
            />
          ) : (
            queueImages.map((img) => (
              <div
                key={img.image_id}
                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <img
                    src={img.image_url}
                    alt={img.filename}
                    className="h-16 w-16 rounded-lg object-cover shrink-0"
                  />
                  <div className="min-w-0">
                    <Link
                      to={`/images/${img.image_id}`}
                      className="text-sm font-semibold hover:text-aws-orange truncate block"
                    >
                      {img.filename}
                    </Link>
                    <p className="text-xs text-slate-500">{img.decision_reason}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => reviewImage(img.image_id, "approve")}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    <Check className="h-3.5 w-3.5" /> Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => reviewImage(img.image_id, "reject")}
                    className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
                  >
                    <X className="h-3.5 w-3.5" /> Reject
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "all" && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-950 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">File</th>
                <th className="px-4 py-3">Owner</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Max Conf.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {allImages.map((img) => (
                <tr key={img.image_id}>
                  <td className="px-4 py-3 font-medium">
                    <Link to={`/images/${img.image_id}`} className="hover:text-aws-orange">
                      {img.filename}
                    </Link>
                  </td>
                  <td className="px-4 py-3">{img.username}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={img.status} />
                  </td>
                  <td className="px-4 py-3 font-mono">{img.max_confidence.toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "users" && isAdmin && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-950 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Username</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {users.map((u) => (
                <tr key={u.user_id}>
                  <td className="px-4 py-3 font-medium">{u.username}</td>
                  <td className="px-4 py-3">{u.email}</td>
                  <td className="px-4 py-3">
                    <select
                      aria-label={`Role for ${u.email}`}
                      value={u.role}
                      onChange={(e) => changeRole(u.user_id, e.target.value)}
                      className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1 text-xs font-medium"
                    >
                      <option value="user">user</option>
                      <option value="moderator">moderator</option>
                      <option value="admin">admin</option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "audit" && isAdmin && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 dark:bg-slate-950 uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Target</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800 font-mono">
              {auditLogs.map((log) => (
                <tr key={log.audit_id}>
                  <td className="px-4 py-2.5">{String(log.timestamp).slice(0, 19)}</td>
                  <td className="px-4 py-2.5 font-semibold text-aws-orange">{log.event}</td>
                  <td className="px-4 py-2.5">{log.actor_email}</td>
                  <td className="px-4 py-2.5 truncate max-w-[180px]">{log.target_id || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
