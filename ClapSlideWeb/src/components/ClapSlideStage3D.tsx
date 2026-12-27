import { useEffect, useRef } from 'react'
import * as THREE from 'three'

export type StageMode = 'voice' | 'bluetooth' | 'gesture' | 'pointer'

interface ClapSlideStage3DProps {
  mode: StageMode
  slide: number
  pulseNonce: number
  slideDir: 1 | -1
}

function drawSlideTexture(ctx: CanvasRenderingContext2D, slide: number, mode: StageMode) {
  const w = ctx.canvas.width
  const h = ctx.canvas.height

  // Background
  ctx.fillStyle = '#111111'
  ctx.fillRect(0, 0, w, h)

  // Subtle grid
  ctx.strokeStyle = '#1F1F1F'
  ctx.lineWidth = 1
  for (let x = 32; x < w; x += 48) {
    ctx.beginPath()
    ctx.moveTo(x, 0)
    ctx.lineTo(x, h)
    ctx.stroke()
  }

  // Top bar
  ctx.fillStyle = '#181818'
  ctx.fillRect(28, 24, w - 56, 36)
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '600 15px Geist, system-ui, sans-serif'
  ctx.fillText(`Q4 Product Architecture  •  Slide ${slide} / 12`, 44, 47)

  // Accent badge
  ctx.fillStyle = '#D14325'
  ctx.fillRect(w - 148, 30, 104, 24)
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '600 12px monospace'
  ctx.fillText(mode.toUpperCase(), w - 134, 46)

  // Slide title
  const titles = [
    'Offline Speech Engine',
    'Direct Bluetooth RFCOMM',
    'Camera Hand Gestures',
    '60 FPS Laser Overlay',
    'Presenter Companions',
    'Zero WiFi Stage Control',
  ]
  const title = titles[(slide - 1) % titles.length]
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '600 28px Geist, system-ui, sans-serif'
  ctx.fillText(title, 36, 114)

  // Animated bar chart graphic per slide
  const barCount = 5
  const baseX = 40
  const baseY = h - 44
  for (let i = 0; i < barCount; i++) {
    const bh = 42 + ((slide * 29 + i * 37) % 110)
    ctx.fillStyle = i === (slide % barCount) ? '#D14325' : '#2B2B2B'
    ctx.fillRect(baseX + i * 54, baseY - bh, 36, bh)
  }

  // Right-side summary card
  ctx.fillStyle = '#181818'
  ctx.fillRect(w - 230, 140, 190, 128)
  ctx.strokeStyle = '#313131'
  ctx.strokeRect(w - 230, 140, 190, 128)
  ctx.fillStyle = '#9B9B9B'
  ctx.font = '500 13px Geist, system-ui, sans-serif'
  ctx.fillText('Active Control', w - 212, 168)
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '600 18px Geist, system-ui, sans-serif'
  ctx.fillText(
    mode === 'voice'
      ? 'Voice: "one"'
      : mode === 'bluetooth'
        ? 'BT Ch 4 Ready'
        : mode === 'gesture'
          ? 'Palm → Next'
          : 'Spotlight On',
    w - 212,
    200
  )
  ctx.fillStyle = '#9B9B9B'
  ctx.font = '400 12px monospace'
  ctx.fillText('Latency < 18ms', w - 212, 236)
}

