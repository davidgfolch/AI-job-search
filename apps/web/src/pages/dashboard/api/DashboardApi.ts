import apiClient from '../../common/api/ApiClient';

export interface ServiceError {
    timestamp: string;
    event: string;
    level: string;
    message: string;
}

export interface OllamaError {
    timestamp: string;
    event: string;
    module: string;
    message: string;
}

export interface ServiceMetrics {
    pendingJobs: number;
    processed: number;
    succeeded: number;
    failed: number;
    lastError: string | null;
    lastErrorAt: string | null;
}

export interface ServiceStatus {
    name: string;
    displayName: string;
    status: 'running' | 'stopped' | 'error';
    lastActivity: string | null;
    usesOllama: boolean;
    deployment: 'docker' | 'host';
    metrics: ServiceMetrics;
    recentErrors: ServiceError[];
}

export interface ServiceHealth {
    reachable: boolean;
    url: string;
}

export interface OllamaModuleServerUsage {
    url: string;
    requests: number;
    active: boolean;
    lastUsedAt: string | null;
}

export interface OllamaModuleUsage {
    name: string;
    label: string;
    backend: string;
    usesOllama: boolean;
    configuredUrl: string | null;
    activeServers: string[];
    lastServer: string | null;
    lastUsedAt: string | null;
    servers: OllamaModuleServerUsage[];
}

export interface OllamaServerInfo {
    url: string;
    ip: string | null;
    isLan: boolean;
    reachable: boolean;
    disabled: boolean;
    busy: boolean;
    activeModules: string[];
    usedBy: string[];
    lastUsedAt: string | null;
}

export interface OllamaStatus {
    reachable: boolean;
    serverUrl: string | null;
    serverIp: string | null;
    isLan: boolean;
    recentErrors: OllamaError[];
    servers?: OllamaServerInfo[];
    modules?: OllamaModuleUsage[];
}

export interface InfrastructureService {
    name: string;
    displayName: string;
    kind: 'ollama' | 'http' | 'database' | 'activity';
    reachable: boolean;
    url: string;
    detail: string | null;
    lastActivity: string | null;
    serverUrl?: string | null;
    serverIp?: string | null;
    isLan?: boolean;
    recentErrors?: OllamaError[];
}

export interface DashboardData {
    services: ServiceStatus[];
    infrastructure: InfrastructureService[];
    ollama?: OllamaStatus;
    llmBackend: string;
    prometheus?: ServiceHealth;
    grafana?: ServiceHealth;
    deployment: 'docker' | 'host';
    timestamp: string;
}

export const dashboardApi = {
    getServicesStatus: async (): Promise<DashboardData> => {
        const response = await apiClient.get<DashboardData>('/dashboard/services');
        return response.data;
    },
};
