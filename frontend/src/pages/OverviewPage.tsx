import React, { useEffect, useState } from 'react';
import { Activity, ArrowRight, FileImage, LockKeyhole, ShieldCheck, Upload } from 'lucide-react';
import { MetricCard } from '../components/common/MetricCard';
import { OverviewMetrics, SystemStatus } from '../types';
import { api } from '../services/api';

interface OverviewPageProps {
  setActivePage: (page: string) => void;
  status: SystemStatus | null;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ setActivePage, status }) => {
  const [metrics, setMetrics] = useState<OverviewMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getMetrics()
      .then(setMetrics)
      .catch((err: unknown) => {
        console.error('Error fetching overview metrics:', err);
        setError('Could not load your activity. Please refresh to try again.');
      });
  }, []);

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-5 py-8 sm:px-8">
      <section className="overflow-hidden rounded-3xl bg-[#253a2f] p-7 text-white shadow-sm sm:p-10">
        <div className="grid gap-8 lg:grid-cols-[1.3fr_0.7fr] lg:items-center">
          <div className="max-w-2xl">
            <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1.5 text-xs font-medium text-[#dbe8d8]">
              <ShieldCheck className="h-4 w-4" />
              Private image protection
            </div>
            <h2 className="font-heading text-3xl font-semibold tracking-tight sm:text-4xl">
              Keep sensitive images in your hands.
            </h2>
            <p className="mt-3 max-w-xl text-sm leading-6 text-white/70">
              Find private details, protect the parts you choose, and save a shareable copy. Restore an image later with its package.
            </p>
            <button
              onClick={() => setActivePage('analyze')}
              className="mt-7 inline-flex items-center gap-2 rounded-xl bg-[#d9e8d5] px-5 py-3 text-sm font-semibold text-[#253a2f] transition hover:bg-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
            >
              <Upload className="h-4 w-4" />
              Protect an image
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
          <div className="hidden justify-center lg:flex">
            <div className="relative flex h-48 w-48 items-center justify-center rounded-[2.5rem] border border-white/10 bg-white/[0.06]">
              <div className="absolute inset-4 rounded-[2rem] border border-dashed border-white/20" />
              <LockKeyhole className="h-16 w-16 text-[#d9e8d5]" strokeWidth={1.3} />
              <span className="absolute -bottom-3 rounded-full bg-[#d9e8d5] px-4 py-1.5 text-xs font-semibold text-[#253a2f]">
                Private by design
              </span>
            </div>
          </div>
        </div>
      </section>

      <section aria-label="Your activity" className="grid gap-4 sm:grid-cols-3">
        <MetricCard label="Images processed" value={metrics?.total_images ?? '—'} subtext="Images analyzed in this workspace" icon={FileImage} />
        <MetricCard label="Sensitive areas found" value={metrics?.sensitive_rois ?? '—'} subtext="Higher-sensitivity regions identified" icon={LockKeyhole} />
        <MetricCard label="Images restored" value={metrics?.reconstructed_count ?? '—'} subtext="Successful decryptions" icon={ShieldCheck} />
      </section>

      <section className="grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
        <div className="rounded-2xl border border-[#e6e9e2] bg-white p-6 shadow-sm sm:p-7">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#eff4ed] text-[#526b55]">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <h3 className="font-heading text-lg font-semibold text-[#253a2f]">A simple, private workflow</h3>
              <p className="mt-1 text-sm text-[#778078]">Everything you need to protect and restore an image.</p>
            </div>
          </div>
          <div className="mt-6 grid gap-5 sm:grid-cols-3">
            {[
              ['01', 'Choose an image', 'Upload an image from your device.'],
              ['02', 'Review and protect', 'Check detected areas and save a protected copy.'],
              ['03', 'Restore or share', 'Decrypt when needed, then download or share the image.']
            ].map(([number, title, description]) => (
              <div key={number} className="border-t border-[#e8ebe5] pt-4">
                <span className="text-xs font-semibold tracking-wide text-[#81927f]">{number}</span>
                <h4 className="mt-2 text-sm font-semibold text-[#253a2f]">{title}</h4>
                <p className="mt-1 text-sm leading-5 text-[#778078]">{description}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-[#e6e9e2] bg-white p-6 shadow-sm sm:p-7">
          <h3 className="font-heading text-lg font-semibold text-[#253a2f]">Ready to restore an image?</h3>
          <p className="mt-2 text-sm leading-6 text-[#778078]">
            Enter a saved package ID to decrypt an image protected in this workspace.
          </p>
          <button
            onClick={() => setActivePage('verify')}
            className="mt-5 inline-flex items-center gap-2 rounded-xl border border-[#dce4d9] bg-[#f5f8f3] px-4 py-2.5 text-sm font-semibold text-[#3e5944] transition hover:bg-[#eaf1e7]"
          >
            Decrypt an image
            <ArrowRight className="h-4 w-4" />
          </button>
          <div className="mt-6 flex items-center gap-2 border-t border-[#e8ebe5] pt-4 text-xs text-[#778078]">
            <span className={`h-2 w-2 rounded-full ${status?.storage_healthy ? 'bg-[#658b62]' : 'bg-[#d69a4e]'}`} />
            {status?.storage_healthy ? 'Workspace storage is ready' : 'Connecting to workspace'}
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-[#e6e9e2] bg-white p-6 shadow-sm sm:p-7">
        <div className="flex flex-col justify-between gap-3 border-b border-[#edf0eb] pb-4 sm:flex-row sm:items-center">
          <div>
            <h3 className="font-heading text-base font-semibold text-[#253a2f]">Security & audit integrity</h3>
            <p className="mt-0.5 text-xs text-[#778078]">
              AES-256-GCM (4 KB padded) · Argon2id / X25519 · Dual ECDSA + Ed25519 · SHA-256 Merkle
            </p>
          </div>
          {status?.audit_chain && (
            <span className={`inline-flex w-fit items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
              status.audit_chain.valid
                ? 'bg-[#eff4ed] text-[#526b55]'
                : 'bg-[#fff2ef] text-[#991b1b]'
            }`}>
              <ShieldCheck className="h-3.5 w-3.5" />
              {status.audit_chain.valid
                ? `Audit hash chain verified (${status.audit_chain.checked_events} events)`
                : 'Audit chain mismatch'}
            </span>
          )}
        </div>

        {metrics?.recent_events && metrics.recent_events.length > 0 ? (
          <ul className="mt-4 divide-y divide-[#f1f3ef]">
            {metrics.recent_events.slice(0, 4).map(ev => (
              <li key={ev.id} className="flex flex-col justify-between gap-1 py-2.5 text-xs sm:flex-row sm:items-center sm:gap-4">
                <div className="min-w-0 flex-1">
                  <span className="mr-2 rounded bg-[#f4f6f2] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#526b55]">
                    {ev.event_type}
                  </span>
                  <span className="text-[#3c4b3e]">{ev.description}</span>
                </div>
                <span className="shrink-0 font-mono text-[11px] text-[#899189]">{ev.created_at}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 text-xs text-[#899189]">Recent security events will appear here after processing an image.</p>
        )}
      </section>

      {error && <p role="status" className="text-sm text-[#a34d40]">{error}</p>}
    </div>
  );
};
