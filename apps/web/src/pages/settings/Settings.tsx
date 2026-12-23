import { useEffect, useState, useRef, useCallback } from 'react';
import PageHeader from '../common/components/PageHeader';
import { settingsApi, type MysqlDiscovery, type OllamaDiscoveryModule, type OllamaServer } from './api/SettingsApi';
import { groupSettingsByKey } from './utils/SettingsUtils';
import MessageContainer from '../common/components/core/MessageContainer';
import { useEnvSettings } from '../common/hooks/useEnvSettings';
import { SETTINGS_MANAGED_KEYS } from './llmProviders.ts';
import LlmProviders from './LlmProviders.tsx';
import DiscoverySection from './components/DiscoverySection';
import { renderGroup, renderScrapperEditor } from './components/EnvGroups';
import './Settings.css';

export default function Settings() {
    const { data: envSettingsData, isError: isEnvError, updateSettings } = useEnvSettings();
    const [envSettings, setEnvSettings] = useState<Record<string, string>>({});
    const [scrapperState, setScrapperState] = useState<string>('');
    const [ollamaDiscovery, setOllamaDiscovery] = useState<OllamaDiscoveryModule[]>([]);
    const [ollamaAvailable, setOllamaAvailable] = useState<OllamaServer[]>([]);
    const [disabledServers, setDisabledServers] = useState<string[]>([]);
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
        const persisted: Record<string, string> = {};
        if (mysql.persisted && mysql.persistedValue) persisted[mysql.envKey] = mysql.persistedValue;
        const modules = (ollama.modules || []).map(m => {
            const cfg = (m.configured || '').trim();
            const enabledCount = (m.available || []).filter(s => !s.disabled).length;
            if ((!cfg || cfg === 'auto') && m.suggested && enabledCount > 1) {
                persisted[m.envKey] = m.suggested;
                void settingsApi.updateEnvSetting(m.envKey, m.suggested);
                return { ...m, configured: m.suggested };
            }
            return m;
        });
        setOllamaDiscovery(modules);
        setOllamaAvailable(ollama.available || modules[0]?.available || []);
        setDisabledServers(ollama.disabledServers || []);
        setMysqlDiscovery(mysql);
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

    const handleToggleServer = async (url: string, enable: boolean) => {
        const current = new Set(disabledServers);
        if (enable) current.delete(url); else current.add(url);
        const next = [...current];
        const previous = envSettings.COMMONLIB_OLLAMA_DISABLED_SERVERS;
        const value = next.join(',');
        setEnvSettings({ ...envSettings, COMMONLIB_OLLAMA_DISABLED_SERVERS: value });
        setDisabledServers(next);
        try {
            await updateSettings('COMMONLIB_OLLAMA_DISABLED_SERVERS', value);
            await loadDiscovery();
            setMessage({ text: `${url} ${enable ? 'enabled' : 'disabled'}`, type: 'success' });
        } catch {
            setEnvSettings({ ...envSettings, COMMONLIB_OLLAMA_DISABLED_SERVERS: previous });
            setDisabledServers(disabledServers);
            setMessage({ text: `Failed to update ${url}`, type: 'error' });
        }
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
    const groupedSettings = Object.fromEntries(Object.entries(rawGroups).map(([group, keys]) => [group, keys.filter(key => !SETTINGS_MANAGED_KEYS.includes(key))]));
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
                    <LlmProviders envSettings={envSettings} setEnvSettings={setEnvSettings} onSave={handleProviderChange} ollamaDiscovery={ollamaDiscovery} />
                    <DiscoverySection ollama={ollamaDiscovery} mysql={mysqlDiscovery} onSelect={handleProviderChange} available={ollamaAvailable} disabledServers={disabledServers} onToggleServer={handleToggleServer} />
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
