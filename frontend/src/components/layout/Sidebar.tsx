import React from 'react';
import { FlaskConical, History, LayoutDashboard, LockKeyhole, Shield, UnlockKeyhole } from 'lucide-react';
import { SystemStatus } from '../../types';

interface SidebarProps {
  activePage: string;
  setActivePage: (page: string) => void;
  status: SystemStatus | null;
}

const navItems = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'analyze', label: 'Protect image', icon: LockKeyhole },
  { id: 'verify', label: 'Decrypt image', icon: UnlockKeyhole },
  { id: 'history', label: 'Your files', icon: History },
  { id: 'simulation', label: 'Simulation lab', icon: FlaskConical }
];

export const Sidebar: React.FC<SidebarProps> = ({ activePage, setActivePage, status }) => (
  <aside className="flex h-full w-[68px] shrink-0 flex-col border-r border-[#e6e9e2] bg-white lg:w-60">
    <div className="flex h-[72px] items-center justify-center border-b border-[#edf0eb] lg:justify-start lg:px-5">
      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#526b55] text-white">
        <Shield className="h-5 w-5" />
      </div>
      <div className="ml-3 hidden lg:block">
        <h1 className="font-heading text-sm font-bold tracking-tight text-[#253a2f]">ImageShieldX</h1>
        <p className="mt-0.5 text-[11px] text-[#879087]">Image privacy</p>
      </div>
    </div>

    <nav aria-label="Main navigation" className="flex-1 space-y-1 px-2 py-5 lg:px-3">
      {navItems.map(({ id, label, icon: Icon }) => {
        const selected = activePage === id || (id === 'analyze' && activePage === 'encrypt');
        return (
          <button
            key={id}
            type="button"
            title={label}
            aria-label={label}
            aria-current={selected ? 'page' : undefined}
            onClick={() => setActivePage(id)}
            className={`flex w-full items-center justify-center gap-3 rounded-xl px-3 py-3 text-sm font-medium transition lg:justify-start ${
              selected
                ? 'bg-[#e4f3ee] text-[#176b56] shadow-sm'
                : 'text-[#718078] hover:bg-[#f1f7f4] hover:text-[#176b56]'
            }`}
          >
            <Icon className="h-[18px] w-[18px] shrink-0" />
            <span className="hidden lg:inline">{label}</span>
          </button>
        );
      })}
    </nav>

    <div className="hidden border-t border-[#edf0eb] p-4 lg:block">
      <div className="rounded-xl bg-[#f7f8f5] p-3">
        <div className="flex items-center gap-2 text-xs font-medium text-[#526b55]">
          <span className={`h-2 w-2 rounded-full ${status?.storage_healthy ? 'bg-[#658b62]' : 'bg-[#d69a4e]'}`} />
          {status?.storage_healthy ? 'Workspace ready' : 'Connecting'}
        </div>
        <p className="mt-1.5 text-[11px] leading-4 text-[#899189]">
          Images stay in this workspace.
        </p>
      </div>
    </div>
  </aside>
);