function drawPhoneTexture(ctx: CanvasRenderingContext2D, slide: number, mode: StageMode) {
  const w = ctx.canvas.width
  const h = ctx.canvas.height
  ctx.fillStyle = '#161513'
  ctx.fillRect(0, 0, w, h)

  ctx.fillStyle = '#F5F1E8'
  ctx.font = '700 20px Geist, system-ui, sans-serif'
  ctx.fillText('ClapSlide BT', 24, 42)

  ctx.fillStyle = '#2C6E49'
  ctx.beginPath()
  ctx.arc(w - 30, 35, 6, 0, Math.PI * 2)
  ctx.fill()

  // Slide pill
  ctx.fillStyle = '#24221F'
  ctx.fillRect(20, 64, w - 40, 68)
  ctx.fillStyle = '#FFFFFF'
  ctx.font = '700 28px Geist, system-ui, sans-serif'
  ctx.fillText(`${slide} / 12`, 36, 108)

  // Touchpad area
  ctx.fillStyle = '#201E1B'
  ctx.fillRect(20, 148, w - 40, 130)
  ctx.strokeStyle = '#3A3630'
  ctx.lineWidth = 2
  ctx.strokeRect(20, 148, w - 40, 130)
  ctx.fillStyle = '#9B9B9B'
  ctx.font = '600 12px monospace'
  ctx.fillText(mode === 'pointer' ? 'LASER ACTIVE' : 'POINTER PAD', 34, 174)

  if (mode === 'pointer') {
    ctx.fillStyle = '#D14325'
    ctx.beginPath()
    ctx.arc(w * 0.56, 224, 10, 0, Math.PI * 2)
    ctx.fill()
  }

  // Big NEXT button
  ctx.fillStyle = '#D14325'
  ctx.fillRect(20, 294, w - 40, 64)
  ctx.fillStyle = '#FFFDFA'
  ctx.font = '700 22px Geist, system-ui, sans-serif'
  ctx.fillText('NEXT', w / 2 - 28, 334)
}

