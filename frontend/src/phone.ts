// Whether the app shows its layout for phones (docs/design.md): in windows
// narrower than a tablet, and on a phone held sideways. The `phone:` variant
// in assets/main.css has the same conditions: change them together.
import { ref } from 'vue'

const PHONE = '(width < 48rem), (height < 30rem) and (pointer: coarse)'

const query = typeof window.matchMedia === 'function' ? window.matchMedia(PHONE) : null
export const isPhone = ref(query?.matches ?? false)
query?.addEventListener('change', (event) => (isPhone.value = event.matches))
