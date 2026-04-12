import { create } from 'zustand';
import * as api from '../api';
import type { RunInfo, ScenarioParams } from '../types/model';

type Tab = 'simulation' | 'parameters' | 'runs' | 'analysis' | 'calibration' | 'figures';

interface AppStore {
  tab: Tab;
  setTab: (t: Tab) => void;

  config: Record<string, unknown> | null;
  fetchConfig: () => Promise<void>;
  updateConfig: (patch: Record<string, unknown>) => Promise<void>;
  resetConfig: () => Promise<void>;

  scenarios: Record<string, ScenarioParams> | null;
  bands: Record<string, unknown> | null;
  fetchScenarios: () => Promise<void>;
  fetchBands: () => Promise<void>;

  runs: RunInfo[];
  fetchRuns: () => Promise<void>;

  regions: Record<string, unknown> | null;
  fetchRegions: () => Promise<void>;

  selectedScenario: string;
  selectedBand: string;
  setSelectedScenario: (s: string) => void;
  setSelectedBand: (b: string) => void;
}

export const useAppStore = create<AppStore>((set) => ({
  tab: 'simulation',
  setTab: (t) => set({ tab: t }),

  config: null,
  async fetchConfig() {
    const c = await api.getConfig();
    set({ config: c });
  },
  async updateConfig(patch) {
    const c = await api.updateConfig(patch);
    set({ config: c });
  },
  async resetConfig() {
    const c = await api.resetConfig();
    set({ config: c });
  },

  scenarios: null,
  bands: null,
  async fetchScenarios() {
    const s = await api.getScenarios() as Record<string, ScenarioParams>;
    set({ scenarios: s });
  },
  async fetchBands() {
    const b = await api.getBands();
    set({ bands: b });
  },

  runs: [],
  async fetchRuns() {
    const r = await api.listRuns();
    set({ runs: r });
  },

  regions: null,
  async fetchRegions() {
    const r = await api.getRegions();
    set({ regions: r });
  },

  selectedScenario: 'S0_CMR_baseline',
  selectedBand: 'central',
  setSelectedScenario: (s) => set({ selectedScenario: s }),
  setSelectedBand: (b) => set({ selectedBand: b }),
}));
