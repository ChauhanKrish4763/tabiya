// Opens the packaged app like a person would, plays through its main parts, and saves screenshots.
import { _electron } from 'playwright-core'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert'

const at = { win32: ['win-unpacked/Tabiya.exe'], darwin: ['mac-arm64/Tabiya.app/Contents/MacOS/Tabiya', 'mac/Tabiya.app/Contents/MacOS/Tabiya'], linux: ['linux-unpacked/tabiya', 'linux-arm64-unpacked/tabiya'] }[process.platform]
const executablePath = at.map(p => path.resolve('release', p)).find(p => fs.existsSync(p))
fs.mkdirSync('shots', { recursive: true })
const profile = fs.mkdtempSync(path.join(process.env.RUNNER_TEMP ?? '/tmp', 'tabiya-'))
const run = () => _electron.launch({ executablePath, args: [`--user-data-dir=${profile}`, ...(process.platform === 'linux' ? ['--no-sandbox'] : [])], timeout: 90000 })
const ready = async a => { const w = await a.firstWindow(); await w.waitForURL(/127\.0\.0\.1/, { timeout: 90000 }); return w }

process.on('exit', code => { if (code) try { console.log('--- server.log\n' + fs.readFileSync(path.join(profile, 'server.log'), 'utf8')) } catch (e) { console.log(e.message) } })

let app = await run(), w = await ready(app)
await w.waitForSelector('input'); await w.screenshot({ path: 'shots/1-welcome.png' })
const api = (m, p, b) => w.evaluate(async ([m, p, b]) => { const r = await fetch('/api' + p, { method: m, headers: { 'Content-Type': 'application/json' }, body: b && JSON.stringify(b) }); return [r.status, await r.json().catch(() => null)] }, [m, p, b])
const ok = async (...a) => { const [s, d] = await api(...a); assert.equal(s, 200, `${a[1]}: ${s} ${JSON.stringify(d)}`); return d }
await ok('POST', '/auth/register', { username: 'smoke', password: 'password123' })
await ok('PUT', '/learn/setup', { start: 2, goal: 40 })
assert((await ok('GET', '/learn/lesson/board')).steps.length > 2)
const judged = await ok('POST', '/learn/judge', { fen: 'rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq g3 0 2', uci: 'd7d6' }) // needs Stockfish
assert.equal(judged.good, false)
assert((await ok('GET', '/training/puzzles/daily')).moves.length)
const status = await ok('GET', '/system/status'); assert(status.memory.total > 500 && status.datasets.openings)
await ok('POST', '/system/backups')
await w.goto(new URL('/', w.url()).href); await w.waitForSelector('.nodekey'); await w.waitForTimeout(1500); await w.screenshot({ path: 'shots/2-learn.png' })
await w.goto(new URL('/analysis', w.url()).href); await w.waitForSelector('.hint-layer *', { timeout: 30000 }); await w.waitForTimeout(1500); await w.screenshot({ path: 'shots/3-analysis.png' })
await app.close()
app = await run(); w = await ready(app) // still signed in after a restart
await w.waitForSelector('.nodekey', { timeout: 30000 }); console.log('PASS', process.platform, process.arch, status.engine.version)
await app.close()
