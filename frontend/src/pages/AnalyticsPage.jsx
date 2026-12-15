import { useCallback, useEffect, useState } from "react";
import { Bar, Doughnut } from "react-chartjs-2";
import { api, extractErrorMessage } from "../api/client";
import { useTheme } from "../context/ThemeContext";
import { useRealtime } from "../context/WebSocketContext";
import { getChartOptions } from "../components/chartConfig";
import { ErrorState, LoadingState } from "../components/EmptyErrorState";

export function AnalyticsPage() {
  const { theme } = useTheme();
  const { refreshTick } = useRealtime();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const res = await api.get("/analytics");
      setData(res.data);
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to load analytics."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  if (loading) return <LoadingState label="Computing analytics..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const dailyData = {
    labels: data.daily_uploads.map((d) => d.date.slice(5)),
    datasets: [
      {
        label: "Uploads",
        data: data.daily_uploads.map((d) => d.count),
        backgroundColor: "#00A1C9",
        borderRadius: 6,
      },
    ],
  };

  const doughnutData = {
    labels: ["Approved", "Manual Review", "Rejected"],
    datasets: [
      {
        data: [
          data.status_breakdown.approved || 0,
          data.status_breakdown.pending || 0,
          data.status_breakdown.rejected || 0,
        ],
        backgroundColor: ["#10B981", "#F59E0B", "#F43F5E"],
        borderWidth: 0,
      },
    ],
  };

  const topLabelsData = {
    labels: data.top_labels.length ? data.top_labels.map((l) => l.label) : ["None"],
    datasets: [
      {
        label: "Detections",
        data: data.top_labels.length ? data.top_labels.map((l) => l.count) : [0],
        backgroundColor: "#FF9900",
        borderRadius: 6,
      },
    ],
  };

  const histData = {
    labels: data.confidence_histogram.map((b) => `${b.range}%`),
    datasets: [
      {
        label: "Images",
        data: data.confidence_histogram.map((b) => b.count),
        backgroundColor: "#4F46E5",
        borderRadius: 6,
      },
    ],
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Pipeline Analytics</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Throughput, approval rates, top Rekognition labels, and confidence distribution.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="min-w-0 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 overflow-hidden">
          <h2 className="text-base font-semibold">Uploads per Day (14 Days)</h2>
          <div className="mt-4 relative w-full h-64">
            <Bar data={dailyData} options={getChartOptions(theme)} />
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 overflow-hidden">
          <h2 className="text-base font-semibold">Approval / Rejection Breakdown</h2>
          <div className="mt-4 relative w-full h-64">
            <Doughnut data={doughnutData} options={getChartOptions(theme, { noScales: true })} />
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 overflow-hidden">
          <h2 className="text-base font-semibold">Top Detected Moderation Labels</h2>
          <div className="mt-4 relative w-full h-64">
            <Bar
              data={topLabelsData}
              options={getChartOptions(theme, { root: { indexAxis: "y" } })}
            />
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 overflow-hidden">
          <h2 className="text-base font-semibold">Confidence Score Distribution</h2>
          <div className="mt-4 relative w-full h-64">
            <Bar data={histData} options={getChartOptions(theme)} />
          </div>
        </div>
      </div>
    </div>
  );
}
