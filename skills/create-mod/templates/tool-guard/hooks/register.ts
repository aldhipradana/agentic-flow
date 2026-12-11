import type { Register } from 'claude-code'

// Starter: refuses edits to .env files. Change PROTECTED, or add tools to the
// matcher's list, to guard something else.
const PROTECTED = /(^|[\\/])\.env(\.|$)/

export const register: Register = on => {
  on('tool.call', { tool: ['Edit', 'Write'] }, ($, e, next) =>
    PROTECTED.test(e.file_path)
      ? { deny: `${$.plugin.name}: ${e.file_path} is protected.` }
      : next(e),
  ).catch(($, e, next) =>
    next.called ? next(e) : { deny: `${$.plugin.name}: its guard failed.` },
  )
}
