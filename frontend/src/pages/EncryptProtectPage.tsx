import React, { useState } from 'react';
import { AlertCircle, ArrowRight, Check, Download, Eye, EyeOff, FileImage, KeyRound, LockKeyhole, Share2, ShieldCheck } from 'lucide-react';
import { ImageCanvas } from '../components/canvas/ImageCanvas';
import { AnalysisResponse, BBox, EncryptResponse, RoiItem } from '../types';
import { api } from '../services/api';
import { downloadImage, shareImage } from '../services/shareImage';

interface EncryptProtectPageProps {
  currentAnalysis: AnalysisResponse | null;
  setCurrentAnalysis: (analysis: AnalysisResponse | null) => void;
  setActivePage: (page: string) => void;
  lastPackage: EncryptResponse | null;
  setLastPackage: (pkg: EncryptResponse | null) => void;
  onDecryptPackage: (packageId: string) => void;
}

const policies = [
  { id: 'standard', title: 'Recommended', description: 'Protect high-sensitivity areas and keep the rest of the image visible.' },
  { id: 'strict', title: 'More private', description: 'Protect medium- and high-sensitivity areas.' },
  { id: 'minimal', title: 'Selected identifiers', description: 'Protect only the most sensitive areas.' },
  { id: 'all', title: 'Select all', description: 'Protect every detected area including text blocks, names, dates, and portraits.' },
  { id: 'custom', title: 'Choose areas myself', description: 'Select exactly which detected areas to protect.' }
];

