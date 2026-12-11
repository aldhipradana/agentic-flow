import type { Register } from 'claude-code'

// Starter: keeps a status line entry with this session's tool-call count and
// the last tool used. Module variables restart at each reload.
export const register: Register = on => {
  let calls = 0

  on('tool.call', async ($, e, next) => {
    calls += 1
    const ran = await next(e)
    $.ui.status(`__MOD_NAME__: ${calls} tool calls, last ${e.tool}`)

    return ran
  })
}
