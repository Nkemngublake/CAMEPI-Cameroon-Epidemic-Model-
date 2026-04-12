import { useEffect, useState } from 'react';
import { useAppStore } from '../stores/appStore';
import * as api from '../api';

export default function CalibrationTab() {
  const runs = useAppStore((s) => s.runs);
  const fetchRuns = useAppStore((s) => s.fetchRuns);
  const [selectedRun, setSelectedRun] = useState('');
  const [report, setReport] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { fetchRuns(); }, []);

  const completedRuns = runs.filter((r) => r.status === 'completed');

  const loadReport = async (runId: string) => {
    setSelectedRun(runId);
    setError(null);
    setLoading(true);
    try {
      const res = await api.getCalibration(runId);
      setReport(res.report);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
      setReport(null);
    }
    setLoading(false);
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-lg shadow p-4">
        <h3 className="font-semibold text-slate-700 mb-3">Calibration Report</h3>
        <div className="flex items-end gap-4 mb-4">
          <div>
            <label className="block text-xs text-slate-500 mb-1">Select completed run</label>
            <select
              className="border rounded px-3 py-1.5 text-sm bg-white min-w-[250px]"
              title="Select completed run"
              aria-label="Select completed run"
              value={selectedRun}
              onChange={(e) => loadReport(e.target.value)}
            >
              <option value="">— choose —</option>
              {completedRuns.map((r) => (
                <option key={r.id} value={r.id}>{r.run_name} ({r.scenario})</option>
              ))}
            </select>
          </div>
          {selectedRun && (
            <button
              onClick={() => loadReport(selectedRun)}
              className="text-sm text-blue-600 hover:underline"
            >
              Refresh
            </button>
          )}
        </div>

        {loading && <p className="text-slate-500 text-sm">Loading report...</p>}
        {error && <p className="text-red-600 text-sm">{error}</p>}
        {report && (
          <pre className="bg-slate-50 border rounded p-4 text-xs font-mono whitespace-pre-wrap overflow-auto max-h-[600px] text-slate-700">
            {report}
          </pre>
        )}
        {!report && !loading && !error && (
          <p className="text-slate-400 text-sm">Select a completed run to view its calibration report.</p>
        )}
      </div>
    </div>
  );
}
