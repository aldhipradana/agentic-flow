import type { Register } from 'claude-code'

// Starter: shows a toast when a session starts, so you can see the mod loaded.
// Replace it with the mod's real hooks.
export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    $.ui.toast('__MOD_NAME__ loaded')

    return next(e)
  })
}
