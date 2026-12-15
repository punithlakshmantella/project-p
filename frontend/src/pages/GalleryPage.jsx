import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Check, Search, X } from "lucide-react";
import { api, extractErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useRealtime } from "../context/WebSocketContext";
import { EmptyState, ErrorState, LoadingState } from "../components/EmptyErrorState";
import { StatusBadge } from "../components/StatusBadge";

export function GalleryPage() {
  const { isStaff } = useAuth();
  const { addToast } = useToast();
  const { refreshTick } = useRealtime();

  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [labelFilter, setLabelFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedIds, setSelectedIds] = useState([]);
  const [bulkBusy, setBulkBusy] = useState(false);

  const load = useCallback(async () => {
    setError("");
    try {
      const params = { page, page_size: 12 };
      if (q.trim()) params.q = q.trim();
      if (status) params.status = status;
      if (labelFilter.trim()) params.label = labelFilter.trim();
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;
      const res = await api.get("/images", { params });
      setData(res.data);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to load gallery."));
    } finally {
      setLoading(false);
    }
  }, [page, q, status, labelFilter, dateFrom, dateTo]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const toggleSelect = (id) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const runBulk = async (action) => {
    if (selectedIds.length === 0) return;
    setBulkBusy(true);
    try {
      const res = await api.put("/bulk", {
        image_ids: selectedIds,
        action,
        reason: `Bulk ${action} from gallery`,
      });
      addToast({
        title: "Bulk Action Complete",
        message: `Updated ${res.data.updated} image(s) to ${action}d.`,
        type: "success",
      });
      setSelectedIds([]);
      load();
    } catch (err) {
      addToast({ title: "Bulk Action Failed", message: extractErrorMessage(err), type: "error" });
    } finally {
      setBulkBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Image Gallery</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Search by filename, username, status, date, tag, or Rekognition label.
          </p>
        </div>
        <Link
          to="/upload"
          className="rounded-lg bg-aws-orange px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-aws-orangeHover"
        >
          + Upload
        </Link>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative lg:col-span-2">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="search"
            value={q}
            onChange={(e) => {
              setPage(1);
              setQ(e.target.value);
            }}
            placeholder="Search filename, tag, label, user..."
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 pl-9 pr-3 py-2 text-sm"
          />
        </div>
        <select
          aria-label="Filter by status"
          value={status}
          onChange={(e) => {
            setPage(1);
            setStatus(e.target.value);
          }}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="approved">Approved</option>
          <option value="pending">Manual Review</option>
          <option value="rejected">Rejected</option>
        </select>
        <input
          type="text"
          value={labelFilter}
          onChange={(e) => {
            setPage(1);
            setLabelFilter(e.target.value);
          }}
          placeholder="Label (e.g. Suggestive)"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
        />
        <div className="flex gap-2">
          <input
            type="date"
            aria-label="From date"
            value={dateFrom}
            onChange={(e) => {
              setPage(1);
              setDateFrom(e.target.value);
            }}
            className="w-1/2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2 py-2 text-xs"
          />
          <input
            type="date"
            aria-label="To date"
            value={dateTo}
            onChange={(e) => {
              setPage(1);
              setDateTo(e.target.value);
            }}
            className="w-1/2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2 py-2 text-xs"
          />
        </div>
      </div>

      {isStaff && selectedIds.length > 0 && (
        <div className="rounded-xl bg-aws-navy text-white px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <span className="text-sm font-medium">{selectedIds.length} image(s) selected</span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={bulkBusy}
              onClick={() => runBulk("approve")}
              className="inline-flex items-center gap-1 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
            >
              <Check className="h-3.5 w-3.5" /> Approve Selected
            </button>
            <button
              type="button"
              disabled={bulkBusy}
              onClick={() => runBulk("reject")}
              className="inline-flex items-center gap-1 rounded-lg bg-rose-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-400"
            >
              <X className="h-3.5 w-3.5" /> Reject Selected
            </button>
          </div>
        </div>
      )}

      {loading ? (
        <LoadingState label="Loading gallery..." />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          title="No matching images"
          description="Try clearing search filters or upload a new image."
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {data.items.map((img) => (
              <div
                key={img.image_id}
                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm flex flex-col"
              >
                <div className="relative aspect-[4/3] bg-slate-200 dark:bg-slate-800">
                  <Link to={`/images/${img.image_id}`} className="block h-full w-full">
                    <img
                      src={img.image_url}
                      alt={img.filename}
                      className="h-full w-full object-cover"
                    />
                  </Link>
                  {isStaff && (
                    <input
                      type="checkbox"
                      aria-label={`Select ${img.filename}`}
                      checked={selectedIds.includes(img.image_id)}
                      onChange={() => toggleSelect(img.image_id)}
                      className="absolute top-2.5 left-2.5 h-4 w-4 accent-aws-orange rounded"
                    />
                  )}
                  <div className="absolute top-2.5 right-2.5">
                    <StatusBadge status={img.status} />
                  </div>
                </div>
                <div className="p-3.5 flex-1 flex flex-col justify-between">
                  <div>
                    <Link
                      to={`/images/${img.image_id}`}
                      className="text-sm font-semibold hover:text-aws-orange truncate block"
                    >
                      {img.filename}
                    </Link>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                      by {img.username} · {img.max_confidence.toFixed(1)}% max
                    </p>
                  </div>
                  {img.tags.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1">
                      {img.tags.slice(0, 3).map((t) => (
                        <span
                          key={t}
                          className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[10px] font-mono"
                        >
                          #{t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between pt-2">
            <p className="text-xs text-slate-500">
              Page {data.page} of {data.total_pages} ({data.total} total)
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={data.page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={data.page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
