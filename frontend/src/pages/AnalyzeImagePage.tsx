import React, { useEffect, useState } from 'react';
import { AlertCircle, ArrowRight, Check, Clock3, Download, FileImage, LockKeyhole, Pencil, ShieldCheck, Trash2, UnlockKeyhole, Upload } from 'lucide-react';
import { ImageCanvas } from '../components/canvas/ImageCanvas';
import { Badge } from '../components/common/Badge';
import { AnalysisResponse, BBox, EncryptResponse, RoiItem, SampleCard } from '../types';
import { api } from '../services/api';
import { downloadImage } from '../services/shareImage';

interface AnalyzeImagePageProps {
  currentAnalysis: AnalysisResponse | null;
  setCurrentAnalysis: (analysis: AnalysisResponse | null) => void;
  setLastPackage: (pkg: EncryptResponse | null) => void;
  setActivePage: (page: string) => void;
  onDecryptPackage: (packageId: string) => void;
}

export const AnalyzeImagePage: React.FC<AnalyzeImagePageProps> = ({
  currentAnalysis,
  setCurrentAnalysis,
  setLastPackage,
  setActivePage,
  onDecryptPackage
}) => {
  const [samples, setSamples] = useState<SampleCard[]>([]);
  const [loadingSamples, setLoadingSamples] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [drawMode, setDrawMode] = useState(false);
  const [selectedRoiId, setSelectedRoiId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getSamples()
      .then(setSamples)
      .catch((err: unknown) => {
        console.error('Error fetching sample images:', err);
        setError('Demo cards could not be loaded. You can still upload an image from your device.');
      })
      .finally(() => setLoadingSamples(false));
  }, []);

  const runAnalysis = async (analyze: () => Promise<AnalysisResponse>) => {
    setAnalyzing(true);
    setError(null);
    setCurrentAnalysis(null);
    setLastPackage(null);
    try {
      setCurrentAnalysis(await analyze());
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to process this image. Please try another file.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleFileUpload = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) void runAnalysis(() => api.analyzeUpload(file));
    event.target.value = '';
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
    const updatedList = [...currentAnalysis.rois, newRoi];
    setError(null);
    try {
      const updated = await api.updateAnalysisRois(currentAnalysis.analysis_id, updatedList);
      setCurrentAnalysis(updated);
      setLastPackage(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not save custom area.');
    }
  };

  const handleDeleteRoi = async (roiId: string) => {
    if (!currentAnalysis) return;
    const updatedList = currentAnalysis.rois.filter(r => r.id !== roiId);
    setError(null);
    try {
      const updated = await api.updateAnalysisRois(currentAnalysis.analysis_id, updatedList);
      setCurrentAnalysis(updated);
      setLastPackage(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not remove area.');
    }
  };

  const sensitiveCount = currentAnalysis?.rois.filter(
    roi => roi.privacy_level === 'CRITICAL' || roi.privacy_level === 'HIGH'
  ).length ?? 0;
  const selectedRoi = currentAnalysis?.rois.find(r => r.id === selectedRoiId) ?? null;

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-5 py-6 sm:px-8 sm:py-8">
      {analyzing && (
        <div role="status" aria-live="polite" className="fixed inset-0 z-50 flex items-center justify-center bg-[#19251d]/55 p-4 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl bg-white p-7 text-center shadow-xl">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#eff4ed] text-[#526b55]">
              <Clock3 className="h-6 w-6 animate-pulse" />
            </div>
            <h3 className="mt-4 font-heading text-lg font-semibold text-[#253a2f]">Checking your image</h3>
            <p className="mt-2 text-sm leading-5 text-[#778078]">This can take a little while. Keep this page open.</p>
            <div className="mt-5 h-1.5 overflow-hidden rounded-full bg-[#edf1eb]">
              <div className="h-full w-1/2 animate-pulse rounded-full bg-[#658b62]" />
            </div>
          </div>
        </div>
      )}

      <section className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#71836f]">Protect an image</p>
          <h2 className="mt-2 font-heading text-2xl font-semibold tracking-tight text-[#253a2f]">Start with an image</h2>
          <p className="mt-1 max-w-2xl text-sm leading-6 text-[#778078]">
            Upload a photo to find sensitive areas before deciding what to protect.
          </p>
        </div>
        {currentAnalysis && (
          <button
            type="button"
            onClick={() => setCurrentAnalysis(null)}
            className="self-start rounded-lg px-3 py-2 text-sm font-medium text-[#526b55] transition hover:bg-white sm:self-auto"
          >
            Choose another image
          </button>
        )}
      </section>

      <div className="grid gap-5 lg:grid-cols-[minmax(240px,0.75fr)_minmax(0,1.65fr)]">
        <aside className="space-y-5">
          <section className="rounded-2xl border border-[#e6e9e2] bg-white p-5 shadow-sm">
            <h3 className="font-heading text-base font-semibold text-[#253a2f]">Upload from your device</h3>
            <p className="mt-1 text-sm text-[#818981]">JPG, PNG, BMP, or WebP</p>
            <label className={`mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-[#cfd9cb] bg-[#f8faf7] px-4 text-center transition hover:border-[#789175] hover:bg-[#f1f6ef] ${currentAnalysis ? 'min-h-24 py-3' : 'min-h-36 py-4'} ${analyzing ? 'pointer-events-none opacity-60' : ''}`}>
              <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-white text-[#526b55] shadow-sm">
                <Upload className="h-5 w-5" />
              </span>
              <span className="mt-3 text-sm font-semibold text-[#35513b]">Select an image</span>
              <span className="mt-1 text-xs text-[#899189]">The image is sent to this workspace for processing</span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp,image/bmp"
                onChange={handleFileUpload}
                disabled={analyzing}
                className="sr-only"
              />
            </label>
          </section>

          {error && (
            <div role="alert" className="flex items-start gap-2 rounded-xl border border-[#f0d2ca] bg-[#fff6f3] p-3.5 text-sm text-[#9b4e3f]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <section className="rounded-2xl border border-[#dce9e2] bg-gradient-to-br from-white to-[#f0f8f3] p-5 shadow-sm">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="font-heading text-base font-semibold text-[#253a2f]">Try a demo card</h3>
                <p className="mt-1 text-xs leading-5 text-[#818981]">Choose a sample to load it and run the full analysis.</p>
              </div>
              <span className="rounded-full bg-[#e0f1e9] px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-[#176b56]">
                {samples.length} samples
              </span>
            </div>
            <div className="mt-4 space-y-2">
              {loadingSamples && (
                <p role="status" className="rounded-xl bg-white/80 px-3 py-4 text-center text-xs text-[#718078]">
                  Loading demo cards…
                </p>
              )}
              {!loadingSamples && samples.length === 0 && (
                <p className="rounded-xl bg-white/80 px-3 py-4 text-center text-xs text-[#718078]">
                  {error ?? 'No demo cards are available right now.'}
                </p>
              )}
                {samples.map(sample => (
                  <button
                    key={sample.filename}
                    type="button"
                    onClick={() => void runAnalysis(() => api.analyzeSample(sample.filename))}
                    disabled={analyzing}
                    className="card-lift group flex w-full items-center gap-3 rounded-xl border border-[#e6ede8] bg-white p-2 text-left disabled:cursor-wait disabled:opacity-60"
                  >
                    <img
                      src={sample.path}
                      alt={`${sample.doc_type.replace(/-/g, ' ')} demo card`}
                      className="h-14 w-[78px] shrink-0 rounded-lg bg-[#edf2ee] object-cover"
                      loading="lazy"
                    />
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold capitalize text-[#263d33]">
                        {sample.doc_type.replace(/-/g, ' ')} card
                      </span>
                      <span className="mt-1 inline-flex items-center gap-1 text-[11px] font-semibold text-[#198267]">
                        Load and analyze
                        <ArrowRight className="h-3 w-3 transition-transform group-hover:translate-x-1" />
                      </span>
                    </span>
                  </button>
                ))}
            </div>
          </section>
        </aside>

        <div className="min-w-0 space-y-5">
          <section className="overflow-hidden rounded-2xl border border-[#e6e9e2] bg-white p-3 shadow-sm sm:p-4">
            {currentAnalysis ? (
              <div className="flex flex-col">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2 px-1">
                  <div className="flex min-w-0 items-center gap-2">
                    <FileImage className="h-4 w-4 shrink-0 text-[#71836f]" />
                    <span className="truncate text-sm font-medium text-[#3c4b3e]">{currentAnalysis.filename}</span>
                  </div>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-[#eff4ed] px-2.5 py-1 text-xs font-medium text-[#526b55]">
                    <Check className="h-3.5 w-3.5" />
                    Image checked
                  </span>
                </div>
                <div className="min-h-0 flex-1">
                  <ImageCanvas
                    originalUrl={currentAnalysis.original_image_url}
                    protectedUrl={currentAnalysis.protected_preview_url}
                    reconstructedUrl={currentAnalysis.reconstructed_image_url}
                    rois={currentAnalysis.rois}
                    selectedRoiId={selectedRoiId}
                    onSelectRoi={(roi) => setSelectedRoiId(roi.id)}
                    onAddRoi={(bbox) => void handleAddCustomRoi(bbox)}
                    onDeleteRoi={(id) => void handleDeleteRoi(id)}
                    drawMode={drawMode}
                    onDrawModeChange={setDrawMode}
                    width={currentAnalysis.width}
                    height={currentAnalysis.height}
                  />
                </div>
              </div>
            ) : (
              <div className="flex h-full min-h-[330px] flex-col items-center justify-center rounded-xl bg-[#f8faf7] px-6 text-center">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white text-[#789175] shadow-sm">
                  <FileImage className="h-7 w-7" strokeWidth={1.5} />
                </div>
                <h3 className="mt-4 font-heading text-base font-semibold text-[#3c4b3e]">Your preview will appear here</h3>
                <p className="mt-1 max-w-sm text-sm leading-5 text-[#899189]">
                  Select an image to review detected private areas before protecting it.
                </p>
              </div>
            )}
          </section>

          {currentAnalysis && (
            <section className="rounded-2xl border border-[#e6e9e2] bg-white p-5 shadow-sm sm:p-6">
              <div className="grid gap-5 md:grid-cols-2 md:items-start">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-heading text-base font-semibold text-[#253a2f]">Review results</h3>
                    <Badge type="privacy" value={currentAnalysis.priority_band} />
                  </div>
                  <div className="mt-3 flex items-center justify-between border-b border-[#edf0eb] pb-2.5 text-sm">
                    <span className="text-[#778078]">Private areas found</span>
                    <span className="font-semibold text-[#253a2f]">{currentAnalysis.rois.length}</span>
                  </div>
                  <div className="flex items-center justify-between py-2.5 text-sm">
                    <span className="text-[#778078]">Higher sensitivity</span>
                    <span className="font-semibold text-[#253a2f]">{sensitiveCount}</span>
                  </div>
                  <div className="mt-1 flex items-start gap-2 rounded-xl bg-[#f5f8f3] p-3 text-xs leading-5 text-[#68776a]">
                    <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#668466]" />
                    Draw custom areas or click any box on the preview above to inspect or remove it.
                  </div>
                  {selectedRoi && (
                    <div className="mt-3 rounded-xl border border-[#e6e9e2] bg-[#fafbf9] p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#253a2f]">{selectedRoi.id}: {selectedRoi.roi_type.replace(/_/g, ' ')}</span>
                        <Badge type="privacy" value={selectedRoi.privacy_level} />
                      </div>
                      {selectedRoi.ocr_text && (
                        <p className="mt-1 truncate font-mono text-[11px] text-[#68776a]">{selectedRoi.ocr_text}</p>
                      )}
                      {selectedRoi.roi_type !== 'DOCUMENT_BOUNDARY' && (
                        <button
                          type="button"
                          onClick={() => {
                            void handleDeleteRoi(selectedRoi.id);
                            setSelectedRoiId(null);
                          }}
                          className="mt-2 inline-flex items-center gap-1 text-[11px] font-semibold text-[#9b4e3f] hover:underline"
                        >
                          <Trash2 className="h-3 w-3" />
                          Remove this box
                        </button>
                      )}
                    </div>
                  )}
                </div>

                <div className="space-y-2.5">
                  <button
                    type="button"
                    onClick={() => setDrawMode(m => !m)}
                    className={`inline-flex w-full items-center justify-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-semibold transition ${
                      drawMode
                        ? 'border-[#D97D68] bg-[#fff3f0] text-[#9b4e3f]'
                        : 'border-[#dce4d9] bg-white text-[#526b55] hover:bg-[#f5f8f3]'
                    }`}
                  >
                    <Pencil className="h-4 w-4" />
                    {drawMode ? 'Drawing active (drag on image)' : 'Draw custom area on image'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setActivePage('encrypt')}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#526b55] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#435946] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#526b55]"
                  >
                    <LockKeyhole className="h-4 w-4" />
                    {currentAnalysis.package_id ? 'Update protection' : 'Protect this image'}
                    <ArrowRight className="h-4 w-4" />
                  </button>
                  {currentAnalysis.package_id && (
                    <button
                      type="button"
                      onClick={() => onDecryptPackage(currentAnalysis.package_id!)}
                      className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-[#dce4d9] bg-[#f8faf7] px-4 py-2.5 text-sm font-semibold text-[#526b55] transition hover:bg-[#eff4ed]"
                    >
                      <UnlockKeyhole className="h-4 w-4" />
                      Decrypt saved package
                    </button>
                  )}
                  {currentAnalysis.protected_preview_url && (
                    <button
                      type="button"
                      onClick={() => void downloadImage(
                        currentAnalysis.protected_preview_url!,
                        `protected_${currentAnalysis.package_id || currentAnalysis.analysis_id}.png`
                      ).catch((err: unknown) => setError(err instanceof Error ? err.message : 'Download failed.'))}
                      className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-[#dce4d9] bg-white px-4 py-2.5 text-sm font-semibold text-[#526b55] transition hover:bg-[#f5f8f3]"
                    >
                      <Download className="h-4 w-4" />
                      Download protected image
                    </button>
                  )}
                  {currentAnalysis.reconstructed_image_url && (
                    <button
                      type="button"
                      onClick={() => void downloadImage(
                        currentAnalysis.reconstructed_image_url!,
                        `decrypted_${currentAnalysis.package_id || currentAnalysis.analysis_id}.png`
                      ).catch((err: unknown) => setError(err instanceof Error ? err.message : 'Download failed.'))}
                      className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-[#dce4d9] bg-white px-4 py-2.5 text-sm font-semibold text-[#3c4b3e] transition hover:bg-[#f5f8f3]"
                    >
                      <Download className="h-4 w-4 text-[#526b55]" />
                      Download decrypted image
                    </button>
                  )}
                </div>
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  );
};
