import React, { useRef, useState } from 'react';
import ChartCard from './ChartCard';
import KeywordChart from './KeywordChart';
import { renderWeekdayChart, renderDateChart, renderHourChart, renderFilterConfigChart, renderHistoryChart, renderSkillDemandChart } from '../utils/statisticsChartRenderers';
import type { ChartDataset } from '../utils/chartUtils';
import type { Skill } from '../../skillsManager/hooks/useLearnList';

const PANEL_ORDER_KEY = 'statistics-panel-order';
const DEFAULT_PANEL_ORDER = ['keyword', 'weekday', 'date', 'hour', 'filterConfig', 'history', 'skillDemand'] as const;
type PanelId = typeof DEFAULT_PANEL_ORDER[number];

const readPanelOrder = (): PanelId[] => {
    try {
        const raw = localStorage.getItem(PANEL_ORDER_KEY);
        const saved = raw ? JSON.parse(raw) as unknown : null;
        if (!Array.isArray(saved)) return [...DEFAULT_PANEL_ORDER];
        const valid = saved.filter((id): id is PanelId => DEFAULT_PANEL_ORDER.includes(id as PanelId));
        return [...valid, ...DEFAULT_PANEL_ORDER.filter(id => !valid.includes(id))];
    } catch {
        return [...DEFAULT_PANEL_ORDER];
    }
};

type Props = {
    columns: number; rowHeight: number; timeRange: string; includeOldJobs: boolean; site: string;
    expandedChart: string | null; onExpandChange: (t: string | null) => void; onFilterChange: (t: string, o: boolean) => void;
    keywordStats: ChartDataset; sourcesWeekdayWide: ChartDataset; sourcesWeekdayKeys: string[]; sourcesDateWide: ChartDataset; sourcesDateKeys: string[];
    sourcesHourWide: ChartDataset; sourcesHourKeys: string[]; filterConfigData: ChartDataset; historyData: ChartDataset;
    skillDemand: ChartDataset; skillCategories: string[]; skillMode: 'required' | 'optional' | 'all'; setSkillMode: (v: 'required' | 'optional' | 'all') => void;
    skillCategory: string; setSkillCategory: (v: string) => void; skillLimit: number; setSkillLimit: (v: number) => void;
    onSkillClick: (name: string) => void; skillExists: (name: string) => Skill | undefined;
};

export const StatisticsPanelGrid = (p: Props) => {
    const [panelOrder, setPanelOrder] = useState<PanelId[]>(readPanelOrder);
    const dragPanel = useRef<PanelId | null>(null);
    const savePanelOrder = (next: PanelId[]) => { setPanelOrder(next); localStorage.setItem(PANEL_ORDER_KEY, JSON.stringify(next)); };
    const onDrop = (id: PanelId) => {
        const from = dragPanel.current; dragPanel.current = null;
        if (!from || from === id) return;
        const next = panelOrder.filter(x => x !== from); next.splice(next.indexOf(id), 0, from); savePanelOrder(next);
    };
    const common = { parentTimeRange: p.timeRange, parentIncludeOldJobs: p.includeOldJobs, onExpandChange: p.onExpandChange, onFilterChange: p.onFilterChange, expandedChart: p.expandedChart };
    const panels: Record<PanelId, React.ReactNode> = {
        keyword: <ChartCard title="Keyword totals & duplicates by date" chartType="keyword" {...common} site={p.site}>{(d: ChartDataset | null) => <KeywordChart rows={d || p.keywordStats || []} />}</ChartCard>,
        weekday: <ChartCard title="Job Postings by Source & Day of Week" chartType="weekday" {...common} site={p.site}>{(d: ChartDataset | null) => renderWeekdayChart(d || p.sourcesWeekdayWide, p.sourcesWeekdayKeys)}</ChartCard>,
        date: <ChartCard title="Job Postings by Source & Created Date" chartType="date" {...common} site={p.site}>{(d: ChartDataset | null) => renderDateChart(d || p.sourcesDateWide, p.sourcesDateKeys)}</ChartCard>,
        hour: <ChartCard title="Job Postings by Source & Day Time" chartType="hour" {...common} site={p.site}>{(d: ChartDataset | null) => renderHourChart(d || p.sourcesHourWide, p.sourcesHourKeys)}</ChartCard>,
        filterConfig: <ChartCard title="Filter Configurations & Job Counts" chartType="filterConfig" {...common}>{(d: ChartDataset | null) => renderFilterConfigChart(d || p.filterConfigData || [])}</ChartCard>,
        history: <ChartCard title="Applied vs Discarded Jobs (History)" chartType="history" {...common}>{(d: ChartDataset | null) => renderHistoryChart(d || p.historyData || [])}</ChartCard>,
        skillDemand: (
            <ChartCard title="Demanding skills" chartType="skillDemand" {...common} skillMode={p.skillMode} skillCategory={p.skillCategory} skillLimit={p.skillLimit}>
                {(data) => (
                    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
                        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: 8, alignItems: 'center' }}>
                            <label>Type<select aria-label="Skill type" value={p.skillMode} onChange={(e) => p.setSkillMode(e.target.value as 'required' | 'optional' | 'all')} style={{ marginLeft: 6 }}><option value="required">Required</option><option value="optional">Optional</option><option value="all">All</option></select></label>
                            <label>Category<select aria-label="Skill category" value={p.skillCategory} onChange={(e) => p.setSkillCategory(e.target.value)} style={{ marginLeft: 6 }}>{p.skillCategories.map((c) => <option key={c} value={c}>{c}</option>)}</select></label>
                            <label>Top<input aria-label="Top N skills" type="number" min={1} max={200} value={p.skillLimit} onChange={(e) => p.setSkillLimit(Math.max(1, Math.min(200, Number(e.target.value) || 100)))} style={{ marginLeft: 6, width: 72 }} /></label>
                        </div>
                        <div style={{ flex: 1, minHeight: 0 }}>{renderSkillDemandChart((data as typeof p.skillDemand) || p.skillDemand || [], p.onSkillClick, p.skillExists)}</div>
                    </div>
                )}
            </ChartCard>
        ),
    };
    return (
        <div className="charts-grid" style={{ gridTemplateColumns: `repeat(${p.columns}, 1fr)`, gridAutoRows: `${p.rowHeight}px` } as React.CSSProperties}>
            {panelOrder.map((id) => (
                <div key={id} className="draggable-panel" draggable onDragStart={() => { dragPanel.current = id; }} onDragOver={(e) => e.preventDefault()} onDrop={() => onDrop(id)}>{panels[id]}</div>
            ))}
        </div>
    );
};
