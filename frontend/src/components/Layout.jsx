import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  BarChart3,
  Images,
  LayoutDashboard,
  Settings,
  ShieldAlert,
  ShieldCheck,
  UploadCloud,
  User,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { Navbar } from "./Navbar";

export function Layout() {
  const { isStaff } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navItems = [
    { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { to: "/upload", label: "Upload Images", icon: UploadCloud },
    { to: "/gallery", label: "Image Gallery", icon: Images },
    { to: "/analytics", label: "Analytics", icon: BarChart3 },
    ...(isStaff ? [{ to: "/admin", label: "Moderation & Admin", icon: ShieldAlert }] : []),
    { to: "/profile", label: "Profile", icon: User },
    { to: "/settings", label: "Settings", icon: Settings },
  ];

  const linkClass = ({ isActive }) =>
    `flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
      isActive
        ? "bg-aws-orange text-slate-950 font-semibold"
        : "text-slate-300 hover:bg-white/10 hover:text-white"
    }`;

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-aws-navy text-white flex flex-col transform transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-white/10 bg-aws-navyDark">
          <NavLink to="/dashboard" className="flex items-center gap-2.5">
            <ShieldCheck className="h-6 w-6 text-aws-orange shrink-0" />
            <div>
              <p className="text-sm font-bold tracking-tight leading-none">GuardVision AI</p>
              <p className="text-[10px] text-slate-400 font-mono mt-0.5">AWS Moderation</p>
            </div>
          </NavLink>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1 text-slate-300 hover:text-white"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto" aria-label="Main navigation">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={linkClass}
              onClick={() => setSidebarOpen(false)}
            >
              <item.icon className="h-4 w-4 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-white/10 text-[11px] text-slate-400">
          <p className="font-semibold text-slate-300">Pipeline Thresholds</p>
          <p className="mt-1 font-mono">&lt;70% Approve · 70-90% Review · &gt;90% Reject</p>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col overflow-x-hidden">
        <Navbar onOpenSidebar={() => setSidebarOpen(true)} />
        <main className="flex-1 min-w-0 p-4 sm:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
