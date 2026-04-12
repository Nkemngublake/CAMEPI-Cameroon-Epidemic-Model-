import { useEffect, useState } from 'react';
import { useAppStore } from '../stores/appStore';
import type {
  FullConfig,
  PhaseEntry,
  ScenarioParams,
  UncertaintyBandParams,
} from '../types/model';
import * as api from '../api';

type Section = 'config' | 'phase_schedule' | 'scenarios' | 'bands';

type FieldDef = {
  key: string;
  label: string;
  min?: number;
  max?: number;
  step?: number;
  type?: 'number' | 'text';
};

const CONFIG_GROUPS: Record<string, { label: string; fields: FieldDef[] }> = {
  simulation: {
    label: 'Simulation',
    fields: [
      { key: 'start_year', label: 'Start Year', min: 1970, max: 2000, step: 1 },
      { key: 'end_year', label: 'End Year', min: 2030, max: 2100, step: 1 },
      { key: 'dt', label: 'Timestep', min: 0.01, max: 1.0, step: 0.01 },
      { key: 'rng_seed', label: 'Random Seed', min: 0, step: 1 },
      { key: 'N_total', label: 'Population Size', min: 10_000, max: 100_000_000, step: 10_000 },
    ],
  },
  transmission: {
    label: 'Transmission',
    fields: [
      { key: 'base_beta', label: 'Base β', min: 0.0001, max: 0.05, step: 0.0001 },
      { key: 'mean_contacts', label: 'Mean Contacts', min: 0.1, max: 50, step: 0.1 },
      { key: 'mixing_eps', label: 'Mixing ε', min: 0, max: 1, step: 0.01 },
      { key: 'circ_efficacy', label: 'Circumcision Efficacy', min: 0, max: 1, step: 0.01 },
      { key: 'mult_acute', label: 'Acute Multiplier', min: 1, max: 30, step: 0.1 },
      { key: 'mult_chronic', label: 'Chronic Multiplier', min: 0.1, max: 5, step: 0.05 },
      { key: 'mult_diag', label: 'Diagnosed Multiplier', min: 0, max: 3, step: 0.05 },
      { key: 'mult_art', label: 'ART Multiplier', min: 0, max: 2, step: 0.01 },
      { key: 'mult_aids', label: 'AIDS Multiplier', min: 0.1, max: 15, step: 0.1 },
    ],
  },
  progression: {
    label: 'Progression & Mortality',
    fields: [
      { key: 'sigma_acute', label: 'σ Acute', min: 0.5, max: 20, step: 0.1 },
      { key: 'sigma_chronic', label: 'σ Chronic', min: 0.01, max: 1, step: 0.01 },
      { key: 'sigma_diag', label: 'σ Diagnosed', min: 0.005, max: 0.5, step: 0.005 },
      { key: 'mu_acute', label: 'μ Acute', min: 0, max: 0.5, step: 0.001 },
      { key: 'mu_chronic', label: 'μ Chronic', min: 0, max: 0.5, step: 0.001 },
      { key: 'mu_diag', label: 'μ Diagnosed', min: 0, max: 0.5, step: 0.001 },
      { key: 'mu_art', label: 'μ ART', min: 0, max: 0.5, step: 0.001 },
      { key: 'mu_aids', label: 'μ AIDS', min: 0.01, max: 2, step: 0.01 },
      { key: 'art_ltfu', label: 'ART LTFU', min: 0, max: 0.5, step: 0.01 },
      { key: 'female_vulnerability', label: 'Female Vulnerability', min: 0.5, max: 5, step: 0.05 },
    ],
  },
  cost: {
    label: 'Cost Parameters',
    fields: [
      { key: 'cost_art_per_yr', label: 'ART Cost / yr', min: 0, max: 10_000, step: 10 },
      { key: 'cost_test_per_event', label: 'Test Cost', min: 0, max: 500, step: 1 },
      { key: 'cost_prep_oral_per_yr', label: 'Oral PrEP Cost / yr', min: 0, max: 5_000, step: 10 },
      { key: 'cost_prep_lcv_per_yr', label: 'LCV PrEP Cost / yr', min: 0, max: 5_000, step: 10 },
      { key: 'cost_discount_rate', label: 'Discount Rate', min: 0, max: 0.2, step: 0.005 },
    ],
  },
  mc: {
    label: 'Monte Carlo',
    fields: [
      { key: 'mc_samples', label: 'Samples', min: 5, max: 500, step: 1 },
      { key: 'mc_dt', label: 'MC dt', min: 0.05, max: 1, step: 0.05 },
      { key: 'mc_accept_tol', label: 'Accept Tolerance', min: 0.05, max: 1, step: 0.01 },
    ],
  },
  output: {
    label: 'Output',
    fields: [
      { key: 'output_root', label: 'Output Root', type: 'text' },
      { key: 'dpi', label: 'Figure DPI', min: 72, max: 600, step: 1 },
      { key: 'figure_format', label: 'Figure Format', type: 'text' },
    ],
  },
};

