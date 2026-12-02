// The print pane's state contract (the 3d-print plugin's hooks module).

export type Stage = 'idea' | 'model' | 'size' | 'slice' | 'ready' | 'printing' | 'feedback'

export type Todo = { who: 'user' | 'claude' | 'none'; text: string; reply: string | null }

/** pane.json, written by `3dp pane set`. */
export type PaneFile = {
  project: string
  title: string
  views: string | null
  stage?: Stage
  todo?: Todo
  viewer_url?: string
  build?: string
  updated_at: string
}

export type Slot = { slot: number; colour: string; material: string; has_filament: boolean }

/** The outputs of `3dp status`; a field the printer doesn't report is absent. */
export type PrinterStatus = {
  reachable: boolean
  state: string
  checked_at: string
  reason?: string
  progress?: number
  layer?: number
  layers?: number
  elapsed_s?: number
  remaining_s?: number
  nozzle?: [number, number | null]
  bed?: [number, number | null]
  error?: string | null
  file?: string
  slots?: Slot[]
  active_slot?: number | null
}

/** preview/pane/views.json, written by `3dp preview`. */
export type Views = {
  title: string
  size_mm: number[]
  parts: { name: string; colour: string }[]
  views: Record<string, string>
}

/** print/build.json, written by `3dp build`. */
export type Build = {
  seconds?: number
  total_g?: number
  used_g?: number[]
  colours?: string[]
  mapping?: { tool: number; slot: number }[]
  /** The OrcaSlicer project (.3mf) the build sliced; absolute, or relative to the project folder. */
  project?: string
}

/** Which pane sections are folded: collapsed by itself when a print starts, opened again when it ends. */
export type Collapsed = { model: boolean; slots: boolean }

export type Snapshot = {
  pane: PaneFile | null
  status: PrinterStatus | null
  statusAt: number
  views: Views | null
  build: Build | null
  /** The build's OrcaSlicer project was saved after the build: the print file doesn't have those changes yet. */
  slicerChanged: boolean
}

declare module 'claude-code' {
  interface PluginState {
    '3d-print': {
      snap: Snapshot
      viewKey: string
      autoTurn: boolean
      plateClear: boolean
      mapping: number[]
      sentFor: string | null
      collapsed: Collapsed
    }
  }
}
