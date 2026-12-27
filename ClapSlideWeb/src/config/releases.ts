export interface ReleaseAsset {
  id: 'windows' | 'android' | 'bundle';
  platform: string;
  fileName: string;
  version: string;
  sizeLabel: string;
  requirements: string;
  githubUrl: string;
  notes: string[];
}

/**
 * Update GITHUB_REPO to your "username/repo" slug when publishing the GitHub Release.
 * Every download button and checksum card reads from this single source.
 */
export const GITHUB_REPO = 'kpranav1226-tech/ClapSlide';
export const RELEASE_TAG = 'v2.0.0';

const releaseBase = `https://github.com/${GITHUB_REPO}/releases/download/${RELEASE_TAG}`;

export const RELEASE_ASSETS: ReleaseAsset[] = [
  {
    id: 'windows',
    platform: 'Windows desktop',
    fileName: 'ClapSlide.exe',
    version: RELEASE_TAG,
    sizeLabel: '117.7 MB',
    requirements: 'Windows 10 or Windows 11, PowerPoint desktop, Bluetooth adapter',
    githubUrl: `${releaseBase}/ClapSlide.exe`,
    notes: [
      'Standalone portable executable with no Python install needed',
      'Bundled offline Vosk voice model for zero internet slide control',
      'Direct Bluetooth RFCOMM server and floating presenter companions',
    ],
  },
  {
    id: 'android',
    platform: 'Android remote',
    fileName: 'ClapSlideRemote.apk',
    version: RELEASE_TAG,
    sizeLabel: '14.2 MB',
    requirements: 'Android 7.0 or newer, Bluetooth, optional front camera',
    githubUrl: `${releaseBase}/ClapSlideRemote.apk`,
    notes: [
      'Direct Bluetooth connection with no WiFi and no password prompt',
      'Scan QR code or pick your active ClapSlide PC from the device list',
      'Adjustable camera gesture box and 60 fps laser pointer touchpad',
    ],
  },
  {
    id: 'bundle',
    platform: 'Complete suite archive',
    fileName: 'ClapSlide_Suite.zip',
    version: RELEASE_TAG,
    sizeLabel: '131.9 MB',
    requirements: 'Includes ClapSlide.exe and ClapSlideRemote.apk together',
    githubUrl: `${releaseBase}/ClapSlide_Suite.zip`,
    notes: [
      'Single archive containing both desktop and mobile installers',
      'Ideal for classroom, conference hall, or offline USB sharing',
      'Matches the latest tagged release on GitHub',
    ],
  },
];

export const REPO_URL = `https://github.com/${GITHUB_REPO}`;
export const RELEASES_PAGE_URL = `https://github.com/${GITHUB_REPO}/releases/tag/${RELEASE_TAG}`;
