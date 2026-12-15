import { useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export function ProfilePage() {
  const { user, setUser } = useAuth();
  const { addToast } = useToast();
  const [username, setUsername] = useState(user?.username || "");
  const [saving, setSaving] = useState(false);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.put("/me", { username });
      setUser(res.data);
      addToast({ title: "Profile updated", message: "Your username was saved.", type: "success" });
    } catch (err) {
      addToast({ title: "Update failed", message: extractErrorMessage(err), type: "error" });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Profile</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage your identity and inspect your assigned RBAC role.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-5">
        <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-4">
          <div>
            <p className="text-xs text-slate-500">Email</p>
            <p className="text-sm font-medium">{user?.email}</p>
          </div>
          <span className="rounded-full bg-aws-orange/15 text-aws-orange px-3 py-1 text-xs font-mono font-semibold uppercase">
            {user?.role}
          </span>
        </div>

        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label htmlFor="profile-username" className="block text-sm font-medium mb-1">
              Display Name
            </label>
            <input
              id="profile-username"
              type="text"
              required
              minLength={2}
              maxLength={50}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3.5 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-aws-orange px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-aws-orangeHover disabled:opacity-60"
          >
            {saving ? "Saving..." : "Save Profile"}
          </button>
        </form>
      </div>
    </div>
  );
}
