import { useEffect, useState } from 'react';
import { useAppStore } from '../stores/appStore';
import * as api from '../api';
import type { RunInfo } from '../types/model';

export default function RunsTab() {
  const runs = useAppStore((s) => s.runs);
  const fetchRuns = useAppStore((s) => s.fetchRuns);
  const scenarios = useAppStore((s) => s.scenarios);
  const bands = useAppStore((s) => s.bands);
  const [starting, setStarting] = useState(false);

  // Form state
  const [scenario, setScenario] = useState('S0_CMR_baseline');
  const [band, setBand] = useState('central');
  const [runName, setRunName] = useState('');
  const [outputDir, setOutputDir] = useState('');
  const [skipFigures, setSkipFigures] = useState(false);

  useEffect(() => { fetchRuns(); }, []);

  // Auto-refresh running runs
  useEffect(() => {
    const hasActive = runs.some((r) => r.status === 'running' || r.status === 'paused');
    if (!hasActive) return;
    const iv = setInterval(fetchRuns, 2000);
    return () => clearInterval(iv);
  }, [runs]);

  const handleStart = async () => {
    setStarting(true);
    await api.startRun({
      scenario,
      band,
      run_name: runName || undefined,
      output_dir: outputDir || undefined,
      skip_figures: skipFigures,
    });
    setStarting(false);
    await fetchRuns();
  };

  const handleDelete = async (id: string) => {
    await api.deleteRun(id);
    await fetchRuns();
  };

  const scenarioKeys = scenarios ? Object.keys(scenarios) : [];
  const bandKeys = bands ? Object.keys(bands) : [];

  return (
    <div className="space-y-4">
      {/* New run form */}
      <div className="bg-white rounded-lg shadow p-4">
        <h3 className="font-semibold text-slate-700 mb-3">Launch Full Pipeline Run</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-3">
          <div>
            <label className="block text-xs text-slate-500 mb-1">Scenario</label>
            <select className="w-full border rounded px-2 py-1.5 text-sm bg-white" title="Select scenario" aria-label="Select scenario" value={scenario} onChange={(e) => setScenario(e.target.value)}>
              {scenarioKeys.map((k) => <option key={k} value={k}>{scenarios![k].name || k}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Band</label>
            <select className="w-full border rounded px-2 py-1.5 text-sm bg-white" title="Select uncertainty band" aria-label="Select uncertainty band" value={band} onChange={(e) => setBand(e.target.value)}>
              {bandKeys.map((k) => <option key={k} value={k}>{k}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Run Name (optional)</label>
            <input className="w-full border rounded px-2 py-1.5 text-sm" placeholder="auto-generated" value={runName} onChange={(e) => setRunName(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Output Dir (optional)</label>
            <input className="w-full border rounded px-2 py-1.5 text-sm" placeholder="default: results/" value={outputDir} onChange={(e) => setOutputDir(e.target.value)} />
          </div>
        </div>
        <div className="flex items-center gap-4">
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input type="checkbox" checked={skipFigures} onChange={(e) => setSkipFigures(e.target.checked)} />
            Skip figure generation
          </label>
          <button
            onClick={handleStart}
            disabled={starting}
            className="bg-blue-600 text-white px-6 py-2 rounded text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {starting ? 'Starting…' : 'Start Run'}
          </button>
        </div>
      </div>

      {/* Run list */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b">
            <tr>
              <th className="text-left px-4 py-2 text-slate-500">Name</th>
              <th className="text-left px-4 py-2 text-slate-500">Scenario</th>
              <th className="text-left px-4 py-2 text-slate-500">Status</th>
              <th className="text-right px-4 py-2 text-slate-500">Progress</th>
              <th className="text-left px-4 py-2 text-slate-500">Started</th>
              <th className="px-4 py-2"></th>
            </tr>
          </thead>
          <tbody>
            {runs.length === 0 ? (
              <tr><td colSpan={6} className="text-center py-8 text-slate-400">No runs yet</td></tr>
            ) : (
              runs.map((r) => <RunRow key={r.id} run={r} onDelete={handleDelete} />)
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function RunRow({ run, onDelete }: { run: RunInfo; onDelete: (id: string) => void }) {
  const statusColors: Record<string, string> = {
    running: 'bg-blue-100 text-blue-700',
    paused: 'bg-yellow-100 text-yellow-700',
    completed: 'bg-green-100 text-green-700',
    failed: 'bg-red-100 text-red-700',
    cancelled: 'bg-slate-100 text-slate-600',
  };

  return (
    <tr className="border-b last:border-0 hover:bg-slate-50">
      <td className="px-4 py-2 font-mono text-xs">{run.run_name}</td>
      <td className="px-4 py-2">{run.scenario}</td>
      <td className="px-4 py-2">
        <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusColors[run.status] ?? ''}`}>
          {run.status}
        </span>
      </td>
      <td className="px-4 py-2 text-right font-mono">{(run.progress * 100).toFixed(0)}%</td>
      <td className="px-4 py-2 text-xs text-slate-500">{run.started_at?.slice(0, 19)}</td>
      <td className="px-4 py-2 text-right">
        {run.status !== 'running' && (
          <button onClick={() => onDelete(run.id)} className="text-xs text-red-500 hover:underline">Delete</button>
        )}
      </td>
    </tr>
  );
}
