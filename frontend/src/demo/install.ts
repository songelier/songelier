// What the demo changes when the app starts.

/** The mark of the demo's build. CI checks that no other build holds it. */
export const DEMO_BUILD = 'songelier-demo-build'

export function installDemo(): void {
  document.documentElement.dataset.build = DEMO_BUILD
}
