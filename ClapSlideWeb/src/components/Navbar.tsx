import { useEffect, useState } from 'react'
import { DownloadSimple, List, X } from '@phosphor-icons/react'

interface NavItem {
  id: string
  label: string
}

const NAV_ITEMS: NavItem[] = [
  { id: 'features', label: 'Features' },
  { id: 'how-it-works', label: 'How it works' },
  { id: 'downloads', label: 'Downloads' },
  { id: 'faq', label: 'FAQ' },
]

export function Navbar({ activeSection }: { activeSection: string }) {
  const [menuOpen, setMenuOpen] = useState(false)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMenuOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const scrollTo = (id: string) => {
    setMenuOpen(false)
    const el = document.getElementById(id)
    if (el) el.scrollIntoView({ behavior: 'smooth' })
  }

  return (
    <>
      <header className="fixed inset-x-0 top-4 z-50 flex justify-center px-4 pointer-events-none">
        <nav
          aria-label="Primary"
          className="pointer-events-auto flex items-center gap-3 rounded-2xl border border-[#313131] bg-[#181818]/80 px-3 py-2 backdrop-blur-md"
        >
          <a
            href="#top"
            onClick={(e) => {
              e.preventDefault()
              scrollTo('top')
            }}
            className="flex items-center gap-2 rounded-lg px-2 py-1 text-[#FFFFFF] transition-opacity duration-300 hover:opacity-80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
          >
            <span className="flex h-6 w-6 items-center justify-center rounded-md border border-[#313131] bg-[#272727]">
              <span className="h-2.5 w-2.5 rounded-xs bg-[#FFFFFF]" />
            </span>
            <span className="title-4 tracking-tight text-[#FFFFFF]">ClapSlide</span>
          </a>

          <div className="hidden md:flex items-center gap-1">
            {NAV_ITEMS.map((item) => {
              const isActive = activeSection === item.id
              return (
                <a
                  key={item.id}
                  href={`#${item.id}`}
                  onClick={(e) => {
                    e.preventDefault()
                    scrollTo(item.id)
                  }}
                  aria-current={isActive ? 'page' : undefined}
                  className={`body-5 rounded-lg px-3 py-1.5 transition-colors duration-300 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF] ${
                    isActive
                      ? 'bg-[#272727] text-[#FFFFFF]'
                      : 'text-[#9B9B9B] hover:text-[#FFFFFF]'
                  }`}
                >
                  {item.label}
                </a>
              )
            })}
          </div>

          <a
            href="#downloads"
            onClick={(e) => {
              e.preventDefault()
              scrollTo('downloads')
            }}
            className="hidden md:inline-flex items-center gap-2 rounded-lg bg-[#FFFFFF] px-3 py-2 button-sm text-[#000000] transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] hover:opacity-90 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
          >
            <DownloadSimple size={16} weight="bold" />
            <span>Download</span>
          </a>

          <button
            type="button"
            aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((v) => !v)}
            className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-[#313131] bg-[#1F1F1F] text-[#FFFFFF] md:hidden transition-transform duration-300 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
          >
            <span
              className={`absolute transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                menuOpen ? 'scale-75 opacity-0 rotate-45' : 'scale-100 opacity-100 rotate-0'
              }`}
            >
              <List size={18} weight="bold" />
            </span>
            <span
              className={`absolute transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                menuOpen ? 'scale-100 opacity-100 rotate-0' : 'scale-75 opacity-0 -rotate-45'
              }`}
            >
              <X size={18} weight="bold" />
            </span>
          </button>
        </nav>
      </header>

      {/* Full height mobile menu overlay */}
      <div
        aria-hidden={!menuOpen}
        className={`fixed inset-0 z-40 flex flex-col justify-between bg-[#000000]/95 px-6 pt-24 pb-10 backdrop-blur-xl transition-opacity duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] md:hidden ${
          menuOpen ? 'pointer-events-auto opacity-100' : 'pointer-events-none opacity-0'
        }`}
      >
        <div className="flex flex-col gap-4">
          {NAV_ITEMS.map((item, idx) => {
            const delayMs = Math.min(idx * 60, 400)
            return (
              <a
                key={item.id}
                href={`#${item.id}`}
                onClick={(e) => {
                  e.preventDefault()
                  scrollTo(item.id)
                }}
                style={{ transitionDelay: menuOpen ? `${delayMs}ms` : '0ms' }}
                className={`heading-4 border-b border-[#272727] pb-4 text-[#FFFFFF] transition-all duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                  menuOpen ? 'translate-y-0 opacity-100' : 'translate-y-6 opacity-0'
                }`}
              >
                {item.label}
              </a>
            )
          })}
        </div>

        <a
          href="#downloads"
          onClick={(e) => {
            e.preventDefault()
            scrollTo('downloads')
          }}
          className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#FFFFFF] px-4 py-3 button-md text-[#000000] transition-transform duration-300 active:scale-[0.98]"
        >
          <DownloadSimple size={18} weight="bold" />
          <span>Download ClapSlide</span>
        </a>
      </div>
    </>
  )
}
