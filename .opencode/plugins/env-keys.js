// env-keys OpenCode plugin
// Keeps .env keys grouped by their owning module.
//
// Every key in a .env* file must start with its owning module prefix or
// COMMONLIB_ when several modules share it. Platform contracts that cannot be
// renamed are allowlisted. The same rule is checked by
// apps/commonlib/commonlib/test/architecture/architecture_env_keys.py and
// mirrored by .claude/hooks/env-keys.py; the canonical policy lives in
// .claude/rules/env-key-prefixes.md.
const PREFIXES = [
  "COMMONLIB_", "BACKEND_", "SCRAPPER_", "AI_ENRICH_", "AI_ENRICHSKILL_",
  "AI_CVMATCHER_", "AI_FORM_", "CRON_", "WEB_", "OLLAMA_", "PROMETHEUS_",
  "GRAFANA_", "GF_", "HEALTHCHECK_", "VITE_",
];
const PLATFORM_KEYS = new Set([
  "TZ", "HF_HOME", "PYTHONUNBUFFERED", "CI", "VITEST", "NODE_ENV",
  "MYSQL_DATABASE", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD",
  "MONGO_INITDB_ROOT_USERNAME", "MONGO_INITDB_ROOT_PASSWORD", "MONGO_INITDB_DATABASE",
]);
const ENV_FILE_KEY = /^\s*#?\s*([A-Za-z_][A-Za-z0-9_]*)\s*=/;
const EDIT_TOOLS = new Set(["edit", "write", "patch", "multiedit"]);

const isEnvFile = (path) => path.split(/[\\/]/).pop().startsWith(".env");
const isAllowed = (key) => PLATFORM_KEYS.has(key) || PREFIXES.some((prefix) => key.startsWith(prefix));

function badKeys(text) {
  const keys = [];
  for (const line of text.split(/\r?\n/)) {
    const match = line.match(ENV_FILE_KEY);
    if (match && !isAllowed(match[1])) keys.push(match[1]);
  }
  return keys;
}

function editedTexts(args) {
  const texts = [args.content, args.newString, args.new_string];
  for (const edit of args.edits || []) {
    if (edit && typeof edit === "object") texts.push(edit.newString, edit.new_string);
  }
  return texts.filter((text) => typeof text === "string");
}

function findViolation(args) {
  const target = args.path || args.filePath || args.file;
  if (typeof target !== "string" || !isEnvFile(target)) return null;
  const keys = [...new Set(editedTexts(args).flatMap(badKeys))].sort();
  if (!keys.length) return null;
  return { target, keys };
}

export default {
  id: "env-keys",
  async setup(ctx) {
    await ctx.tool.hook("execute.before", async (event) => {
      if (!event || !event.tool || !EDIT_TOOLS.has(event.tool)) return;
      const violation = findViolation(event.input || {});
      if (!violation) return;
      throw new Error(
        "BLOCKED by .claude/rules/env-key-prefixes.md: unprefixed environment key(s): " +
          `${violation.keys.join(", ")}.\n` +
          "Name every key after its owning module (BACKEND_, SCRAPPER_, AI_ENRICH_, " +
          "AI_ENRICHSKILL_, AI_CVMATCHER_, AI_FORM_, CRON_, WEB_) or COMMONLIB_ when " +
          "several modules share it. Platform contracts are listed in the rule.\n" +
          `Offending file: ${violation.target}`,
      );
    });
  },
};
