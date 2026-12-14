import { renderHook, act, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { useJobShortcuts } from '../useJobShortcuts';
import { WEB_UI_SHORTCUTS_STORAGE_KEY } from '../../shortcutsConfig';

const mockUseEnvSettings = vi.fn();
vi.mock('../../../common/hooks/useEnvSettings', () => ({
    useEnvSettings: (...args: unknown[]) => mockUseEnvSettings(...args),
}));

const onAction = vi.fn();
const onPinnedConfigShortcut = vi.fn();

const render = () => renderHook(() => useJobShortcuts({ onAction, onPinnedConfigShortcut }));

describe('useJobShortcuts', () => {
    beforeEach(() => {
        localStorage.clear();
        onAction.mockClear();
        onPinnedConfigShortcut.mockClear();
        mockUseEnvSettings.mockReturnValue({ data: undefined });
    });

    it('fires action for matching alt combo', () => {
        render();
        fireEvent.keyDown(window, { key: 'i', altKey: true });
        expect(onAction).toHaveBeenCalledWith('ignore');
    });

    it('fires the edit action on alt+e', () => {
        render();
        fireEvent.keyDown(window, { key: 'e', altKey: true });
        expect(onAction).toHaveBeenCalledWith('edit');
    });

    it('uses env-defined ctrl combos', () => {
        mockUseEnvSettings.mockReturnValue({ data: { WEB_UI_SHORTCUTS_IGNORE: 'ctrl+i' } });
        render();
        fireEvent.keyDown(window, { key: 'i', ctrlKey: true });
        expect(onAction).toHaveBeenCalledWith('ignore');
        fireEvent.keyDown(window, { key: 'i', altKey: true });
        expect(onAction).toHaveBeenCalledTimes(1);
    });

    it('does not fire when disabled', () => {
        const { result } = render();
        act(() => result.current.toggleEnabled());
        fireEvent.keyDown(window, { key: 'i', altKey: true });
        expect(onAction).not.toHaveBeenCalled();
    });

    it('ignores editable targets', () => {
        render();
        const input = document.createElement('input');
        document.body.appendChild(input);
        try {
            fireEvent.keyDown(input, { key: 'i', altKey: true });
            expect(onAction).not.toHaveBeenCalled();
        } finally {
            document.body.removeChild(input);
        }
    });

    it('fires action when focus is on a checkbox input', () => {
        render();
        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        document.body.appendChild(checkbox);
        try {
            fireEvent.keyDown(checkbox, { key: 'i', altKey: true });
            expect(onAction).toHaveBeenCalledWith('ignore');
        } finally {
            document.body.removeChild(checkbox);
        }
    });

    it('ignores keys when a modal is open', () => {
        render();
        const overlay = document.createElement('div');
        overlay.className = 'modal-overlay';
        document.body.appendChild(overlay);
        try {
            fireEvent.keyDown(window, { key: 'i', altKey: true });
            expect(onAction).not.toHaveBeenCalled();
        } finally {
            document.body.removeChild(overlay);
        }
    });

    it('does not fire for non-matching keys', () => {
        render();
        fireEvent.keyDown(window, { key: 'x', altKey: true });
        fireEvent.keyDown(window, { key: 'i' });
        expect(onAction).not.toHaveBeenCalled();
    });

    it('persists the toggle in localStorage', () => {
        const { result } = render();
        act(() => result.current.toggleEnabled());
        expect(localStorage.getItem(WEB_UI_SHORTCUTS_STORAGE_KEY)).toBe('false');
        act(() => result.current.toggleEnabled());
        expect(localStorage.getItem(WEB_UI_SHORTCUTS_STORAGE_KEY)).toBe('true');
    });

    it('initializes disabled from localStorage', () => {
        localStorage.setItem(WEB_UI_SHORTCUTS_STORAGE_KEY, 'false');
        const { result } = render();
        expect(result.current.enabled).toBe(false);
        fireEvent.keyDown(window, { key: 'i', altKey: true });
        expect(onAction).not.toHaveBeenCalled();
    });

    it('fires pinned config shortcut for alt+digit by position', () => {
        render();
        fireEvent.keyDown(window, { key: '3', altKey: true });
        expect(onPinnedConfigShortcut).toHaveBeenCalledWith(3);
    });

    it('maps alt+0 to the tenth pinned config', () => {
        render();
        fireEvent.keyDown(window, { key: '0', altKey: true });
        expect(onPinnedConfigShortcut).toHaveBeenCalledWith(10);
    });

    it('does not fire pinned config shortcut without alt', () => {
        render();
        fireEvent.keyDown(window, { key: '2' });
        expect(onPinnedConfigShortcut).not.toHaveBeenCalled();
    });

    it('does not fire pinned config shortcut for non-digit keys', () => {
        render();
        fireEvent.keyDown(window, { key: 'a', altKey: true });
        expect(onPinnedConfigShortcut).not.toHaveBeenCalled();
    });

    it('does not fire pinned config shortcut with ctrl', () => {
        render();
        fireEvent.keyDown(window, { key: '1', altKey: true, ctrlKey: true });
        expect(onPinnedConfigShortcut).not.toHaveBeenCalled();
    });

    it('does not fire when disabled', () => {
        const { result } = render();
        act(() => result.current.toggleEnabled());
        fireEvent.keyDown(window, { key: '1', altKey: true });
        expect(onPinnedConfigShortcut).not.toHaveBeenCalled();
    });

    it('respects env WEB_UI_SHORTCUTS_ENABLED default when nothing stored', () => {
        mockUseEnvSettings.mockReturnValue({ data: { WEB_UI_SHORTCUTS_ENABLED: 'false' } });
        const { result } = render();
        expect(result.current.enabled).toBe(false);
        fireEvent.keyDown(window, { key: 'i', altKey: true });
        expect(onAction).not.toHaveBeenCalled();
    });

    it('returns resolved shortcuts from env settings', () => {
        mockUseEnvSettings.mockReturnValue({ data: { WEB_UI_SHORTCUTS_APPLY: 'ctrl+a' } });
        const { result } = render();
        expect(result.current.shortcuts.apply).toEqual({ ctrl: true, alt: false, key: 'a', display: 'Ctrl+A' });
        expect(result.current.shortcuts.ignore.display).toBe('Alt+I');
    });

});
