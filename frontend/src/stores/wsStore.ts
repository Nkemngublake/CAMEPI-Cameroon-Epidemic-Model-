import { create } from 'zustand';
import type { StepMetrics, WsCommand, WsMessage } from '../types/model';

interface WsState {
  ws: WebSocket | null;
  connected: boolean;
  runId: string | null;
  status: 'idle' | 'running' | 'paused' | 'complete' | 'error';
  progress: number;
  currentYear: number;
  metrics: StepMetrics[];
  error: string | null;
  elapsed: number | null;

  connect: () => void;
  disconnect: () => void;
  send: (cmd: WsCommand) => void;
  clearMetrics: () => void;
}

export const useWsStore = create<WsState>((set, get) => ({
  ws: null,
  connected: false,
  runId: null,
  status: 'idle',
  progress: 0,
  currentYear: 1985,
  metrics: [],
  error: null,
  elapsed: null,

  connect() {
    const existing = get().ws;
    if (existing && existing.readyState <= 1) return;

    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/simulation`);

    ws.onopen = () => set({ connected: true });
    ws.onclose = () => set({ connected: false, ws: null });
    ws.onerror = () => set({ error: 'WebSocket connection failed' });
    ws.onmessage = (ev) => {
      const msg: WsMessage = JSON.parse(ev.data);
      switch (msg.type) {
        case 'started':
          set({
            runId: msg.data.run_id as string,
            status: 'running',
            progress: 0,
            metrics: [],
            error: null,
            elapsed: null,
          });
          break;
        case 'step': {
          const m = msg.data as unknown as StepMetrics;
          set((s) => ({
            metrics: [...s.metrics, m],
            progress: m.progress,
            currentYear: m.year,
          }));
          break;
        }
        case 'paused':
          set({ status: 'paused' });
          break;
        case 'resumed':
          set({ status: 'running' });
          break;
        case 'complete':
          set({
            status: 'complete',
            progress: 1,
            elapsed: msg.data.elapsed as number,
          });
          break;
        case 'cancelled':
          set({ status: 'idle' });
          break;
        case 'error':
          set({ status: 'error', error: msg.data.message as string });
          break;
      }
    };

    set({ ws });
  },

  disconnect() {
    get().ws?.close();
    set({ ws: null, connected: false });
  },

  send(cmd) {
    const { ws } = get();
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(cmd));
    }
  },

  clearMetrics() {
    set({ metrics: [], progress: 0, currentYear: 1985, status: 'idle', error: null, elapsed: null });
  },
}));
