import { useEffect, useState } from 'react';
import { useAppStore } from '../stores/appStore';
import * as api from '../api';

export default function FiguresTab() {
  const runs = useAppStore((s) => s.runs);
  const fetchRuns = useAppStore((s) => s.fetchRuns);
  const [selectedRun, setSelectedRun] = useState('');
  const [figures, setFigures] = useState<string[]>([]);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => { fetchRuns(); }, []);

  const completedRuns = runs.filter((r) => r.status === 'completed');

  const loadFigures = async (runId: string) => {
    setSelectedRun(runId);
    setSelected(null);
    const res = await api.listFigures(runId);
    setFigures(res.figures);
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-lg shadow p-4">
        <h3 className="font-semibold text-slate-700 mb-3">Figures & Export</h3>
        <div className="flex items-end gap-4 mb-4">
          <div>
            <label className="block text-xs text-slate-500 mb-1">Select completed run</label>
            <select
              className="border rounded px-3 py-1.5 text-sm bg-white min-w-[250px]"
              title="Select completed run"
              aria-label="Select completed run"
              value={selectedRun}
              onChange={(e) => loadFigures(e.target.value)}
            >
              <option value="">— choose —</option>
              {completedRuns.map((r) => (
                <option key={r.id} value={r.id}>{r.run_name} ({r.scenario})</option>
              ))}
            </select>
          </div>
        </div>

        {figures.length > 0 ? (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {figures.map((fig) => (
              <button
                key={fig}
                onClick={() => setSelected(fig)}
                className={`border rounded p-2 text-xs text-center hover:border-blue-400 transition ${
                  selected === fig ? 'border-blue-500 bg-blue-50' : ''
                }`}
              >
                <img
                  src={api.figureUrl(selectedRun, fig)}
                  alt={fig}
                  className="w-full rounded mb-1"
                  loading="lazy"
                />
                {fig.replace('.png', '').replace(/_/g, ' ')}
              </button>
            ))}
          </div>
        ) : selectedRun ? (
          <p className="text-slate-400 text-sm">No figures found for this run.</p>
        ) : (
          <p className="text-slate-400 text-sm">Select a completed run to view its figures.</p>
        )}
      </div>

      {/* Full-size preview */}
      {selected && selectedRun && (
        <div className="bg-white rounded-lg shadow p-4">
          <div className="flex items-center justify-between mb-3">
            <h4 className="font-medium text-slate-700">
              {selected.replace('.png', '').replace(/_/g, ' ')}
            </h4>
            <a
              href={api.figureUrl(selectedRun, selected)}
              download={selected}
              className="text-sm text-blue-600 hover:underline"
            >
              Download PNG
            </a>
          </div>
          <img
            src={api.figureUrl(selectedRun, selected)}
            alt={selected}
            className="w-full max-w-4xl mx-auto rounded"
          />
        </div>
      )}
    </div>
  );
}
