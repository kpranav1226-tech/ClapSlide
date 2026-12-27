import { lazy, Suspense, useEffect, useState } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  BluetoothConnected,
  Cube,
  CursorClick,
  HandPalm,
  Microphone,
} from '@phosphor-icons/react'
import type { StageMode } from './ClapSlideStage3D'

const ClapSlideStage3D = lazy(() => import('./ClapSlideStage3D'))

const MODES: { id: StageMode; label: string; icon: typeof Microphone; hint: string }[] = [
  { id: 'voice', label: 'Offline voice', icon: Microphone, hint: 'Local Vosk trigger rings' },
  { id: 'bluetooth', label: 'Bluetooth remote', icon: BluetoothConnected, hint: 'Direct RFCOMM packet link' },
  { id: 'gesture', label: 'Camera palm', icon: HandPalm, hint: 'Palm, fist, and thumbs up' },
  { id: 'pointer', label: 'Live pointer', icon: CursorClick, hint: '60 fps laser spotlight' },
]

function hasWebGL(): boolean {
  try {
    const c = document.createElement('canvas')
    return Boolean(c.getContext('webgl2') || c.getContext('webgl'))
  } catch {
    return false
  }
}

export function HeroStage() {
  const [mode, setMode] = useState<StageMode>('bluetooth')
  const [slide, setSlide] = useState(3)
  const [pulseNonce, setPulseNonce] = useState(0)
  const [slideDir, setSlideDir] = useState<1 | -1>(1)
  const [webglReady, setWebglReady] = useState(false)

  useEffect(() => {
    setWebglReady(hasWebGL())
  }, [])

  const stepSlide = (dir: 1 | -1) => {
    setSlideDir(dir)
    setSlide((s) => {
      const next = s + dir
      if (next > 12) return 1
      if (next < 1) return 12
      return next
    })
    setPulseNonce((n) => n + 1)
  }

  return (
    <div className="mt-12 rounded-2xl border border-[#313131] bg-[#181818] p-2">
      <div className="relative h-[340px] sm:h-[420px] w-full overflow-hidden rounded-lg border border-[#272727] bg-[#111111]">
        {webglReady ? (
          <Suspense
            fallback={
              <div className="flex h-full w-full items-center justify-center bg-[#181818]">
                <span className="caption-2 text-[#9B9B9B]">Loading 3D overview...</span>
              </div>
            }
          >
            <ClapSlideStage3D
              mode={mode}
              slide={slide}
              pulseNonce={pulseNonce}
              slideDir={slideDir}
            />
          </Suspense>
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center gap-2 p-6 text-center">
            <Cube size={28} className="text-[#9B9B9B]" />
            <p className="body-5 text-[#FFFFFF]">ClapSlide 3D Workspace</p>
            <p className="caption-2 text-[#9B9B9B]">
              Slide {slide} of 12 active on {mode} mode
            </p>
          </div>
        )}

        {/* Top floating HUD */}
        <div className="pointer-events-none absolute inset-x-4 top-4 flex flex-wrap items-center justify-between gap-2">
          <div className="pointer-events-auto inline-flex items-center gap-2 rounded-lg border border-[#313131] bg-[#181818]/90 px-3 py-1.5 backdrop-blur-md">
            <Cube size={14} className="text-[#FFFFFF]" />
            <span className="caption-4 text-[#FFFFFF]">Interactive 3D Overview</span>
            <span className="hidden sm:inline caption-5 text-[#9B9B9B]">
              Drag to orbit
            </span>
          </div>

          <div className="pointer-events-auto flex items-center gap-2">
            <button
              type="button"
              onClick={() => stepSlide(-1)}
              aria-label="Previous slide in 3D preview"
              className="inline-flex items-center gap-1 rounded-lg border border-[#313131] bg-[#181818]/90 px-3 py-1.5 button-xsm text-[#FFFFFF] backdrop-blur-md transition-transform duration-300 active:scale-[0.98] hover:bg-[#272727]"
            >
              <ArrowLeft size={14} />
              <span>Prev</span>
            </button>
            <button
              type="button"
              onClick={() => stepSlide(1)}
              aria-label="Next slide in 3D preview"
              className="inline-flex items-center gap-1 rounded-lg bg-[#FFFFFF] px-3 py-1.5 button-xsm text-[#000000] transition-transform duration-300 active:scale-[0.98] hover:opacity-90"
            >
              <span>Next slide</span>
              <ArrowRight size={14} />
            </button>
          </div>
        </div>
      </div>

      {/* Mode selector strip */}
      <div className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {MODES.map((m) => {
          const Icon = m.icon
          const selected = mode === m.id
          return (
            <button
              key={m.id}
              type="button"
              onClick={() => {
                setMode(m.id)
                setPulseNonce((n) => n + 1)
              }}
              aria-pressed={selected}
              className={`flex items-center gap-3 rounded-lg border px-3 py-2 text-left transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF] ${
                selected
                  ? 'border-[#FFFFFF] bg-[#272727] text-[#FFFFFF]'
                  : 'border-[#272727] bg-[#1F1F1F] text-[#9B9B9B] hover:border-[#313131] hover:text-[#FFFFFF]'
              }`}
            >
              <Icon size={18} className="shrink-0" />
              <div className="min-w-0">
                <p className="button-sm truncate">{m.label}</p>
                <p className="caption-5 truncate text-[#9B9B9B]">{m.hint}</p>
              </div>
            </button>
          )
        })}
      </div>
    </div>
  )
}
