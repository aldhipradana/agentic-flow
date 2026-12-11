import type { Register } from 'claude-code'

// Starter: adds the /__MOD_NAME__ slash command and answers it with text.
export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: '__MOD_NAME__',
      description: __MOD_DESCRIPTION_JSON__,
    })

    return next(e)
  })

  on('command.run', { command: '__MOD_NAME__' }, async (_$, e) => ({
    text: e.args
      ? `__MOD_NAME__ received: ${e.args}`
      : '__MOD_NAME__ is ready. Type arguments after the command.',
  }))
}
