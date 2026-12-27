import { useState } from 'react'
import {
  BluetoothConnected,
  Camera,
  CursorClick,
  HandPalm,
  Microphone,
  Slideshow,
} from '@phosphor-icons/react'

const MODES = [
  {
    id: 'voice',
    label: 'Offline voice',
    icon: Microphone,
    trigger: 'Voice match "one"',
    detail: '95% confidence match on local Vosk model',
    slide: 4,
  },
  {
    id: 'bluetooth',
    label: 'Bluetooth remote',
    icon: BluetoothConnected,
    trigger: 'Phone remote next',
    detail: 'Direct RFCOMM link on Android without WiFi',
    slide: 5,
  },
  {
    id: 'gesture',
    label: 'Camera palm',
    icon: HandPalm,
    trigger: 'Open palm detected',
    detail: 'Front camera hand shape classifier',
    slide: 6,
  },
  {
    id: 'pointer',
    label: 'Live pointer',
    icon: CursorClick,
    trigger: 'Spotlight active',
    detail: '60 fps overlay synced over Bluetooth',
    slide: 6,
  },
] as const

export function HeroMockup() {
  const [activeIdx, setActiveIdx] = useState(0)
  const current = MODES[activeIdx]

  return (
    <div className="mt-12 rounded-2xl border border-[#313131] bg-[#181818] p-2">
      <div className="grid gap-2 md:grid-cols-12">
        {/* Desktop console preview */}
        <div className="rounded-lg border border-[#272727] bg-[#1F1F1F] p-6 md:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#272727] pb-4">
            <div className="flex items-center gap-2">
              <Slideshow size={18} className="text-[#FFFFFF]" />
              <span className="title-4 text-[#FFFFFF]">ClapSlide Desktop</span>
            </div>
            <span className="caption-4 rounded-md border border-[#313131] bg-[#181818] px-2 py-1 font-mono text-[#9B9B9B]">
              BT Channel 4 Ready
            </span>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-[#272727] bg-[#181818] p-4">
              <p className="caption-4 text-[#9B9B9B]">Active deck</p>
              <p className="title-3 mt-1 text-[#FFFFFF]">Quarterly Review.pptx</p>
              <p className="caption-2 mt-2 font-mono text-[#FFFFFF]">
                Slide {current.slide} of 12
              </p>
            </div>
            <div className="rounded-lg border border-[#272727] bg-[#181818] p-4">
              <p className="caption-4 text-[#9B9B9B]">Last input</p>
              <p className="title-3 mt-1 text-[#FFFFFF]">{current.trigger}</p>
              <p className="caption-2 mt-2 text-[#9B9B9B]">{current.detail}</p>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            {MODES.map((m, idx) => {
              const Icon = m.icon
              const selected = idx === activeIdx
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setActiveIdx(idx)}
                  className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 button-sm transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF] ${
                    selected
                      ? 'border-[#FFFFFF] bg-[#272727] text-[#FFFFFF]'
                      : 'border-[#313131] bg-[#181818] text-[#9B9B9B] hover:text-[#FFFFFF]'
                  }`}
                >
                  <Icon size={16} />
                  <span>{m.label}</span>
                </button>
              )
            })}
          </div>
        </div>

        {/* Android remote preview */}
        <div className="flex flex-col justify-between rounded-lg border border-[#272727] bg-[#1F1F1F] p-6 md:col-span-4">
          <div className="flex items-center justify-between">
            <span className="title-4 text-[#FFFFFF]">Android Remote</span>
            <span className="caption-4 rounded-md border border-[#313131] bg-[#181818] px-2 py-1 text-[#FFFFFF]">
              Connected
            </span>
          </div>

          <div className="my-4 rounded-lg border border-[#272727] bg-[#181818] p-4">
            <div className="flex items-center justify-between text-[#9B9B9B]">
              <span className="caption-4">Camera gesture</span>
              <Camera size={16} />
            </div>
            <p className="body-5 mt-2 text-[#FFFFFF]">
              Palm next, closed palm first, thumbs up back
            </p>
          </div>

          <div className="rounded-lg border border-[#313131] bg-[#272727] px-3 py-2 text-center button-sm text-[#FFFFFF]">
            Slide {current.slide} / 12
          </div>
        </div>
      </div>
    </div>
  )
}
