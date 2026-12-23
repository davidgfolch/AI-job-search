import { FormField } from '../../common/components/core/FormField';
import { type MysqlDiscovery, type OllamaDiscoveryModule } from '../api/SettingsApi';

const optionLabel = (m: OllamaDiscoveryModule, o: string) => {
    if (o === 'auto') return `Auto (suggested: ${m.suggested || 'none'})`;
    if (o === 'lan-auto') return 'LAN (auto, exclude current host)';
    const server = (m.available || []).find(s => s.url === o);
    if (server) return `${o} (${server.isLan ? 'LAN' : 'local'})`;
    return o;
};

export default function DiscoverySection({ ollama, mysql, onSelect }: { ollama: OllamaDiscoveryModule[]; mysql: MysqlDiscovery | null; onSelect: (key: string, value: string) => Promise<void> }) {
    return (
        <div className="settings-section discovery-section">
            <h2>Service discovery</h2>
            <p className="llm-providers-hint">Auto picks an available Ollama (LAN first). When several are found, modules are assigned different servers by default; you can override per module. Selections are saved as-is.</p>
            <div className="llm-providers-flex">
                {ollama.map(m => (
                    <div key={m.envKey} className="llm-provider-group">
                        <FormField id={`discovery-${m.envKey}`} label={<span className="env-key-label">{m.label} ({m.envKey})</span>} className="env-item inline-item">
                            <select id={`discovery-${m.envKey}`} className="env-input compact-input" value={m.configured || 'auto'} onChange={e => void onSelect(m.envKey, e.target.value)}>
                                {m.options.map(o => <option key={o} value={o}>{optionLabel(m, o)}</option>)}
                            </select>
                        </FormField>
                        <small className="llm-fallback-note">resolved: {m.resolvedUrl || 'none'}{m.serverIp ? ` (${m.serverIp}${m.isLan ? ', LAN' : ''})` : ''} · {m.reachable ? 'reachable' : 'unreachable'} · available: {(m.available || []).length}</small>
                    </div>
                ))}
                {mysql && (
                    <div className="llm-provider-group">
                        <FormField id="discovery-mysql" label={<span className="env-key-label">MySQL ({mysql.envKey})</span>} className="env-item inline-item">
                            <select id="discovery-mysql" className="env-input compact-input" value={mysql.configured || 'auto'} onChange={e => void onSelect(mysql.envKey, e.target.value)}>
                                {mysql.options.map(o => <option key={o} value={o}>{o === 'lan-auto' ? 'LAN (auto, exclude current host)' : o}</option>)}
                            </select>
                        </FormField>
                        <small className="llm-fallback-note">resolved: {mysql.resolvedHost || 'none'} · {mysql.reachable ? 'reachable' : 'unreachable'}{mysql.persisted ? ' · persisted' : ''}</small>
                    </div>
                )}
            </div>
        </div>
    );
}
