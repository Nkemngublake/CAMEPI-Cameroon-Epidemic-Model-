import { useMemo } from 'react';
import EChart from './EChart';
import { useWsStore } from '../stores/wsStore';
import { useAppStore } from '../stores/appStore';

export default function SimulationTab() {
  const { status, progress, currentYear, metrics, error, elapsed, send, clearMetrics } = useWsStore();
  const scenarios = useAppStore((s) => s.scenarios);
  const bands = useAppStore((s) => s.bands);
  const selectedScenario = useAppStore((s) => s.selectedScenario);
  const selectedBand = useAppStore((s) => s.selectedBand);
  const setSelectedScenario = useAppStore((s) => s.setSelectedScenario);
  const setSelectedBand = useAppStore((s) => s.setSelectedBand);
  const config = useAppStore((s) => s.config);

  const dt = config?.dt as number ?? 0.1;

  const handleStart = () => {
    clearMetrics();
    send({ cmd: 'start', scenario: selectedScenario, band: selectedBand, dt });
  };

  const prevalenceOption = useMemo(() => ({
    title: { text: 'HIV Prevalence (%) — Live', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis' as const },
    legend: { bottom: 0, data: ['Overall', 'Male', 'Female'] },
    grid: { top: 40, right: 30, bottom: 50, left: 60 },
    xAxis: { type: 'value' as const, name: 'Year', min: 1985, max: config?.end_year ?? 2070 },
    yAxis: { type: 'value' as const, name: '%', min: 0 },
    series: [
      {
        name: 'Overall', type: 'line', smooth: true, symbol: 'none',
        data: metrics.map((m) => [m.year, +(m.prevalence * 100).toFixed(3)]),
        lineStyle: { width: 2.5 },
      },
      {
        name: 'Male', type: 'line', smooth: true, symbol: 'none',
        data: metrics.map((m) => [m.year, +(m.prevalence_m * 100).toFixed(3)]),
        lineStyle: { width: 1.5, type: 'dashed' as const },
      },
      {
        name: 'Female', type: 'line', smooth: true, symbol: 'none',
        data: metrics.map((m) => [m.year, +(m.prevalence_f * 100).toFixed(3)]),
        lineStyle: { width: 1.5, type: 'dashed' as const },
      },
    ],
  }), [metrics, config]);

  const cascadeOption = useMemo(() => ({
    title: { text: 'ART Coverage & Diagnosis', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis' as const },
    legend: { bottom: 0, data: ['ART Coverage', 'Diagnosed'] },
    grid: { top: 40, right: 30, bottom: 50, left: 60 },
    xAxis: { type: 'value' as const, name: 'Year', min: 1985, max: config?.end_year ?? 2070 },
    yAxis: { type: 'value' as const, name: '%', min: 0, max: 100 },
    series: [
      {
        name: 'ART Coverage', type: 'line', smooth: true, symbol: 'none',
        data: metrics.map((m) => [m.year, +(m.art_coverage * 100).toFixed(2)]),
        lineStyle: { width: 2 },
      },
      {
        name: 'Diagnosed', type: 'line', smooth: true, symbol: 'none',
        data: metrics.map((m) => [m.year, +(m.diagnosed_frac * 100).toFixed(2)]),
        lineStyle: { width: 2, type: 'dashed' as const },
      },
    ],
  }), [metrics, config]);

  const scenarioKeys = scenarios ? Object.keys(scenarios) : [];
  const bandKeys = bands ? Object.keys(bands) : [];
  const latest = metrics.length > 0 ? metrics[metrics.length - 1] : null;

  return (
    <div className="space-y-4">
      {/* Controls row */}
      <div className="bg-white rounded-lg shadow p-4 flex flex-wrap items-end gap-4">
        <div>
          <label className="block text-xs text-slate-500 mb-1">Scenario</label>
          <select
            className="border rounded px-3 py-1.5 text-sm bg-white"
            title="Select scenario"
            aria-label="Select scenario"
            value={selectedScenario}
            onChange={(e) => setSelectedScenario(e.target.value)}
            disabled={status === 'running'}
          >
            {scenarioKeys.map((k) => (
              <option key={k} value={k}>{scenarios![k].name || k}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">Band</label>
          <select
            className="border rounded px-3 py-1.5 text-sm bg-white"
            title="Select uncertainty band"
            aria-label="Select uncertainty band"
            value={selectedBand}
            onChange={(e) => setSelectedBand(e.target.value)}
            disabled={status === 'running'}
          >
            {bandKeys.map((k) => (
              <option key={k} value={k}>{k}</option>
            ))}
          </select>
        </div>

        <div className="flex gap-2">
          {status === 'idle' || status === 'complete' || status === 'error' ? (
            <button onClick={handleStart} className="bg-blue-600 text-white px-4 py-1.5 rounded text-sm font-medium hover:bg-blue-700">
              Start
            </button>
          ) : status === 'running' ? (
            <>
              <button onClick={() => send({ cmd: 'pause' })} className="bg-yellow-500 text-white px-4 py-1.5 rounded text-sm font-medium hover:bg-yellow-600">
                Pause
              </button>
              <button onClick={() => send({ cmd: 'cancel' })} className="bg-red-500 text-white px-4 py-1.5 rounded text-sm font-medium hover:bg-red-600">
                Cancel
              </button>
            </>
          ) : status === 'paused' ? (
            <>
              <button onClick={() => send({ cmd: 'resume' })} className="bg-green-600 text-white px-4 py-1.5 rounded text-sm font-medium hover:bg-green-700">
                Resume
              </button>
              <button onClick={() => send({ cmd: 'cancel' })} className="bg-red-500 text-white px-4 py-1.5 rounded text-sm font-medium hover:bg-red-600">
                Cancel
              </button>
            </>
          ) : null}
        </div>

        {/* Status badges */}
        <div className="ml-auto flex items-center gap-4 text-sm">
          {status !== 'idle' && (
            <>
              <span className="text-slate-500">
                Year: <span className="font-mono font-medium text-slate-800">{Math.round(currentYear)}</span>
              </span>
              <span className="text-slate-500">
                Progress: <span className="font-mono font-medium text-slate-800">{(progress * 100).toFixed(1)}%</span>
              </span>
            </>
          )}
          {elapsed !== null && (
            <span className="text-green-600 font-medium">Done in {elapsed}s</span>
          )}
          {error && <span className="text-red-600 font-medium">{error}</span>}
        </div>
      </div>

      {/* Progress bar */}
      {status === 'running' || status === 'paused' ? (
        <progress
          className="w-full h-1.5 [&::-webkit-progress-bar]:bg-slate-200 [&::-webkit-progress-bar]:rounded-full [&::-webkit-progress-value]:rounded-full [&::-webkit-progress-value]:bg-blue-500"
          max={1}
          value={progress}
          aria-label="Simulation progress"
        />
      ) : null}

      {/* Metric cards */}
      {latest && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <MetricCard label="Prevalence" value={`${(latest.prevalence * 100).toFixed(2)}%`} />
          <MetricCard label="ART Coverage" value={`${(latest.art_coverage * 100).toFixed(1)}%`} />
          <MetricCard label="Population" value={formatNum(latest.population)} />
          <MetricCard label="Cumulative Infections" value={formatNum(latest.cum_new_inf)} />
        </div>
      )}

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-lg shadow p-3">
          <EChart option={prevalenceOption} style={{ height: 350 }} />
        </div>
        <div className="bg-white rounded-lg shadow p-3">
          <EChart option={cascadeOption} style={{ height: 350 }} />
        </div>
      </div>
    </div>
  );
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white rounded-lg shadow p-3">
      <div className="text-xs text-slate-500">{label}</div>
      <div className="text-lg font-semibold text-slate-800 font-mono">{value}</div>
    </div>
  );
}

function formatNum(n: number) {
  if (n >= 1e6) return `${(n / 1e6).toFixed(2)}M`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)}K`;
  return n.toFixed(0);
}