const SCENARIO_FIELDS: { key: keyof ScenarioParams; label: string; step?: number; type?: 'number' | 'text' }[] = [
  { key: 'name', label: 'Name', type: 'text' },
  { key: 'desc', label: 'Description', type: 'text' },
  { key: 'color', label: 'Color', type: 'text' },
  { key: 'ls', label: 'Line Style', type: 'text' },
  { key: 'conf_m', label: 'Conflict Mult', step: 0.05 },
  { key: 'art_cut', label: 'ART Cut', step: 0.01 },
  { key: 'art_imp', label: 'ART Improvement', step: 0.005 },
  { key: 'test_imp', label: 'Test Improvement', step: 0.005 },
  { key: 'prep_c', label: 'PrEP Coverage', step: 0.01 },
  { key: 'prep_e', label: 'PrEP Efficacy', step: 0.01 },
];

const BAND_FIELDS: { key: keyof UncertaintyBandParams; label: string; step: number }[] = [
  { key: 'beta_scale', label: 'β Scale', step: 0.01 },
  { key: 'sigma_c', label: 'σC', step: 0.001 },
  { key: 'ltfu', label: 'LTFU', step: 0.005 },
  { key: 'tr_scale', label: 'Testing Scale', step: 0.01 },
  { key: 'f_vuln', label: 'Female Vulnerability', step: 0.01 },
];

function flattenConfig(config: Record<string, unknown>) {
  return { ...config };
}

export default function ParametersTab() {
  const config = useAppStore((s) => s.config);
  const scenarios = useAppStore((s) => s.scenarios);
  const bands = useAppStore((s) => s.bands) as Record<string, UncertaintyBandParams> | null;
  const fetchConfig = useAppStore((s) => s.fetchConfig);
  const fetchScenarios = useAppStore((s) => s.fetchScenarios);
  const fetchBands = useAppStore((s) => s.fetchBands);
  const resetConfig = useAppStore((s) => s.resetConfig);
  const [section, setSection] = useState<Section>('config');

  useEffect(() => {
    fetchConfig();
    fetchScenarios();
    fetchBands();
  }, [fetchConfig, fetchScenarios, fetchBands]);

  if (!config || !scenarios || !bands) {
    return <div className="py-8 text-center text-slate-500">Loading parameter workspace...</div>;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {(
          [
            ['config', 'Model Config'],
            ['phase_schedule', 'Phase Schedule'],
            ['scenarios', 'Scenarios'],
            ['bands', 'Uncertainty Bands'],
          ] as [Section, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setSection(key)}
            className={`rounded px-4 py-2 text-sm font-medium ${
              section === key
                ? 'bg-blue-600 text-white'
                : 'border bg-white text-slate-600'
            }`}
          >
            {label}
          </button>
        ))}
        <button
          onClick={async () => {
            await resetConfig();
            await fetchScenarios();
            await fetchBands();
            await fetchConfig();
          }}
          className="ml-auto rounded border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-100"
        >
          Reset All to Defaults
        </button>
      </div>

      {section === 'config' && (
        <ConfigEditor config={config} onSaved={fetchConfig} />
      )}
      {section === 'phase_schedule' && (
        <PhaseScheduleEditor config={config} onSaved={fetchConfig} />
      )}
      {section === 'scenarios' && (
        <ScenariosEditor scenarios={scenarios} onRefresh={fetchScenarios} />
      )}
      {section === 'bands' && (
        <BandsEditor bands={bands} onRefresh={fetchBands} />
      )}
    </div>
  );
}

