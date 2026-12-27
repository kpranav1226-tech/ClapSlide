import { useEffect, useRef, useState } from 'react'

const LINES = [
  'Present from anywhere in the room',
  'without touching your laptop once.',
]

export function TaglineReveal() {
  const containerRef = useRef<HTMLDivElement>(null)
  const [revealedCount, setRevealedCount] = useState(0)

  const words = LINES.flatMap((line, lineIdx) =>
    line.split(' ').map((word, wordIdx) => ({
      text: word,
      lineIdx,
      key: `${lineIdx}-${wordIdx}`,
    }))
  )

  useEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduced) {
      setRevealedCount(words.length)
      return
    }

    let rafId = 0
    const updateProgress = () => {
      const el = containerRef.current
      if (!el) return
      const rect = el.getBoundingClientRect()
      const vh = window.innerHeight || 800
      const start = vh * 0.85
      const end = vh * 0.32
      const raw = (start - rect.top) / Math.max(1, start - end)
      const clamped = Math.max(0, Math.min(1, raw))
      const count = Math.round(clamped * words.length)
      setRevealedCount(count)
    }

    const onScroll = () => {
      cancelAnimationFrame(rafId)
      rafId = requestAnimationFrame(updateProgress)
    }

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) {
          updateProgress()
        }
      },
      { threshold: 0.05 }
    )

    if (containerRef.current) {
      observer.observe(containerRef.current)
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    updateProgress()

    return () => {
      cancelAnimationFrame(rafId)
      observer.disconnect()
      window.removeEventListener('scroll', onScroll)
    }
  }, [words.length])

  let globalIdx = 0

  return (
    <section
      aria-label="Core benefit statement"
      className="mx-auto max-w-5xl px-6 py-24 md:py-24"
    >
      <div ref={containerRef} className="max-w-[680px]">
        <p className="heading-2 leading-tight">
          {LINES.map((line, lineIdx) => (
            <span key={lineIdx} className="block">
              {line.split(' ').map((word) => {
                const idx = globalIdx++
                const active = idx < revealedCount
                return (
                  <span
                    key={`${lineIdx}-${idx}`}
                    className={`inline-block mr-3 transition-opacity duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                      active ? 'opacity-100 text-[#FFFFFF]' : 'opacity-30 text-[#FFFFFF]'
                    }`}
                  >
                    {word}
                  </span>
                )
              })}
            </span>
          ))}
        </p>
      </div>
    </section>
  )
}
