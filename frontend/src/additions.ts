// What a build of the app adds to it, without the rest knowing whose they are:
// the demo's build (src/demo/install.ts) adds its music credits. Every other build
// leaves these empty.
import { shallowReactive, type Component } from 'vue'

export interface AddedLink {
  label: string
  icon: Component
  action: () => void
}

export const added = shallowReactive({
  /** Under Music in the sidebar, and in a phone's More. */
  links: [] as AddedLink[],
  /** Shown along with every page of the app, such as a dialog of their own. */
  layers: [] as Component[],
})
