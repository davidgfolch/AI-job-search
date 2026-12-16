import React, { useState, useRef, useEffect } from 'react';
import ChartCard from './components/ChartCard';
import StatisticsControls from './components/StatisticsControls';
import {
    renderWeekdayChart, renderDateChart, renderHourChart, renderFilterConfigChart, renderHistoryChart, renderSkillDemandChart
} from './utils/statisticsChartRenderers';
import './Statistics.css';
import { useStatistics } from './useStatistics';
import type { ChartDataset } from './utils/chartUtils';
import PageHeader from '../common/components/PageHeader';
import KeywordChart from './components/KeywordChart';
import { EditSkillModal } from '../skillsManager/components/EditSkillModal';
import { useLearnList, type Skill } from '../skillsManager/hooks/useLearnList';

const Statistics = () => {
    const [columns, setColumns] = useState(2);
    const contentRef = useRef<HTMLDivElement>(null);
    const [rowHeight, setRowHeight] = useState(400);

    useEffect(() => {
        const el = contentRef.current;
        if (!el) return;
        const calc = () => {
            const h = el.clientHeight;
            const margin = 150;
            if (columns === 1) {
                setRowHeight(Math.max(h - margin, 200));
            } else {
                setRowHeight(Math.max((h - 20) / 2 - margin / 2, 200));
            }
        };
        calc();
        window.addEventListener('resize', calc);
        return () => window.removeEventListener('resize', calc);
    }, [columns]);
    const [expandedChart, setExpandedChart] = useState<string | null>(null);
    const [editingSkill, setEditingSkill] = useState<Skill | null>(null);
    const [editMode, setEditMode] = useState(false);
    const { skillExists, saveSkill } = useLearnList();

    const handleSkillClick = (skillName: string) => {
        const existing = skillExists(skillName);
        if (existing) {
            setEditMode(false);
            setEditingSkill(existing);
        } else {
            setEditMode(true);
            setEditingSkill({ name: skillName.trim(), description: '', learningPath: [], disabled: false });
        }
    };

    const handleSaveSkill = (skill: Skill) => {
        saveSkill(skill);
        setEditingSkill(null);
    };
    const [fullScreenFilters, setFullScreenFilters] = useState<{ timeRange: string; includeOldJobs: boolean } | null>(null);
    const prevFiltersRef = useRef<{ timeRange: string; includeOldJobs: boolean }>({ timeRange: '', includeOldJobs: false });

    const {
        timeRange, setTimeRange, includeOldJobs, setIncludeOldJobs, site, setSite,
        historyData, sourcesDateWide, sourcesDateKeys, sourcesHourWide, sourcesHourKeys,
        sourcesWeekdayWide, sourcesWeekdayKeys, filterConfigData, keywordStats,
        skillDemand, skillCategories, skillMode, setSkillMode, skillCategory, setSkillCategory, skillLimit, setSkillLimit,
    } = useStatistics();

    React.useEffect(() => {
        prevFiltersRef.current = { timeRange, includeOldJobs };
    }, [timeRange, includeOldJobs]);

    const handleExpandChange = (chartTitle: string | null) => {
        if (chartTitle) {
            prevFiltersRef.current = { timeRange, includeOldJobs };
            setExpandedChart(chartTitle);
        } else {
            const prevFilters = prevFiltersRef.current;
            const filterChanged = fullScreenFilters &&
                (fullScreenFilters.timeRange !== prevFilters.timeRange ||
                 fullScreenFilters.includeOldJobs !== prevFilters.includeOldJobs);
            if (filterChanged) {
                setTimeRange(fullScreenFilters.timeRange);
                setIncludeOldJobs(fullScreenFilters.includeOldJobs);
            }
            setExpandedChart(null);
            setFullScreenFilters(null);
        }
    };

    const handleFilterChange = (newTimeRange: string, newIncludeOldJobs: boolean) => {
        setFullScreenFilters({ timeRange: newTimeRange, includeOldJobs: newIncludeOldJobs });
    };

    return (
        <div className="statistics-page">
            <PageHeader title="Statistics" />
            <StatisticsControls
                timeRange={timeRange} setTimeRange={setTimeRange}
                includeOldJobs={includeOldJobs} setIncludeOldJobs={setIncludeOldJobs}
                site={site} setSite={setSite}
                columns={columns} setColumns={setColumns}
            />
            <main className="statistics-content" ref={contentRef}>
                <div className="charts-grid" style={{ gridTemplateColumns: `repeat(${columns}, 1fr)`, gridAutoRows: `${rowHeight}px` } as React.CSSProperties}>
                    <ChartCard title="Keyword totals & duplicates by date" chartType="keyword"
                        parentTimeRange={timeRange} parentIncludeOldJobs={includeOldJobs} site={site}
                        onExpandChange={handleExpandChange} onFilterChange={handleFilterChange} expandedChart={expandedChart}
                    >
                        {(data: ChartDataset | null) => <KeywordChart rows={data || keywordStats || []} />}
                    </ChartCard>

                    <ChartCard title="Job Postings by Source & Day of Week" chartType="weekday"
                        parentTimeRange={timeRange} parentIncludeOldJobs={includeOldJobs} site={site}
                        onExpandChange={handleExpandChange} onFilterChange={handleFilterChange} expandedChart={expandedChart}
                    >
                        {(data: ChartDataset | null) => renderWeekdayChart(data || sourcesWeekdayWide, sourcesWeekdayKeys)}
                    </ChartCard>

                    <ChartCard title="Job Postings by Source & Created Date" chartType="date"
                        parentTimeRange={timeRange} parentIncludeOldJobs={includeOldJobs} site={site}
                        onExpandChange={handleExpandChange} onFilterChange={handleFilterChange} expandedChart={expandedChart}
                    >
                        {(data: ChartDataset | null) => renderDateChart(data || sourcesDateWide, sourcesDateKeys)}
                    </ChartCard>

                    <ChartCard title="Job Postings by Source & Day Time" chartType="hour"
                        parentTimeRange={timeRange} parentIncludeOldJobs={includeOldJobs} site={site}
                        onExpandChange={handleExpandChange} onFilterChange={handleFilterChange} expandedChart={expandedChart}
                    >
                        {(data: ChartDataset | null) => renderHourChart(data || sourcesHourWide, sourcesHourKeys)}
                    </ChartCard>

                    <ChartCard title="Filter Configurations & Job Counts" chartType="filterConfig"
                        parentTimeRange={timeRange} parentIncludeOldJobs={includeOldJobs}
                        onExpandChange={handleExpandChange} onFilterChange={handleFilterChange} expandedChart={expandedChart}
                    >
                        {(data: ChartDataset | null) => renderFilterConfigChart(data || filterConfigData || [])}
                    </ChartCard>

                    <ChartCard title="Applied vs Discarded Jobs (History)" chartType="history"
                        parentTimeRange={timeRange} parentIncludeOldJobs={includeOldJobs}
                        onExpandChange={handleExpandChange} onFilterChange={handleFilterChange} expandedChart={expandedChart}
                    >
                        {(data: ChartDataset | null) => renderHistoryChart(data || historyData || [])}
                    </ChartCard>
                    <ChartCard
                        title="Demanding skills"
                        chartType="skillDemand"
                        parentTimeRange={timeRange}
                        parentIncludeOldJobs={includeOldJobs}
                        expandedChart={expandedChart}
                        onExpandChange={handleExpandChange}
                        onFilterChange={handleFilterChange}
                        skillMode={skillMode}
                        skillCategory={skillCategory}
                        skillLimit={skillLimit}>
                        {(data) => (
                            <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
                                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: 8, alignItems: 'center' }}>
                                    <label>Type
                                        <select aria-label="Skill type" value={skillMode} onChange={(e) => setSkillMode(e.target.value as 'required' | 'optional' | 'all')} style={{ marginLeft: 6 }}>
                                            <option value="required">Required</option>
                                            <option value="optional">Optional</option>
                                            <option value="all">All</option>
                                        </select>
                                    </label>
                                    <label>Category
                                        <select aria-label="Skill category" value={skillCategory} onChange={(e) => setSkillCategory(e.target.value)} style={{ marginLeft: 6 }}>
                                            {skillCategories.map((c) => <option key={c} value={c}>{c}</option>)}
                                        </select>
                                    </label>
                                    <label>Top
                                        <input aria-label="Top N skills" type="number" min={1} max={200} value={skillLimit} onChange={(e) => setSkillLimit(Math.max(1, Math.min(200, Number(e.target.value) || 100)))} style={{ marginLeft: 6, width: 72 }} />
                                    </label>
                                </div>
                                <div style={{ flex: 1, minHeight: 0 }}>{renderSkillDemandChart((data as typeof skillDemand) || skillDemand || [], handleSkillClick, skillExists)}</div>
                            </div>
                        )}
                    </ChartCard>
                </div>
            </main>
            {editingSkill && (
                <EditSkillModal
                    skill={editingSkill}
                    onSave={handleSaveSkill}
                    onUpdate={saveSkill}
                    onClose={() => setEditingSkill(null)}
                    startInEditMode={editMode}
                />
            )}
        </div>
    );
};

export default Statistics;