export default function ClapSlideStage3D({
  mode,
  slide,
  pulseNonce,
  slideDir,
}: ClapSlideStage3DProps) {
  const mountRef = useRef<HTMLDivElement>(null)
  const stateRef = useRef({ mode, slide, pulseNonce, slideDir })
  stateRef.current = { mode, slide, pulseNonce, slideDir }

  const slideCanvasRef = useRef<HTMLCanvasElement | null>(null)
  const phoneCanvasRef = useRef<HTMLCanvasElement | null>(null)
  const slideTexRef = useRef<THREE.CanvasTexture | null>(null)
  const phoneTexRef = useRef<THREE.CanvasTexture | null>(null)
  const lastPulseRef = useRef(0)

  // Redraw screen textures whenever slide or mode changes
  useEffect(() => {
    if (slideCanvasRef.current && slideTexRef.current) {
      const ctx = slideCanvasRef.current.getContext('2d')
      if (ctx) {
        drawSlideTexture(ctx, slide, mode)
        slideTexRef.current.needsUpdate = true
      }
    }
    if (phoneCanvasRef.current && phoneTexRef.current) {
      const ctx = phoneCanvasRef.current.getContext('2d')
      if (ctx) {
        drawPhoneTexture(ctx, slide, mode)
        phoneTexRef.current.needsUpdate = true
      }
    }
  }, [slide, mode])

  useEffect(() => {
    const container = mountRef.current
    if (!container) return

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(
      38,
      container.clientWidth / Math.max(1, container.clientHeight),
      0.1,
      50
    )
    camera.position.set(0.15, 1.35, 5.4)
    camera.lookAt(0, 0.25, 0)

    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance',
      })
    } catch {
      return
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(container.clientWidth, container.clientHeight)
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.1
    container.appendChild(renderer.domElement)

    // Lighting
    const ambient = new THREE.AmbientLight('#ffffff', 0.65)
    scene.add(ambient)

    const keyLight = new THREE.DirectionalLight('#ffffff', 1.8)
    keyLight.position.set(4, 6, 5)
    scene.add(keyLight)

    const rimLight = new THREE.PointLight('#d14325', 2.2, 12)
    rimLight.position.set(-2.5, 1.8, 2.5)
    scene.add(rimLight)

    const coolFill = new THREE.PointLight('#7fa6ff', 1.1, 12)
    coolFill.position.set(3.2, 2.2, -1.5)
    scene.add(coolFill)

    // Root stage group for interactive orbit
    const stage = new THREE.Group()
    scene.add(stage)

    // Subtle ground grid ring
    const ringGeo = new THREE.RingGeometry(2.05, 2.08, 64)
    const ringMat = new THREE.MeshBasicMaterial({
      color: '#2e2e2e',
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.65,
    })
    const groundRing = new THREE.Mesh(ringGeo, ringMat)
    groundRing.rotation.x = -Math.PI / 2
    groundRing.position.y = -0.68
    stage.add(groundRing)

    // --- 1. 3D Presentation Laptop ---
    const laptop = new THREE.Group()
    laptop.position.set(0.55, -0.15, -0.15)
    laptop.rotation.y = -0.22
    stage.add(laptop)

    const chassisMat = new THREE.MeshStandardMaterial({
      color: '#232325',
      metalness: 0.65,
      roughness: 0.35,
    })
    const baseMesh = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.09, 1.75), chassisMat)
    baseMesh.position.y = -0.48
    laptop.add(baseMesh)

    const kbMesh = new THREE.Mesh(
      new THREE.BoxGeometry(2.1, 0.02, 0.88),
      new THREE.MeshStandardMaterial({ color: '#141414', roughness: 0.7 })
    )
    kbMesh.position.set(0, -0.43, -0.15)
    laptop.add(kbMesh)

    const lidGroup = new THREE.Group()
    lidGroup.position.set(0, -0.43, -0.84)
    lidGroup.rotation.x = -0.2
    laptop.add(lidGroup)

    const lidBack = new THREE.Mesh(new THREE.BoxGeometry(2.6, 1.62, 0.06), chassisMat)
    lidBack.position.set(0, 0.81, 0)
    lidGroup.add(lidBack)

    // Dynamic Slide Canvas Texture
    const slideCanvas = document.createElement('canvas')
    slideCanvas.width = 512
    slideCanvas.height = 320
    slideCanvasRef.current = slideCanvas
    const sCtx = slideCanvas.getContext('2d')
    if (sCtx) drawSlideTexture(sCtx, stateRef.current.slide, stateRef.current.mode)
    const slideTex = new THREE.CanvasTexture(slideCanvas)
    slideTex.colorSpace = THREE.SRGBColorSpace
    slideTexRef.current = slideTex

    const screenMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(2.42, 1.46),
      new THREE.MeshBasicMaterial({ map: slideTex })
    )
    screenMesh.position.set(0, 0.81, 0.036)
    lidGroup.add(screenMesh)

    // Laser spotlight dot on laptop screen
    const laserDot = new THREE.Mesh(
      new THREE.SphereGeometry(0.045, 16, 16),
      new THREE.MeshBasicMaterial({ color: '#ff4b2b' })
    )
    laserDot.position.set(0.2, 0.85, 0.055)
    lidGroup.add(laserDot)

    // --- 2. 3D Android Phone Remote ---
    const phone = new THREE.Group()
    phone.position.set(-1.55, 0.1, 0.65)
    phone.rotation.set(-0.18, 0.42, 0.08)
    stage.add(phone)

    const phoneBody = new THREE.Mesh(
      new THREE.BoxGeometry(0.76, 1.48, 0.08),
      new THREE.MeshStandardMaterial({ color: '#1b1b1c', metalness: 0.5, roughness: 0.3 })
    )
    phone.add(phoneBody)

    const phoneCanvas = document.createElement('canvas')
    phoneCanvas.width = 240
    phoneCanvas.height = 420
    phoneCanvasRef.current = phoneCanvas
    const pCtx = phoneCanvas.getContext('2d')
    if (pCtx) drawPhoneTexture(pCtx, stateRef.current.slide, stateRef.current.mode)
    const phoneTex = new THREE.CanvasTexture(phoneCanvas)
    phoneTex.colorSpace = THREE.SRGBColorSpace
    phoneTexRef.current = phoneTex

    const phoneScreen = new THREE.Mesh(
      new THREE.PlaneGeometry(0.66, 1.34),
      new THREE.MeshBasicMaterial({ map: phoneTex })
    )
    phoneScreen.position.z = 0.045
    phone.add(phoneScreen)

    // --- 3. 3D Bluetooth Signal Arc & Moving Packet ---
    const arcCurve = new THREE.QuadraticBezierCurve3(
      new THREE.Vector3(-1.35, 0.35, 0.65),
      new THREE.Vector3(-0.4, 1.35, 0.25),
      new THREE.Vector3(0.45, 0.4, -0.35)
    )
    const arcGeo = new THREE.TubeGeometry(arcCurve, 40, 0.012, 8, false)
    const arcMat = new THREE.MeshBasicMaterial({
      color: '#555555',
      transparent: true,
      opacity: 0.55,
    })
    const signalArc = new THREE.Mesh(arcGeo, arcMat)
    stage.add(signalArc)

    const packetOrb = new THREE.Mesh(
      new THREE.SphereGeometry(0.055, 16, 16),
      new THREE.MeshBasicMaterial({ color: '#ffffff' })
    )
    stage.add(packetOrb)

    // --- 4. 3D Laser Beam (Phone -> Screen) ---
    const laserMat = new THREE.LineBasicMaterial({
      color: '#d14325',
      transparent: true,
      opacity: 0.85,
    })
    const laserGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-1.45, 0.2, 0.68),
      new THREE.Vector3(0.55, 0.45, -0.7),
    ])
    const laserBeam = new THREE.Line(laserGeo, laserMat)
    stage.add(laserBeam)

    // --- 5. 3D Voice Acoustic Rings ---
    const voiceRings: THREE.Mesh[] = []
    for (let i = 0; i < 3; i++) {
      const rGeo = new THREE.TorusGeometry(0.22 + i * 0.14, 0.008, 12, 48)
      const rMat = new THREE.MeshBasicMaterial({
        color: '#ffffff',
        transparent: true,
        opacity: 0.35,
      })
      const ring = new THREE.Mesh(rGeo, rMat)
      ring.position.set(0.55, -0.35, 0.72)
      ring.rotation.x = Math.PI / 2
      stage.add(ring)
      voiceRings.push(ring)
    }

    // --- 6. 3D Presenter Companion (Straw Hat Mascot) ---
    const companion = new THREE.Group()
    companion.position.set(2.05, -0.3, 0.55)
    stage.add(companion)

    const compBody = new THREE.Mesh(
      new THREE.CylinderGeometry(0.14, 0.18, 0.34, 24),
      new THREE.MeshStandardMaterial({ color: '#c82b1e', roughness: 0.45 })
    )
    compBody.position.y = 0.05
    companion.add(compBody)

    const compHead = new THREE.Mesh(
      new THREE.SphereGeometry(0.2, 24, 24),
      new THREE.MeshStandardMaterial({ color: '#f7c29b', roughness: 0.5 })
    )
    compHead.position.y = 0.36
    companion.add(compHead)

    const hatBrim = new THREE.Mesh(
      new THREE.CylinderGeometry(0.32, 0.34, 0.03, 32),
      new THREE.MeshStandardMaterial({ color: '#e6b43a', roughness: 0.6 })
    )
    hatBrim.position.y = 0.5
    companion.add(hatBrim)

    const hatDome = new THREE.Mesh(
      new THREE.SphereGeometry(0.19, 24, 16, 0, Math.PI * 2, 0, Math.PI / 2),
      new THREE.MeshStandardMaterial({ color: '#e6b43a', roughness: 0.6 })
    )
    hatDome.position.y = 0.51
    companion.add(hatDome)

    const hatBand = new THREE.Mesh(
      new THREE.CylinderGeometry(0.195, 0.195, 0.045, 24),
      new THREE.MeshStandardMaterial({ color: '#c82b1e', roughness: 0.5 })
    )
    hatBand.position.y = 0.525
    companion.add(hatBand)

    // Pointer drag-to-orbit state
    let dragging = false
    let prevX = 0
    let prevY = 0
    let targetYaw = 0
    let targetPitch = 0
    let currentYaw = 0
    let currentPitch = 0

    const onPointerDown = (e: PointerEvent) => {
      dragging = true
      prevX = e.clientX
      prevY = e.clientY
    }
    const onPointerMove = (e: PointerEvent) => {
      if (!dragging) return
      const dx = e.clientX - prevX
      const dy = e.clientY - prevY
      prevX = e.clientX
      prevY = e.clientY
      targetYaw = Math.max(-0.7, Math.min(0.7, targetYaw + dx * 0.006))
      targetPitch = Math.max(-0.28, Math.min(0.32, targetPitch + dy * 0.005))
    }
    const onPointerUp = () => {
      dragging = false
    }

    const dom = renderer.domElement
    dom.addEventListener('pointerdown', onPointerDown)
    window.addEventListener('pointermove', onPointerMove)
    window.addEventListener('pointerup', onPointerUp)

    const onResize = () => {
      if (!container) return
      const w = container.clientWidth
      const h = Math.max(1, container.clientHeight)
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer.setSize(w, h)
    }
    window.addEventListener('resize', onResize)

    let dashTimer = 0
    let rafId = 0
    const clock = new THREE.Clock()

    const animate = () => {
      rafId = requestAnimationFrame(animate)
      const dt = Math.min(clock.getDelta(), 0.05)
      const t = clock.elapsedTime

      const cur = stateRef.current
      if (cur.pulseNonce !== lastPulseRef.current) {
        lastPulseRef.current = cur.pulseNonce
        dashTimer = 0.7
      }
      if (dashTimer > 0) dashTimer = Math.max(0, dashTimer - dt)

      // Smooth orbit damping + gentle idle sway
      const idleYaw = reducedMotion || dragging ? 0 : Math.sin(t * 0.4) * 0.08
      currentYaw += (targetYaw + idleYaw - currentYaw) * 0.08
      currentPitch += (targetPitch - currentPitch) * 0.08
      stage.rotation.y = currentYaw
      stage.rotation.x = currentPitch

      // Phone hover
      phone.position.y = 0.1 + (reducedMotion ? 0 : Math.sin(t * 1.8) * 0.05)

      // Bluetooth packet travel along arc
      const showArc = cur.mode === 'bluetooth' || dashTimer > 0
      signalArc.visible = showArc
      packetOrb.visible = showArc
      if (showArc) {
        const u = (t * 1.1) % 1
        packetOrb.position.copy(arcCurve.getPoint(u))
      }

      // Laser beam & dot on screen in pointer mode
      const showLaser = cur.mode === 'pointer'
      laserBeam.visible = showLaser
      laserDot.visible = showLaser
      if (showLaser) {
        const lx = Math.sin(t * 2.1) * 0.75
        const ly = 0.8 + Math.cos(t * 1.6) * 0.35
        laserDot.position.set(lx, ly, 0.055)
        const worldDot = new THREE.Vector3()
        laserDot.getWorldPosition(worldDot)
        stage.worldToLocal(worldDot)
        const pts = laserGeo.attributes.position as THREE.BufferAttribute
        pts.setXYZ(1, worldDot.x, worldDot.y, worldDot.z)
        pts.needsUpdate = true
      }

      // Voice acoustic rings
      const showVoice = cur.mode === 'voice' || cur.mode === 'gesture'
      voiceRings.forEach((ring, idx) => {
        ring.visible = showVoice
        if (showVoice) {
          const p = (t * 0.9 + idx * 0.33) % 1
          const sc = 0.6 + p * 1.2
          ring.scale.set(sc, sc, 1)
          const mat = ring.material as THREE.MeshBasicMaterial
          mat.opacity = (1 - p) * 0.55
        }
      })

      // Companion idle bob & slide dash
      const dashPhase = dashTimer > 0 ? Math.sin((dashTimer / 0.7) * Math.PI) : 0
      companion.position.x = 2.05 + dashPhase * 0.35 * cur.slideDir
      companion.position.y = -0.3 + Math.abs(Math.sin(t * 3.0)) * 0.04 + dashPhase * 0.16
      companion.rotation.z = -dashPhase * 0.18 * cur.slideDir

      renderer.render(scene, camera)
    }

    animate()

    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('resize', onResize)
      dom.removeEventListener('pointerdown', onPointerDown)
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('pointerup', onPointerUp)
      slideTex.dispose()
      phoneTex.dispose()
      renderer.dispose()
      if (dom.parentNode === container) container.removeChild(dom)
    }
  }, [])

  return (
    <div
      ref={mountRef}
      aria-label="Interactive 3D overview of ClapSlide desktop, Android Bluetooth remote, and presenter companion"
      className="h-full w-full cursor-grab active:cursor-grabbing touch-pan-y"
    />
  )
}
