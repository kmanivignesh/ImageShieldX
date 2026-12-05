import React from 'react';
import { LucideIcon } from 'lucide-react';

interface MetricCardProps {
  label: string;
  value: string | number;
  subtext?: string;
  icon?: LucideIcon;
  badge?: string;
}

export const MetricCard: React.FC<MetricCardProps> = ({
  label,
  value,
  subtext,
  icon: Icon,
  badge
}) => {
  return (
    <div className="rounded-2xl border border-[#e6e9e2] bg-white p-5 shadow-sm transition hover:border-[#d4ddd1]">
      <div className="mb-4 flex items-center justify-between">
        <span className="text-xs font-medium text-[#778078]">{label}</span>
        {Icon && (
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#eff4ed] text-[#526b55]">
            <Icon className="h-4 w-4" />
          </div>
        )}
      </div>

      <div className="mb-1 flex items-baseline gap-2">
        <span className="font-heading text-2xl font-semibold tracking-tight text-[#253a2f] tabular-nums">
          {value}
        </span>
        {badge && (
          <span className="rounded-full border border-[#dce8d8] bg-[#eff4ed] px-2 py-0.5 text-[11px] font-semibold text-[#526b55]">
            {badge}
          </span>
        )}
      </div>

      {subtext && (
        <p className="text-xs leading-relaxed text-[#818981]">{subtext}</p>
      )}
    </div>
  );
};
