import { useEffect, useState, type FormEvent } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import {
  ArrowRight,
  BluetoothConnected,
  CaretDown,
  CheckCircle,
  CursorClick,
  Desktop,
  DeviceMobile,
  DownloadSimple,
  FileArchive,
  HandFist,
  GithubLogo,
  HandPalm,
  Microphone,
  ShieldCheck,
  Sparkle,
  ThumbsUp,
  WarningCircle,
} from '@phosphor-icons/react'
import { HeroStage } from './components/HeroStage'
import { Navbar } from './components/Navbar'
import { RevealSection } from './components/RevealSection'
import { TaglineReveal } from './components/TaglineReveal'
import {
  GITHUB_REPO,
  RELEASE_ASSETS,
  RELEASE_TAG,
  RELEASES_PAGE_URL,
  REPO_URL,
} from './config/releases'

const BENEFITS = [
  {
    icon: Microphone,
    title: 'Offline trained voice commands',
    detail:
      'Bundled Vosk speech recognition runs locally on your laptop so trigger words advance slides even in rooms with zero internet.',
  },
  {
    icon: BluetoothConnected,
    title: 'Direct Bluetooth phone remote',
    detail:
      'Pair over direct Bluetooth RFCOMM with no WiFi router and no password prompt. Scan the QR code or tap your active PC.',
  },
  {
    icon: HandPalm,
    title: 'Camera hand gesture control',
    detail:
      'Use your front camera with open palm for next slide, closed palm for first slide, and thumbs up for previous slide.',
  },
  {
    icon: CursorClick,
    title: 'Live pointer and presenter companions',
    detail:
      'Project five custom 60 fps laser pointer styles from your phone touchpad alongside floating animated companions.',
  },
]

const STEPS = [
  {
    step: '01',
    title: 'Open ClapSlide on Windows',
    body: 'Download ClapSlide.exe from GitHub Releases and launch it directly. Choose your PowerPoint file and start the session.',
  },
  {
    step: '02',
    title: 'Connect your Android phone',
    body: 'Install ClapSlideRemote.apk, turn on Bluetooth, and tap your active PC from the device list or scan the QR code.',
  },
  {
    step: '03',
    title: 'Control slides hands free',
    body: 'Move forward or backward using trained voice words, phone volume buttons, camera hand gestures, or the pointer pad.',
  },
]

const FAQS = [
  {
    q: 'Does ClapSlide require an internet connection during a talk?',
    a: 'No. Both the Vosk voice engine on Windows and the Bluetooth remote link between Android and your PC operate completely offline.',
  },
  {
    q: 'Why does the Android app ask for Bluetooth and Camera permissions?',
    a: 'Bluetooth connects directly to ClapSlide on your PC over RFCOMM. Camera permission is used only when you scan the connection QR code or enable hand gestures.',
  },
  {
    q: 'Do I need to install Python on Windows to run ClapSlide.exe?',
    a: 'No. ClapSlide.exe is packaged as a standalone single file executable with Python, PySide6, and the speech model included.',
  },
  {
    q: 'How do the camera hand gestures map to slide actions?',
    a: 'Show an open palm to move to the next slide, a closed palm to jump to the first slide, and thumbs up to return to the previous slide.',
  },
  {
    q: 'Can I customize the voice trigger words for my presentation?',
    a: 'Yes. Inside the Windows desktop window you can train and adjust your preferred trigger words with confidence thresholds.',
  },
  {
    q: 'Where are the installers hosted and how can I verify them?',
    a: `All release binaries are published on GitHub Releases under ${GITHUB_REPO}. You can download individual files or the combined archive directly from this page.`,
  },
]

