import { lazy, Suspense, useEffect } from 'react';
import { useAppStore } from './stores/appStore';
import { useWsStore } from './stores/wsStore';

const SimulationTab = lazy(() => import('./components/SimulationTab'));
const ParametersTab = lazy(() => import('./components/ParametersTab'));
const RunsTab = lazy(() => import('./components/RunsTab'));
const AnalysisTab = lazy(() => import('./components/AnalysisTab'));
const CalibrationTab = lazy(() => import('./components/CalibrationTab'));
const FiguresTab = lazy(() => import('./components/FiguresTab'));

const TABS = [
  { key: 'simulation', label: 'Live Simulation' },
  { key: 'parameters', label: 'Parameters & Scenarios' },
  { key: 'runs', label: 'Run Manager' },
  { key: 'analysis', label: 'Analysis Tools' },
  { key: 'calibration', label: 'Calibration' },
  { key: 'figures', label: 'Figures & Export' },
] as const;

function App() {
  const tab = useAppStore((s) => s.tab);
  const setTab = useAppStore((s) => s.setTab);
  const fetchConfig = useAppStore((s) => s.fetchConfig);
  const fetchScenarios = useAppStore((s) => s.fetchScenarios);
  const fetchBands = useAppStore((s) => s.fetchBands);
  const connect = useWsStore((s) => s.connect);
  const connected = useWsStore((s) => s.connected);

  useEffect(() => {
    fetchConfig();
    fetchScenarios();
    fetchBands();
    connect();
  }, []);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      {/* Header */}
      <header className="bg-slate-800 text-white px-6 py-3 flex items-center justify-between shadow-md">
        <div className="flex items-center gap-3">
          <h1 className="text-lg font-bold tracking-tight">CAMEPI</h1>
          <span className="text-slate-400 text-sm">HIV Epidemic Model — Cameroon</span>
        </div>
        <div className="flex items-center gap-2 text-sm">
          <span className={`w-2 h-2 rounded-full ${connected ? 'bg-green-400' : 'bg-red-400'}`} />
          <span className="text-slate-300">{connected ? 'Connected' : 'Disconnected'}</span>
        </div>
      </header>

      {/* Tab bar */}
      <nav className="bg-white border-b border-slate-200 px-4 flex gap-1 overflow-x-auto">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`px-4 py-2.5 text-sm font-medium whitespace-nowrap border-b-2 transition-colors ${
              tab === t.key
                ? 'border-blue-600 text-blue-700'
                : 'border-transparent text-slate-500 hover:text-slate-700 hover:border-slate-300'
            }`}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {/* Tab content */}
      <main className="flex-1 p-4 overflow-auto">
        <Suspense fallback={<div className="py-10 text-center text-slate-500">Loading tab...</div>}>
          {tab === 'simulation' && <SimulationTab />}
          {tab === 'parameters' && <ParametersTab />}
          {tab === 'runs' && <RunsTab />}
          {tab === 'analysis' && <AnalysisTab />}
          {tab === 'calibration' && <CalibrationTab />}
          {tab === 'figures' && <FiguresTab />}
        </Suspense>
      </main>
    </div>
  );
}

export default App;
