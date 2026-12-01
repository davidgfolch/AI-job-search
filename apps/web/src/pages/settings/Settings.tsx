import { useEffect, useState, useRef, useCallback, type ReactNode } from 'react';
import EditorImport from 'react-simple-code-editor';
import Prism from 'prismjs';
import 'prismjs/components/prism-json';
import 'prismjs/themes/prism-tomorrow.css';
import PageHeader from '../common/components/PageHeader';
import { settingsApi, type MysqlDiscovery, type OllamaDiscoveryModule } from './api/SettingsApi';
import { groupSettingsByKey, getSubgroupTitle } from './utils/SettingsUtils';
import MessageContainer from '../common/components/core/MessageContainer';
import { FormField } from '../common/components/core/FormField';
import { useEnvSettings } from '../common/hooks/useEnvSettings';
import { LLM_CONFIG_KEYS } from './llmProviders.ts';
import LlmProviders from './LlmProviders.tsx';
import './Settings.css';

type SetStateAction<T> = React.Dispatch<React.SetStateAction<T>>;
type CodeEditorProps = { value: string; onValueChange: (code: string) => void; highlight: (code: string) => ReactNode; padding: number; className: string };

const Editor = ((EditorImport as unknown as { default?: unknown }).default ?? EditorImport) as React.ComponentType<CodeEditorProps>;

