import { type ReactNode } from 'react';
import EditorImport from 'react-simple-code-editor';
import Prism from 'prismjs';
import 'prismjs/components/prism-json';
import 'prismjs/themes/prism-tomorrow.css';
import { FormField } from '../../common/components/core/FormField';
import { getSubgroupTitle } from '../utils/SettingsUtils';

export type SetStateAction<T> = React.Dispatch<React.SetStateAction<T>>;
type CodeEditorProps = { value: string; onValueChange: (code: string) => void; highlight: (code: string) => ReactNode; padding: number; className: string };

const Editor = ((EditorImport as unknown as { default?: unknown }).default ?? EditorImport) as React.ComponentType<CodeEditorProps>;

export const renderGroup = (groupName: string, groupedSettings: Record<string, string[]>, envSettings: Record<string, string>, setEnvSettings: SetStateAction<Record<string, string>>) => {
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
};

const sortSubGroups = (a: string, b: string, groupName: string) => {
    if (groupName !== 'Scrapper') return a.localeCompare(b);
    const top = ['SCRAPPER_JOBS', 'SCRAPPER_RUN', 'SCRAPPER_USE'];
    const aIdx = top.findIndex(t => a.startsWith(t)), bIdx = top.findIndex(t => b.startsWith(t));
    if (aIdx !== -1 && bIdx !== -1 && aIdx !== bIdx) return aIdx - bIdx;
    if (aIdx !== -1 && bIdx === -1) return -1;
    if (bIdx !== -1 && aIdx === -1) return 1;
    return a.localeCompare(b);
};

const renderInlineItem = (key: string, envSettings: Record<string, string>, setEnvSettings: SetStateAction<Record<string, string>>) => {
    const isPassword = key.includes('PWD') || key.includes('PASSWORD') || key.includes('EMAIL') || key.includes('API_KEY') || key.endsWith('_TOKEN');
    return (<FormField key={key} id={`env-${key}`} label={<span className="env-key-label">{key}</span>} className="env-item inline-item"><input id={`env-${key}`} name={key} className="env-input compact-input" type={isPassword ? "password" : "text"} value={envSettings[key] || ''} onChange={(e) => setEnvSettings({ ...envSettings, [key]: e.target.value })} /></FormField>);
};

const renderSubgroup = (subTitle: string, subKeys: string[], envSettings: Record<string, string>, setEnvSettings: SetStateAction<Record<string, string>>) => (
    <div key={subTitle} className="env-subgroup">
        <h4 className="env-subgroup-title">{subTitle}</h4>
        <div className="env-items">{subKeys.map(key => renderInlineItem(key, envSettings, setEnvSettings))}
        </div>
    </div>
);

export const renderScrapperEditor = (scrapperState: string, setScrapperState: SetStateAction<string>, handleRefresh: () => void, handleSave: () => void) => (
    <div className="env-subgroup"><h4 className="env-subgroup-title">Scrapper State</h4>
        <div className="scrapper-editor-wrapper">
            <Editor value={scrapperState} onValueChange={code => setScrapperState(code)}
                highlight={code => Prism.highlight(code, Prism.languages.json, 'json')} padding={12} className="scrapper-editor" />
        </div>
        <div className="scrapper-actions">
            <button className="scrapper-refresh-btn" onClick={handleRefresh}>↻ Refresh</button>
            <button className="scrapper-save-btn" onClick={handleSave}>Save</button>
        </div>
    </div>
);
