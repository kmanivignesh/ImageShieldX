import React, { useEffect, useState } from 'react';
import { ArrowRight, Download, FileImage, FolderOpen, LockKeyhole, RefreshCw, Trash2 } from 'lucide-react';
import { AnalysisHistoryItem } from '../types';
import { api } from '../services/api';
import { downloadImage } from '../services/shareImage';

interface HistoryAuditPageProps {
  onSelectAnalysis: (analysisId: string) => void;
  onDecryptPackage: (packageId: string) => void;
}

export const HistoryAuditPage: React.FC<HistoryAuditPageProps> = ({ onSelectAnalysis, onDecryptPackage }) => {
  const [analyses, setAnalyses] = useState<AnalysisHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      setAnalyses(await api.getAnalysesHistory());
    } catch (err: unknown) {
      console.error('Error fetching saved images:', err);
      setError(err instanceof Error ? err.message : 'Could not load saved images.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    api.getAnalysesHistory()
      .then(data => {
        if (active) setAnalyses(data);
      })
      .catch((err: unknown) => {
        console.error('Error fetching saved images:', err);
        if (active) setError(err instanceof Error ? err.message : 'Could not load saved images.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleDelete = async (analysis: AnalysisHistoryItem) => {
    if (!window.confirm(`Delete "${analysis.filename}" and its saved workspace records?`)) return;
    setError(null);
    try {
      await api.deleteAnalysis(analysis.id);
      setAnalyses(previous => previous.filter(item => item.id !== analysis.id));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not delete this image.');
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-6 sm:px-8 sm:py-8">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#71836f]">Workspace</p>
          <h2 className="mt-2 font-heading text-2xl font-semibold tracking-tight text-[#253a2f]">Your files</h2>
          <p className="mt-1 text-sm text-[#778078]">Open previous images or restore one using its saved package.</p>
        </div>
        <button
          type="button"
          onClick={() => void loadData()}
          disabled={loading}
          className="inline-flex items-center justify-center gap-2 self-start rounded-xl border border-[#dfe5dc] bg-white px-3.5 py-2.5 text-sm font-medium text-[#526b55] transition hover:bg-[#f5f8f3] disabled:opacity-50 sm:self-auto"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </section>

      {error && <div role="alert" className="rounded-xl border border-[#f0d2ca] bg-[#fff6f3] p-3.5 text-sm text-[#9b4e3f]">{error}</div>}

      {loading ? (
        <div role="status" className="rounded-2xl border border-[#e6e9e2] bg-white px-6 py-12 text-center text-sm text-[#778078]">Loading your files…</div>
      ) : analyses.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {analyses.map(analysis => (
            <article key={analysis.id} className="overflow-hidden rounded-2xl border border-[#e6e9e2] bg-white shadow-sm">
              <div className="flex h-40 items-center justify-center bg-[#f7f8f5] p-3">
                {analysis.protected_preview_url || analysis.original_image_url ? (
                  <img
                    src={analysis.protected_preview_url || analysis.original_image_url || ''}
                    alt=""
                    className="max-h-full max-w-full rounded-lg object-contain"
                  />
                ) : <FileImage className="h-8 w-8 text-[#aab5a7]" />}
              </div>
              <div className="p-4">
                <h3 className="truncate text-sm font-semibold text-[#3c4b3e]" title={analysis.filename}>{analysis.filename}</h3>
                <p className="mt-1 text-xs text-[#899189]">{analysis.created_at || 'Saved in this workspace'}</p>
                <div className="mt-3 flex items-center justify-between">
                  <span className="rounded-full bg-[#f2f5ef] px-2.5 py-1 text-xs font-medium capitalize text-[#657562]">{analysis.status.toLowerCase()}</span>
                  <span className="text-xs text-[#818981]">{analysis.roi_count} areas found</span>
                </div>
                {analysis.package_id && (
                  <div className="mt-3 flex items-center gap-2 rounded-lg bg-[#f7f8f5] px-2.5 py-2">
                    <LockKeyhole className="h-3.5 w-3.5 shrink-0 text-[#71836f]" />
                    <span className="truncate font-mono text-[11px] text-[#657562]">{analysis.package_id}</span>
                  </div>
                )}
                <div className="mt-4 grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => onSelectAnalysis(analysis.id)}
                    className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#dfe5dc] px-2.5 py-2 text-xs font-semibold text-[#526b55] transition hover:bg-[#f5f8f3]"
                  >
                    <FolderOpen className="h-3.5 w-3.5" />
                    Open
                  </button>
                  {analysis.package_id ? (
                    <button
                      type="button"
                      onClick={() => onDecryptPackage(analysis.package_id!)}
                      className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-[#526b55] px-2.5 py-2 text-xs font-semibold text-white transition hover:bg-[#435946]"
                    >
                      Decrypt
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  ) : (
                    <span className="flex items-center justify-center rounded-lg bg-[#f7f8f5] px-2.5 py-2 text-center text-[11px] text-[#a0a79f]">No package</span>
                  )}
                </div>
                {analysis.protected_preview_url && (
                  <button
                    type="button"
                    onClick={() => void downloadImage(
                      analysis.protected_preview_url!,
                      `protected_${analysis.package_id || analysis.id}.png`
                    ).catch((err: unknown) => setError(err instanceof Error ? err.message : 'Download failed.'))}
                    className="mt-2 inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-[#dce4d9] bg-white px-2.5 py-2 text-xs font-semibold text-[#526b55] transition hover:bg-[#f5f8f3]"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download protected image
                  </button>
                )}
                {analysis.reconstructed_image_url && (
                  <button
                    type="button"
                    onClick={() => void downloadImage(
                      analysis.reconstructed_image_url!,
                      `decrypted_${analysis.package_id || analysis.id}.png`
                    ).catch((err: unknown) => setError(err instanceof Error ? err.message : 'Download failed.'))}
                    className="mt-2 inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-[#dce4d9] bg-[#f8faf7] px-2.5 py-2 text-xs font-semibold text-[#526b55] transition hover:bg-[#eff4ed]"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download decrypted image
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => void handleDelete(analysis)}
                  className="mt-3 inline-flex items-center gap-1.5 text-xs text-[#9b6b61] transition hover:text-[#9b4e3f]"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete record
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <section className="rounded-2xl border border-dashed border-[#d6dfd3] bg-white/70 px-6 py-12 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#eff4ed] text-[#789175]">
            <FileImage className="h-6 w-6" />
          </div>
          <h3 className="mt-3 font-heading text-base font-semibold text-[#3c4b3e]">No files here yet</h3>
          <p className="mt-1 text-sm text-[#899189]">Images you protect in this workspace will appear here.</p>
        </section>
      )}
    </div>
  );
};
