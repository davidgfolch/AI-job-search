export type ShortcutAction = 'ignore' | 'apply' | 'next' | 'previous' | 'openUrl' | 'edit' | 'listFocus' | 'detailFocus';

export interface ShortcutActionInfo {
    action: ShortcutAction;
    label: string;
    description: string;
}

export interface ShortcutCombo {
    ctrl: boolean;
    alt: boolean;
    key: string;
    display: string;
}

export const SHORTCUT_ACTIONS: ShortcutActionInfo[] = [
    { action: 'ignore', label: 'Ignore job', description: 'Mark selected job as ignored' },
    { action: 'apply', label: 'Apply job', description: 'Open the apply modal for the selected job' },
    { action: 'next', label: 'Next job', description: 'Select the next job in the list' },
    { action: 'previous', label: 'Previous job', description: 'Select the previous job in the list' },
    { action: 'openUrl', label: 'Open job URL', description: 'Open the selected job link in a new tab' },
    { action: 'edit', label: 'Edit job', description: 'Open the edit view for the selected job' },
    { action: 'listFocus', label: 'List scroll focus', description: 'Show the list view and focus it to scroll with arrow keys' },
    { action: 'detailFocus', label: 'Job detail scroll focus', description: 'Focus the job detail to scroll with arrow keys' },
];

export const DEFAULT_SHORTCUTS: Record<ShortcutAction, string> = {
    ignore: 'alt+i',
    apply: 'alt+a',
    next: 'alt+n',
    previous: 'alt+p',
    openUrl: 'alt+o',
    edit: 'alt+e',
    listFocus: 'alt+l',
    detailFocus: 'alt+j',
};

export const SHORTCUT_ENV_KEYS: Record<ShortcutAction, string> = {
    ignore: 'WEB_UI_SHORTCUTS_IGNORE',
    apply: 'WEB_UI_SHORTCUTS_APPLY',
    next: 'WEB_UI_SHORTCUTS_NEXT',
    previous: 'WEB_UI_SHORTCUTS_PREVIOUS',
    openUrl: 'WEB_UI_SHORTCUTS_OPEN_URL',
    edit: 'WEB_UI_SHORTCUTS_EDIT',
    listFocus: 'WEB_UI_SHORTCUTS_LIST_FOCUS',
    detailFocus: 'WEB_UI_SHORTCUTS_DETAIL_FOCUS',
};

export const WEB_UI_SHORTCUTS_ENABLED_KEY = 'WEB_UI_SHORTCUTS_ENABLED';
export const WEB_UI_SHORTCUTS_STORAGE_KEY = 'ui_shortcuts_enabled';

const PINNED_SHORTCUT_TENTH_KEY = '0';

export const pinnedShortcutDisplay = (position: number): string => `Alt+${position === 10 ? PINNED_SHORTCUT_TENTH_KEY : position}`;

export function pinnedShortcutPosition(key: string): number | null {
    if (key === PINNED_SHORTCUT_TENTH_KEY) return 10;
    return /^[1-9]$/.test(key) ? Number(key) : null;
}

export function parseShortcut(value: string | undefined): ShortcutCombo | null {
    if (!value) return null;
    const parts = value.trim().toLowerCase().split('+');
    if (parts.length !== 2) return null;
    const [modifier, key] = parts;
    if (modifier !== 'ctrl' && modifier !== 'alt') return null;
    if (key.length !== 1) return null;
    const ctrl = modifier === 'ctrl';
    return { ctrl, alt: !ctrl, key, display: `${modifier.charAt(0).toUpperCase()}${modifier.slice(1)}+${key.toUpperCase()}` };
}

export const titleWithShortcut = (description: string, combo: ShortcutCombo): string => `${description} — ${combo.display}`;

export function resolveShortcuts(envSettings: Record<string, string> | undefined): Record<ShortcutAction, ShortcutCombo> {
    const result = {} as Record<ShortcutAction, ShortcutCombo>;
    for (const info of SHORTCUT_ACTIONS) {
        const envKey = SHORTCUT_ENV_KEYS[info.action];
        const parsed = parseShortcut(envSettings?.[envKey]) ?? parseShortcut(DEFAULT_SHORTCUTS[info.action]);
        result[info.action] = parsed as ShortcutCombo;
    }
    return result;
}
