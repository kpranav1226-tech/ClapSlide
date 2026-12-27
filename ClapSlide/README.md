# ClapSlide 2.0

A studio-grade, hands-free Windows desktop controller for Microsoft PowerPoint. Import any presentation, calibrate your microphone in one click, and navigate slides with natural hand claps.

## Features
- **Zero-dependency user experience** — packaged with PyInstaller and Inno Setup (`ClapSlide_Setup.exe`), no Python or terminal required.
- **Premium Obsidian & Emerald UI** — built with PySide6-Essentials, custom high-DPI `QPainter` live waveform visualizer, animated circular clap-grouping countdown ring, and glowing status indicators.
- **Drag-and-drop PowerPoint import** — supports `.pptx`, `.ppt`, `.pptm`, `.ppsx`, and `.ppsm`. Always opens presentations **read-only** so your original file is never modified.
- **Transient-aware clap detection** — combines peak amplitude, crest factor, high-frequency sharpness, envelope re-arming, and refractory debounce to reject normal speech and background noise.
- **One-click room calibration** — measures ambient noise for 1.6 seconds and automatically tunes the detection threshold.
- **Simulation mode** — test 1/2/3 clap navigation and preview the UI even without a microphone.
- **Thread-safe COM automation** — dedicated STA COM worker thread guarantees clean `CoInitialize` / `CoUninitialize` handling and safe shutdown without orphaned PowerPoint processes.

## Controls
| Gesture | Action |
|---|---|
| 1 clap | Next slide |
| 2 claps | Previous slide |
| 3 claps | First slide |

## Requirements
- Windows 10/11 (x64)
- Microsoft PowerPoint desktop for Windows (PowerPoint for the web is not supported)
- Microphone input with Windows desktop app access enabled

## Developer Build
```powershell
.\build.ps1
```
Logs are written to `%LOCALAPPDATA%\ClapSlide\logs\clapslide.log`.
