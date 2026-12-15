import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Line } from "react-chartjs-2";
import { CheckCircle2, Clock, Images, ShieldAlert, UploadCloud } from "lucide-react";
import { api, extractErrorMessage } from "../api/client";
import { useTheme } from "../context/ThemeContext";
import { useRealtime } from "../context/WebSocketContext";
import { getChartOptions } from "../components/chartConfig";
import { EmptyState, ErrorState, LoadingState } from "../components/EmptyErrorState";
import { StatCard } from "../components/StatCard";
import { StatusBadge } from "../components/StatusBadge";

export function DashboardPage() {
  const { theme } = useTheme();
  const { refreshTick } = useRealtime();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const res = await api.get("/dashboard");
      setData(res.data);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load dashboard metrics."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  if (loading) return <LoadingState label="Loading dashboard metrics..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const trendChart = {
    labels: data.seven_day_trend.map((d) => d.date.slice(5)),
    datasets: [
      {
        label: "Approved",
        data: data.seven_day_trend.map((d) => d.approved),
        borderColor: "#10B981",
        backgroundColor: "rgba(16, 185, 129, 0.15)",
        fill: true,
        tension: 0.3,
      },
      {
        label: "Manual Review",
        data: data.seven_day_trend.map((d) => d.pending),
        borderColor: "#F59E0B",
        backgroundColor: "rgba(245, 158, 11, 0.12)",
        fill: true,
        tension: 0.3,
      },
      {
        label: "Rejected",
        data: data.seven_day_trend.map((d) => d.rejected),
        borderColor: "#F43F5E",
        backgroundColor: "rgba(244, 63, 94, 0.12)",
        fill: true,
        tension: 0.3,
      },
    ],
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Moderation Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time overview of pipeline throughput and confidence statistics.
          </p>
        </div>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 rounded-lg bg-aws-orange px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-aws-orangeHover"
        >
          <UploadCloud className="h-4 w-4" />
          Upload Images
        </Link>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard title="Total Images" value={data.total} icon={Images} variant="navy" />
        <StatCard title="Approved" value={data.approved} icon={CheckCircle2} variant="teal" />
        <StatCard title="Manual Review" value={data.pending} icon={Clock} variant="indigo" />
        <StatCard title="Rejected" value={data.rejected} icon={ShieldAlert} variant="rose" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="min-w-0 lg:col-span-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 overflow-hidden">
          <h2 className="text-base font-semibold">7-Day Upload &amp; Decision Trend</h2>
          <div className="mt-4 relative w-full h-64">
            <Line data={trendChart} options={getChartOptions(theme)} />
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex flex-col justify-between overflow-hidden">
          <div>
            <h2 className="text-base font-semibold">Confidence Summary</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Peak Rekognition confidence across moderated assets
            </p>
            <dl className="mt-5 space-y-4">
              {[
                { label: "Average Confidence", value: `${data.confidence_avg.toFixed(2)}%` },
                { label: "Minimum Confidence", value: `${data.confidence_min.toFixed(2)}%` },
                { label: "Maximum Confidence", value: `${data.confidence_max.toFixed(2)}%` },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3"
                >
                  <dt className="text-sm text-slate-600 dark:text-slate-300">{stat.label}</dt>
                  <dd className="text-base font-bold font-mono">{stat.value}</dd>
                </div>
              ))}
            </dl>
          </div>
          <Link
            to="/analytics"
            className="mt-4 text-sm font-semibold text-aws-orange hover:underline"
          >
            View detailed analytics →
          </Link>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold">Recent Images</h2>
          <Link to="/gallery" className="text-sm font-semibold text-aws-orange hover:underline">
            View all
          </Link>
        </div>
        {data.recent_images.length === 0 ? (
          <EmptyState
            title="No images uploaded yet"
            description="Upload JPG, PNG, or WEBP files to see live automated moderation decisions."
          />
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {data.recent_images.map((img) => (
              <Link
                key={img.image_id}
                to={`/images/${img.image_id}`}
                className="py-3 flex items-center justify-between gap-3 hover:bg-slate-50 dark:hover:bg-slate-800/50 px-2 rounded-lg"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <img
                    src={img.image_url}
                    alt={img.filename}
                    className="h-11 w-11 rounded-lg object-cover bg-slate-200 dark:bg-slate-800 shrink-0"
                  />
                  <div className="min-w-0">
                    <p className="text-sm font-medium truncate">{img.filename}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {img.max_confidence.toFixed(1)}% max confidence
                    </p>
                  </div>
                </div>
                <StatusBadge status={img.status} />
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
