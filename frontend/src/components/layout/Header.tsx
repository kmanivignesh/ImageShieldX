import React from 'react';
import { RefreshCw, ShieldCheck } from 'lucide-react';
import { SystemStatus } from '../../types';

interface HeaderProps {
  title: string;
  subtitle: string;
  status: SystemStatus | null;
  onRefresh?: () => void;
}

export const Header: React.FC<HeaderProps> = ({ title, subtitle, status, onRefresh }) => (
  <header className="flex min-h-[72px] shrink-0 items-center justify-between border-b border-[#e1eae5] bg-white/95 px-5 shadow-[0_4px_20px_-16px_rgba(24,66,53,0.4)] backdrop-blur sm:px-8">
    <div className="min-w-0">
      <h2 className="truncate font-heading text-base font-semibold tracking-tight text-[#253a2f] sm:text-lg">{title}</h2>
      <p className="mt-0.5 hidden truncate text-xs text-[#818981] sm:block">{subtitle}</p>
    </div>
    <div className="ml-3 flex shrink-0 items-center gap-3">
      <span className={`hidden items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium sm:inline-flex ${
        status?.storage_healthy ? 'bg-[#e4f3ee] text-[#176b56]' : 'bg-[#fbf3e8] text-[#9b703c]'
      }`}>
        <ShieldCheck className="h-3.5 w-3.5" />
        {status?.storage_healthy ? 'Workspace ready' : 'Connecting'}
      </span>
      {onRefresh && (
        <button
          type="button"
          onClick={onRefresh}
          title="Refresh status"
          aria-label="Refresh status"
          className="rounded-lg p-2 text-[#778078] transition duration-200 hover:bg-[#edf6f1] hover:text-[#176b56] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#176b56]"
        >
          <RefreshCw className="h-4 w-4" />
        </button>
      )}
    </div>
  </header>
);
