import React, { useRef, useState } from 'react';
import { Lock, Pencil, RotateCcw, Sliders, Unlock, X, ZoomIn, ZoomOut } from 'lucide-react';
import { BBox, RoiItem } from '../../types';

interface ImageCanvasProps {
  originalUrl: string;
  protectedUrl?: string | null;
  reconstructedUrl?: string | null;
  rois: RoiItem[];
  selectedRoiId?: string | null;
  highlightedRoiIds?: Record<string, boolean>;
  onSelectRoi?: (roi: RoiItem) => void;
  onAddRoi?: (bbox: BBox) => void;
  onDeleteRoi?: (roiId: string) => void;
  drawMode?: boolean;
  onDrawModeChange?: (active: boolean) => void;
  initialViewMode?: 'original' | 'protected' | 'reconstructed' | 'split';
  width?: number;
  height?: number;
}

export const ImageCanvas: React.FC<ImageCanvasProps> = ({
  originalUrl,
  protectedUrl,
  reconstructedUrl,
  rois,
  selectedRoiId,
  highlightedRoiIds,
  onSelectRoi,
  onAddRoi,
  onDeleteRoi,
  drawMode: controlledDrawMode,
  onDrawModeChange,
  initialViewMode = 'original',
  width = 600,
  height = 400
}) => {
  const [zoom, setZoom] = useState(1);
  const [viewMode, setViewMode] = useState<'original' | 'protected' | 'reconstructed' | 'split'>(initialViewMode);
  const [splitPos, setSplitPos] = useState(50);
  const [internalDrawMode, setInternalDrawMode] = useState(false);
  const [dragStart, setDragStart] = useState<{ x: number; y: number } | null>(null);
  const [dragCurrent, setDragCurrent] = useState<{ x: number; y: number } | null>(null);
  const surfaceRef = useRef<HTMLDivElement | null>(null);

  const drawMode = controlledDrawMode ?? internalDrawMode;
  const setDrawMode = (next: boolean | ((prev: boolean) => boolean)) => {
    const resolved = typeof next === 'function' ? next(drawMode) : next;
    if (onDrawModeChange) {
      onDrawModeChange(resolved);
    } else {
      setInternalDrawMode(resolved);
    }
  };

  const [visibleCategories, setVisibleCategories] = useState<{ [key: string]: boolean }>({
    FACE_PORTRAIT: true,
    ID_NUMBER: true,
    SIGNATURE: true,
    QR_CODE: true,
    DOCUMENT_TEXT_BLOCK: true,
    DOCUMENT_BOUNDARY: true,
    NAME_FIELD: true,
    DATE_FIELD: true,
    CUSTOM_SENSITIVE: true
  });

  const toggleCategory = (cat: string) => {
    setVisibleCategories(prev => ({ ...prev, [cat]: !prev[cat] }));
  };

  const currentDisplayUrl = () => {
    if (viewMode === 'protected' && protectedUrl) return protectedUrl;
    if (viewMode === 'reconstructed' && reconstructedUrl) return reconstructedUrl;
    return originalUrl;
  };

  const getRoiColor = (roi: RoiItem, isMarked?: boolean) => {
    if (isMarked === true) {
      return { border: 'border-[#198267]', bg: 'bg-[#198267]/25', text: 'bg-[#198267]' };
    }
    if (isMarked === false) {
      return { border: 'border-dashed border-[#aab5ac]', bg: 'bg-white/10', text: 'bg-[#7d8b80]' };
    }
    switch (roi.privacy_level) {
      case 'CRITICAL':
        return { border: 'border-[#D97D68]', bg: 'bg-[#D97D68]/15', text: 'bg-[#D97D68]' };
      case 'HIGH':
        return { border: 'border-[#E08D79]', bg: 'bg-[#E08D79]/15', text: 'bg-[#E08D79]' };
      case 'MEDIUM':
        return { border: 'border-[#F2D6A1]', bg: 'bg-[#F2D6A1]/20', text: 'bg-[#D4A346]' };
      case 'LOW':
      default:
        return { border: 'border-[#526B55]', bg: 'bg-[#526B55]/15', text: 'bg-[#526B55]' };
    }
  };

  const toImagePoint = (clientX: number, clientY: number) => {
    const el = surfaceRef.current;
    if (!el) return null;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;
    const relX = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
    const relY = Math.max(0, Math.min(1, (clientY - rect.top) / rect.height));
    return {
      x: Math.round(relX * width),
      y: Math.round(relY * height)
    };
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!drawMode || viewMode !== 'original' || !onAddRoi) return;
    const pt = toImagePoint(e.clientX, e.clientY);
    if (!pt) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    setDragStart(pt);
    setDragCurrent(pt);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!drawMode || !dragStart) return;
    const pt = toImagePoint(e.clientX, e.clientY);
    if (pt) setDragCurrent(pt);
  };

  const handlePointerUp = () => {
    if (!drawMode || !dragStart || !dragCurrent || !onAddRoi) {
      setDragStart(null);
      setDragCurrent(null);
      return;
    }
    const x1 = Math.min(dragStart.x, dragCurrent.x);
    const y1 = Math.min(dragStart.y, dragCurrent.y);
    const x2 = Math.max(dragStart.x, dragCurrent.x);
    const y2 = Math.max(dragStart.y, dragCurrent.y);
    setDragStart(null);
    setDragCurrent(null);

    if (x2 - x1 >= 10 && y2 - y1 >= 10) {
      onAddRoi({ x1, y1, x2, y2 });
    }
  };

  const draftRect = dragStart && dragCurrent
    ? {
        x1: Math.min(dragStart.x, dragCurrent.x),
        y1: Math.min(dragStart.y, dragCurrent.y),
        x2: Math.max(dragStart.x, dragCurrent.x),
        y2: Math.max(dragStart.y, dragCurrent.y)
      }
    : null;

  return (
    <div className="flex flex-col h-full bg-[#FFFFFF] rounded-xl border border-[#E4E7DF] overflow-hidden shadow-sm">
      {/* Canvas Top Control Bar */}
      <div className="px-4 py-2.5 border-b border-[#E4E7DF] bg-[#F7F6F0] flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-1 bg-[#FFFFFF] p-1 rounded-lg border border-[#E4E7DF]">
          <button
            type="button"
            onClick={() => setViewMode('original')}
            className={`px-2.5 py-1 rounded text-xs font-medium transition-all ${
              viewMode === 'original'
                ? 'bg-[#526B55] text-white shadow-xs'
                : 'text-[#758078] hover:text-[#24382D]'
            }`}
          >
            Original
          </button>
          {protectedUrl && (
            <button
              type="button"
              onClick={() => {
                setDrawMode(false);
                setViewMode('protected');
              }}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-medium transition-all ${
                viewMode === 'protected'
                  ? 'bg-[#526B55] text-white shadow-xs'
                  : 'text-[#758078] hover:text-[#24382D]'
              }`}
            >
              <Lock className="w-3 h-3" />
              <span>Protected</span>
            </button>
          )}
          {reconstructedUrl && (
            <button
              type="button"
              onClick={() => {
                setDrawMode(false);
                setViewMode('reconstructed');
              }}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-medium transition-all ${
                viewMode === 'reconstructed'
                  ? 'bg-[#526B55] text-white shadow-xs'
                  : 'text-[#758078] hover:text-[#24382D]'
              }`}
            >
              <Unlock className="w-3 h-3 text-[#E9F0E6]" />
              <span>Reconstructed</span>
            </button>
          )}
          {protectedUrl && (
            <button
              type="button"
              onClick={() => {
                setDrawMode(false);
                setViewMode('split');
              }}
              className={`flex items-center gap-1 px-2.5 py-1 rounded text-xs font-medium transition-all ${
                viewMode === 'split'
                  ? 'bg-[#477C78] text-white shadow-xs'
                  : 'text-[#758078] hover:text-[#24382D]'
              }`}
            >
              <Sliders className="w-3 h-3" />
              <span>Compare</span>
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {viewMode === 'original' && onAddRoi && (
            <button
              type="button"
              onClick={() => setDrawMode(m => !m)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                drawMode
                  ? 'border-[#D97D68] bg-[#D97D68] text-white shadow-sm'
                  : 'border-[#526B55] bg-[#eff4ed] text-[#253a2f] hover:bg-[#e1ecde]'
              }`}
            >
              <Pencil className="h-3.5 w-3.5" />
              {drawMode ? 'Done drawing (click & drag image)' : '+ Draw custom area'}
            </button>
          )}

          <div className="flex items-center gap-1.5 bg-[#FFFFFF] px-2 py-1 rounded-lg border border-[#E4E7DF]">
            <button
              type="button"
              onClick={() => setZoom(z => Math.max(0.5, z - 0.25))}
              className="p-1 text-[#758078] hover:text-[#24382D]"
              title="Zoom Out"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <span className="text-[11px] font-mono text-[#24382D] w-12 text-center">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              onClick={() => setZoom(z => Math.min(3, z + 0.25))}
              className="p-1 text-[#758078] hover:text-[#24382D]"
              title="Zoom In"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => setZoom(1)}
              className="p-1 text-[#758078] hover:text-[#24382D]"
              title="Reset"
            >
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* ROI Category Filter Chips */}
      <div className="px-4 py-2 border-b border-[#E4E7DF] bg-[#FFFFFF] flex flex-wrap items-center gap-1.5 text-[11px]">
        <span className="text-[#758078] font-semibold uppercase text-[10px] mr-1">Overlays:</span>
        {Object.keys(visibleCategories).map((cat) => {
          const count = rois.filter(r => r.roi_type === cat).length;
          if (count === 0 && cat !== 'FACE_PORTRAIT' && cat !== 'ID_NUMBER') return null;
          const isVisible = visibleCategories[cat];
          return (
            <button
              key={cat}
              type="button"
              onClick={() => toggleCategory(cat)}
              className={`px-2 py-0.5 rounded-full border transition-all ${
                isVisible
                  ? 'bg-[#E9F0E6] text-[#24382D] border-[#C3D7BE] font-medium'
                  : 'bg-[#F7F6F0] text-[#A0A8A0] border-[#E4E7DF]'
              }`}
            >
              {cat.replace(/_/g, ' ')} ({count})
            </button>
          );
        })}
      </div>

      {drawMode && viewMode === 'original' && (
        <div className="border-b border-[#f0d2ca] bg-[#fff6f3] px-4 py-2 text-xs font-medium text-[#9b4e3f]">
          Drawing mode active: click and drag anywhere on the image below to create a custom protected box.
        </div>
      )}

      {/* Main Canvas Area */}
      <div className="flex-1 overflow-auto bg-[#F7F6F0] p-3 flex items-center justify-center relative select-none">
        <div
          ref={surfaceRef}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          className={`relative shadow-md transition-transform duration-100 ease-out border border-[#D5DAD0] bg-white rounded-lg overflow-hidden ${
            drawMode && viewMode === 'original' ? 'cursor-crosshair touch-none ring-2 ring-[#D97D68]' : ''
          }`}
          style={{
            width: `${Math.min(580, Math.max(220, Math.round(320 * (width / Math.max(1, height)))))}px`,
            maxWidth: '100%',
            aspectRatio: `${width} / ${height}`,
            transform: `scale(${zoom})`,
            transformOrigin: 'center'
          }}
        >
          {viewMode === 'split' && protectedUrl ? (
            <div className="relative w-full h-full overflow-hidden select-none">
              <img
                src={protectedUrl}
                alt="Protected Preview"
                className="absolute inset-0 w-full h-full object-fill pointer-events-none"
              />
              <div
                className="absolute inset-0 overflow-hidden pointer-events-none"
                style={{ clipPath: `inset(0 ${100 - splitPos}% 0 0)` }}
              >
                <img
                  src={originalUrl}
                  alt="Original"
                  className="w-full h-full object-fill pointer-events-none"
                />
              </div>

              <div
                className="absolute top-0 bottom-0 w-0.5 bg-[#526B55] pointer-events-none z-20 flex flex-col items-center"
                style={{ left: `${splitPos}%`, transform: 'translateX(-50%)' }}
              >
                <div className="w-6 h-6 rounded-full bg-[#526B55] text-white flex items-center justify-center shadow-lg text-[10px] font-bold mt-4">
                  ↔
                </div>
              </div>

              <input
                type="range"
                min="0"
                max="100"
                value={splitPos}
                onChange={(e) => setSplitPos(Number(e.target.value))}
                aria-label="Compare original and protected image"
                className="absolute inset-0 w-full h-full opacity-0 cursor-ew-resize z-30"
              />
            </div>
          ) : (
            <div className="relative w-full h-full">
              <img
                src={currentDisplayUrl()}
                alt="Identity Card"
                className="w-full h-full object-fill pointer-events-none"
              />

              {viewMode === 'original' &&
                rois.map((roi) => {
                  if (!visibleCategories[roi.roi_type]) return null;
                  const isSelected = selectedRoiId === roi.id;
                  const isMarked = highlightedRoiIds ? Boolean(highlightedRoiIds[roi.id]) : undefined;
                  const colors = getRoiColor(roi, isMarked);
                  const leftPct = (roi.bbox.x1 / width) * 100;
                  const topPct = (roi.bbox.y1 / height) * 100;
                  const widthPct = ((roi.bbox.x2 - roi.bbox.x1) / width) * 100;
                  const heightPct = ((roi.bbox.y2 - roi.bbox.y1) / height) * 100;

                  return (
                    <div
                      key={roi.id}
                      onClick={(e) => {
                        if (drawMode) return;
                        e.stopPropagation();
                        onSelectRoi?.(roi);
                      }}
                      className={`group absolute transition-all border-2 ${colors.border} ${
                        drawMode ? 'pointer-events-none' : 'cursor-pointer'
                      } ${isSelected ? 'ring-2 ring-[#24382D] ring-offset-1 z-20' : 'hover:opacity-90'} ${colors.bg}`}
                      style={{
                        left: `${leftPct}%`,
                        top: `${topPct}%`,
                        width: `${widthPct}%`,
                        height: `${heightPct}%`
                      }}
                    >
                      <span
                        className={`absolute -top-3.5 left-0 px-1.5 py-0.2 text-[9px] font-bold text-white rounded shadow-xs ${colors.text} uppercase tracking-wider truncate max-w-[140px]`}
                      >
                        {roi.id}: {roi.roi_type.replace(/_/g, ' ')}
                      </span>
                      {onDeleteRoi && !drawMode && roi.roi_type !== 'DOCUMENT_BOUNDARY' && (
                        <button
                          type="button"
                          title="Remove this area"
                          aria-label={`Remove ${roi.id}`}
                          onClick={(e) => {
                            e.stopPropagation();
                            onDeleteRoi(roi.id);
                          }}
                          className={`absolute -right-2 -top-2 h-4 w-4 items-center justify-center rounded-full bg-[#991B1B] text-white shadow-sm ${
                            isSelected ? 'flex' : 'hidden group-hover:flex'
                          }`}
                        >
                          <X className="h-2.5 w-2.5" />
                        </button>
                      )}
                    </div>
                  );
                })}

              {draftRect && (
                <div
                  className="pointer-events-none absolute border-2 border-dashed border-[#D97D68] bg-[#D97D68]/20 z-30"
                  style={{
                    left: `${(draftRect.x1 / width) * 100}%`,
                    top: `${(draftRect.y1 / height) * 100}%`,
                    width: `${((draftRect.x2 - draftRect.x1) / width) * 100}%`,
                    height: `${((draftRect.y2 - draftRect.y1) / height) * 100}%`
                  }}
                />
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
