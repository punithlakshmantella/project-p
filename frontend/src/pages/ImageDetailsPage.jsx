import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Check, Download, Plus, Tag, Trash2, X } from "lucide-react";
import { api, extractErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useRealtime } from "../context/WebSocketContext";
import { ErrorState, LoadingState } from "../components/EmptyErrorState";
import { StatusBadge } from "../components/StatusBadge";

export function ImageDetailsPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user, isStaff, isAdmin } = useAuth();
  const { addToast } = useToast();
  const { refreshTick } = useRealtime();

  const [image, setImage] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [tagInput, setTagInput] = useState("");
  const [tags, setTags] = useState([]);
  const [reviewNote, setReviewNote] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError("");
    try {
      const res = await api.get(`/image/${id}`);
      setImage(res.data);
      setTags(res.data.tags || []);
    } catch (err) {
      setError(extractErrorMessage(err, "Image not found or you do not have access."));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const handleReview = async (action) => {
    setBusy(true);
    try {
      const res = await api.put(`/${action}/${id}`, { reason: reviewNote || undefined });
      setImage(res.data);
      setReviewNote("");
      addToast({ title: `Image ${action}d`, message: res.data.decision_reason, type: "success" });
    } catch (err) {
      addToast({ title: "Review failed", message: extractErrorMessage(err), type: "error" });
    } finally {
      setBusy(false);
    }
  };

  const handleSaveTags = async (nextTags) => {
    try {
      const res = await api.put(`/image/${id}/tags`, { tags: nextTags });
      setImage(res.data);
      setTags(res.data.tags);
      addToast({ title: "Tags updated", message: "Saved tags to DynamoDB.", type: "success" });
    } catch (err) {
      addToast({ title: "Tag update failed", message: extractErrorMessage(err), type: "error" });
    }
  };

  const addTag = () => {
    const clean = tagInput.trim();
    if (!clean || tags.includes(clean)) return;
    const next = [...tags, clean];
    setTagInput("");
    handleSaveTags(next);
  };

  const handleDelete = async () => {
    setBusy(true);
    try {
      await api.delete(`/image/${id}`);
      addToast({ title: "Image deleted", message: "Removed from S3 and DynamoDB.", type: "info" });
      navigate("/gallery", { replace: true });
    } catch (err) {
      addToast({ title: "Delete failed", message: extractErrorMessage(err), type: "error" });
      setBusy(false);
    }
  };

  const handleDownloadPdf = async () => {
    try {
      const res = await api.get(`/image/${id}/report`, { responseType: "blob" });
      const url = URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = `moderation-report-${id}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      addToast({ title: "PDF export failed", message: extractErrorMessage(err), type: "error" });
    }
  };

  if (loading) return <LoadingState label="Loading image details..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!image) return null;

  const canDelete = isAdmin || image.user_id === user?.user_id;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/gallery"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 dark:text-slate-300 hover:text-aws-orange"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Gallery
        </Link>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleDownloadPdf}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 px-3 py-2 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <Download className="h-4 w-4" /> Download PDF Report
          </button>
          {canDelete && (
            <button
              type="button"
              disabled={busy}
              onClick={handleDelete}
              className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-2 text-xs font-semibold text-white hover:bg-rose-700"
            >
              <Trash2 className="h-4 w-4" /> Delete
            </button>
          )}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3 space-y-5">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
            <img
              src={image.image_url}
              alt={image.filename}
              className="w-full max-h-[480px] object-contain rounded-lg bg-slate-100 dark:bg-slate-950"
            />
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-base font-semibold">Detected Rekognition Labels</h2>
            {image.labels.length === 0 ? (
              <p className="mt-2 text-sm text-slate-500">No unsafe moderation labels detected.</p>
            ) : (
              <div className="mt-4 space-y-3">
                {image.labels.map((lbl, i) => (
                  <div key={`${lbl.name}-${i}`}>
                    <div className="flex items-center justify-between text-xs mb-1">
                      <span className="font-medium">
                        {lbl.name}
                        {lbl.parent ? (
                          <span className="text-slate-400"> · {lbl.parent}</span>
                        ) : null}
                      </span>
                      <span className="font-mono font-semibold">{lbl.confidence.toFixed(2)}%</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          lbl.confidence > 90
                            ? "bg-rose-500"
                            : lbl.confidence >= 70
                            ? "bg-amber-500"
                            : "bg-emerald-500"
                        }`}
                        style={{ width: `${Math.min(100, lbl.confidence)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-2 space-y-5">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h1 className="text-lg font-bold truncate">{image.filename}</h1>
              <StatusBadge status={image.status} />
            </div>
            <div className="rounded-lg bg-slate-50 dark:bg-slate-950 p-3.5 border border-slate-200 dark:border-slate-800">
              <p className="text-xs font-semibold uppercase tracking-wider text-aws-orange">
                Why This Decision
              </p>
              <p className="mt-1 text-sm text-slate-700 dark:text-slate-200">{image.explanation}</p>
            </div>
            <dl className="grid grid-cols-2 gap-2 text-xs pt-2">
              <div>
                <dt className="text-slate-500">Uploader</dt>
                <dd className="font-medium">{image.username}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Dimensions</dt>
                <dd className="font-mono">
                  {image.width}×{image.height}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Max Confidence</dt>
                <dd className="font-mono">{image.max_confidence.toFixed(2)}%</dd>
              </div>
              <div>
                <dt className="text-slate-500">Reviewed By</dt>
                <dd className="truncate">{image.reviewed_by || "Automated"}</dd>
              </div>
            </dl>
          </div>

          {isStaff && (
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
              <h2 className="text-sm font-semibold">Moderator Actions</h2>
              <input
                type="text"
                value={reviewNote}
                onChange={(e) => setReviewNote(e.target.value)}
                placeholder="Optional review notes..."
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleReview("approve")}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-emerald-600 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  <Check className="h-4 w-4" /> Approve
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleReview("reject")}
                  className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-rose-600 py-2 text-xs font-semibold text-white hover:bg-rose-700"
                >
                  <X className="h-4 w-4" /> Reject
                </button>
              </div>
            </div>
          )}

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
            <h2 className="text-sm font-semibold flex items-center gap-1.5">
              <Tag className="h-4 w-4 text-aws-orange" /> Tags
            </h2>
            <div className="flex gap-2">
              <input
                type="text"
                value={tagInput}
                onChange={(e) => setTagInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && addTag()}
                placeholder="Add tag..."
                className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5 text-sm"
              />
              <button
                type="button"
                onClick={addTag}
                className="rounded-lg bg-aws-navy px-3 py-1.5 text-xs font-semibold text-white dark:bg-aws-orange dark:text-slate-950"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {tags.map((t) => (
                <span
                  key={t}
                  className="inline-flex items-center gap-1 rounded-full bg-slate-100 dark:bg-slate-800 px-2.5 py-1 text-xs"
                >
                  #{t}
                  <button
                    type="button"
                    aria-label={`Remove tag ${t}`}
                    onClick={() => handleSaveTags(tags.filter((x) => x !== t))}
                    className="text-slate-400 hover:text-rose-500"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold mb-3">Activity Timeline</h2>
            <ol className="space-y-3 border-l-2 border-slate-200 dark:border-slate-800 pl-3.5">
              {image.history.map((h, i) => (
                <li key={i} className="text-xs">
                  <p className="font-semibold uppercase tracking-wide text-aws-orange">{h.action}</p>
                  <p className="text-slate-700 dark:text-slate-200 mt-0.5">{h.details}</p>
                  <p className="text-slate-400 font-mono mt-0.5">
                    {h.actor_email} · {String(h.timestamp).slice(0, 19).replace("T", " ")}
                  </p>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>
    </div>
  );
}
