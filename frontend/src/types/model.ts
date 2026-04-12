/* Types matching server/schemas.py Pydantic models */

export interface SimulationConfig {
  start_year: number;
  end_year: number;
  dt: number;
  rng_seed: number;
  N_total: number;
}

export interface TransmissionConfig {
  base_beta: number;
  mean_contacts: number;
  mixing_eps: number;
  circ_efficacy: number;
  mult_acute: number;
  mult_chronic: number;
  mult_diag: number;
  mult_art: number;
  mult_aids: number;
}

export interface ProgressionConfig {
  sigma_acute: number;
  sigma_chronic: number;
  sigma_diag: number;
  mu_acute: number;
  mu_chronic: number;
  mu_diag: number;
  mu_art: number;
  mu_aids: number;
  art_ltfu: number;
  female_vulnerability: number;
}

export interface CostConfig {
  cost_art_per_yr: number;
  cost_test_per_event: number;
  cost_prep_oral_per_yr: number;
  cost_prep_lcv_per_yr: number;
  cost_discount_rate: number;
}

export interface MCConfig {
  mc_samples: number;
  mc_dt: number;
  mc_accept_tol: number;
}

export interface OutputConfig {
  output_root: string;
  dpi: number;
  figure_format: string;
}

export interface PhaseEntry {
  start: number;
  end: number;
  multiplier: number;
}

export interface UncertaintyBandParams {
  beta_scale: number;
  sigma_c: number;
  ltfu: number;
  tr_scale: number;
  f_vuln: number;
}

export interface FullConfig {
  simulation?: Partial<SimulationConfig>;
  transmission?: Partial<TransmissionConfig>;
  progression?: Partial<ProgressionConfig>;
  cost?: Partial<CostConfig>;
  mc?: Partial<MCConfig>;
  output?: Partial<OutputConfig>;
  phase_schedule?: PhaseEntry[];
  uncertainty_bands?: Record<string, UncertaintyBandParams>;
  [key: string]: unknown;
}

export interface ScenarioParams {
  name: string;
  desc: string;
  color: string;
  ls: string;
  conf_m: number;
  art_cut: number;
  art_imp: number;
  test_imp: number;
  prep_c: number;
  prep_e: number;
}

export interface RunRequest {
  scenario: string;
  band: string;
  run_name?: string;
  output_dir?: string;
  dt?: number;
  skip_mc?: boolean;
  skip_figures?: boolean;
}

export interface RunInfo {
  id: string;
  scenario: string;
  band: string;
  status: 'running' | 'paused' | 'completed' | 'failed' | 'cancelled';
  run_name: string;
  output_dir: string;
  progress: number;
  current_year: number;
  started_at: string;
  finished_at?: string;
  error?: string;
}

export interface StepMetrics {
  year: number;
  progress: number;
  prevalence: number;
  prevalence_m: number;
  prevalence_f: number;
  art_coverage: number;
  diagnosed_frac: number;
  population: number;
  cum_new_inf: number;
}

export interface RegionData {
  pop_frac: number;
  hiv_1985: number;
  hiv_2022: number;
  circ: number;
  msm_f: number;
  fsw_f: number;
  conflict_start: number | null;
  art_dis: number;
  test_dis: number;
}

export type WsCommand =
  | { cmd: 'start'; scenario: string; band: string; dt?: number }
  | { cmd: 'pause' }
  | { cmd: 'resume' }
  | { cmd: 'cancel' };

export interface WsMessage {
  type: 'step' | 'started' | 'paused' | 'resumed' | 'complete' | 'cancelled' | 'error';
  data: Record<string, unknown>;
}
