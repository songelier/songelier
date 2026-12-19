// The public demo's build (issue #51). Built with `--mode demo` or
// VITE_SONGELIER_DEMO=true; every other build has DEMO as a literal false, so the
// bundler leaves out the code behind it, and the published image holds none of it.
//
// The flag changes only what is shown, never what is allowed: what visitors may do
// is decided by the demo's server, and nothing in the backend reads it.
//
// The seams, the only places where the rest of the app reaches in here:
// - main.ts: installs the demo (install.ts), which puts the welcome page in place
//   of the login page, the explanation in place of the Import page's drop zone, its
//   own Settings, and the music credits
// - views/ImportView.vue: the drop zone is the default of the `intake` slot
// - views/SettingsView.vue: the password and email forms are the default of the
//   `account` slot, "Where you're logged in" of the `logins` slot, and
//   `phone-apps-note` goes into PhoneApps.vue's `note`
// - additions.ts: the "Music credits" link (in the sidebar and a phone's More) and
//   the credits dialog, which App.vue shows
//
// What the demo's server offers besides the app is in server.ts; in the dev loop
// vite.demo.ts stands in for it.

export const DEMO: boolean = __SONGELIER_DEMO__
