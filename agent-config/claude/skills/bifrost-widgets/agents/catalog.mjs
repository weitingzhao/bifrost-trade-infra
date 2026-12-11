#!/usr/bin/env node
const isOf = (w, place) => {
  const bare = (t) => t.replace(/[.。]$/, "");
  return w.shown ? `\`${w.id}\` ${w.shown.name}${place}: ${bare(w.shown.means)}. ${w.shown.by} says: "${w.name}: ${bare(w.answers)}"` : `\`${w.id}\` ${w.name}${place}: ${bare(w.answers)}.`;
};
const lineOf = (w) => (w.heard ? `${[w.domain, w.class].filter(Boolean).join(", ")}, a page of widgets: ${w.answers} Numbers: ${w.read}. Page: ${w.open}` : `${isOf(w, ` (${[w.domain, w.class].filter(Boolean).join(", ")})`)} Asked as: ${w.ask.join(" / ")}. Numbers: ${w.read}. Page: ${w.open}`).replace(/\s+/g, " ");
const LINE = 300;
const plainOf = (w) => {
  const at = ` Numbers: ${w.read}. Page: ${w.open}`, is = w.shown ? `\`${w.id}\` (${[w.domain, w.class].filter(Boolean).join(", ")}) shows \`${w.shown.id}\`.` : lineOf(w).replace(/ Numbers: .*$/, "");
  return `${is.length + at.length > LINE ? `${is.slice(0, Math.max(0, LINE - at.length - 1))}…` : is}${at}`;
};
const catalogOf = (all, list = all.filter((w) => !w.heard), line = plainOf) => [...new Set(list.map((w) => w.domain))].map((d) => `## ${d ?? "Every domain"}

${list.filter((w) => w.domain === d).map((w) => `- ${line(w)}`).join("\n")}`).join("\n\n");
process.env.WIDGETS_FRESH = "1";
const { default: system } = await import(process.env.WIDGETS_SYSTEM ?? "./system.mjs");
try {
  const list = await system.list(), more = await system.readings?.() ?? [];
  process.stdout.write(`${[catalogOf(list), ...system.stood ? [`It does not answer now: this is how they stood at ${new Date(system.stood).toISOString()}.`] : [], ...more.length ? [`## What can be asked, shown or not

${more.length > 40 ? `${more.length} readings: find_widgets with a question gives those that tell it.` : more.join("\n")}`] : []].join("\n\n")}
`);
} catch (e) {
  process.stdout.write(`The list of ${system.name}'s widgets was not read: ${e instanceof Error ? e.message : e}
`);
}