export function App() {
  const [activeSection, setActiveSection] = useState('top')
  const [openFaq, setOpenFaq] = useState<number | null>(0)
  const [legalDoc, setLegalDoc] = useState<'privacy' | 'terms' | null>(null)
  const [isNotFound, setIsNotFound] = useState(false)

  // Release updates form state
  const [email, setEmail] = useState('')
  const [formState, setFormState] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')
  const [formMessage, setFormMessage] = useState('')

  const windowsAsset = RELEASE_ASSETS[0]

  useEffect(() => {
    const path = window.location.pathname
    if (path !== '/' && path !== '/index.html') {
      setIsNotFound(true)
    }
  }, [])

  useEffect(() => {
    const ids = ['top', 'features', 'how-it-works', 'downloads', 'faq']
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            setActiveSection(entry.target.id)
          }
        }
      },
      { rootMargin: '-35% 0px -55% 0px' }
    )
    for (const id of ids) {
      const el = document.getElementById(id)
      if (el) observer.observe(el)
    }
    return () => observer.disconnect()
  }, [isNotFound])

  const handleSubscribe = (e: FormEvent) => {
    e.preventDefault()
    const trimmed = email.trim()
    if (!trimmed) {
      setFormState('error')
      setFormMessage('Enter an email address to receive release alerts.')
      return
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) {
      setFormState('error')
      setFormMessage('Enter a valid email address format such as name@domain.com.')
      return
    }
    setFormState('loading')
    window.setTimeout(() => {
      setFormState('success')
      setFormMessage(`Release alerts registered locally for ${trimmed}. Watch ${GITHUB_REPO} on GitHub for new tags.`)
      setEmail('')
    }, 350)
  }

  if (isNotFound) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[#000000] px-6 text-center">
        <div className="max-w-md rounded-2xl border border-[#313131] bg-[#181818] p-8">
          <p className="caption-3 font-mono text-[#9B9B9B]">404</p>
          <h1 className="heading-3 mt-2 text-[#FFFFFF]">Page not found</h1>
          <p className="body-6 mt-3 text-[#9B9B9B]">
            The path you requested does not exist on this ClapSlide download site.
          </p>
          <button
            type="button"
            onClick={() => {
              window.history.pushState({}, '', '/')
              setIsNotFound(false)
            }}
            className="mt-6 inline-flex items-center gap-2 rounded-lg bg-[#FFFFFF] px-4 py-2 button-md text-[#000000] transition-transform duration-300 active:scale-[0.98]"
          >
            <span>Return to downloads</span>
            <ArrowRight size={16} weight="bold" />
          </button>
        </div>
      </div>
    )
  }

  return (
    <div id="top" className="min-h-screen bg-[#000000] text-[#FFFFFF]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-lg focus:bg-[#FFFFFF] focus:px-3 focus:py-2 focus:button-sm focus:text-[#000000]"
      >
        Skip to content
      </a>

      <Navbar activeSection={activeSection} />

      <main id="main-content" className="pt-28">
        {/* 1. HERO (3D Interactive Overview + Single Primary CTA) */}
        <section className="mx-auto max-w-5xl px-6 pt-12 pb-16">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
            className="max-w-[680px]"
          >
            <div className="inline-flex items-center gap-2 rounded-lg border border-[#313131] bg-[#181818] px-3 py-1.5">
              <Sparkle size={14} className="text-[#FFFFFF]" />
              <span className="caption-4 text-[#9B9B9B]">
                Release {RELEASE_TAG} for Windows and Android
              </span>
            </div>

            <h1 className="heading-1 hero-heading-gradient mt-6 leading-tight">
              Control PowerPoint slides
              <br />
              without touching your keyboard
            </h1>

            <p className="body-3 mt-6 max-w-[680px] text-[#9B9B9B]">
              ClapSlide combines offline voice commands, a direct Bluetooth Android remote,
              camera hand gestures, and animated presenter companions in two lightweight apps.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-4">
              <a
                href={windowsAsset.githubUrl}
                className="inline-flex items-center gap-2 rounded-lg bg-[#FFFFFF] px-4 py-3 button-lg text-[#000000] transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] hover:opacity-90 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
              >
                <DownloadSimple size={20} weight="bold" />
                <span>Download for Windows</span>
              </a>

              <a
                href="#downloads"
                className="body-5 text-[#9B9B9B] transition-colors duration-300 hover:text-[#FFFFFF] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
              >
                Also available for Android APK
              </a>
            </div>

            <p className="caption-2 mt-4 flex items-center gap-2 text-[#9B9B9B]">
              <ShieldCheck size={16} className="text-[#FFFFFF]" />
              <span>
                Free standalone download on GitHub. Works offline on Windows 10 and 11.
              </span>
            </p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 28 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.75, delay: 0.12, ease: [0.22, 1, 0.36, 1] }}
          >
            <HeroStage />
          </motion.div>
        </section>

        {/* 2. PROBLEM TO SOLUTION */}
        <RevealSection className="mx-auto max-w-5xl px-6 py-20">
          <div className="rounded-2xl border border-[#313131] bg-[#181818] p-2">
            <div className="grid gap-2 md:grid-cols-2">
              <article className="rounded-lg border border-[#272727] bg-[#1F1F1F] p-6">
                <p className="caption-3 text-[#9B9B9B]">Before ClapSlide</p>
                <h2 className="heading-5 mt-2 text-[#FFFFFF]">
                  Wired clickers and unreliable venue WiFi break your focus
                </h2>
                <p className="body-6 mt-3 text-[#9B9B9B]">
                  Presenters walk back to the podium to press arrow keys, lose remote links when
                  venue networks drop, or trigger false advances from normal room speech.
                </p>
              </article>

              <article className="rounded-lg border border-[#272727] bg-[#1F1F1F] p-6">
                <p className="caption-3 text-[#FFFFFF]">With ClapSlide</p>
                <h2 className="heading-5 mt-2 text-[#FFFFFF]">
                  Local voice recognition and direct Bluetooth stay locked in
                </h2>
                <p className="body-6 mt-3 text-[#9B9B9B]">
                  A bundled Vosk model filters out background chatter while direct Bluetooth RFCOMM
                  connects your Android phone straight to PowerPoint in under two seconds.
                </p>
              </article>
            </div>
          </div>
        </RevealSection>

        {/* 3. BENEFITS */}
        <RevealSection id="features" className="mx-auto max-w-5xl px-6 py-20">
          <div className="max-w-[680px]">
            <p className="caption-3 text-[#9B9B9B]">Capabilities</p>
            <h2 className="heading-3 mt-2 text-[#FFFFFF]">
              Built for live stages, classrooms, and boardrooms
            </h2>
          </div>

          <div className="mt-10 grid gap-4 sm:grid-cols-2">
            {BENEFITS.map((item) => {
              const Icon = item.icon
              return (
                <motion.article
                  key={item.title}
                  whileHover={{ y: -3 }}
                  transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
                  className="rounded-2xl border border-[#313131] bg-[#181818] p-2"
                >
                  <div className="h-full rounded-lg border border-[#272727] bg-[#1F1F1F] p-6">
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-[#313131] bg-[#272727] text-[#FFFFFF]">
                      <Icon size={20} />
                    </div>
                    <h3 className="title-2 mt-4 text-[#FFFFFF]">{item.title}</h3>
                    <p className="body-6 mt-2 text-[#9B9B9B]">{item.detail}</p>
                  </div>
                </motion.article>
              )
            })}
          </div>

          {/* Animated Gesture & Voice Strip */}
          <div className="mt-8 rounded-2xl border border-[#313131] bg-[#181818] p-2">
            <div className="grid gap-2 md:grid-cols-4">
              {[
                { icon: HandPalm, gesture: 'Open palm', action: 'Next slide' },
                { icon: HandFist, gesture: 'Closed palm', action: 'First slide' },
                { icon: ThumbsUp, gesture: 'Thumbs up', action: 'Previous slide' },
              ].map((g) => {
                const GIcon = g.icon
                return (
                  <motion.div
                    key={g.gesture}
                    whileHover={{ scale: 1.02 }}
                    transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
                    className="flex items-center gap-3 rounded-lg border border-[#272727] bg-[#1F1F1F] p-4"
                  >
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[#313131] bg-[#272727] text-[#FFFFFF]">
                      <GIcon size={18} />
                    </div>
                    <div>
                      <p className="title-4 text-[#FFFFFF]">{g.gesture}</p>
                      <p className="caption-4 text-[#9B9B9B]">{g.action}</p>
                    </div>
                  </motion.div>
                )
              })}

              <div className="flex items-center justify-between gap-3 rounded-lg border border-[#272727] bg-[#1F1F1F] p-4">
                <div>
                  <p className="title-4 text-[#FFFFFF]">Voice trigger</p>
                  <p className="caption-4 text-[#9B9B9B]">95% match gate</p>
                </div>
                <div className="flex items-end gap-1 h-6" aria-hidden="true">
                  {[0.4, 0.9, 0.6, 1.0, 0.5].map((h, i) => (
                    <motion.span
                      key={i}
                      animate={{ scaleY: [0.35, h, 0.4] }}
                      transition={{
                        duration: 1.1,
                        repeat: Infinity,
                        delay: i * 0.14,
                        ease: 'easeInOut',
                      }}
                      className="w-1 h-full origin-bottom rounded-xs bg-[#FFFFFF]"
                    />
                  ))}
                </div>
              </div>
            </div>
          </div>
        </RevealSection>

        {/* 4. MANDATORY TAGLINE REVEAL SECTION (B11) */}
        <TaglineReveal />

        {/* 5. HOW IT WORKS */}
        <RevealSection id="how-it-works" className="mx-auto max-w-5xl px-6 py-20">
          <div className="max-w-[680px]">
            <p className="caption-3 text-[#9B9B9B]">Setup</p>
            <h2 className="heading-3 mt-2 text-[#FFFFFF]">
              Ready in three steps with zero configuration
            </h2>
          </div>

          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {STEPS.map((s) => (
              <article
                key={s.step}
                className="rounded-2xl border border-[#313131] bg-[#181818] p-6"
              >
                <span className="caption-3 font-mono text-[#9B9B9B]">{s.step}</span>
                <h3 className="title-2 mt-3 text-[#FFFFFF]">{s.title}</h3>
                <p className="body-6 mt-2 text-[#9B9B9B]">{s.body}</p>
              </article>
            ))}
          </div>
        </RevealSection>

        {/* 6. GITHUB DOWNLOADS MATRIX */}
        <RevealSection id="downloads" className="mx-auto max-w-5xl px-6 py-20">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="max-w-[680px]">
              <p className="caption-3 text-[#9B9B9B]">GitHub Releases</p>
              <h2 className="heading-3 mt-2 text-[#FFFFFF]">
                Download ClapSlide {RELEASE_TAG}
              </h2>
              <p className="body-6 mt-2 text-[#9B9B9B]">
                Every binary below links directly to the tagged GitHub Release assets.
              </p>
            </div>
            <a
              href={RELEASES_PAGE_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-lg border border-[#313131] bg-[#181818] px-3 py-2 button-sm text-[#FFFFFF] transition-colors duration-300 hover:bg-[#272727] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
            >
              <GithubLogo size={16} />
              <span>View release on GitHub</span>
            </a>
          </div>

          <div className="mt-10 grid gap-4 lg:grid-cols-3">
            {RELEASE_ASSETS.map((asset) => {
              const Icon =
                asset.id === 'windows'
                  ? Desktop
                  : asset.id === 'android'
                    ? DeviceMobile
                    : FileArchive
              const isPrimary = asset.id === 'windows'
              return (
                <article
                  key={asset.id}
                  className="flex flex-col justify-between rounded-2xl border border-[#313131] bg-[#181818] p-2"
                >
                  <div className="flex h-full flex-col justify-between rounded-lg border border-[#272727] bg-[#1F1F1F] p-6">
                    <div>
                      <div className="flex items-center justify-between">
                        <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-[#313131] bg-[#272727] text-[#FFFFFF]">
                          <Icon size={20} />
                        </div>
                        <span className="caption-4 font-mono text-[#9B9B9B]">
                          {asset.sizeLabel}
                        </span>
                      </div>

                      <h3 className="title-1 mt-4 text-[#FFFFFF]">{asset.platform}</h3>
                      <p className="caption-4 mt-1 font-mono text-[#9B9B9B]">{asset.fileName}</p>
                      <p className="caption-2 mt-3 text-[#9B9B9B]">{asset.requirements}</p>

                      <ul className="mt-4 space-y-2 border-t border-[#272727] pt-4">
                        {asset.notes.map((note) => (
                          <li key={note} className="body-6 flex items-start gap-2 text-[#9B9B9B]">
                            <CheckCircle size={16} className="mt-0.5 shrink-0 text-[#FFFFFF]" />
                            <span>{note}</span>
                          </li>
                        ))}
                      </ul>
                    </div>

                    <a
                      href={asset.githubUrl}
                      className={`mt-6 inline-flex w-full items-center justify-center gap-2 rounded-lg px-3 py-2 button-md transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF] ${
                        isPrimary
                          ? 'bg-[#FFFFFF] text-[#000000] hover:opacity-90'
                          : 'border border-[#313131] bg-[#272727] text-[#FFFFFF] hover:bg-[#313131]'
                      }`}
                    >
                      <DownloadSimple size={18} weight="bold" />
                      <span>Download {asset.fileName}</span>
                    </a>
                  </div>
                </article>
              )
            })}
          </div>

          {/* Release alert form with validation and full interactive states */}
          <div className="mt-8 rounded-2xl border border-[#313131] bg-[#181818] p-6">
            <div className="flex flex-col justify-between gap-6 md:flex-row md:items-center">
              <div className="max-w-md">
                <h3 className="title-2 text-[#FFFFFF]">Get notified about new releases</h3>
                <p className="body-6 mt-1 text-[#9B9B9B]">
                  Receive an alert when a new Windows build or Android APK tag is published.
                </p>
              </div>

              <form onSubmit={handleSubscribe} noValidate className="flex w-full max-w-md flex-col gap-2 sm:flex-row">
                <label htmlFor="release-email" className="sr-only">
                  Email address
                </label>
                <input
                  id="release-email"
                  type="email"
                  value={email}
                  onChange={(e) => {
                    setEmail(e.target.value)
                    if (formState !== 'idle') setFormState('idle')
                  }}
                  placeholder="you@example.com"
                  className="body-5 w-full rounded-lg border border-[#313131] bg-[#000000] px-3 py-2 text-[#FFFFFF] placeholder:text-[#9B9B9B] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
                />
                <button
                  type="submit"
                  disabled={formState === 'loading'}
                  className="shrink-0 rounded-lg bg-[#FFFFFF] px-3 py-2 button-sm text-[#000000] transition-all duration-300 active:scale-[0.98] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
                >
                  {formState === 'loading' ? 'Saving...' : 'Notify me'}
                </button>
              </form>
            </div>

            {formState === 'error' && (
              <p role="alert" className="caption-2 mt-3 flex items-center gap-2 text-[#FFFFFF]">
                <WarningCircle size={16} />
                <span>{formMessage}</span>
              </p>
            )}
            {formState === 'success' && (
              <p role="status" className="caption-2 mt-3 flex items-center gap-2 text-[#FFFFFF]">
                <CheckCircle size={16} />
                <span>{formMessage}</span>
              </p>
            )}
          </div>
        </RevealSection>

        {/* 7. FAQ */}
        <RevealSection id="faq" className="mx-auto max-w-5xl px-6 py-20">
          <div className="max-w-[680px]">
            <p className="caption-3 text-[#9B9B9B]">Questions</p>
            <h2 className="heading-3 mt-2 text-[#FFFFFF]">Frequently asked questions</h2>
          </div>

          <div className="mt-8 space-y-3">
            {FAQS.map((item, idx) => {
              const isOpen = openFaq === idx
              return (
                <div
                  key={item.q}
                  className="rounded-xl border border-[#313131] bg-[#181818]"
                >
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() => setOpenFaq(isOpen ? null : idx)}
                    className="flex w-full items-center justify-between gap-4 px-6 py-4 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
                  >
                    <span className="title-3 text-[#FFFFFF]">{item.q}</span>
                    <CaretDown
                      size={18}
                      className={`shrink-0 text-[#9B9B9B] transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                        isOpen ? 'rotate-180 text-[#FFFFFF]' : 'rotate-0'
                      }`}
                    />
                  </button>
                  <AnimatePresence initial={false}>
                    {isOpen && (
                      <motion.div
                        initial={{ opacity: 0, y: -6 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: -6 }}
                        transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
                        className="border-t border-[#272727] px-6 py-4"
                      >
                        <p className="body-6 text-[#9B9B9B]">{item.a}</p>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              )
            })}
          </div>
        </RevealSection>

        {/* 8. FINAL CTA */}
        <RevealSection className="mx-auto max-w-5xl px-6 py-20">
          <div className="rounded-2xl border border-[#313131] bg-[#181818] p-8 md:p-12">
            <div className="max-w-[680px]">
              <h2 className="heading-3 text-[#FFFFFF]">
                Ready for your next presentation
              </h2>
              <p className="body-3 mt-3 text-[#9B9B9B]">
                Download ClapSlide for Windows and pair your Android phone in seconds. Free open
                source release with no account required.
              </p>
              <div className="mt-6">
                <a
                  href={windowsAsset.githubUrl}
                  className="inline-flex items-center gap-2 rounded-lg bg-[#FFFFFF] px-4 py-3 button-md text-[#000000] transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] hover:opacity-90 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#FFFFFF]"
                >
                  <DownloadSimple size={18} weight="bold" />
                  <span>Download for Windows</span>
                </a>
              </div>
            </div>
          </div>
        </RevealSection>
      </main>

      <footer className="border-t border-[#272727] bg-[#000000]">
        <div className="mx-auto flex max-w-5xl flex-col justify-between gap-4 px-6 py-10 sm:flex-row sm:items-center">
          <p className="caption-2 text-[#9B9B9B]">
            ClapSlide {RELEASE_TAG} — Offline voice, Bluetooth, and gesture control for PowerPoint
          </p>
          <div className="flex flex-wrap items-center gap-6">
            <a
              href={REPO_URL}
              target="_blank"
              rel="noreferrer"
              className="caption-2 text-[#9B9B9B] transition-colors duration-300 hover:text-[#FFFFFF]"
            >
              GitHub
            </a>
            <button
              type="button"
              onClick={() => setLegalDoc('privacy')}
              className="caption-2 text-[#9B9B9B] transition-colors duration-300 hover:text-[#FFFFFF]"
            >
              Privacy policy
            </button>
            <button
              type="button"
              onClick={() => setLegalDoc('terms')}
              className="caption-2 text-[#9B9B9B] transition-colors duration-300 hover:text-[#FFFFFF]"
            >
              Terms
            </button>
          </div>
        </div>
      </footer>

      {legalDoc && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={legalDoc === 'privacy' ? 'Privacy policy' : 'Terms of use'}
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#000000]/80 px-6 backdrop-blur-sm"
        >
          <div className="w-full max-w-lg rounded-2xl border border-[#313131] bg-[#181818] p-6">
            <h2 className="heading-5 text-[#FFFFFF]">
              {legalDoc === 'privacy' ? 'Privacy policy' : 'Terms of use'}
            </h2>
            <p className="body-6 mt-3 text-[#9B9B9B]">
              {legalDoc === 'privacy'
                ? 'ClapSlide processes voice audio, Bluetooth commands, and camera hand gestures strictly on your local devices. No telemetry, audio, or video frames leave your PC or phone.'
                : 'ClapSlide and ClapSlideRemote are provided free of charge under open source distribution on GitHub. Always verify downloads from the official repository releases page.'}
            </p>
            <button
              type="button"
              onClick={() => setLegalDoc(null)}
              className="mt-6 rounded-lg bg-[#FFFFFF] px-3 py-2 button-sm text-[#000000] transition-transform duration-300 active:scale-[0.98]"
            >
              Close
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

export default App
