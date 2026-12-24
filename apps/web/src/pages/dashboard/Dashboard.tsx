import PageHeader from '../common/components/PageHeader';
import { useDashboard, REFRESH_INTERVAL_MS } from './hooks/useDashboard';
import ServiceCard from './components/ServiceCard';
import InfrastructurePanel from './components/InfrastructurePanel';
import RecentErrors from './components/RecentErrors';
import './Dashboard.css';

export default function Dashboard() {
    const { data, isLoading, isError } = useDashboard();

    if (isLoading) return <div className="dashboard-loading">Loading dashboard...</div>;
    if (isError || !data) return <div className="dashboard-error">Failed to load dashboard data</div>;

    const runningCount = data.services.filter(s => s.status === 'running').length;
    const totalCount = data.services.length;
    const refreshedAt = data.timestamp ? new Date(data.timestamp).toLocaleString() : '-';
    const ollamaModules = new Map((data.ollama?.modules ?? []).map(module => [module.name, module]));

    return (
        <>
            <PageHeader title="Dashboard" />
            <main className="dashboard-main">
                <div className="dashboard-last-updated">
                    <span className="last-updated-label">Last updated:</span>
                    <span className="last-updated-value">{refreshedAt}</span>
                    <span className="last-updated-refresh">Autorefresh every {REFRESH_INTERVAL_MS / 1000}s</span>
                </div>
                <div className="dashboard-summary">
                    <div className="summary-item">
                        <span className="summary-value">{runningCount}/{totalCount}</span>
                        <span className="summary-label">Services Running</span>
                    </div>
                    <div className="summary-item">
                        <span className="summary-value">
                            {data.services.reduce((acc, s) => acc + s.metrics.pendingJobs, 0)}
                        </span>
                        <span className="summary-label">Total Pending</span>
                    </div>
                    <div className="summary-item">
                        <span className="summary-value">{data.deployment === 'docker' ? 'Docker' : 'Host'}</span>
                        <span className="summary-label">Deployment</span>
                    </div>
                </div>

                <div className="dashboard-top-row">
                    <div className="service-pill service-pill--ai-backend">
                        <span className="status-dot status-dot--running" />
                        <span className="service-pill-label">LLM Backend</span>
                        <span className="service-pill-value">{data.llmBackend}</span>
                    </div>
                </div>

                <InfrastructurePanel entries={(data.infrastructure ?? []).filter(entry => entry.kind !== 'ollama')} />

                <div className="dashboard-services-grid">
                    {data.services.map(service => (
                        <ServiceCard key={service.name} service={service} ollama={ollamaModules.get(service.name)} />
                    ))}
                </div>

                <RecentErrors services={data.services} />
            </main>
        </>
    );
}
