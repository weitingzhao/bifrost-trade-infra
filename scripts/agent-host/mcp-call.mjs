// mcp-call.mjs — run a list of platform MCP tool calls as one thread, for scripts (Station, 11-station/I22).
// stdin: JSON [{"tool": "...", "args": {...}}, ...]; stdout: JSON [{"tool", "text"} | {"tool", "error"}, ...].
// Starts the platform MCP server from the workspace's bifrost-platform checkout; the server resolves its own
// token the way it does for any session, and this script never reads one. The thread is the session the
// caller sets (CODEX_THREAD_ID or CLAUDE_CODE_HOST_SESSION_ID).
import path from 'node:path'
import os from 'node:os'

const ws = process.env.BIFROST_WORKSPACE || path.join(os.homedir(), 'Desktop', 'stocks')
const mcp = path.join(ws, 'bifrost-platform', 'mcp', 'platform')
const sdk = (p) => path.join(mcp, 'node_modules', '@modelcontextprotocol', 'sdk', 'dist', 'esm', p)
const { Client } = await import(sdk('client/index.js'))
const { StdioClientTransport } = await import(sdk('client/stdio.js'))

let input = ''
for await (const chunk of process.stdin) input += chunk
const calls = JSON.parse(input || '[]')
const transport = new StdioClientTransport({
  command: 'npx',
  args: ['tsx', path.join(mcp, 'src', 'index.ts')],
  cwd: mcp,
  env: { ...process.env, BIFROST_WORKSPACE: ws, PLATFORM_API_URL: process.env.PLATFORM_API_URL || 'http://192.168.10.100:30876', MCP_LAW_BRIEF: 'off' },
  stderr: 'ignore',
})
const client = new Client({ name: 'station-script', version: '1' })
await client.connect(transport)
const out = []
for (const c of calls) {
  try {
    const r = await client.callTool({ name: c.tool, arguments: c.args || {} })
    out.push({ tool: c.tool, text: (r.content || []).filter((x) => x.type === 'text').map((x) => x.text).join('\n') })
  } catch (e) {
    out.push({ tool: c.tool, error: String(e && e.message ? e.message : e) })
  }
}
await client.close()
process.stdout.write(JSON.stringify(out) + '\n')
