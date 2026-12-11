export type Item = { id: string; label: string; isDone: boolean }

declare module 'claude-code' {
  interface PluginState {
    '__MOD_NAME__': { items: Shaped<Item[]> }
  }
}
