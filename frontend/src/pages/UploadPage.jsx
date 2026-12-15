import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, CheckCircle2, FileImage, UploadCloud, X } from "lucide-react";
import { api, extractErrorMessage } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";

const ALLOWED_TYPES = new Set(["image/jpeg", "image/jpg", "image/png", "image/webp"]);
const MAX_SIZE_BYTES = 10 * 1024 * 1024;
const MAX_FILES = 20;

export function UploadPage() {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [queue, setQueue] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [results, setResults] = useState([]);
  const [globalError, setGlobalError] = useState("");

  const addFiles = (fileList) => {
    setGlobalError("");
    const incoming = Array.from(fileList || []);
    if (queue.length + incoming.length > MAX_FILES) {
      setGlobalError(`You can upload at most ${MAX_FILES} files per batch.`);
      return;
    }

    const prepared = incoming.map((file) => {
      let clientError = "";
      if (!ALLOWED_TYPES.has(file.type)) {
        clientError = "Unsupported format. Allowed: JPG, PNG, WEBP.";
      } else if (file.size > MAX_SIZE_BYTES) {
        clientError = "Exceeds the 10 MB per-file limit.";
      } else if (file.size === 0) {
        clientError = "File is empty.";
      }
      return {
        id: `${file.name}-${file.size}-${Math.random().toString(36).slice(2, 7)}`,
        file,
        preview: URL.createObjectURL(file),
        progress: 0,
        clientError,
      };
    });
    setQueue((prev) => [...prev, ...prepared]);
  };

  const removeItem = (id) => {
    setQueue((prev) => {
      const target = prev.find((i) => i.id === id);
      if (target) URL.revokeObjectURL(target.preview);
      return prev.filter((i) => i.id !== id);
    });
  };

  const handleUpload = async () => {
    const validItems = queue.filter((i) => !i.clientError);
    if (validItems.length === 0) {
      setGlobalError("Select at least one valid JPG, PNG, or WEBP image under 10 MB.");
      return;
    }

    setGlobalError("");
    setUploading(true);
    setResults([]);

    const formData = new FormData();
    validItems.forEach((item) => formData.append("files", item.file));

    try {
      const res = await api.post("/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (evt) => {
          const pct = evt.total ? Math.round((evt.loaded / evt.total) * 100) : 50;
          setQueue((prev) => prev.map((q) => (q.clientError ? q : { ...q, progress: pct })));
        },
      });
      setResults(res.data.results || []);
      setQueue([]);
    } catch (err) {
      setGlobalError(extractErrorMessage(err, "Upload failed. Check file format/size and retry."));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Upload Images</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          JPG, PNG, or WEBP up to 10 MB each (max 20 files per batch).
        </p>
      </div>

      {globalError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/30 p-4 text-sm text-rose-700 dark:text-rose-300"
        >
          {globalError}
        </div>
      )}

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          addFiles(e.dataTransfer.files);
        }}
        className={`rounded-2xl border-2 border-dashed p-10 text-center transition-colors ${
          dragging
            ? "border-aws-orange bg-amber-50/40 dark:bg-amber-950/20"
            : "border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
        }`}
      >
        <UploadCloud className="mx-auto h-10 w-10 text-aws-orange" />
        <p className="mt-3 text-base font-semibold">Drag and drop images here</p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Files are scanned server-side with magic-byte checks and Amazon Rekognition.
        </p>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={(e) => {
            addFiles(e.target.files);
            e.target.value = "";
          }}
        />
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          className="mt-4 rounded-lg bg-aws-navy px-4 py-2 text-sm font-semibold text-white hover:bg-aws-navyDark dark:bg-aws-orange dark:text-slate-950"
        >
          Choose Files
        </button>
      </div>

      {queue.length > 0 && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold">Queued Files ({queue.length})</h2>
            <button
              type="button"
              disabled={uploading}
              onClick={handleUpload}
              className="rounded-lg bg-aws-orange px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-aws-orangeHover disabled:opacity-60"
            >
              {uploading ? "Uploading & Moderating..." : "Start Moderation Pipeline"}
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {queue.map((item) => (
              <div
                key={item.id}
                className="flex items-center gap-3 rounded-lg border border-slate-200 dark:border-slate-800 p-3"
              >
                <img
                  src={item.preview}
                  alt={item.file.name}
                  className="h-14 w-14 rounded-lg object-cover bg-slate-200 shrink-0"
                />
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium truncate">{item.file.name}</p>
                  <p className="text-xs text-slate-500 font-mono">
                    {(item.file.size / 1024).toFixed(1)} KB
                  </p>
                  {item.clientError ? (
                    <p className="text-xs text-rose-600 dark:text-rose-400 mt-1">
                      {item.clientError}
                    </p>
                  ) : (
                    <div className="mt-2 h-1.5 w-full rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                      <div
                        className="h-full bg-aws-orange transition-all duration-200"
                        style={{ width: `${item.progress}%` }}
                      />
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => removeItem(item.id)}
                  aria-label={`Remove ${item.file.name}`}
                  className="p-1 text-slate-400 hover:text-rose-500"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {results.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-base font-semibold">Moderation Results</h2>
          {results.map((r, idx) => (
            <div
              key={`${r.filename}-${idx}`}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
            >
              <div className="flex items-start gap-3 min-w-0">
                {r.ok && r.image ? (
                  <img
                    src={r.image.image_url}
                    alt={r.filename}
                    className="h-14 w-14 rounded-lg object-cover shrink-0"
                  />
                ) : (
                  <FileImage className="h-10 w-10 text-rose-500 shrink-0" />
                )}
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-sm truncate">{r.filename}</span>
                    {r.ok && r.image ? (
                      <StatusBadge status={r.image.status} />
                    ) : (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-rose-600">
                        <AlertTriangle className="h-3.5 w-3.5" /> Failed
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                    {r.ok && r.image ? r.image.explanation : r.error}
                  </p>
                </div>
              </div>
              {r.ok && r.image && (
                <Link
                  to={`/images/${r.image.image_id}`}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-aws-orange hover:underline shrink-0"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Inspect Details
                </Link>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
