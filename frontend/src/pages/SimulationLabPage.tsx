import React, { useEffect, useState } from 'react';
import {
  Play,
  RotateCcw,
  CheckCircle2,
  XCircle,
  FlaskConical,
  ShieldCheck,
  AlertTriangle,
  Eye,
  EyeOff,
  ChevronDown,
  ChevronUp,
  Sparkles,
  Image as ImageIcon,
  Lock,
} from 'lucide-react';
import { api } from '../services/api';
import { SimulationScenario, SimulationRunResult, TamperBlock } from '../types';
import { Badge } from '../components/common/Badge';

const CATEGORIES = ['All scenarios', 'Privacy & Encryption', 'Image Quality', 'Tamper Detection'];

export const SimulationLabPage: React.FC = () => {
  const [scenarios, setScenarios] = useState<SimulationScenario[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('All scenarios');
  const [selectedId, setSelectedId] = useState<string>('SCN-01');
  const [runResult, setRunResult] = useState<SimulationRunResult | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showTamperBoxes, setShowTamperBoxes] = useState(true);
  const [selectedBlock, setSelectedBlock] = useState<{ block: TamperBlock; idx: number } | null>(null);
  const [showCryptoDetails, setShowCryptoDetails] = useState(false);

  useEffect(() => {
    api
      .getScenarios()
      .then((list) => {
        setScenarios(list);
        if (list.length > 0) {
          setSelectedId((prev) => (list.some((item) => item.id === prev) ? prev : list[0].id));
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load scenarios.'));
  }, []);

  const filteredScenarios = scenarios.filter(
    (s) => selectedCategory === 'All scenarios' || s.category === selectedCategory
  );

  const selectedScenario =
    scenarios.find((s) => s.id === selectedId) || filteredScenarios[0] || scenarios[0] || null;

  const handleSelectScenario = (scenarioId: string) => {
    setSelectedId(scenarioId);
    setRunResult(null);
    setError(null);
    setSelectedBlock(null);
    setShowTamperBoxes(true);
    setShowCryptoDetails(false);
  };

  const handleReset = () => {
    setRunResult(null);
    setError(null);
    setSelectedBlock(null);
  };

  const handleRunSimulation = async () => {
    if (!selectedScenario || isRunning) return;
    setIsRunning(true);
    setError(null);
    setRunResult(null);
    setSelectedBlock(null);
    setShowTamperBoxes(true);

    try {
      const res = await api.runScenario(selectedScenario.id);
      setRunResult(res);
      const firstTamperedIdx =
        res.results.visuals?.tamper_map?.filter((b) => b.is_tampered) ?? [];
      setSelectedBlock(
        firstTamperedIdx.length > 0 ? { block: firstTamperedIdx[0], idx: 1 } : null
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Simulation failed to run.');
    } finally {
      setIsRunning(false);
    }
  };

  const visuals = runResult?.results.visuals;
  const tamperedBlocks = (visuals?.tamper_map || []).filter((b) => b.is_tampered);
  const imageWidth = visuals?.image_width || 600;
  const imageHeight = visuals?.image_height || 380;

  const visualCards = visuals
    ? [
        {
          key: 'input',
          stepLabel: '1. Before',
          title: visuals.input_label || 'Original sample ID',
          url: visuals.input_image_url,
          overlayTamper: false,
        },
        {
          key: 'protected',
          stepLabel: '2. Protected',
          title: visuals.protected_label || 'Protected output',
          url: visuals.protected_image_url,
          overlayTamper: false,
        },
        {
          key: 'result',
          stepLabel: '3. After check / restore',
          title: visuals.result_label || 'Verification result',
          url: visuals.result_image_url,
          overlayTamper: tamperedBlocks.length > 0,
        },
      ].filter((card) => Boolean(card.url))
    : [];

  return (
    <div className="min-h-[calc(100vh-4rem)] bg-[#f8faf7] text-[#253a2f]">
      {/* Page Header */}
      <div className="bg-white border-b border-[#e6e9e2]">
        <div className="max-w-7xl mx-auto px-6 py-7 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#eef3ec] text-[#355240] text-xs font-semibold tracking-wide mb-2">
              <FlaskConical className="w-3.5 h-3.5" />
              Interactive Sandbox • Safe Synthetic Card
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-[#253a2f] tracking-tight">
              Simulation Lab
            </h1>
            <p className="text-sm text-[#55665d] mt-1 max-w-2xl">
              Test how ImageShieldX encrypts private regions, checks exact pixel integrity, and spots
              tampering using a synthetic sample ID card—with live before-and-after images and plain
              step-by-step results.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {CATEGORIES.map((category) => {
              const active = selectedCategory === category;
              return (
                <button
                  key={category}
                  type="button"
                  onClick={() => {
                    setSelectedCategory(category);
                    const nextList = scenarios.filter(
                      (s) => category === 'All scenarios' || s.category === category
                    );
                    if (nextList.length > 0 && !nextList.some((s) => s.id === selectedId)) {
                      handleSelectScenario(nextList[0].id);
                    }
                  }}
                  className={`px-3.5 py-2 rounded-xl text-xs font-semibold transition-all border ${
                    active
                      ? 'bg-[#253a2f] text-white border-[#253a2f] shadow-sm'
                      : 'bg-[#f8faf7] text-[#55665d] border-[#e6e9e2] hover:bg-[#eef3ec] hover:text-[#253a2f]'
                  }`}
                >
                  {category}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-6 py-7 grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Sidebar: Scenario Picker */}
        <aside className="lg:col-span-4 space-y-3">
          <div className="flex items-center justify-between px-1">
            <h2 className="text-xs font-bold uppercase tracking-wider text-[#6a7a71]">
              Test Scenarios ({filteredScenarios.length})
            </h2>
            <span className="text-xs text-[#6a7a71]">Pick one to try</span>
          </div>

          <div className="space-y-2.5">
            {filteredScenarios.map((scenario) => {
              const active = selectedScenario?.id === scenario.id;
              return (
                <button
                  key={scenario.id}
                  type="button"
                  onClick={() => handleSelectScenario(scenario.id)}
                  className={`w-full text-left p-4 rounded-2xl border transition-all ${
                    active
                      ? 'bg-white border-[#526b55] ring-2 ring-[#526b55]/15 shadow-sm'
                      : 'bg-white/80 border-[#e6e9e2] hover:bg-white hover:border-[#c9d3c6]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <span
                      className={`text-[11px] font-bold px-2 py-0.5 rounded-md ${
                        active ? 'bg-[#253a2f] text-white' : 'bg-[#eef3ec] text-[#355240]'
                      }`}
                    >
                      {scenario.id}
                    </span>
                    <span className="text-[11px] font-medium text-[#6a7a71]">
                      {scenario.category}
                    </span>
                  </div>
                  <p className="text-sm font-bold text-[#253a2f] leading-snug">{scenario.title}</p>
                  <p className="text-xs text-[#55665d] mt-1 line-clamp-2 leading-relaxed">
                    {scenario.description}
                  </p>
                </button>
              );
            })}
          </div>
        </aside>

        {/* Right Stage */}
        <main className="lg:col-span-8 space-y-5">
          {selectedScenario && (
            <>
              {/* Scenario Overview & Action Card */}
              <div className="bg-white rounded-3xl border border-[#e6e9e2] p-6 shadow-sm">
                <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-bold px-2.5 py-1 rounded-lg bg-[#253a2f] text-white">
                        {selectedScenario.id}
                      </span>
                      <span className="text-xs font-semibold px-2.5 py-1 rounded-lg bg-[#eef3ec] text-[#355240]">
                        {selectedScenario.category}
                      </span>
                    </div>
                    <h2 className="text-xl sm:text-2xl font-bold text-[#253a2f]">
                      {selectedScenario.title}
                    </h2>
                    <p className="text-sm text-[#55665d] leading-relaxed">
                      {selectedScenario.description}
                    </p>
                  </div>

                  <div className="flex items-center gap-2.5 shrink-0">
                    {runResult && (
                      <button
                        type="button"
                        onClick={handleReset}
                        disabled={isRunning}
                        className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl border border-[#dbe2d8] bg-[#f8faf7] hover:bg-[#eef3ec] text-[#253a2f] text-sm font-semibold transition-colors"
                      >
                        <RotateCcw className="w-4 h-4" />
                        Reset
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={handleRunSimulation}
                      disabled={isRunning}
                      className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#253a2f] hover:bg-[#355240] disabled:opacity-60 text-white text-sm font-semibold shadow-sm transition-colors cursor-pointer"
                    >
                      <Play className="w-4 h-4 fill-current" />
                      {isRunning
                        ? 'Running...'
                        : runResult
                          ? 'Run again'
                          : 'Run simulation'}
                    </button>
                  </div>
                </div>

                {/* Expected outcome bar */}
                <div className="mt-4 pt-4 border-t border-[#eef1ea] flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs">
                  <div className="flex items-center gap-2 text-[#55665d]">
                    <Sparkles className="w-4 h-4 text-[#526b55] shrink-0" />
                    <span>
                      <strong className="text-[#253a2f]">What should happen:</strong>{' '}
                      {selectedScenario.expected_outcome}
                    </span>
                  </div>
                  <span className="text-[#6a7a71] shrink-0">
                    Vault &amp; saved packages are untouched
                  </span>
                </div>
              </div>

              {/* Error Banner */}
              {error && (
                <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 flex items-start gap-3 text-rose-800 text-sm">
                  <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-semibold">Could not run simulation</p>
                    <p className="text-xs mt-0.5 text-rose-700">{error}</p>
                  </div>
                </div>
              )}

              {/* Pre-run Explanation Card */}
              {!runResult && !isRunning && (
                <div className="bg-white rounded-3xl border border-[#e6e9e2] p-6 space-y-4">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-xl bg-[#eef3ec] text-[#355240] flex items-center justify-center">
                      <ImageIcon className="w-5 h-5" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-[#253a2f]">
                        4 checks this simulation will run
                      </h3>
                      <p className="text-xs text-[#6a7a71]">
                        Click <span className="font-semibold text-[#253a2f]">Run simulation</span>{' '}
                        above to execute the real crypto and tamper engine on a synthetic ID card.
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {selectedScenario.steps.map((stepText, idx) => (
                      <div
                        key={stepText}
                        className="p-3.5 rounded-2xl bg-[#f8faf7] border border-[#e6e9e2] flex items-start gap-3"
                      >
                        <span className="w-6 h-6 rounded-full bg-[#253a2f] text-white text-xs font-bold flex items-center justify-center shrink-0">
                          {idx + 1}
                        </span>
                        <p className="text-xs sm:text-sm font-medium text-[#253a2f] leading-snug">
                          {stepText}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Running Spinner */}
              {isRunning && (
                <div className="bg-white rounded-3xl border border-[#e6e9e2] p-10 flex flex-col items-center justify-center text-center gap-3">
                  <div className="w-10 h-10 rounded-full border-3 border-[#e6e9e2] border-t-[#253a2f] animate-spin" />
                  <p className="text-sm font-semibold text-[#253a2f]">
                    Running encryption, signature, and pixel checks...
                  </p>
                  <p className="text-xs text-[#6a7a71]">
                    Generating live preview images for {selectedScenario.id}
                  </p>
                </div>
              )}

              {/* Results View */}
              {runResult && !isRunning && (
                <div className="space-y-5">
                  {/* 1. Plain-English Verdict + Metric Chips */}
                  <div
                    className={`rounded-3xl border p-6 shadow-sm ${
                      runResult.results.verdict_passed !== false
                        ? 'bg-emerald-50/70 border-emerald-200'
                        : 'bg-rose-50/70 border-rose-200'
                    }`}
                  >
                    <div className="flex items-start gap-3.5">
                      <div
                        className={`w-10 h-10 rounded-2xl flex items-center justify-center shrink-0 ${
                          runResult.results.verdict_passed !== false
                            ? 'bg-emerald-600 text-white'
                            : 'bg-rose-600 text-white'
                        }`}
                      >
                        {runResult.results.verdict_passed !== false ? (
                          <CheckCircle2 className="w-5 h-5" />
                        ) : (
                          <XCircle className="w-5 h-5" />
                        )}
                      </div>
                      <div className="flex-1 space-y-2">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <h3 className="text-lg font-bold text-[#1f2f26]">
                            {runResult.results.verdict_title || 'Simulation complete'}
                          </h3>
                          <Badge
                            type="status"
                            value={runResult.results.verdict_passed !== false ? 'PASSED' : 'FAILED'}
                          />
                        </div>
                        <p className="text-sm text-[#314238] leading-relaxed">
                          {runResult.results.plain_summary || runResult.disclaimer}
                        </p>

                        {runResult.results.metrics && runResult.results.metrics.length > 0 && (
                          <div className="pt-2 flex flex-wrap gap-2">
                            {runResult.results.metrics.map((metric) => (
                              <div
                                key={`${metric.label}-${metric.value}`}
                                className="px-3 py-1.5 rounded-xl bg-white/90 border border-[#dce4db] text-xs"
                              >
                                <span className="text-[#6a7a71] mr-1.5">{metric.label}:</span>
                                <span className="font-bold text-[#253a2f]">{metric.value}</span>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* 2. Visual Before / Protected / After Comparison */}
                  {visualCards.length > 0 && (
                    <div className="bg-white rounded-3xl border border-[#e6e9e2] p-6 space-y-4 shadow-sm">
                      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                        <div>
                          <h3 className="text-base font-bold text-[#253a2f]">
                            See what happened to the image
                          </h3>
                          <p className="text-xs text-[#6a7a71]">
                            Actual images produced by this simulation run.
                          </p>
                        </div>

                        {tamperedBlocks.length > 0 && (
                          <button
                            type="button"
                            onClick={() => setShowTamperBoxes((v) => !v)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-semibold transition-colors self-start sm:self-auto"
                          >
                            {showTamperBoxes ? (
                              <EyeOff className="w-3.5 h-3.5" />
                            ) : (
                              <Eye className="w-3.5 h-3.5" />
                            )}
                            {showTamperBoxes ? 'Hide tamper grid' : 'Show tamper grid'} (
                            {tamperedBlocks.length} blocks)
                          </button>
                        )}
                      </div>

                      <div
                        className={`grid grid-cols-1 gap-4 ${
                          visualCards.length === 2 ? 'md:grid-cols-2' : 'md:grid-cols-3'
                        }`}
                      >
                        {visualCards.map((card) => (
                          <div
                            key={card.key}
                            className="rounded-2xl border border-[#e6e9e2] bg-[#f8faf7] overflow-hidden flex flex-col"
                          >
                            <div className="px-3.5 py-2.5 border-b border-[#e6e9e2] bg-white flex items-center justify-between gap-2">
                              <span className="text-[11px] font-bold uppercase tracking-wider text-[#526b55]">
                                {card.stepLabel}
                              </span>
                              {card.overlayTamper && (
                                <span className="text-[11px] font-semibold text-rose-600">
                                  Click red box to inspect
                                </span>
                              )}
                            </div>

                            <div className="relative bg-[#eef1ea] w-full">
                              <img
                                src={card.url || ''}
                                alt={card.title}
                                className="w-full h-auto block select-none"
                              />

                              {/* Interactive 32x32 tampered block overlays */}
                              {card.overlayTamper && showTamperBoxes && (
                                <div className="absolute inset-0">
                                  {tamperedBlocks.map((block, idx) => {
                                    const blockNumber = idx + 1;
                                    const isSelected =
                                      selectedBlock?.block.x === block.x &&
                                      selectedBlock?.block.y === block.y;
                                    const leftPct = (block.x / imageWidth) * 100;
                                    const topPct = (block.y / imageHeight) * 100;
                                    const widthPct = (block.w / imageWidth) * 100;
                                    const heightPct = (block.h / imageHeight) * 100;
                                    return (
                                      <button
                                        key={`${block.x}-${block.y}`}
                                        type="button"
                                        onClick={() => setSelectedBlock({ block, idx: blockNumber })}
                                        onMouseEnter={() =>
                                          setSelectedBlock({ block, idx: blockNumber })
                                        }
                                        title={`Modified block #${blockNumber} at (${block.x}, ${block.y})`}
                                        style={{
                                          left: `${leftPct}%`,
                                          top: `${topPct}%`,
                                          width: `${widthPct}%`,
                                          height: `${heightPct}%`,
                                        }}
                                        className={`absolute transition-all cursor-pointer border ${
                                          isSelected
                                            ? 'bg-rose-500/45 border-rose-200 ring-2 ring-rose-600 z-10'
                                            : 'bg-rose-500/25 border-rose-500/80 hover:bg-rose-500/40'
                                        }`}
                                      />
                                    );
                                  })}
                                </div>
                              )}
                            </div>

                            <div className="px-3.5 py-2.5 text-xs font-medium text-[#253a2f]">
                              {card.title}
                            </div>
                          </div>
                        ))}
                      </div>

                      {/* Selected Tamper Block Inspector */}
                      {tamperedBlocks.length > 0 && selectedBlock && (
                        <div className="rounded-2xl border border-rose-200 bg-rose-50/60 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs">
                          <div className="space-y-1">
                            <p className="font-bold text-rose-900">
                              Inspected modified 32×32 block #{selectedBlock.idx} at pixel (
                              {selectedBlock.block.x}, {selectedBlock.block.y})
                            </p>
                            <p className="text-rose-800">
                              The block&apos;s SHA-256 fingerprint no longer matches the signed
                              Merkle tree root, proving those exact pixels were altered.
                            </p>
                          </div>
                          <div className="font-mono text-[11px] bg-white rounded-xl border border-rose-200 px-3 py-2 space-y-0.5 shrink-0">
                            <div>
                              <span className="text-[#6a7a71]">Signed: </span>
                              <span className="text-emerald-700 font-semibold">
                                {selectedBlock.block.expected_hash.slice(0, 14)}...
                              </span>
                            </div>
                            <div>
                              <span className="text-[#6a7a71]">Actual: </span>
                              <span className="text-rose-700 font-semibold">
                                {selectedBlock.block.actual_hash.slice(0, 14)}...
                              </span>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* 3. Real Step-by-Step Execution Log */}
                  <div className="bg-white rounded-3xl border border-[#e6e9e2] p-6 space-y-4 shadow-sm">
                    <div className="flex items-center justify-between">
                      <div>
                        <h3 className="text-base font-bold text-[#253a2f]">
                          Step-by-step execution
                        </h3>
                        <p className="text-xs text-[#6a7a71]">
                          Measured output from each stage of the pipeline
                        </p>
                      </div>
                      <ShieldCheck className="w-5 h-5 text-[#526b55]" />
                    </div>

                    <div className="space-y-2.5">
                      {runResult.results.step_outputs.map((stepOut, idx) => {
                        const statusVal = stepOut.status || 'PASSED';
                        const isFailure =
                          statusVal.includes('TAMPER') ||
                          statusVal.includes('FAILED') ||
                          statusVal.includes('INVALID');
                        return (
                          <div
                            key={`${idx}-${stepOut.step}`}
                            className={`p-4 rounded-2xl border flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 ${
                              isFailure
                                ? 'bg-rose-50/50 border-rose-200'
                                : 'bg-[#f8faf7] border-[#e6e9e2]'
                            }`}
                          >
                            <div className="flex items-start gap-3">
                              <span
                                className={`w-6 h-6 rounded-full text-xs font-bold flex items-center justify-center shrink-0 mt-0.5 ${
                                  isFailure
                                    ? 'bg-rose-600 text-white'
                                    : 'bg-[#253a2f] text-white'
                                }`}
                              >
                                {idx + 1}
                              </span>
                              <div>
                                <p className="text-sm font-bold text-[#253a2f]">{stepOut.step}</p>
                                {stepOut.message && (
                                  <p className="text-xs sm:text-sm text-[#55665d] mt-0.5 leading-relaxed">
                                    {stepOut.message}
                                  </p>
                                )}
                              </div>
                            </div>

                            <div className="flex items-center gap-2 shrink-0 self-start">
                              {typeof stepOut.tampered_blocks === 'number' && (
                                <span className="text-[11px] font-semibold px-2.5 py-1 rounded-lg bg-rose-100 text-rose-800">
                                  {stepOut.tampered_blocks} block(s) •{' '}
                                  {stepOut.tamper_pct?.toFixed(2)}%
                                </span>
                              )}
                              <Badge type="status" value={statusVal} />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* 4. Collapsible Cryptographic Proof Details */}
                  <div className="bg-white rounded-3xl border border-[#e6e9e2] overflow-hidden shadow-sm">
                    <button
                      type="button"
                      onClick={() => setShowCryptoDetails((prev) => !prev)}
                      className="w-full px-6 py-4 flex items-center justify-between text-left hover:bg-[#f8faf7] transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-2.5">
                        <Lock className="w-4 h-4 text-[#526b55]" />
                        <div>
                          <p className="text-sm font-bold text-[#253a2f]">
                            Technical cryptographic proof &amp; hashes
                          </p>
                          <p className="text-xs text-[#6a7a71]">
                            Package ID, SHA-256 fingerprints, Merkle root, and digital signature
                          </p>
                        </div>
                      </div>
                      {showCryptoDetails ? (
                        <ChevronUp className="w-4 h-4 text-[#55665d]" />
                      ) : (
                        <ChevronDown className="w-4 h-4 text-[#55665d]" />
                      )}
                    </button>

                    {showCryptoDetails && (
                      <div className="px-6 pb-5 pt-2 border-t border-[#e6e9e2] grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                        <div className="p-3 rounded-xl bg-[#f8faf7] border border-[#e6e9e2]">
                          <p className="text-[#6a7a71] font-semibold mb-1">Simulated Package ID</p>
                          <p className="font-mono text-[#253a2f] break-all">
                            {runResult.results.package_id}
                          </p>
                        </div>
                        <div className="p-3 rounded-xl bg-[#f8faf7] border border-[#e6e9e2]">
                          <p className="text-[#6a7a71] font-semibold mb-1">
                            32×32 Block Merkle Root (SHA-256)
                          </p>
                          <p className="font-mono text-[#253a2f] break-all">
                            {runResult.results.block_merkle_root || 'N/A'}
                          </p>
                        </div>
                        <div className="p-3 rounded-xl bg-[#f8faf7] border border-[#e6e9e2]">
                          <p className="text-[#6a7a71] font-semibold mb-1">Original SHA-256</p>
                          <p className="font-mono text-[#253a2f] break-all">
                            {runResult.results.original_sha256}
                          </p>
                        </div>
                        <div className="p-3 rounded-xl bg-[#f8faf7] border border-[#e6e9e2]">
                          <p className="text-[#6a7a71] font-semibold mb-1">Protected SHA-256</p>
                          <p className="font-mono text-[#253a2f] break-all">
                            {runResult.results.protected_sha256}
                          </p>
                        </div>
                        <div className="sm:col-span-2 p-3 rounded-xl bg-[#f8faf7] border border-[#e6e9e2]">
                          <p className="text-[#6a7a71] font-semibold mb-1">
                            Digital Signature Prefix (ECDSA + Ed25519)
                          </p>
                          <p className="font-mono text-[#253a2f] break-all">
                            {runResult.results.signature_hex}
                          </p>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
};
