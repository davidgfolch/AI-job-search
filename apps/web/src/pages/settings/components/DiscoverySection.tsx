import { FormField } from '../../common/components/core/FormField';
import { type MysqlDiscovery, type OllamaDiscoveryModule } from '../api/SettingsApi';

export default function DiscoverySection({ ollama, mysql, onSelect }: { ollama: OllamaDiscoveryModule[]; mysql: MysqlDiscovery | null; onSelect: (key: string, value: string) => Promise<void> }) {
    return (
        <div className="settings-section discovery-section">
            <h2>Service discovery</h2>
            <p className="llm-providers-hint">Selections are saved as-is; the resolved endpoint is shown for reference and is never written back over your choice.</p>
            <div className="llm-providers-flex">
                {ollama.map(m => (
                    <div key={m.envKey} className="llm-provider-group">
                        <FormField id={`discovery-${m.envKey}`} label={<span className="env-key-label">{m.label} ({m.envKey})</span>} className="env-item inline-item">
                            <select id={`discovery-${m.envKey}`} className="env-input compact-input" value={m.configured || 'auto'} onChange={e => void onSelect(m.envKey, e.target.value)}>
                                {m.options.map(o => <option key={o} value={o}>{o}</option>)}
                            </select>
                        </FormField>
                        <small className="llm-fallback-note">resolved: {m.resolvedUrl || 'none'}{m.serverIp ? ` (${m.serverIp}${m.isLan ? ', LAN' : ''})` : ''} · {m.reachable ? 'reachable' : 'unreachable'}</small>
                    </div>
                ))}
                {mysql && (
                    <div className="llm-provider-group">
                        <FormField id="discovery-mysql" label={<span className="env-key-label">MySQL ({mysql.envKey})</span>} className="env-item inline-item">
                            <select id="discovery-mysql" className="env-input compact-input" value={mysql.configured || 'auto'} onChange={e => void onSelect(mysql.envKey, e.target.value)}>
                                {mysql.options.map(o => <option key={o} value={o}>{o}</option>)}
                            </select>
                        </FormField>
                        <small className="llm-fallback-note">resolved: {mysql.resolvedHost || 'none'} · {mysql.reachable ? 'reachable' : 'unreachable'}{mysql.persisted ? ' · persisted' : ''}</small>
                    </div>
                )}
            </div>
        </div>
    );
}
