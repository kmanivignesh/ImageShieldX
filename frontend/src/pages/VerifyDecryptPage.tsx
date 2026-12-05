import React, { useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  Check,
  Download,
  Eye,
  EyeOff,
  FileArchive,
  FileKey2,
  Image,
  KeyRound,
  Lock,
  Share2,
  ShieldAlert,
  ShieldCheck,
  Upload,
  X
} from 'lucide-react';
import { AnalysisResponse, DecryptReconstructResponse, EncryptResponse, TamperBlock } from '../types';
import { api } from '../services/api';
import { downloadImage, shareImage } from '../services/shareImage';

interface VerifyDecryptPageProps {
  currentAnalysis: AnalysisResponse | null;
  setCurrentAnalysis: (analysis: AnalysisResponse | null) => void;
  lastPackage: EncryptResponse | null;
  initialPackageId: string;
  setActivePage: (page: string) => void;
}

export const VerifyDecryptPage: React.FC<VerifyDecryptPageProps> = ({
  currentAnalysis,
  setCurrentAnalysis,
  lastPackage,
  initialPackageId,
  setActivePage
}) => {
  const prefilledPackageId = initialPackageId || lastPackage?.package_id || '';
  const [mode, setMode] = useState<'upload' | 'id'>(prefilledPackageId ? 'id' : 'upload');
  const [enteredPackageId, setEnteredPackageId] = useState<string | null>(null);
  const [packageFile, setPackageFile] = useState<File | null>(null);
  const [protectedImageFile, setProtectedImageFile] = useState<File | null>(null);
  const [passphrase, setPassphrase] = useState('');
  const [showPassphrase, setShowPassphrase] = useState(false);
  const [customPrivateKey, setCustomPrivateKey] = useState('');
  const [showAdvancedKey, setShowAdvancedKey] = useState(false);
  const [hoveredBlock, setHoveredBlock] = useState<TamperBlock | null>(null);
  const [showTamperOverlay, setShowTamperOverlay] = useState(true);
  const [decrypting, setDecrypting] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [result, setResult] = useState<DecryptReconstructResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [shareMessage, setShareMessage] = useState<string | null>(null);

  const packageId = enteredPackageId ?? prefilledPackageId;

  const applySuccessState = (response: DecryptReconstructResponse) => {
    setResult(response);
    setHoveredBlock(null);
    setShowTamperOverlay(true);
    if (response.reconstructed_image_url && currentAnalysis?.analysis_id === response.analysis_id) {
      setCurrentAnalysis({
        ...currentAnalysis,
        reconstructed_image_url: response.reconstructed_image_url,
        reconstructed_sha256: response.reconstructed_sha256,
        status: response.status
      });
    }
  };

  const handleDecryptById = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const requestedPackageId = packageId.trim();
    if (!requestedPackageId) return;
    setDecrypting(true);
    setError(null);
    setShareMessage(null);
    setResult(null);
    try {
      const response = await api.reconstructImage(
        requestedPackageId,
        customPrivateKey.trim() || undefined,
        passphrase.trim() || undefined
      );
      applySuccessState(response);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not decrypt this image. Check the package ID and try again.');
    } finally {
      setDecrypting(false);
    }
  };

  const handleDecryptByUpload = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!packageFile) return;
    setDecrypting(true);
    setError(null);
    setShareMessage(null);
    setResult(null);
    try {
      const response = await api.reconstructFromUpload(
        packageFile,
        protectedImageFile,
        customPrivateKey.trim() || undefined,
        passphrase.trim() || undefined
      );
      applySuccessState(response);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not decrypt this package file.');
    } finally {
      setDecrypting(false);
    }
  };

  const handleDownload = async () => {
    if (!result?.reconstructed_image_url) return;
    setDownloading(true);
    setError(null);
    try {
      const filename = `decrypted_${result.package_id || 'image'}.png`;
      await downloadImage(result.reconstructed_image_url, filename);
      setShareMessage(`Downloaded ${filename}.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not download this image.');
    } finally {
      setDownloading(false);
    }
  };

  const handleShare = async () => {
    if (!result?.reconstructed_image_url || !result.is_hash_match) return;
    setSharing(true);
    setError(null);
    try {
      const shareResult = await shareImage(result.reconstructed_image_url, 'restored-image.png');
      setShareMessage(shareResult === 'shared' ? 'Image shared.' : shareResult === 'downloaded' ? 'Image downloaded. You can attach it to a message.' : null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not share this image.');
    } finally {
      setSharing(false);
    }
  };

  const isBlocked = Boolean(result && !result.reconstructed_image_url);

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-5 py-6 sm:px-8 sm:py-8">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#71836f]">Restore an image</p>
          <h2 className="mt-2 font-heading text-2xl font-semibold tracking-tight text-[#253a2f]">Decrypt a protected image</h2>
          <p className="mt-1 max-w-2xl text-sm leading-6 text-[#778078]">
            Upload the <code className="rounded bg-[#edf2ec] px-1.5 py-0.5 font-mono text-xs text-[#3c4b3e]">.isxp</code> package you downloaded, or enter a workspace package ID.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-[#dfe5dc] bg-white p-1 shadow-xs">
          <button
            type="button"
            onClick={() => {
              setMode('upload');
              setError(null);
              setResult(null);
            }}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              mode === 'upload' ? 'bg-[#526b55] text-white' : 'text-[#6c7a70] hover:text-[#253a2f]'
            }`}
          >
            <Upload className="h-3.5 w-3.5" />
            Upload package
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('id');
              setError(null);
              setResult(null);
            }}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              mode === 'id' ? 'bg-[#526b55] text-white' : 'text-[#6c7a70] hover:text-[#253a2f]'
            }`}
          >
            <FileKey2 className="h-3.5 w-3.5" />
            Package ID
          </button>
        </div>
      </section>

      <section className="rounded-2xl border border-[#e6e9e2] bg-white p-5 shadow-sm sm:p-7">
        {mode === 'upload' ? (
          <form onSubmit={handleDecryptByUpload} className="space-y-4">
            <div>
              <label className="block text-sm font-semibold text-[#3c4b3e]">
                Encrypted package file (<span className="font-mono text-xs">.isxp</span>)
              </label>
              <label className="mt-2 flex min-h-32 cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-[#cfd9cb] bg-[#f8faf7] px-4 py-5 text-center transition hover:border-[#789175] hover:bg-[#f1f6ef]">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-white text-[#526b55] shadow-sm">
                  <FileArchive className="h-5 w-5" />
                </span>
                {packageFile ? (
                  <div className="mt-2.5 flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-[#253a2f]">{packageFile.name}</span>
                    <span className="text-xs text-[#818981]">({Math.max(1, Math.round(packageFile.size / 1024))} KB)</span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        setPackageFile(null);
                        setResult(null);
                        setError(null);
                      }}
                      aria-label="Remove selected package file"
                      className="rounded-md p-1 text-[#818981] hover:bg-white hover:text-[#9b4e3f]"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ) : (
                  <>
                    <span className="mt-2.5 text-sm font-semibold text-[#35513b]">Choose your downloaded .isxp package</span>
                    <span className="mt-1 text-xs text-[#899189]">Self-contained cryptographic package saved from Protect image</span>
                  </>
                )}
                <input
                  type="file"
                  accept=".isxp,.json,application/json"
                  onChange={(event) => {
                    const file = event.target.files?.[0] ?? null;
                    setPackageFile(file);
                    setResult(null);
                    setError(null);
                    event.target.value = '';
                  }}
                  className="sr-only"
                />
              </label>
            </div>

            <div className="flex flex-col justify-between gap-3 rounded-xl border border-[#edf0eb] bg-[#fafbf9] p-3.5 sm:flex-row sm:items-center">
              <div className="min-w-0">
                <p className="text-xs font-semibold text-[#3c4b3e]">Protected PNG image (optional)</p>
                <p className="mt-0.5 text-[11px] text-[#818981]">
                  {protectedImageFile
                    ? `Attached: ${protectedImageFile.name}`
                    : 'Not needed for new .isxp packages — attach only to verify an external PNG or older package.'}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {protectedImageFile && (
                  <button
                    type="button"
                    onClick={() => setProtectedImageFile(null)}
                    className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-[#9b4e3f] hover:bg-[#fff6f3]"
                  >
                    Clear
                  </button>
                )}
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#dce4d9] bg-white px-3 py-1.5 text-xs font-semibold text-[#526b55] transition hover:bg-[#f5f8f3]">
                  <Image className="h-3.5 w-3.5" />
                  {protectedImageFile ? 'Change PNG' : 'Attach PNG'}
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={(event) => {
                      const file = event.target.files?.[0] ?? null;
                      setProtectedImageFile(file);
                      setResult(null);
                      setError(null);
                      event.target.value = '';
                    }}
                    className="sr-only"
                  />
                </label>
              </div>
            </div>

            <button
              type="submit"
              disabled={decrypting || !packageFile}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#526b55] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#435946] disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
            >
              <KeyRound className="h-4 w-4" />
              {decrypting ? 'Verifying & restoring…' : 'Decrypt package'}
            </button>
          </form>
        ) : (
          <form onSubmit={handleDecryptById} className="space-y-4">
            <div>
              <label htmlFor="package-id" className="block text-sm font-semibold text-[#3c4b3e]">Package ID</label>
              <div className="mt-2 flex flex-col gap-3 sm:flex-row">
                <div className="relative min-w-0 flex-1">
                  <FileKey2 className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#899189]" />
                  <input
                    id="package-id"
                    value={packageId}
                    onChange={event => {
                      setEnteredPackageId(event.target.value);
                      setResult(null);
                      setError(null);
                    }}
                    placeholder="For example, PKG-1234ABCD5678"
                    autoComplete="off"
                    spellCheck={false}
                    className="w-full rounded-xl border border-[#dfe5dc] bg-white py-3 pl-10 pr-3 font-mono text-sm text-[#3c4b3e] outline-none transition placeholder:font-sans placeholder:text-[#a0a79f] focus:border-[#8eaa89] focus:ring-2 focus:ring-[#8eaa89]/20"
                  />
                </div>
                <button
                  type="submit"
                  disabled={decrypting || !packageId.trim()}
                  className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-[#526b55] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#435946] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <KeyRound className="h-4 w-4" />
                  {decrypting ? 'Restoring image…' : 'Decrypt image'}
                </button>
              </div>
            </div>
          </form>
        )}

        <div className="mt-4 space-y-3 border-t border-[#edf0eb] pt-4">
          <div>
            <label htmlFor="decrypt-passphrase" className="flex items-center gap-1.5 text-xs font-semibold text-[#3c4b3e]">
              <Lock className="h-3.5 w-3.5 text-[#526b55]" />
              Passphrase (required if package is passphrase-locked)
            </label>
            <div className="relative mt-1.5">
              <input
                id="decrypt-passphrase"
                type={showPassphrase ? 'text' : 'password'}
                value={passphrase}
                onChange={e => setPassphrase(e.target.value)}
                placeholder="Enter passphrase if set during protection"
                autoComplete="current-password"
                className={`w-full rounded-xl border bg-white py-2.5 pl-3.5 pr-10 text-xs text-[#3c4b3e] outline-none placeholder:text-[#a0a79f] focus:ring-2 ${
                  result?.status === 'PASSPHRASE_REQUIRED' || result?.status === 'INVALID_PASSPHRASE'
                    ? 'border-[#d97d68] focus:border-[#d97d68] focus:ring-[#d97d68]/20'
                    : 'border-[#dfe5dc] focus:border-[#8eaa89] focus:ring-[#8eaa89]/20'
                }`}
              />
              <button
                type="button"
                onClick={() => setShowPassphrase(v => !v)}
                aria-label={showPassphrase ? 'Hide passphrase' : 'Show passphrase'}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-[#818981] hover:text-[#253a2f]"
              >
                {showPassphrase ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              </button>
            </div>
          </div>

          <div>
            <button
              type="button"
              onClick={() => setShowAdvancedKey(v => !v)}
              className="text-xs font-medium text-[#526b55] hover:underline"
            >
              {showAdvancedKey ? 'Hide custom X25519 private key' : 'Advanced: provide custom X25519 private key (.pem)'}
            </button>
            {showAdvancedKey && (
              <textarea
                rows={3}
                value={customPrivateKey}
                onChange={e => setCustomPrivateKey(e.target.value)}
                placeholder="-----BEGIN PRIVATE KEY-----"
                spellCheck={false}
                className="mt-2 w-full rounded-xl border border-[#dfe5dc] bg-[#fafbf9] p-3 font-mono text-[11px] text-[#3c4b3e] outline-none placeholder:text-[#a0a79f] focus:border-[#8eaa89]"
              />
            )}
          </div>
        </div>

        <div className="mt-4 flex items-start gap-2 rounded-xl bg-[#f5f8f3] p-3 text-xs leading-5 text-[#68776a]">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#668466]" />
          ECDSA + Ed25519 signatures, Merkle block root, AES-256-GCM tags, and lossless pixel integrity are verified before releasing the image.
        </div>
      </section>

      {!result && !error && mode === 'id' && !prefilledPackageId && (
        <section className="rounded-2xl border border-dashed border-[#d6dfd3] bg-white/70 px-6 py-10 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#eff4ed] text-[#789175]">
            <Image className="h-6 w-6" />
          </div>
          <h3 className="mt-3 font-heading text-base font-semibold text-[#3c4b3e]">No package selected yet</h3>
          <p className="mx-auto mt-1 max-w-sm text-sm leading-5 text-[#899189]">
            Protect an image first, or switch to Upload package to restore from a saved <span className="font-mono text-xs">.isxp</span> file.
          </p>
          <button type="button" onClick={() => setActivePage('analyze')} className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-[#526b55] hover:underline">
            Protect an image
            <ArrowRight className="h-4 w-4" />
          </button>
        </section>
      )}

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-[#f0d2ca] bg-[#fff6f3] p-4 text-sm text-[#9b4e3f]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {result && (
        <section className="overflow-hidden rounded-2xl border border-[#e6e9e2] bg-white shadow-sm">
          <div className="flex flex-col gap-3 border-b border-[#edf0eb] p-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
            <div>
              <h3 className="font-heading text-lg font-semibold text-[#253a2f]">
                {isBlocked
                  ? 'Decryption blocked'
                  : result.is_hash_match
                    ? 'Image restored successfully'
                    : 'Image restored with a warning'}
              </h3>
              <p className="mt-1 text-sm text-[#818981]">{result.message}</p>
            </div>
            <span className={`inline-flex w-fit items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold ${
              isBlocked
                ? 'bg-[#fff2ef] text-[#991B1B]'
                : result.is_hash_match
                  ? 'bg-[#eff4ed] text-[#526b55]'
                  : 'bg-[#fbf3e8] text-[#9b703c]'
            }`}>
              {isBlocked ? (
                <ShieldAlert className="h-3.5 w-3.5" />
              ) : result.is_hash_match ? (
                <Check className="h-3.5 w-3.5" />
              ) : (
                <AlertCircle className="h-3.5 w-3.5" />
              )}
              {isBlocked ? result.status : result.is_hash_match ? 'Verified copy' : 'Check required'}
            </span>
          </div>

          {(() => {
            const sigOk = result.status !== 'INVALID_SIGNATURE';
            const merkleOk = sigOk && result.status !== 'INVALID_MERKLE_COMMITMENT';
            const hasBlockTamper = (result.tampered_block_count ?? 0) > 0;
            const gcmOk = sigOk && merkleOk && !['TAMPERED_ROI_PAYLOAD', 'DECRYPTION_FAILED', 'PASSPHRASE_REQUIRED', 'INVALID_PASSPHRASE', 'UNAUTHORIZED_KEY_ERROR', 'TAMPERED_PREVIEW_PAYLOAD'].includes(result.status);
            const checks = [
              {
                label: 'ECDSA + Ed25519 signature',
                ok: sigOk,
                text: sigOk ? 'Valid' : 'Forged / altered'
              },
              {
                label: 'Merkle block root',
                ok: merkleOk,
                text: !sigOk ? 'Blocked' : merkleOk ? 'Verified' : 'Mismatch'
              },
              {
                label: '32×32 image blocks',
                ok: sigOk && merkleOk && !hasBlockTamper && result.status !== 'TAMPERED_PREVIEW_PAYLOAD',
                text: result.status === 'TAMPERED_PREVIEW_PAYLOAD'
                  ? 'Preview altered'
                  : hasBlockTamper
                    ? `${result.tampered_block_count} of ${result.total_blocks} altered (${result.tamper_percentage}%)`
                    : (result.total_blocks ?? 0) > 0
                      ? `All ${result.total_blocks} intact`
                      : 'Pending'
              },
              {
                label: 'AES-256-GCM ROIs',
                ok: gcmOk && result.decrypted_roi_count === result.total_protected_rois,
                text: result.status === 'TAMPERED_ROI_PAYLOAD'
                  ? 'Tag mismatch'
                  : `${result.decrypted_roi_count} / ${result.total_protected_rois} verified`
              },
              {
                label: 'Lossless pixel hash',
                ok: result.is_hash_match,
                text: result.is_hash_match ? '100% match' : 'Mismatch / blocked'
              }
            ];

            return (
              <div className="grid gap-2 border-b border-[#edf0eb] bg-[#fafbf9] px-5 py-3.5 sm:grid-cols-5 sm:px-6">
                {checks.map(item => (
                  <div key={item.label} className="rounded-xl border border-[#e9ece7] bg-white px-3 py-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-[#818981]">{item.label}</p>
                    <p className={`mt-1 flex items-center gap-1 text-xs font-semibold ${
                      item.ok ? 'text-[#255d47]' : 'text-[#991b1b]'
                    }`}>
                      {item.ok ? <Check className="h-3.5 w-3.5 shrink-0" /> : <AlertCircle className="h-3.5 w-3.5 shrink-0" />}
                      <span className="truncate">{item.text}</span>
                    </p>
                  </div>
                ))}
              </div>
            );
          })()}

          {result.reconstructed_image_url && (
            <>
              {(result.tampered_block_count ?? 0) > 0 && result.tamper_map && result.tamper_map.length > 0 ? (
                <div className="space-y-3 bg-[#f7f8f5] p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#f0d2ca] bg-[#fff6f3] px-4 py-2.5 text-xs text-[#9b4e3f]">
                    <span className="font-semibold">
                      Tamper localization: {result.tampered_block_count} of {result.total_blocks} blocks modified ({result.tamper_percentage}%) — click or hover a red box to inspect its SHA-256 hash.
                    </span>
                    <button
                      type="button"
                      onClick={() => setShowTamperOverlay(v => !v)}
                      className="rounded-lg border border-[#e6bcb1] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#991b1b] hover:bg-[#fff9f7]"
                    >
                      {showTamperOverlay ? 'Hide tamper boxes' : 'Show tamper boxes'}
                    </button>
                  </div>
                  <div className="flex justify-center">
                    <div
                      className="relative w-full max-w-[680px] overflow-hidden rounded-lg border border-[#d5dad0] bg-white shadow-sm"
                      style={{ aspectRatio: `${result.image_width || 600} / ${result.image_height || 400}` }}
                    >
                      <img
                        src={result.reconstructed_image_url}
                        alt="Restored image with tamper overlay"
                        className="h-full w-full object-fill pointer-events-none"
                      />
                      {showTamperOverlay && result.tamper_map.map((b, idx) => {
                        if (!b.is_tampered) return null;
                        const imgW = result.image_width || 600;
                        const imgH = result.image_height || 400;
                        return (
                          <div
                            key={idx}
                            onClick={() => setHoveredBlock(b)}
                            onMouseEnter={() => setHoveredBlock(b)}
                            className={`absolute cursor-crosshair border border-[#991b1b] bg-[#d97d68]/45 ${
                              hoveredBlock?.x === b.x && hoveredBlock?.y === b.y ? 'ring-2 ring-[#991b1b]' : ''
                            }`}
                            style={{
                              left: `${(b.x / imgW) * 100}%`,
                              top: `${(b.y / imgH) * 100}%`,
                              width: `${(b.w / imgW) * 100}%`,
                              height: `${(b.h / imgH) * 100}%`
                            }}
                          />
                        );
                      })}
                    </div>
                  </div>
                  {hoveredBlock && (
                    <div className="mx-auto max-w-xl rounded-xl border border-[#e6e9e2] bg-white p-3 text-xs shadow-xs">
                      <div className="flex items-center justify-between font-semibold text-[#253a2f]">
                        <span>Block ({hoveredBlock.x}, {hoveredBlock.y}) · {hoveredBlock.w}×{hoveredBlock.h}px</span>
                        <span className="rounded bg-[#fff2ef] px-2 py-0.5 text-[10px] font-bold text-[#991b1b]">TAMPERED</span>
                      </div>
                      <p className="mt-1 truncate font-mono text-[10px] text-[#778078]">Expected: {hoveredBlock.expected_hash}</p>
                      <p className="truncate font-mono text-[10px] text-[#991b1b]">Actual: {hoveredBlock.actual_hash}</p>
                    </div>
                  )}
                </div>
              ) : (
                <div className="flex min-h-64 items-center justify-center bg-[#f7f8f5] p-5">
                  <img src={result.reconstructed_image_url} alt="Restored original image" className="max-h-[520px] max-w-full rounded-lg object-contain" />
                </div>
              )}
              <div className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center sm:px-6">
                <p className="text-sm text-[#778078]">
                  {result.decrypted_roi_count} of {result.total_protected_rois} protected areas restored
                </p>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => void handleDownload()}
                    disabled={downloading}
                    className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#dce4d9] bg-[#f8faf7] px-4 py-2.5 text-sm font-semibold text-[#3c4b3e] transition hover:bg-[#eff4ed] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <Download className="h-4 w-4 text-[#526b55]" />
                    {downloading ? 'Downloading…' : 'Download decrypted image'}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleShare()}
                    disabled={sharing || !result.is_hash_match}
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#526b55] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#435946] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <Share2 className="h-4 w-4" />
                    {sharing ? 'Preparing…' : 'Share image'}
                  </button>
                </div>
              </div>
            </>
          )}
        </section>
      )}

      {shareMessage && <p role="status" className="text-sm text-[#526b55]">{shareMessage}</p>}
    </div>
  );
};
