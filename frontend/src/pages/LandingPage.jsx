import { Link } from "react-router-dom";
import { ArrowRight, CheckCircle2, Lock, ShieldCheck, Zap } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function LandingPage() {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <header className="bg-aws-navy text-white border-b border-white/10">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-6 w-6 text-aws-orange" />
            <span className="font-bold tracking-tight">GuardVision AI</span>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="rounded-lg bg-aws-orange px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-aws-orangeHover"
              >
                Open Console
              </Link>
            ) : (
              <>
                <Link to="/login" className="text-sm font-medium text-slate-200 hover:text-white">
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-aws-orange px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-aws-orangeHover"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-16">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/10 border border-amber-500/30 px-3 py-1 text-xs font-semibold text-amber-700 dark:text-amber-300">
            AWS S3 · Rekognition · DynamoDB · Real-Time WebSockets
          </span>
          <h1 className="mt-5 text-4xl sm:text-5xl font-bold tracking-tight text-slate-900 dark:text-white">
            Cloud-Based Automated Image Moderation Pipeline
          </h1>
          <p className="mt-4 text-lg text-slate-600 dark:text-slate-300 leading-relaxed">
            Upload images securely to private Amazon S3, classify unsafe content automatically with
            Amazon Rekognition, route borderline assets to human moderators, and monitor analytics
            in real time.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              to={user ? "/upload" : "/register"}
              className="inline-flex items-center gap-2 rounded-lg bg-aws-orange px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-aws-orangeHover"
            >
              {user ? "Upload Images" : "Create Free Account"}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/login"
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 dark:border-slate-700 px-5 py-3 text-sm font-semibold hover:bg-slate-100 dark:hover:bg-slate-900"
            >
              Moderator Console
            </Link>
          </div>
        </div>

        <div className="mt-14 grid gap-6 sm:grid-cols-3">
          {[
            {
              icon: Zap,
              title: "Deterministic Thresholds",
              desc: ">90% auto-rejected, 70-90% queued for manual review, <70% auto-approved, and fail-safe on outages.",
            },
            {
              icon: Lock,
              title: "Defense-in-Depth Security",
              desc: "Magic-byte + Pillow verification, private SSE-AES256 S3, presigned URLs, RBAC, and partitioned audit logs.",
            },
            {
              icon: CheckCircle2,
              title: "Full Moderation Workflow",
              desc: "Bulk actions, AI decision explanations, custom tags, downloadable PDF reports, and live WebSocket updates.",
            },
          ].map((f) => (
            <div
              key={f.title}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm"
            >
              <f.icon className="h-6 w-6 text-aws-orange" />
              <h2 className="mt-3 text-base font-semibold">{f.title}</h2>
              <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{f.desc}</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
