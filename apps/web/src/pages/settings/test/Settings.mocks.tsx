import { vi } from 'vitest';
import { render } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import React from 'react';
import { settingsApi } from '../api/SettingsApi';
import { groupSettingsByKey, getSubgroupTitle } from '../utils/SettingsUtils';
import { mockGroupedSettings, mockEnvSettings, mockScrapperState } from './Settings.fixtures';

export const createTestQueryClient = () => new QueryClient({
    defaultOptions: {
        queries: { retry: false },
    },
});

export const setupSettingsMocks = () => {
    vi.clearAllMocks();
    vi.mocked(groupSettingsByKey).mockReturnValue(mockGroupedSettings);
    vi.mocked(getSubgroupTitle).mockImplementation((key) => {
        if (key.startsWith('PREFIX_')) return 'PREFIX_SUBGROUP';
        return key;
    });
    vi.mocked(settingsApi.getEnvSettings).mockResolvedValue(mockEnvSettings);
    vi.mocked(settingsApi.getProviderModels).mockImplementation(async (provider) => ({ provider, models: [], source: 'fallback', cached: false, fetched_at: null }));
    vi.mocked(settingsApi.getScrapperState).mockResolvedValue(mockScrapperState);
    vi.mocked(settingsApi.getOllamaDiscovery).mockResolvedValue({
        modules: [
            { module: 'aienrich', label: 'aiEnrich', envKey: 'AI_ENRICH_OLLAMA_BASE_URL', configured: '', auto: true, candidates: ['http://host.docker.internal:11434'], resolvedUrl: 'http://host.docker.internal:11434', serverIp: null, isLan: false, reachable: true, discoveryEnabled: true, lastKnownUrl: 'http://host.docker.internal:11434', options: ['auto', 'http://host.docker.internal:11434', 'http://localhost:11434'], resolvedModel: 'ollama/qwen2.5:3b' },
            { module: 'aienrichskill', label: 'aiEnrichSkill', envKey: 'AI_ENRICHSKILL_OLLAMA_BASE_URL', configured: '', auto: true, candidates: ['http://host.docker.internal:11434'], resolvedUrl: 'http://host.docker.internal:11434', serverIp: null, isLan: false, reachable: true, discoveryEnabled: true, lastKnownUrl: 'http://host.docker.internal:11434', options: ['auto', 'http://host.docker.internal:11434', 'http://localhost:11434'], resolvedModel: 'ollama/qwen2.5:3b' },
        ]
    });
    vi.mocked(settingsApi.getMysqlDiscovery).mockResolvedValue({ envKey: 'COMMONLIB_DB_HOST', configured: '', auto: true, candidates: [], resolvedHost: null, reachable: false, options: ['auto'], persisted: false, persistedValue: null });
    vi.mocked(settingsApi.updateEnvSetting).mockImplementation(async (key, value) => ({ [key]: value }));
    vi.mocked(settingsApi.updateEnvSettingsBulk).mockImplementation(async (settings) => settings);
    vi.mocked(settingsApi.updateScrapperState).mockImplementation(async (state) => state);
};

export const renderWithClient = (ui: React.ReactElement) => {
    const testQueryClient = createTestQueryClient();
    return render(
        <QueryClientProvider client={testQueryClient}>
            {ui}
        </QueryClientProvider>
    );
};
