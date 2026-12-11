export type Turn = { seconds: number; tools: number }

declare module 'claude-code' {
  interface PluginState {
    '__MOD_NAME__': { last: Turn | null; isHidden: boolean }
  }
}