export default function Settings() {
    const { data: envSettingsData, isError: isEnvError, updateSettings } = useEnvSettings();
    const [envSettings, setEnvSettings] = useState<Record<string, string>>({});
    const [scrapperState, setScrapperState] = useState<string>('');
    const [ollamaDiscovery, setOllamaDiscovery] = useState<OllamaDiscoveryModule[]>([]);
    const [mysqlDiscovery, setMysqlDiscovery] = useState<MysqlDiscovery | null>(null);
    const [message, setMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [hasInitialized, setHasInitialized] = useState(false);
    const [dismissedEnvError, setDismissedEnvError] = useState(false);
    const [lastEnvError, setLastEnvError] = useState(isEnvError);
    const loadStartedRef = useRef(false);

    if (lastEnvError !== isEnvError) { setLastEnvError(isEnvError); setDismissedEnvError(false); }
    if (!isEnvError && envSettingsData && !hasInitialized) {
        setHasInitialized(true);
        setEnvSettings(envSettingsData);
    }

    const loadScrapperState = useCallback(async () => setScrapperState(JSON.stringify(await settingsApi.getScrapperState(), null, 2)), []);
    const loadDiscovery = useCallback(async () => {
        const [ollama, mysql] = await Promise.all([settingsApi.getOllamaDiscovery(), settingsApi.getMysqlDiscovery()]);
        setOllamaDiscovery(ollama.modules || []);
        setMysqlDiscovery(mysql);
        const persisted: Record<string, string> = {};
        for (const m of ollama.modules || []) if (m.persisted && m.persistedValue) persisted[m.envKey] = m.persistedValue;
        if (mysql.persisted && mysql.persistedValue) persisted[mysql.envKey] = mysql.persistedValue;
        if (Object.keys(persisted).length) setEnvSettings(prev => ({ ...prev, ...persisted }));
    }, []);

    const loadData = useCallback(async () => {
        try {
            setIsLoading(true);
            await Promise.all([loadScrapperState(), loadDiscovery()]);
        } catch { setMessage({ text: 'Failed to load settings', type: 'error' }); }
        finally { setIsLoading(false); }
    }, [loadDiscovery, loadScrapperState]);

    useEffect(() => {
        if (isEnvError || !envSettingsData || loadStartedRef.current) return;
        loadStartedRef.current = true;
        loadData();
    }, [envSettingsData, isEnvError, loadData]);

    const displayedMessage = isEnvError && !dismissedEnvError ? { text: 'Failed to load settings', type: 'error' as const } : message;
    const showLoading = isEnvError ? false : isLoading;

    const handleScrapperStateRefresh = async () => {
        try { await loadScrapperState(); setMessage({ text: 'Scrapper state refreshed', type: 'success' }); setTimeout(() => setMessage(null), 3000); }
        catch { setMessage({ text: 'Failed to refresh scrapper state', type: 'error' }); }
    };

    const handleProviderChange = async (key: string, value: string) => {
        const previous = envSettings[key];
        setEnvSettings({ ...envSettings, [key]: value });
        try {
            await updateSettings(key, value);
            if (key.includes('OLLAMA_BASE_URL') || key === 'COMMONLIB_DB_HOST') await loadDiscovery();
            setMessage({ text: `${key} switched to ${value}`, type: 'success' });
        }
        catch { setEnvSettings({ ...envSettings, [key]: previous }); setMessage({ text: `Failed to switch ${key}`, type: 'error' }); }
        setTimeout(() => setMessage(null), 3000);
    };

    const handleEnvUpdateAll = async () => {
        try { const updated = await settingsApi.updateEnvSettingsBulk(envSettings); setEnvSettings(updated); setMessage({ text: `Settings saved successfully`, type: 'success' }); setTimeout(() => setMessage(null), 3000); }
        catch { setMessage({ text: `Failed to update settings`, type: 'error' }); }
    };

    const handleScrapperStateSave = async () => {
        try { const parsed = JSON.parse(scrapperState); const updated = await settingsApi.updateScrapperState(parsed); setScrapperState(JSON.stringify(updated, null, 2)); setMessage({ text: 'Scrapper state saved successfully', type: 'success' }); setTimeout(() => setMessage(null), 3000); }
        catch { setMessage({ text: 'Invalid JSON format for scrapper state', type: 'error' }); }
    };

    if (showLoading) return <div className="settings-loading">Loading settings...</div>;

    const rawGroups = groupSettingsByKey(envSettings);
    const groupedSettings = Object.fromEntries(Object.entries(rawGroups).map(([group, keys]) => [group, keys.filter(key => !LLM_CONFIG_KEYS.includes(key))]));
    const sortedGroupNames = Object.keys(groupedSettings).sort((a, b) => {
        const order = ['System & Base', 'UI Frontend', 'Scrapper', 'AI Enrichment', 'Other'];
        const getIdx = (k: string) => (i => i === -1 ? order.length : i)(order.indexOf(k));
        return getIdx(a) - getIdx(b);
    });
    const leftGroups = sortedGroupNames.filter(g => g === 'System & Base' || g === 'UI Frontend' || g === 'Other');
    const middleGroups = sortedGroupNames.filter(g => g === 'Scrapper');
    const rightGroups = sortedGroupNames.filter(g => g === 'AI Enrichment');

    return (
        <>
            <PageHeader title="Settings" />
            <main className="settings-main">
                <MessageContainer message={displayedMessage} error={null} onDismissMessage={() => { setDismissedEnvError(true); setMessage(null); }} />
                <div className="settings-container">
                    <LlmProviders envSettings={envSettings} setEnvSettings={setEnvSettings} onSave={handleProviderChange} />
                    <DiscoverySection ollama={ollamaDiscovery} mysql={mysqlDiscovery} onSelect={handleProviderChange} />
                    <div className="settings-section env-variables-section">
                        <div className="env-section-header"><h2>Environment Variables (.env.local overrides)</h2><button className="env-save-btn" onClick={handleEnvUpdateAll}>Save</button></div>
                        <div className="env-groups-container">
                            <div className="env-groups-column">{leftGroups.map(g => renderGroup(g, groupedSettings, envSettings, setEnvSettings))}{renderScrapperEditor(scrapperState, setScrapperState, handleScrapperStateRefresh, handleScrapperStateSave)}</div>
                            <div className="env-groups-column">{middleGroups.map(g => renderGroup(g, groupedSettings, envSettings, setEnvSettings))}</div>
                            <div className="env-groups-column">{rightGroups.map(g => renderGroup(g, groupedSettings, envSettings, setEnvSettings))}</div>
                        </div>
                        <div className="env-section-footer"><button className="env-save-btn" onClick={handleEnvUpdateAll}>Save</button></div>
                    </div>
                </div>
            </main>
        </>
    );
}

function renderGroup(groupName: string, groupedSettings: Record<string, string[]>, envSettings: Record<string, string>, setEnvSettings: SetStateAction<Record<string, string>>) {
    if (!groupedSettings[groupName]) return null;
    const keys = groupedSettings[groupName];
    const subGroups = keys.reduce((acc, key) => { const sub = getSubgroupTitle(key); (acc[sub] ??= []).push(key); return acc; }, {} as Record<string, string[]>);
    return (
        <div key={groupName} className="env-group">
            <div className="env-group-header"><h3>{groupName}</h3></div>
            <div className="env-items-scrollable">
                {Object.entries(subGroups).sort(([a], [b]) => sortSubGroups(a, b, groupName)).map(([subTitle, subKeys]) => subKeys.length === 1 ? renderInlineItem(subKeys[0], envSettings, setEnvSettings) : renderSubgroup(subTitle, subKeys, envSettings, setEnvSettings))}
            </div>
        </div>
    );
}

function sortSubGroups(a: string, b: string, groupName: string) {
    if (groupName !== 'Scrapper') return a.localeCompare(b);
    const top = ['SCRAPPER_JOBS', 'SCRAPPER_RUN', 'SCRAPPER_USE'];
    const aIdx = top.findIndex(t => a.startsWith(t)), bIdx = top.findIndex(t => b.startsWith(t));
    if (aIdx !== -1 && bIdx !== -1 && aIdx !== bIdx) return aIdx - bIdx;
    if (aIdx !== -1 && bIdx === -1) return -1;
    if (bIdx !== -1 && aIdx === -1) return 1;
    return a.localeCompare(b);
}

function renderInlineItem(key: string, envSettings: Record<string, string>, setEnvSettings: SetStateAction<Record<string, string>>) {
    const isPassword = key.includes('PWD') || key.includes('PASSWORD') || key.includes('EMAIL') || key.includes('API_KEY') || key.endsWith('_TOKEN');
    return (<FormField key={key} id={`env-${key}`} label={<span className="env-key-label">{key}</span>} className="env-item inline-item"><input id={`env-${key}`} name={key} className="env-input compact-input" type={isPassword ? "password" : "text"} value={envSettings[key] || ''} onChange={(e) => setEnvSettings({ ...envSettings, [key]: e.target.value })} /></FormField>);
}

function renderSubgroup(subTitle: string, subKeys: string[], envSettings: Record<string, string>, setEnvSettings: SetStateAction<Record<string, string>>) {
    return (<div key={subTitle} className="env-subgroup">
        <h4 className="env-subgroup-title">{subTitle}</h4>
        <div className="env-items">{subKeys.map(key => renderInlineItem(key, envSettings, setEnvSettings))}
        </div>
    </div>);
}

function renderScrapperEditor(scrapperState: string, setScrapperState: SetStateAction<string>, handleRefresh: () => void, handleSave: () => void) {
    return (
    <div className="env-subgroup"><h4 className="env-subgroup-title">Scrapper State</h4>
        <div className="scrapper-editor-wrapper">
            <Editor value={scrapperState} onValueChange={code => setScrapperState(code)}
                highlight={code => Prism.highlight(code, Prism.languages.json, 'json')} padding={12} className="scrapper-editor" />
        </div>
        <div className="scrapper-actions">
            <button className="scrapper-refresh-btn" onClick={handleRefresh}>↻ Refresh</button>
            <button className="scrapper-save-btn" onClick={handleSave}>Save</button>
        </div>
    </div>);
}

function DiscoverySection({ ollama, mysql, onSelect }: { ollama: OllamaDiscoveryModule[]; mysql: MysqlDiscovery | null; onSelect: (key: string, value: string) => Promise<void> }) {
    return (
        <div className="settings-section discovery-section">
            <h2>Service discovery</h2>
            <p className="llm-providers-hint">Discovered endpoints are persisted implicitly to .env.local when needed; explicit reachable selections are kept.</p>
            <div className="llm-providers-flex">
                {ollama.map(m => (
                    <div key={m.envKey} className="llm-provider-group">
                        <FormField id={`discovery-${m.envKey}`} label={<span className="env-key-label">{m.label} ({m.envKey})</span>} className="env-item inline-item">
                            <select id={`discovery-${m.envKey}`} className="env-input compact-input" value={m.configured || 'auto'} onChange={e => void onSelect(m.envKey, e.target.value)}>
                                {m.options.map(o => <option key={o} value={o}>{o}</option>)}
                            </select>
                        </FormField>
                        <small className="llm-fallback-note">resolved: {m.resolvedUrl || 'none'}{m.serverIp ? ` (${m.serverIp}${m.isLan ? ', LAN' : ''})` : ''} · {m.reachable ? 'reachable' : 'unreachable'}{m.persisted ? ' · persisted' : ''}</small>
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
