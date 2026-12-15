import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Title,
  Tooltip,
} from "chart.js";

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

export function getChartOptions(theme, extra = {}) {
  const isDark = theme === "dark";
  const textColor = isDark ? "#CBD5E1" : "#334155";
  const gridColor = isDark ? "rgba(148, 163, 184, 0.14)" : "rgba(15, 23, 42, 0.08)";

  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        labels: { color: textColor, font: { family: "IBM Plex Sans", size: 12 } },
      },
      tooltip: {
        backgroundColor: isDark ? "#0F172A" : "#232F3E",
        titleColor: "#F8FAFC",
        bodyColor: "#E2E8F0",
        borderColor: "#FF9900",
        borderWidth: 1,
      },
      ...extra.plugins,
    },
    scales: extra.noScales
      ? undefined
      : {
          x: {
            ticks: { color: textColor },
            grid: { color: gridColor },
            ...extra.xScale,
          },
          y: {
            beginAtZero: true,
            ticks: { color: textColor, precision: 0 },
            grid: { color: gridColor },
            ...extra.yScale,
          },
        },
    ...extra.root,
  };
}