function ConfigEditor({
  config,
  onSaved,
}: {
  config: Record<string, unknown>;
  onSaved: () => Promise<void>;
}) {
  const [draft, setDraft] = useState<Record<string, unknown>>(flattenConfig(config));
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setDraft(flattenConfig(config));
  }, [config]);

  const handleChange = (key: string, raw: string, type: 'number' | 'text' = 'number') => {
    setDraft((current) => ({
      ...current,
      [key]: type === 'text' ? raw : Number(raw),
    }));
  };

  const handleSave = async () => {
    setSaving(true);
    const payload: FullConfig = {};

    for (const [groupKey, group] of Object.entries(CONFIG_GROUPS)) {
      const section: Record<string, unknown> = {};
      for (const field of group.fields) {
        if (draft[field.key] !== config[field.key]) {
          section[field.key] = draft[field.key];
        }
      }
      if (Object.keys(section).length > 0) {
        payload[groupKey as keyof FullConfig] = section as never;
      }
    }

    if (Object.keys(payload).length > 0) {
      await api.updateConfig(payload);
      await onSaved();
    }
    setSaving(false);
  };

  return (
    <div className="space-y-4">
      {Object.entries(CONFIG_GROUPS).map(([groupKey, group]) => (
        <div key={groupKey} className="rounded-lg bg-white p-4 shadow">
          <h3 className="mb-3 font-semibold text-slate-700">{group.label}</h3>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3 xl:grid-cols-4">
            {group.fields.map((field) => (
              <div key={field.key}>
                <label className="mb-1 block text-xs text-slate-500">
                  {field.label}
                </label>
                <input
                  type={field.type === 'text' ? 'text' : 'number'}
                  title={field.label}
                  className="w-full rounded border px-2 py-1.5 text-sm font-mono"
                  value={String(draft[field.key] ?? '')}
                  min={field.min}
                  max={field.max}
                  step={field.step}
                  onChange={(event) => handleChange(
                    field.key,
                    event.target.value,
                    field.type,
                  )}
                />
              </div>
            ))}
          </div>
        </div>
      ))}
      <button
        onClick={handleSave}
        disabled={saving}
        className="rounded bg-blue-600 px-6 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {saving ? 'Saving…' : 'Save Config'}
      </button>
    </div>
  );
}

function PhaseScheduleEditor({
  config,
  onSaved,
}: {
  config: Record<string, unknown>;
  onSaved: () => Promise<void>;
}) {
  const [rows, setRows] = useState<PhaseEntry[]>([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const schedule = (config.phase_schedule as [number, number, number][] | undefined) ?? [];
    setRows(schedule.map(([start, end, multiplier]) => ({ start, end, multiplier })));
  }, [config]);

  const updateRow = (index: number, key: keyof PhaseEntry, value: number) => {
    setRows((current) =>
      current.map((row, rowIndex) =>
        rowIndex === index ? { ...row, [key]: value } : row,
      ),
    );
  };

  const addRow = () => {
    setRows((current) => [...current, { start: 2025, end: 2030, multiplier: 1.0 }]);
  };

  const removeRow = (index: number) => {
    setRows((current) => current.filter((_, rowIndex) => rowIndex !== index));
  };

  const save = async () => {
    setSaving(true);
    await api.updateConfig({ phase_schedule: rows });
    await onSaved();
    setSaving(false);
  };

  return (
    <div className="rounded-lg bg-white p-4 shadow">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="font-semibold text-slate-700">Phase Schedule</h3>
        <button
          onClick={addRow}
          className="rounded border px-3 py-1.5 text-sm text-slate-600 hover:bg-slate-50"
        >
          Add Phase
        </button>
      </div>
      <div className="space-y-3">
        {rows.map((row, index) => (
          <div key={`${row.start}-${row.end}-${index}`} className="grid grid-cols-4 gap-3">
            <FieldInput
              label="Start"
              value={row.start}
              onChange={(value) => updateRow(index, 'start', value)}
            />
            <FieldInput
              label="End"
              value={row.end}
              onChange={(value) => updateRow(index, 'end', value)}
            />
            <FieldInput
              label="Multiplier"
              step={0.01}
              value={row.multiplier}
              onChange={(value) => updateRow(index, 'multiplier', value)}
            />
            <div className="flex items-end">
              <button
                onClick={() => removeRow(index)}
                className="rounded border border-red-200 px-3 py-1.5 text-sm text-red-600 hover:bg-red-50"
              >
                Remove
              </button>
            </div>
          </div>
        ))}
      </div>
      <button
        onClick={save}
        disabled={saving}
        className="mt-4 rounded bg-blue-600 px-6 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {saving ? 'Saving…' : 'Save Phase Schedule'}
      </button>
    </div>
  );
}

