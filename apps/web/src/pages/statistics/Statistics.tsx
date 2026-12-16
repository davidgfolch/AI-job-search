import React, { useState, useRef, useEffect } from 'react';
import StatisticsControls from './components/StatisticsControls';
import './Statistics.css';
import { useStatistics } from './useStatistics';
import PageHeader from '../common/components/PageHeader';
import { EditSkillModal } from '../skillsManager/components/EditSkillModal';
import { useLearnList, type Skill } from '../skillsManager/hooks/useLearnList';
import { StatisticsPanelGrid } from './components/StatisticsPanelGrid';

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
            setRowHeight(columns === 1 ? Math.max(h - margin, 200) : Math.max((h - 20) / 2 - margin / 2, 200));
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
        if (existing) { setEditMode(false); setEditingSkill(existing); }
        else { setEditMode(true); setEditingSkill({ name: skillName.trim(), description: '', learningPath: [], disabled: false }); }
    };
    const handleSaveSkill = (skill: Skill) => { saveSkill(skill); setEditingSkill(null); };
    const [fullScreenFilters, setFullScreenFilters] = useState<{ timeRange: string; includeOldJobs: boolean } | null>(null);
    const prevFiltersRef = useRef<{ timeRange: string; includeOldJobs: boolean }>({ timeRange: '', includeOldJobs: false });
    const s = useStatistics();
    React.useEffect(() => { prevFiltersRef.current = { timeRange: s.timeRange, includeOldJobs: s.includeOldJobs }; }, [s.timeRange, s.includeOldJobs]);
    const handleExpandChange = (chartTitle: string | null) => {
        if (chartTitle) { prevFiltersRef.current = { timeRange: s.timeRange, includeOldJobs: s.includeOldJobs }; setExpandedChart(chartTitle); }
        else {
            const prev = prevFiltersRef.current;
            if (fullScreenFilters && (fullScreenFilters.timeRange !== prev.timeRange || fullScreenFilters.includeOldJobs !== prev.includeOldJobs)) {
                s.setTimeRange(fullScreenFilters.timeRange); s.setIncludeOldJobs(fullScreenFilters.includeOldJobs);
            }
            setExpandedChart(null); setFullScreenFilters(null);
        }
    };
    return (
        <div className="statistics-page">
            <PageHeader title="Statistics" />
            <StatisticsControls timeRange={s.timeRange} setTimeRange={s.setTimeRange} includeOldJobs={s.includeOldJobs} setIncludeOldJobs={s.setIncludeOldJobs} site={s.site} setSite={s.setSite} columns={columns} setColumns={setColumns} />
            <main className="statistics-content" ref={contentRef}>
                <StatisticsPanelGrid columns={columns} rowHeight={rowHeight} timeRange={s.timeRange} includeOldJobs={s.includeOldJobs} site={s.site}
                    expandedChart={expandedChart} onExpandChange={handleExpandChange} onFilterChange={(t, o) => setFullScreenFilters({ timeRange: t, includeOldJobs: o })}
                    keywordStats={s.keywordStats || []} sourcesWeekdayWide={s.sourcesWeekdayWide} sourcesWeekdayKeys={s.sourcesWeekdayKeys}
                    sourcesDateWide={s.sourcesDateWide} sourcesDateKeys={s.sourcesDateKeys} sourcesHourWide={s.sourcesHourWide} sourcesHourKeys={s.sourcesHourKeys}
                    filterConfigData={s.filterConfigData || []} historyData={s.historyData || []} skillDemand={s.skillDemand || []}
                    skillCategories={s.skillCategories} skillMode={s.skillMode} setSkillMode={s.setSkillMode} skillCategory={s.skillCategory} setSkillCategory={s.setSkillCategory}
                    skillLimit={s.skillLimit} setSkillLimit={s.setSkillLimit} onSkillClick={handleSkillClick} skillExists={skillExists} />
            </main>
            {editingSkill && <EditSkillModal skill={editingSkill} onSave={handleSaveSkill} onUpdate={saveSkill} onClose={() => setEditingSkill(null)} startInEditMode={editMode} />}
        </div>
    );
};

export default Statistics;
