import type { OllamaModuleUsage, ServiceStatus } from '../api/DashboardApi';
import './ServiceCard.css';

const STATUS_LABELS: Record<string, string> = {
    running: 'Running',
    stopped: 'Stopped',
    error: 'Error',
};

interface Props {
    service: ServiceStatus;
    ollama?: OllamaModuleUsage;
}

function formatTime(value: string | null): string {
    return value ? new Date(value).toLocaleString() : '-';
}

export default function ServiceCard({ service, ollama }: Props) {
    const { displayName, status, lastActivity, usesOllama, deployment, metrics } = service;
    return (
        <div className={`service-card service-card--${status}`}>
            <div className="service-card-header">
                <span className={`status-dot status-dot--${status}`} />
                <h3 className="service-card-name">{displayName}</h3>
                <span className="service-card-status">{STATUS_LABELS[status]}</span>
            </div>
            <div className="service-card-body">
                <div className="service-card-metrics">
                    <div className="metric">
                        <span className="metric-value">{metrics.pendingJobs}</span>
                        <span className="metric-label">Pending</span>
                    </div>
                    <div className="metric">
                        <span className="metric-value">{metrics.succeeded}</span>
                        <span className="metric-label">Succeeded</span>
                    </div>
                    <div className="metric metric--error">
                        <span className="metric-value">{metrics.failed}</span>
                        <span className="metric-label">Failed</span>
                    </div>
                </div>
                {usesOllama && (
                    <div className="service-card-tag">Ollama</div>
                )}
                <div className="service-card-tag service-card-tag--deployment">
                    {deployment === 'docker' ? 'Docker' : 'Host'}
                </div>
                {ollama && (
                    <div className="service-card-ollama">
                        <div className="service-card-ollama-row">
                            <span className="service-card-ollama-label">Using</span>
                            <span className="service-card-ollama-value">
                                {ollama.activeServers.length > 0 ? ollama.activeServers.join(', ') : (ollama.lastServer || ollama.configuredUrl || 'Idle')}
                            </span>
                        </div>
                        {ollama.configuredUrl && (
                            <div className="service-card-ollama-row">
                                <span className="service-card-ollama-label">Configured</span>
                                <span className="service-card-ollama-value">{ollama.configuredUrl}</span>
                            </div>
                        )}
                        {ollama.servers.length > 0 ? ollama.servers.map(server => (
                            <div key={server.url} className="service-card-ollama-usage">
                                <span className="service-card-ollama-value">{server.url}</span>
                                <span className="service-card-ollama-label">
                                    {server.active ? 'active · ' : ''}{server.requests} req · {formatTime(server.lastUsedAt)}
                                </span>
                            </div>
                        )) : (
                            <span className="service-card-ollama-label">No recent requests</span>
                        )}
                    </div>
                )}
                {lastActivity && (
                    <div className="service-card-last-activity">
                        Last: {new Date(lastActivity).toLocaleString()}
                    </div>
                )}
                {metrics.lastError && (
                    <div className="service-card-last-error" title={metrics.lastError}>
                        Last error: {metrics.lastError.substring(0, 60)}
                        {metrics.lastError.length > 60 ? '...' : ''}
                    </div>
                )}
            </div>
        </div>
    );
}
