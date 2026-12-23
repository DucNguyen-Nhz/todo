// Both ⌘ and Ctrl work everywhere; only the label differs.
const isApple = /Mac|iPhone|iPad/.test(globalThis.navigator?.platform ?? '')

/** `⌘K` on Apple devices, `Ctrl+K` elsewhere. */
export const shortcut = (key: string) => (isApple ? `⌘${key}` : `Ctrl+${key}`)