function ScenariosEditor({
  scenarios,
  onRefresh,
}: {
  scenarios: Record<string, ScenarioParams>;
  onRefresh: () => Promise<void>;
}) {
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState<ScenarioParams | null>(null);

  const startEdit = (key: string) => {
    setEditing(key);
    setDraft({ ...scenarios[key] });
  };

  const save = async () => {
    if (!editing || !draft) return;
    await api.updateScenario(editing, draft as unknown as Record<string, unknown>);
    setEditing(null);
    setDraft(null);
    await onRefresh();
  };

  return (
    <div className="space-y-3">
      {Object.entries(scenarios).map(([key, scenario]) => (
        <div key={key} className="rounded-lg bg-white p-4 shadow">
          <div className="mb-2 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="inline-flex rounded border border-slate-200 px-1.5 py-0.5 text-[10px] font-mono text-slate-500">
                {scenario.color}
              </span>
              <span className="font-semibold text-slate-700">{scenario.name || key}</span>
              <span className="text-xs text-slate-400">{key}</span>
            </div>
            {editing === key ? (
              <button onClick={save} className="text-sm font-medium text-blue-600">
                Save
              </button>
            ) : (
              <button onClick={() => startEdit(key)} className="text-sm text-slate-500 hover:text-blue-600">
                Edit
              </button>
            )}
          </div>

          {editing === key && draft ? (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-5">
              {SCENARIO_FIELDS.map((field) => (
                <div key={field.key}>
                  <label className="mb-1 block text-xs text-slate-500">{field.label}</label>
                  <input
                    type={field.type === 'text' ? 'text' : 'number'}
                    title={field.label}
                    className="w-full rounded border px-2 py-1 text-sm font-mono"
                    step={field.step}
                    value={String(draft[field.key] ?? '')}
                    onChange={(event) => setDraft({
                      ...draft,
                      [field.key]: field.type === 'text'
                        ? event.target.value
                        : Number(event.target.value),
                    })}
                  />
                </div>
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-2 text-sm text-slate-600 md:grid-cols-2 xl:grid-cols-5">
              {SCENARIO_FIELDS.map((field) => (
                <div key={field.key}>
                  <span className="text-xs text-slate-400">{field.label}: </span>
                  <span className="font-mono">{String(scenario[field.key])}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      ))}
      <button
        onClick={async () => {
          await api.resetScenarios();
          await onRefresh();
        }}
        className="text-sm text-red-600 hover:underline"
      >
        Reset scenarios and bands to defaults
      </button>
    </div>
  );
}

function BandsEditor({
  bands,
  onRefresh,
}: {
  bands: Record<string, UncertaintyBandParams>;
  onRefresh: () => Promise<void>;
}) {
  const [draft, setDraft] = useState<Record<string, UncertaintyBandParams>>(bands);
  const [savingKey, setSavingKey] = useState<string | null>(null);

  useEffect(() => {
    setDraft(bands);
  }, [bands]);

  const updateValue = (
    bandKey: string,
    fieldKey: keyof UncertaintyBandParams,
    value: number,
  ) => {
    setDraft((current) => ({
      ...current,
      [bandKey]: {
        ...current[bandKey],
        [fieldKey]: value,
      },
    }));
  };

  const saveBand = async (bandKey: string) => {
    setSavingKey(bandKey);
    await api.updateBand(bandKey, draft[bandKey]);
    await onRefresh();
    setSavingKey(null);
  };

  return (
    <div className="space-y-3">
      {Object.entries(draft).map(([bandKey, values]) => (
        <div key={bandKey} className="rounded-lg bg-white p-4 shadow">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-semibold text-slate-700">{bandKey}</h3>
            <button
              onClick={() => saveBand(bandKey)}
              disabled={savingKey === bandKey}
              className="rounded bg-blue-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {savingKey === bandKey ? 'Saving…' : 'Save Band'}
            </button>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
            {BAND_FIELDS.map((field) => (
              <div key={field.key}>
                <label className="mb-1 block text-xs text-slate-500">{field.label}</label>
                <input
                  type="number"
                  title={field.label}
                  className="w-full rounded border px-2 py-1 text-sm font-mono"
                  step={field.step}
                  value={values[field.key]}
                  onChange={(event) => updateValue(
                    bandKey,
                    field.key,
                    Number(event.target.value),
                  )}
                />
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function FieldInput({
  label,
  value,
  onChange,
  step = 1,
}: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  step?: number;
}) {
  return (
    <div>
      <label className="mb-1 block text-xs text-slate-500">{label}</label>
      <input
        type="number"
        title={label}
        step={step}
        className="w-full rounded border px-2 py-1.5 text-sm font-mono"
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </div>
  );
}