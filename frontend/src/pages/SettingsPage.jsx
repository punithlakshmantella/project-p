import { useState } from "react";
import { Moon, Sun } from "lucide-react";
import { api, extractErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";

export function SettingsPage() {
  const { user, setUser } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { addToast } = useToast();
  const [saving, setSaving] = useState(false);

  const toggleEmailNotifications = async () => {
    setSaving(true);
    try {
      const res = await api.put("/me", {
        email_notifications: !user?.email_notifications,
      });
      setUser(res.data);
      addToast({
        title: "Preferences saved",
        message: `Email notifications ${res.data.email_notifications ? "enabled" : "disabled"}.`,
        type: "success",
      });
    } catch (err) {
      addToast({ title: "Save failed", message: extractErrorMessage(err), type: "error" });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Customize appearance, notification preferences, and review moderation thresholds.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-5">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold">Color Theme</h2>
            <p className="text-xs text-slate-500">Persists in localStorage across sessions.</p>
          </div>
          <button
            type="button"
            onClick={toggleTheme}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 dark:border-slate-700 px-3.5 py-2 text-xs font-semibold"
          >
            {theme === "dark" ? (
              <>
                <Sun className="h-4 w-4 text-aws-orange" /> Light Mode
              </>
            ) : (
              <>
                <Moon className="h-4 w-4" /> Dark Mode
              </>
            )}
          </button>
        </div>

        <div className="border-t border-slate-100 dark:border-slate-800 pt-5 flex items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold">Email Moderation Alerts (SES)</h2>
            <p className="text-xs text-slate-500">
              Receive email alerts when automated or manual moderation finishes.
            </p>
          </div>
          <button
            type="button"
            disabled={saving}
            onClick={toggleEmailNotifications}
            className={`rounded-lg px-3.5 py-2 text-xs font-semibold ${
              user?.email_notifications
                ? "bg-emerald-600 text-white"
                : "bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-200"
            }`}
          >
            {user?.email_notifications ? "Enabled" : "Disabled"}
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <h2 className="text-sm font-semibold">Moderation Policy Reference</h2>
        <ul className="mt-3 space-y-1.5 text-xs text-slate-600 dark:text-slate-300 font-mono">
          <li>• &gt; 90.00% confidence → Auto-Rejected</li>
          <li>• 70.00% – 90.00% confidence → Queued for Manual Review</li>
          <li>• &lt; 70.00% or no labels → Auto-Approved</li>
          <li>• Service outage / throttling → Fail-safe Manual Review</li>
        </ul>
      </div>
    </div>
  );
}
