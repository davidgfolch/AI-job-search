import apiClient from '../../common/api/ApiClient';

export interface SettingsEnvUpdateDto {
    key: string;
    value: string;
}

/** Free-form scraper state persisted by the backend; the payload is not schema constrained. */
export type ScrapperState = Record<string, unknown>;

export interface ScrapperStateUpdateDto {
    state: ScrapperState;
}

export type ProviderModel = { id: string; label: string; free: boolean };
export type ProviderModels = { provider: string; models: ProviderModel[]; source: string; cached: boolean; fetched_at: number | null };
export type OllamaServer = { url: string; ip: string; isLan: boolean; disabled?: boolean };
export type OllamaDiscoveryModule = { module: string; label: string; envKey: string; configured: string; auto: boolean; candidates: string[]; resolvedUrl: string | null; serverIp: string | null; isLan: boolean; reachable: boolean; discoveryEnabled: boolean; lastKnownUrl: string | null; options: string[]; resolvedModel?: string; suggested?: string; available?: OllamaServer[] };
export type MysqlDiscovery = { envKey: string; configured: string; auto: boolean; candidates: string[]; resolvedHost: string | null; reachable: boolean; options: string[]; persisted: boolean; persistedValue: string | null };

export const settingsApi = {
    getEnvSettings: async (): Promise<Record<string, string>> => {
        const response = await apiClient.get<Record<string, string>>('/settings/env');
        return response.data;
    },

    updateEnvSetting: async (key: string, value: string): Promise<Record<string, string>> => {
        const response = await apiClient.post<Record<string, string>>('/settings/env', { key, value });
        return response.data;
    },

    updateEnvSettingsBulk: async (updates: Record<string, string>): Promise<Record<string, string>> => {
        const response = await apiClient.post<Record<string, string>>('/settings/env-bulk', { updates });
        return response.data;
    },

    getProviderModels: async (provider: string, refresh = false): Promise<ProviderModels> => {
        const response = await apiClient.get<ProviderModels>('/settings/provider-models', { params: { provider, ...(refresh && { refresh: true }) } });
        return response.data;
    },

    getOllamaDiscovery: async (): Promise<{ modules: OllamaDiscoveryModule[]; available?: OllamaServer[]; disabledServers?: string[] }> => {
        const response = await apiClient.get<{ modules: OllamaDiscoveryModule[]; available?: OllamaServer[]; disabledServers?: string[] }>('/settings/ollama-discovery');
        return response.data;
    },

    getMysqlDiscovery: async (): Promise<MysqlDiscovery> => {
        const response = await apiClient.get<MysqlDiscovery>('/settings/mysql-discovery');
        return response.data;
    },

    getScrapperState: async (): Promise<ScrapperState> => {
        const response = await apiClient.get<ScrapperState>('/settings/scrapper-state');
        return response.data;
    },

    updateScrapperState: async (state: ScrapperState): Promise<ScrapperState> => {
        const response = await apiClient.post<ScrapperState>('/settings/scrapper-state', { state });
        return response.data;
    }
};
