import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-slate-50 dark:bg-slate-950 px-4 text-center">
      <p className="text-sm font-mono font-semibold text-aws-orange">404</p>
      <h1 className="mt-2 text-3xl font-bold">Page not found</h1>
      <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
        The route you requested does not exist in GuardVision AI.
      </p>
      <Link
        to="/dashboard"
        className="mt-6 rounded-lg bg-aws-orange px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-aws-orangeHover"
      >
        Return to Dashboard
      </Link>
    </div>
  );
}
