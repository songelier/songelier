// The public demo's build (issue #51). Built with `--mode demo` or
// VITE_SONGELIER_DEMO=true; every other build has DEMO as a literal false, so the
// bundler leaves out the code behind it, and the published image holds none of it.
//
// The flag changes only what is shown, never what is allowed: what visitors may do
// is decided by the demo's server, and nothing in the backend reads it.
//
// The seams, the only places where the rest of the app reaches in here:
// - main.ts: installs the demo (install.ts)

export const DEMO: boolean = __SONGELIER_DEMO__
