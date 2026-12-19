// The demo's server, as far as the dev loop needs it (`npm run dev:demo`): see
// src/demo/server.ts for what the real one offers. The family's Members must exist
// in the dev database with the password in DEMO_PASSWORD, kept in .env.demo.local
// (git-ignored):
//
//   uv run songelier create-member john.doe --password "..." --color cobalt
//
// DEMO_CREDITS there names a credits.json, as the demo's repo makes it; without
// one, the app says that the credits can't be loaded.
import { readFile } from 'node:fs/promises'
import type { IncomingMessage, ServerResponse } from 'node:http'
import type { Plugin } from 'vite'

const FAMILY = ['john.doe', 'jane.doe', 'tiny.doe']
const BACKEND = 'http://127.0.0.1:8000'
const HOUR = 60 * 60 * 1000

export function demoServer(env: Record<string, string>): Plugin {
  const password = env.DEMO_PASSWORD

  return {
    name: 'songelier-demo-server',
    configureServer(server) {
      server.middlewares.use('/demo', (req, res, next) => {
        if (req.method === 'GET' && req.url === '/status.json') return status(res)
        if (req.method === 'GET' && req.url === '/credits.json') return credits(res)
        const login = req.url?.match(/^\/login\/([^/?]+)$/)
        if (req.method === 'POST' && login) return logIn(decodeURIComponent(login[1]!), res)
        next()
      })
    },
  }

  /** Put back every hour, on the hour. */
  function status(res: ServerResponse) {
    const last = Math.floor(Date.now() / HOUR) * HOUR
    res.setHeader('Content-Type', 'application/json')
    res.end(
      JSON.stringify({
        last_reset: new Date(last).toISOString(),
        next_reset: new Date(last + HOUR).toISOString(),
      }),
    )
  }

  async function credits(res: ServerResponse) {
    const file = env.DEMO_CREDITS
    const json = file ? await readFile(file, 'utf8').catch(() => null) : null
    if (!json) return answer(res, 404, 'Set DEMO_CREDITS in .env.demo.local.')
    res.setHeader('Content-Type', 'application/json')
    res.end(json)
  }

  /** Log in through the app's own login, and hand on its cookies. */
  async function logIn(username: string, res: ServerResponse) {
    if (!FAMILY.includes(username)) return answer(res, 404, 'Not one of the family.')
    if (!password) return answer(res, 500, 'Set DEMO_PASSWORD in .env.demo.local.')
    const response = await fetch(`${BACKEND}/api/session`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    }).catch(() => null)
    if (!response) return answer(res, 502, "Can't reach the backend.")
    const body = (await response.json()) as Record<string, unknown>
    if (!response.ok || 'token' in body) {
      return answer(res, 502, `The app said no: ${JSON.stringify(body)}`)
    }
    res.setHeader('Set-Cookie', response.headers.getSetCookie())
    res.statusCode = 204
    res.end()
  }
}

function answer(res: ServerResponse<IncomingMessage>, code: number, detail: string) {
  res.statusCode = code
  res.setHeader('Content-Type', 'application/json')
  res.end(JSON.stringify({ detail }))
}
