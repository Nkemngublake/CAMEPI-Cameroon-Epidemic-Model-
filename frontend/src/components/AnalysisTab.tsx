import { useState } from 'react';
import * as api from '../api';
import EChart from './EChart';

export default function AnalysisTab() {
  return (
    <div className="space-y-4">
      <SensitivityPanel />
      <MonteCarloPanel />
    </div>
  );
}

function SensitivityPanel() {
  const [baseline, setBaseline] = useState(2.5);
  const [dt, setDt] = useState(0.25);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<{ param: string; low: number; high: number }[] | null>(null);

  const run = async () => {
    setLoading(true);
    const res = await api.runSensitivity({ baseline_prev_2030: baseline, dt }) as {
      results: { param: string; prev_low: number; prev_high: number }[];
    };
    setResults(
      res.results.map((r) => ({ param: r.param, low: r.prev_low, high: r.prev_high }))
    );
    setLoading(false);
  };

  const chartOption = results
    ? {
        title: { text: 'Sensitivity Tornado — 2030 Prevalence', left: 'center', textStyle: { fontSize: 14 } },
        tooltip: { trigger: 'axis' as const },
        grid: { left: 160, right: 30, top: 40, bottom: 30 },
        xAxis: { type: 'value' as const, name: 'Prevalence (%)' },
        yAxis: {
          type: 'category' as const,
          data: results.map((r) => r.param),
          inverse: true,
        },
        series: [
          {
            name: 'Low', type: 'bar', stack: 'sa',
            data: results.map((r) => r.low),
            itemStyle: { color: '#3b82f6' },
          },
          {
            name: 'High', type: 'bar', stack: 'sa',
            data: results.map((r) => r.high - r.low),
            itemStyle: { color: '#ef4444' },
          },
        ],
      }
    : null;

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <h3 className="font-semibold text-slate-700 mb-3">Sensitivity Analysis</h3>
      <div className="flex items-end gap-4 mb-4">
        <div>
          <label className="block text-xs text-slate-500 mb-1">Baseline Prevalence 2030 (%)</label>
          <input type="number" step={0.1} title="Baseline prevalence in 2030" className="border rounded px-2 py-1.5 text-sm w-28 font-mono" value={baseline} onChange={(e) => setBaseline(Number(e.target.value))} />
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">dt</label>
          <input type="number" step={0.05} title="Sensitivity timestep" className="border rounded px-2 py-1.5 text-sm w-20 font-mono" value={dt} onChange={(e) => setDt(Number(e.target.value))} />
        </div>
        <button onClick={run} disabled={loading} className="bg-blue-600 text-white px-4 py-1.5 rounded text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
          {loading ? 'Running…' : 'Run Sensitivity'}
        </button>
      </div>
      {chartOption && <EChart option={chartOption} style={{ height: 400 }} />}
    </div>
  );
}

function MonteCarloPanel() {
  const [nSamples, setNSamples] = useState(30);
  const [dt, setDt] = useState(0.25);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<{ years: number[]; median: number[]; p5: number[]; p95: number[] } | null>(null);

  const run = async () => {
    setLoading(true);
    const res = await api.runMonteCarlo({ n_samples: nSamples, dt }) as {
      years: number[]; median: number[]; p5: number[]; p95: number[];
    };
    setResults(res);
    setLoading(false);
  };

  const chartOption = results
    ? {
        title: { text: `Monte Carlo LHS (n=${nSamples})`, left: 'center', textStyle: { fontSize: 14 } },
        tooltip: { trigger: 'axis' as const },
        legend: { bottom: 0 },
        grid: { top: 40, right: 30, bottom: 50, left: 60 },
        xAxis: { type: 'category' as const, data: results.years.map(String) },
        yAxis: { type: 'value' as const, name: 'Prevalence (%)' },
        series: [
          {
            name: 'p5–p95', type: 'line', symbol: 'none',
            data: results.p5,
            lineStyle: { opacity: 0 },
            areaStyle: { color: 'rgba(59,130,246,0.15)' },
            stack: 'ci',
          },
          {
            name: '', type: 'line', symbol: 'none',
            data: results.p95.map((v: number, i: number) => v - results.p5[i]),
            lineStyle: { opacity: 0 },
            areaStyle: { color: 'rgba(59,130,246,0.15)' },
            stack: 'ci',
          },
          {
            name: 'Median', type: 'line', symbol: 'none',
            data: results.median,
            lineStyle: { width: 2.5 },
          },
        ],
      }
    : null;

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <h3 className="font-semibold text-slate-700 mb-3">Monte Carlo LHS</h3>
      <div className="flex items-end gap-4 mb-4">
        <div>
          <label className="block text-xs text-slate-500 mb-1">Samples</label>
          <input type="number" min={5} max={500} title="Monte Carlo sample count" className="border rounded px-2 py-1.5 text-sm w-24 font-mono" value={nSamples} onChange={(e) => setNSamples(Number(e.target.value))} />
        </div>
        <div>
          <label className="block text-xs text-slate-500 mb-1">dt</label>
          <input type="number" step={0.05} title="Monte Carlo timestep" className="border rounded px-2 py-1.5 text-sm w-20 font-mono" value={dt} onChange={(e) => setDt(Number(e.target.value))} />
        </div>
        <button onClick={run} disabled={loading} className="bg-blue-600 text-white px-4 py-1.5 rounded text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
          {loading ? 'Running…' : 'Run MC'}
        </button>
      </div>
      {chartOption && <EChart option={chartOption} style={{ height: 400 }} />}
    </div>
  );
}