export const EncryptProtectPage: React.FC<EncryptProtectPageProps> = ({
  currentAnalysis,
  setCurrentAnalysis,
  setActivePage,
  lastPackage,
  setLastPackage,
  onDecryptPackage
}) => {
  const [policy, setPolicy] = useState('standard');
  const [selectedRoiIds, setSelectedRoiIds] = useState<Record<string, boolean>>({});
  const [passphrase, setPassphrase] = useState('');
  const [showPassphrase, setShowPassphrase] = useState(false);
  const [encrypting, setEncrypting] = useState(false);
  const [downloadingImage, setDownloadingImage] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [shareMessage, setShareMessage] = useState<string | null>(null);

  const rois = currentAnalysis?.rois ?? [];
  const matchingPackage = lastPackage?.analysis_id === currentAnalysis?.analysis_id ? lastPackage : null;

  const handleProtect = async () => {
    if (!currentAnalysis) return;
    setEncrypting(true);
    setError(null);
    setShareMessage(null);
    try {
      const customIds = policy === 'custom'
        ? Object.keys(selectedRoiIds).filter(id => selectedRoiIds[id])
        : undefined;
      const result = await api.encryptAndPackage(
        currentAnalysis.analysis_id,
        policy,
        customIds,
        32,
        passphrase.trim() || undefined
      );
      setLastPackage(result);
      setCurrentAnalysis({
        ...currentAnalysis,
        package_id: result.package_id,
        protected_preview_url: result.protected_preview_url,
        protected_sha256: result.protected_sha256,
        status: 'ENCRYPTED',
        privacy_risk_score: result.privacy_risk_score,
        priority_band: result.priority_band,
        rois: result.rois
      });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not protect this image. Please try again.');
    } finally {
      setEncrypting(false);
    }
  };

  const handleDownloadProtectedImage = async () => {
    if (!matchingPackage) return;
    setDownloadingImage(true);
    setError(null);
    try {
      const filename = `protected_${matchingPackage.package_id}.png`;
      await downloadImage(matchingPackage.protected_preview_url, filename);
      setShareMessage(`Downloaded ${filename}.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not download protected image.');
    } finally {
      setDownloadingImage(false);
    }
  };

  const handleShare = async () => {
    if (!matchingPackage) return;
    setSharing(true);
    setError(null);
    try {
      const result = await shareImage(matchingPackage.protected_preview_url, 'protected-image.png');
      setShareMessage(result === 'shared' ? 'Image shared.' : result === 'downloaded' ? 'Image downloaded. You can attach it to a message.' : null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not share this image.');
    } finally {
      setSharing(false);
    }
  };

  if (!currentAnalysis) {
    return (
      <div className="mx-auto max-w-3xl px-5 py-10 sm:px-8">
        <div className="rounded-2xl border border-[#e6e9e2] bg-white p-8 text-center shadow-sm sm:p-12">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#eff4ed] text-[#526b55]">
            <FileImage className="h-7 w-7" />
          </div>
          <h2 className="mt-4 font-heading text-xl font-semibold text-[#253a2f]">Choose an image to protect</h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-[#778078]">
            Start by uploading an image. You’ll be able to review the areas found before creating a protected copy.
          </p>
          <button onClick={() => setActivePage('analyze')} className="mt-6 rounded-xl bg-[#526b55] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#435946]">
            Choose an image
          </button>
        </div>
      </div>
    );
  }

  const selectableRois = rois.filter(roi => roi.roi_type !== 'DOCUMENT_BOUNDARY');
  const allCustomSelected = selectableRois.length > 0 && selectableRois.every(roi => !!selectedRoiIds[roi.id]);

  const handleSelectAllCustom = () => {
    const next: Record<string, boolean> = {};
    for (const roi of selectableRois) {
      next[roi.id] = true;
    }
    setSelectedRoiIds(next);
  };

  const handleAddCustomRoi = async (bbox: BBox) => {
    if (!currentAnalysis) return;
    const nextNum = currentAnalysis.rois.length + 1;
    const newRoi: RoiItem = {
      id: `ROI-${String(nextNum).padStart(2, '0')}-${Date.now().toString(36).slice(-3).toUpperCase()}`,
      roi_type: 'CUSTOM_SENSITIVE',
      bbox,
      detection_method: 'manual_selection',
      confidence: 1.0,
      ocr_text: 'Manual region',
      privacy_level: 'CRITICAL',
      explanation: 'Manually marked by user for protection.',
      is_encrypted: false,
      encryption_status: 'PLAINTEXT'
    };
    setError(null);
    try {
      const updated = await api.updateAnalysisRois(currentAnalysis.analysis_id, [...currentAnalysis.rois, newRoi]);
      setCurrentAnalysis(updated);
      setLastPackage(null);
      setPolicy('custom');
      setSelectedRoiIds(prev => ({ ...prev, [newRoi.id]: true }));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not add custom area.');
    }
  };

  const handleToggleCanvasRoi = (roi: RoiItem) => {
    if (roi.roi_type === 'DOCUMENT_BOUNDARY') return;
    if (policy !== 'custom') {
      // Switch into custom mode pre-seeded with current policy's active ROIs, then toggle clicked one
      const seed: Record<string, boolean> = {};
      for (const r of selectableRois) {
        const activeByDefault =
          policy === 'all' ||
          (policy === 'strict' && r.privacy_level !== 'LOW') ||
          (policy === 'minimal' && r.privacy_level === 'CRITICAL') ||
          (policy === 'standard' && (r.privacy_level === 'HIGH' || r.privacy_level === 'CRITICAL'));
        seed[r.id] = activeByDefault;
      }
      seed[roi.id] = !seed[roi.id];
      setPolicy('custom');
      setSelectedRoiIds(seed);
      return;
    }
    setSelectedRoiIds(prev => ({ ...prev, [roi.id]: !prev[roi.id] }));
  };

  const activeMaskMap: Record<string, boolean> = {};
  for (const r of selectableRois) {
    activeMaskMap[r.id] = policy === 'custom'
      ? Boolean(selectedRoiIds[r.id])
      : policy === 'all'
        ? true
        : policy === 'strict'
          ? r.privacy_level !== 'LOW'
          : policy === 'minimal'
            ? r.privacy_level === 'CRITICAL'
            : (r.privacy_level === 'HIGH' || r.privacy_level === 'CRITICAL');
  }

  const selectedCount = Object.values(activeMaskMap).filter(Boolean).length;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-6 sm:px-8 sm:py-8">
      <section>
        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#71836f]">Protect an image</p>
        <h2 className="mt-2 font-heading text-2xl font-semibold tracking-tight text-[#253a2f]">Choose what to protect</h2>
        <p className="mt-1 text-sm text-[#778078]">Review the options, then create a protected image and a package you can save.</p>
      </section>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(280px,0.9fr)]">
        <section className="rounded-2xl border border-[#e6e9e2] bg-white p-5 shadow-sm sm:p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h3 className="font-heading text-base font-semibold text-[#253a2f]">Protection level</h3>
              <p className="mt-1 text-sm text-[#818981]">You can change this before creating the protected copy.</p>
            </div>
            <span className="rounded-full bg-[#f4f6f2] px-3 py-1 text-xs text-[#778078]">{selectedCount} areas</span>
          </div>

          <div className="mt-5 space-y-2.5">
            {policies.map(option => (
              <label key={option.id} className={`flex cursor-pointer gap-3 rounded-xl border p-3.5 transition ${
                policy === option.id ? 'border-[#8eaa89] bg-[#f4f8f2]' : 'border-[#e9ece7] hover:bg-[#fafbf9]'
              }`}>
                <input
                  type="radio"
                  name="privacy-policy"
                  value={option.id}
                  checked={policy === option.id}
                  onChange={() => setPolicy(option.id)}
                  className="mt-0.5 accent-[#526b55]"
                />
                <span>
                  <span className="block text-sm font-semibold text-[#3c4b3e]">{option.title}</span>
                  <span className="mt-0.5 block text-xs leading-5 text-[#818981]">{option.description}</span>
                </span>
              </label>
            ))}
          </div>

          {policy === 'custom' && (
            <div className="mt-4 rounded-xl border border-[#e9ece7] p-3">
              {selectableRois.length > 0 && (
                <div className="mb-2.5 flex items-center justify-between border-b border-[#edf0eb] pb-2">
                  <span className="text-xs font-medium text-[#778078]">
                    {selectedCount} of {selectableRois.length} selected
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={handleSelectAllCustom}
                      disabled={allCustomSelected}
                      className="rounded-md bg-[#eff4ed] px-2.5 py-1 text-xs font-semibold text-[#526b55] transition hover:bg-[#e1ecde] disabled:opacity-50"
                    >
                      Select all
                    </button>
                    <button
                      type="button"
                      onClick={() => setSelectedRoiIds({})}
                      disabled={selectedCount === 0}
                      className="rounded-md px-2 py-1 text-xs font-medium text-[#818981] transition hover:bg-[#f4f6f2] disabled:opacity-40"
                    >
                      Clear
                    </button>
                  </div>
                </div>
              )}
              <div className="max-h-56 space-y-2 overflow-y-auto">
                {selectableRois.length > 0 ? selectableRois.map(roi => (
                  <label key={roi.id} className="flex cursor-pointer items-center gap-2.5 py-1 text-sm text-[#3c4b3e]">
                    <input
                      type="checkbox"
                      checked={!!selectedRoiIds[roi.id]}
                      onChange={() => setSelectedRoiIds(previous => ({ ...previous, [roi.id]: !previous[roi.id] }))}
                      className="accent-[#526b55]"
                    />
                    <span className="min-w-0 flex-1 truncate">
                      {roi.roi_type.replace(/_/g, ' ')}
                      {roi.ocr_text ? <span className="ml-1.5 text-xs text-[#899189]">({roi.ocr_text})</span> : null}
                    </span>
                    <span className="text-xs text-[#899189]">{roi.privacy_level.toLowerCase()}</span>
                  </label>
                )) : <p className="text-sm text-[#818981]">No areas were found to select.</p>}
              </div>
            </div>
          )}

          <div className="mt-5 rounded-xl border border-[#e9ece7] bg-[#fafbf9] p-3.5">
            <label htmlFor="protect-passphrase" className="flex items-center gap-1.5 text-xs font-semibold text-[#3c4b3e]">
              <KeyRound className="h-3.5 w-3.5 text-[#526b55]" />
              Passphrase lock (optional)
            </label>
            <div className="relative mt-2">
              <input
                id="protect-passphrase"
                type={showPassphrase ? 'text' : 'password'}
                value={passphrase}
                onChange={e => setPassphrase(e.target.value)}
                placeholder="Leave blank to use workspace X25519 key"
                autoComplete="new-password"
                className="w-full rounded-lg border border-[#dfe5dc] bg-white py-2 pl-3 pr-9 text-xs text-[#3c4b3e] outline-none placeholder:text-[#a0a79f] focus:border-[#8eaa89] focus:ring-2 focus:ring-[#8eaa89]/20"
              />
              <button
                type="button"
                onClick={() => setShowPassphrase(v => !v)}
                aria-label={showPassphrase ? 'Hide passphrase' : 'Show passphrase'}
                className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-[#818981] hover:text-[#253a2f]"
              >
                {showPassphrase ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              </button>
            </div>
            <p className="mt-1.5 text-[11px] leading-4 text-[#818981]">
              When set, the AES-256-GCM key is wrapped with Argon2id so the package can only be decrypted with this passphrase.
            </p>
          </div>

          <div className="mt-4 flex items-start gap-2 rounded-xl bg-[#f5f8f3] p-3 text-xs leading-5 text-[#68776a]">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#668466]" />
            Protected with AES-256-GCM (4 KB padded), Merkle block commitment, and dual ECDSA + Ed25519 signatures.
          </div>

          <button
            type="button"
            onClick={handleProtect}
            disabled={encrypting || (policy === 'custom' && selectedCount === 0)}
            className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#526b55] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#435946] disabled:cursor-not-allowed disabled:opacity-55"
          >
            <LockKeyhole className="h-4 w-4" />
            {encrypting ? 'Protecting image…' : matchingPackage ? 'Create new protected copy' : 'Protect image'}
          </button>
        </section>

        <section className="space-y-5">
          {matchingPackage ? (
            <div className="overflow-hidden rounded-2xl border border-[#e6e9e2] bg-white shadow-sm">
              <div className="flex items-center justify-between gap-3 border-b border-[#edf0eb] px-5 py-4">
                <div>
                  <h3 className="font-heading text-base font-semibold text-[#253a2f]">Protected copy ready</h3>
                  <p className="mt-0.5 text-xs text-[#818981]">{matchingPackage.encrypted_roi_count} private areas protected</p>
                </div>
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#eff4ed] text-[#526b55]">
                  <Check className="h-5 w-5" />
                </span>
              </div>
              <div className="bg-[#f7f8f5] p-3">
                <ImageCanvas
                  key={matchingPackage.package_id}
                  originalUrl={currentAnalysis.original_image_url}
                  protectedUrl={matchingPackage.protected_preview_url}
                  reconstructedUrl={currentAnalysis.reconstructed_image_url}
                  rois={currentAnalysis.rois}
                  initialViewMode="split"
                  width={currentAnalysis.width}
                  height={currentAnalysis.height}
                />
              </div>
              <div className="space-y-3 p-5">
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs text-[#818981]">Package ID</span>
                    <span className="rounded-full bg-[#eff4ed] px-2.5 py-0.5 text-[10px] font-semibold text-[#526b55]">
                      {matchingPackage.key_mode === 'passphrase' ? 'Argon2id passphrase lock' : 'X25519 key lock'} · ECDSA + Ed25519
                    </span>
                  </div>
                  <p className="mt-1 break-all rounded-lg bg-[#f7f8f5] px-3 py-2 font-mono text-xs text-[#3c4b3e]">{matchingPackage.package_id}</p>
                  <p className="mt-1 text-[11px] text-[#899189]">Upload the saved <span className="font-mono">.isxp</span> file (or use this ID) in Decrypt image to restore later.</p>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  <a href={matchingPackage.package_download_url} download={`${matchingPackage.package_id}.isxp`} className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#dce4d9] px-3 py-2.5 text-sm font-semibold text-[#526b55] transition hover:bg-[#f5f8f3]">
                    <Download className="h-4 w-4" />
                    Save package (.isxp)
                  </a>
                  <button type="button" onClick={() => void handleDownloadProtectedImage()} disabled={downloadingImage} className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#dce4d9] bg-[#f8faf7] px-3 py-2.5 text-sm font-semibold text-[#3c4b3e] transition hover:bg-[#eff4ed] disabled:opacity-50">
                    <Download className="h-4 w-4 text-[#526b55]" />
                    {downloadingImage ? 'Downloading…' : 'Download image'}
                  </button>
                </div>
                <button type="button" onClick={() => void handleShare()} disabled={sharing} className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-[#dce4d9] px-3 py-2.5 text-sm font-semibold text-[#526b55] transition hover:bg-[#f5f8f3] disabled:opacity-50">
                  <Share2 className="h-4 w-4" />
                  {sharing ? 'Preparing…' : 'Share protected image'}
                </button>
                <button type="button" onClick={() => {
                  onDecryptPackage(matchingPackage.package_id);
                }} className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#526b55] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#435946]">
                  Decrypt this image later
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border border-[#e6e9e2] bg-white p-5 shadow-sm sm:p-6">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h3 className="font-heading text-base font-semibold text-[#253a2f]">Interactive preview</h3>
                  <p className="mt-1 text-xs text-[#818981]">Click any box to toggle protection, or draw a custom box directly on the image.</p>
                </div>
                <FileImage className="h-5 w-5 shrink-0 text-[#789175]" />
              </div>
              <div className="mt-3">
                <ImageCanvas
                  originalUrl={currentAnalysis.original_image_url}
                  rois={currentAnalysis.rois}
                  highlightedRoiIds={activeMaskMap}
                  onSelectRoi={handleToggleCanvasRoi}
                  onAddRoi={(bbox) => void handleAddCustomRoi(bbox)}
                  width={currentAnalysis.width}
                  height={currentAnalysis.height}
                />
              </div>
              <div className="mt-4 flex items-center justify-between text-sm">
                <span className="text-[#778078]">Selected to protect</span>
                <span className="font-semibold text-[#253a2f]">{selectedCount} of {selectableRois.length} areas</span>
              </div>
            </div>
          )}

          {shareMessage && <p role="status" className="text-sm text-[#526b55]">{shareMessage}</p>}
          {error && (
            <div role="alert" className="flex items-start gap-2 rounded-xl border border-[#f0d2ca] bg-[#fff6f3] p-3.5 text-sm text-[#9b4e3f]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
