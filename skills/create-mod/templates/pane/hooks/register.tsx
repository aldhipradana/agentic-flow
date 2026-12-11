import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Item } from '../types'

// Starter: a pane listing this session's recent tool calls, reopened with
// /__MOD_NAME__. Change the shape tag when Item's fields change: it declines
// values an earlier version stored, which outlive a reload.
const PANE = '__MOD_NAME__'
const items = atom({ plugin: '__MOD_NAME__', key: 'items' } as const, [], {
  shape: 'items-1',
})

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: '__MOD_NAME__',
      description: __MOD_DESCRIPTION_JSON__,
    })
    void $.ui.open({ id: PANE, title: '__MOD_NAME__' })

    return next(e)
  })

  on('command.run', { command: '__MOD_NAME__' }, async $ => {
    await $.ui.open({ id: PANE, title: '__MOD_NAME__' })

    return { text: '__MOD_NAME__ pane opened.' }
  })

  on('tool.call', async ($, e, next) => {
    const item: Item = { id: e.tool_use_id, label: e.tool, isDone: false }
    await update($, items, list => [...list, item].slice(-200))
    const ran = await next(e)
    await update($, items, list =>
      list.map(one => (one.id === item.id ? { ...one, isDone: true } : one)),
    )

    return ran
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text } = $.ui.resolve(e)
    const list = await read($, items)
    const room = Math.max(1, (e.viewport?.rows ?? 24) - 4)

    return (
      <Box flexDirection="column">
        {list.length === 0 && <Text dimColor>Nothing yet.</Text>}
        {list.slice(-room).map(item => (
          <Text dimColor={item.isDone}>
            {item.isDone ? 'done' : 'runs'} {item.label}
          </Text>
        ))}
      </Box>
    )
  })
}
