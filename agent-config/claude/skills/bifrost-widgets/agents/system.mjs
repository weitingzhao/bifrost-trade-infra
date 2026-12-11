import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
const SERVES_MS = 6e4, KEPT_MS = 864e5, WAIT_MS = 900;
function systemAt({ address, id, name, list, calls }, { now = Date.now, fresh = false, wait = WAIT_MS } = {}) {
  const dir = process.env.WIDGETS_KEPT ?? join(homedir(), ".widgets"), file = join(dir, `${id}-told.json`), at = `${address}/own/told${`?calls=${calls}`}`;
  const kept = () => {
    try {
      const k = JSON.parse(readFileSync(file, "utf8"));
      return k.address === at && Array.isArray(k.told) ? k : null;
    } catch {
      return null;
    }
  };
  const ask = async () => {
    return JSON.parse(execFileSync("sh", ["-c", list], { encoding: "utf8", timeout: wait, maxBuffer: 8 << 20, stdio: ["ignore", "pipe", "ignore"] }));
  };
  const s = {
    id,
    name,
    connect: true,
    /** When the list is of, where it is not of now. */
    stood: null,
    async list() {
      const was = kept();
      if (!fresh && was && now() - was.at < SERVES_MS) return was.told;
      try {
        const is = await ask().catch((e) => {
          throw list ? new Error(`the command that lists it failed${e.status ? ` (${e.status})` : ""}`) : e;
        });
        if (!Array.isArray(is?.told)) throw new Error(`${address} gives no list`);
        const told = is.told.map((w) => String(w.open).startsWith("#") ? { ...w, open: `${address}/${w.open}` } : w);
        mkdirSync(dir, { recursive: true });
        writeFileSync(file, JSON.stringify({ address: at, at: now(), told }));
        s.stood = null;
        return told;
      } catch (e) {
        if (!was || now() - was.at > KEPT_MS) throw e;
        s.stood = was.at;
        return was.told;
      }
    }
  };
  return s;
}
const _asked = Object.assign(systemAt({ "address": "https://ops.bifrost.lan/lobby", "id": "bifrost", "name": "Bifrost", "list": 'node "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/lobby-list.js"', "calls": "platform" }, process.env.WIDGETS_FRESH ? { fresh: true, wait: 8e3 } : {}), { "after": 'python3 "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/widget-hint-report.py"' });
export {
  _asked as default
};
