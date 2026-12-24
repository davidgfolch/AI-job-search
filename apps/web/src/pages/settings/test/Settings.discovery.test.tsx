import { screen, waitFor, fireEvent, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import Settings from '../Settings';
import { settingsApi } from '../api/SettingsApi';
import { setupSettingsMocks, renderWithClient } from './Settings.mocks';

vi.mock('prismjs/components/prism-json', () => ({}));
vi.mock('prismjs', () => ({ default: { highlight: vi.fn((code) => code), languages: { json: {} } } }));
vi.mock('../api/SettingsApi');
vi.mock('../utils/SettingsUtils');
vi.mock('../../common/components/PageHeader', () => ({ default: ({ title }: { title: string }) => <div>{title}</div> }));
vi.mock('../../common/components/core/MessageContainer', () => ({
    default: ({ message, onDismissMessage }: { message: { text: string; type: 'success' | 'error' } | null; onDismissMessage: () => void }) =>
        message ? <div data-testid="message" onClick={onDismissMessage}>{message.text}</div> : null
}));

const server = (url: string) => ({ url, ip: '10.0.0.1', isLan: true });

const discoveryWithSuggestion = {
    modules: [{
        module: 'aienrich', label: 'aiEnrich', envKey: 'AI_ENRICH_OLLAMA_BASE_URL',
        configured: 'auto', auto: true, candidates: [], resolvedUrl: null, serverIp: null,
        isLan: false, reachable: true, discoveryEnabled: true, lastKnownUrl: null,
        options: ['auto', 'http://a:11434', 'http://b:11434'],
        suggested: 'http://a:11434',
        available: [server('http://a:11434'), server('http://b:11434'), server('http://c:11434')],
    }],
    available: [server('http://a:11434'), server('http://b:11434'), server('http://c:11434')],
    disabledServers: ['http://c:11434'],
};

const mysqlPersisted = {
    envKey: 'COMMONLIB_DB_HOST', configured: '', auto: true, candidates: [],
    resolvedHost: 'db', reachable: true, options: ['auto'], persisted: true, persistedValue: 'db'
};

describe('Settings discovery and server toggles', () => {
    beforeEach(() => {
        setupSettingsMocks();
    });
    afterEach(() => {
        vi.useRealTimers();
    });

    it('persists suggested module and mysql values from discovery', async () => {
        vi.mocked(settingsApi.getOllamaDiscovery).mockResolvedValue(discoveryWithSuggestion);
        vi.mocked(settingsApi.getMysqlDiscovery).mockResolvedValue(mysqlPersisted);
        renderWithClient(<Settings />);

        await waitFor(() => {
            expect(settingsApi.updateEnvSetting).toHaveBeenCalledWith('AI_ENRICH_OLLAMA_BASE_URL', 'http://a:11434');
        });
        expect(screen.getByLabelText('aiEnrich (AI_ENRICH_OLLAMA_BASE_URL)')).toHaveValue('http://a:11434');
        expect(screen.getByText(/· persisted/)).toBeInTheDocument();
    });

    it('toggles a discovered server and clears the message after the timeout', async () => {
        vi.useFakeTimers();
        vi.mocked(settingsApi.getOllamaDiscovery).mockImplementation(async () => {
            const last = vi.mocked(settingsApi.updateEnvSetting).mock.calls
                .filter(([key]) => key === 'COMMONLIB_OLLAMA_DISABLED_SERVERS').at(-1);
            return { ...discoveryWithSuggestion, disabledServers: last ? last[1].split(',') : discoveryWithSuggestion.disabledServers };
        });
        vi.mocked(settingsApi.getMysqlDiscovery).mockResolvedValue(mysqlPersisted);
        renderWithClient(<Settings />);
        await vi.waitFor(() => expect(screen.getByLabelText('Enable http://a:11434')).toBeInTheDocument());

        const checkbox = screen.getByLabelText('Enable http://a:11434') as HTMLInputElement;
        expect(checkbox.checked).toBe(true);
        fireEvent.click(checkbox);
        await vi.waitFor(() => expect(settingsApi.updateEnvSetting).toHaveBeenCalledWith('COMMONLIB_OLLAMA_DISABLED_SERVERS', 'http://c:11434,http://a:11434'));
        await vi.waitFor(() => expect(screen.getByTestId('message')).toHaveTextContent('http://a:11434 disabled'));
        act(() => { vi.advanceTimersByTime(3000); });
        expect(screen.queryByTestId('message')).not.toBeInTheDocument();

        fireEvent.click(checkbox);
        await vi.waitFor(() => expect(settingsApi.updateEnvSetting).toHaveBeenCalledWith('COMMONLIB_OLLAMA_DISABLED_SERVERS', 'http://c:11434'));
        await vi.waitFor(() => expect(screen.getByTestId('message')).toHaveTextContent('http://a:11434 enabled'));
    });

    it('rolls back the server list when update fails', async () => {
        vi.mocked(settingsApi.getOllamaDiscovery).mockResolvedValue(discoveryWithSuggestion);
        vi.mocked(settingsApi.getMysqlDiscovery).mockResolvedValue(mysqlPersisted);
        vi.mocked(settingsApi.updateEnvSetting).mockRejectedValue(new Error('update failed'));
        renderWithClient(<Settings />);
        await waitFor(() => expect(screen.getByLabelText('Enable http://a:11434')).toBeInTheDocument());

        await userEvent.click(screen.getByLabelText('Enable http://a:11434'));
        await waitFor(() => expect(screen.getByTestId('message')).toHaveTextContent('Failed to update http://a:11434'));
        expect(screen.getByLabelText('Enable http://a:11434')).toBeChecked();
    });

    it('reloads discovery when an Ollama URL provider changes', async () => {
        vi.mocked(settingsApi.getOllamaDiscovery).mockResolvedValue(discoveryWithSuggestion);
        vi.mocked(settingsApi.getMysqlDiscovery).mockResolvedValue(mysqlPersisted);
        renderWithClient(<Settings />);
        await waitFor(() => expect(screen.getByLabelText('aiEnrich (AI_ENRICH_OLLAMA_BASE_URL)')).toHaveValue('http://a:11434'));

        const selector = screen.getByLabelText('aiEnrich (AI_ENRICH_OLLAMA_BASE_URL)');
        await userEvent.selectOptions(selector, 'http://b:11434');
        await waitFor(() => expect(screen.getByTestId('message')).toHaveTextContent('AI_ENRICH_OLLAMA_BASE_URL switched to http://b:11434'));
        expect(settingsApi.getOllamaDiscovery).toHaveBeenCalledTimes(2);
    });
});
