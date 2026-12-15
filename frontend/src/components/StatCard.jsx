const GRADIENTS = {
  navy: "from-[#232F3E] to-[#37475A] text-white",
  teal: "from-[#00738A] to-[#00A1C9] text-white",
  indigo: "from-indigo-600 to-indigo-800 text-white",
  orange: "from-[#D97706] to-[#FF9900] text-slate-950",
  rose: "from-rose-600 to-rose-700 text-white",
};

export function StatCard({ title, value, subtitle, icon: Icon, variant = "navy" }) {
  const gradient = GRADIENTS[variant] || GRADIENTS.navy;
  return (
    <div className={`rounded-xl bg-gradient-to-br ${gradient} p-5 shadow-sm`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider opacity-85">{title}</p>
          <p className="mt-2 text-3xl font-bold font-mono tracking-tight">{value}</p>
          {subtitle && <p className="mt-1 text-xs opacity-85">{subtitle}</p>}
        </div>
        {Icon && (
          <div className="rounded-lg bg-white/15 p-2.5">
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
    </div>
  );
}
