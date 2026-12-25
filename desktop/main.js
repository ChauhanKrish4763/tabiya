// Tabiya in a window of its own. The app itself is the same one a server runs: this starts that server
// quietly in the background, shows it, and stops it again.
const { app, BrowserWindow, Menu, dialog, shell } = require('electron')
const { spawn } = require('node:child_process')
const fs = require('node:fs')
const net = require('node:net')
const path = require('node:path')

const HOME = 'https://github.com/ChauhanKrish4763/tabiya'
const dir = app.isPackaged ? path.join(process.resourcesPath, 'server') : path.join(__dirname, 'bundle', 'tabiya-server')
const exe = path.join(dir, process.platform === 'win32' ? 'tabiya-server.exe' : 'tabiya-server')
const data = path.join(app.getPath('userData'), 'data')
const logFile = path.join(app.getPath('userData'), 'server.log')
const file = path.join(app.getPath('userData'), 'window.json')
let prefs = { width: 1360, height: 880, lan: false }
try { prefs = { ...prefs, ...JSON.parse(fs.readFileSync(file, 'utf8')) } } catch { /* first start */ }
const save = () => { try { fs.writeFileSync(file, JSON.stringify(prefs)) } catch { /* not worth stopping for */ } }

let win, server, port, log = '', quitting = false

const free = p => new Promise(done => { const s = net.createServer(); s.once('error', () => done(0)); s.listen(p, '0.0.0.0', () => { const { port: got } = s.address(); s.close(() => done(got)) }) })
const url = () => `http://127.0.0.1:${port}`

async function start() {
  port = port || await free(18800) || await free(0) // the same address each time keeps you signed in
  log = ''
  try { fs.writeFileSync(logFile, '') } catch { /* logging is optional */ }
  const me = spawn(exe, ['--child', '--port', String(port), '--host', prefs.lan ? '0.0.0.0' : '127.0.0.1', '--data', data], { cwd: dir, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] })
  server = me
  for (const s of [me.stdout, me.stderr]) s.on('data', d => { log = (log + d).slice(-4000); fs.appendFile(logFile, d, () => {}) })
  me.on('error', e => { log += e.message })
  me.on('exit', code => { if (server === me && !quitting) failed(`The chess server stopped (${code}).`) })
  for (let i = 0; i < 600; i++) {
    if (server !== me) return
    try { if ((await fetch(`${url()}/api/health`)).ok) return void await win?.loadURL(url()) } catch { /* not up yet */ }
    await new Promise(r => setTimeout(r, 200))
  }
  failed('The chess server did not start in time.')
}

function stop() {
  const old = server
  server = null
  if (!old || old.exitCode !== null) return Promise.resolve()
  return new Promise(done => { const t = setTimeout(() => { old.kill('SIGKILL'); done() }, 9000); old.once('exit', () => { clearTimeout(t); done() }); old.stdin.end() })
}

function failed(why) {
  server = null
  dialog.showMessageBoxSync({ type: 'error', title: 'Tabiya', message: why, detail: log.slice(-1200) || undefined })
  app.quit()
}

function menu() {
  const mac = process.platform === 'darwin'
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    ...(mac ? [{ role: 'appMenu' }] : []),
    { label: 'File', submenu: [
      { label: 'Open in browser', click: () => shell.openExternal(url()) },
      { label: 'Let others on my network join', type: 'checkbox', checked: prefs.lan, click: async i => { prefs.lan = i.checked; save(); win?.loadFile('splash.html'); await stop(); await start(); if (prefs.lan) shareInfo() } },
      { label: 'Open data folder', click: () => shell.openPath(data) },
      { type: 'separator' }, mac ? { role: 'close' } : { role: 'quit' }] },
    { role: 'editMenu' }, { role: 'viewMenu' }, { role: 'windowMenu' },
    { label: 'Help', submenu: [{ label: 'Tabiya on GitHub', click: () => shell.openExternal(HOME) }] },
  ]))
}

function shareInfo() {
  const ips = Object.values(require('node:os').networkInterfaces()).flat().filter(a => a.family === 'IPv4' && !a.internal).map(a => `http://${a.address}:${port}`)
  dialog.showMessageBox(win, { message: 'Others on your network can now join', detail: `${ips.join('\n') || 'No network connection was found.'}\n\nThey each make their own account. Your computer may ask you to allow the connection.` })
}

function open() {
  win = new BrowserWindow({ width: prefs.width, height: prefs.height, minWidth: 380, minHeight: 560, backgroundColor: '#f7d8ae', autoHideMenuBar: true, icon: path.join(__dirname, 'icon.png'), title: 'Tabiya', webPreferences: { spellcheck: false } })
  if (prefs.max) win.maximize()
  win.on('close', () => { const b = win.getNormalBounds(); prefs = { ...prefs, width: b.width, height: b.height, max: win.isMaximized() }; save() })
  win.on('closed', () => { win = null })
  // Anything that is not Tabiya belongs in the real browser.
  win.webContents.setWindowOpenHandler(({ url: u }) => { if (u.startsWith(url())) return { action: 'allow' }; if (/^https?:/.test(u)) shell.openExternal(u); return { action: 'deny' } })
  win.webContents.on('will-navigate', (e, u) => { if (!u.startsWith(url())) { e.preventDefault(); if (/^https?:/.test(u)) shell.openExternal(u) } })
}

if (!app.requestSingleInstanceLock()) app.quit()
else {
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus() } })
  app.whenReady().then(async () => { menu(); open(); await win.loadFile('splash.html'); await start() })
  app.on('activate', () => { if (!win && server) { open(); win.loadURL(url()) } })
  app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit() })
  app.on('before-quit', e => { if (quitting) return; e.preventDefault(); quitting = true; stop().then(() => app.quit()) })
}
