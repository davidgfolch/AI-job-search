import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, within, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import Statistics from '../Statistics';
import * as StatisticsApi from '../api/StatisticsApi';
import { useLearnList } from '../../skillsManager/hooks/useLearnList';

vi.mock('../api/StatisticsApi');
vi.mock('recharts', () => ({
    LineChart: () => null, Line: () => null, XAxis: () => null, YAxis: () => null, CartesianGrid: () => null,
    Tooltip: () => null, Legend: () => null, ResponsiveContainer: ({ children }: { children: React.ReactNode }) => children,
    BarChart: () => null, ComposedChart: () => null, Bar: () => null,
}));
vi.mock('../utils/statisticsChartRenderers', () => ({
    renderWeekdayChart: () => null, renderDateChart: () => null, renderHourChart: () => null,
    renderFilterConfigChart: () => null, renderHistoryChart: () => null,
    renderSkillDemandChart: (_data: unknown, onSkillClick?: (name: string) => void) =>
        <button onClick={() => onSkillClick?.('Python')}>Skill: Python</button>,
}));
vi.mock('../../skillsManager/hooks/useLearnList', () => ({ useLearnList: vi.fn() }));
vi.mock('../../skillsManager/components/EditSkillModal', () => ({
    EditSkillModal: ({ skill, onSave }: { skill: { name: string }; onSave: (s: { name: string }) => void }) =>
        <div data-testid="edit-skill-modal">{skill.name}<button onClick={() => onSave(skill)}>Save skill</button></div>,
}));

const saveSkill = vi.fn();
const existingSkill = { name: 'Python', description: 'existing', learningPath: [], disabled: false };
const skillExists = vi.fn((name: string) => name === 'Python' ? existingSkill : undefined);
const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
const renderPage = () => render(<QueryClientProvider client={client}><Statistics /></QueryClientProvider>);

describe('Statistics interactions', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        client.clear();
        localStorage.clear();
        for (const fn of ['getHistoryStats', 'getSourcesByDate', 'getSourcesByHour', 'getSourcesByWeekday', 'getFilterConfigStats', 'getKeywordStats']) {
            vi.mocked(StatisticsApi[fn as keyof typeof StatisticsApi]).mockResolvedValue([] as never);
        }
        vi.mocked(StatisticsApi.getSkillDemandStats).mockResolvedValue({ items: [], categories: ['All', 'Data'] });
        vi.mocked(useLearnList).mockReturnValue({ skillExists, saveSkill } as never);
    });

    it('expands a chart, changes its filters and closes it', async () => {
        renderPage();
        const section = screen.getByRole('heading', { name: 'Demanding skills' }).closest('section')!;
        fireEvent.click(within(section).getByTitle('Expand to Full Screen'));
        expect(within(section).getByTitle('Close Full Screen')).toBeInTheDocument();
        await waitFor(() => expect(within(section).getByLabelText('Skill type')).toBeInTheDocument());

        const changeFilter = async (label: string, value: string) => {
            await waitFor(() => expect(within(section).getByLabelText(label)).toBeInTheDocument());
            fireEvent.change(within(section).getByLabelText(label), { target: { value } });
        };
        await changeFilter('Skill category', 'Data');
        await changeFilter('Top N skills', '500');
        await waitFor(() => expect(within(section).getByLabelText('Top N skills')).toHaveValue(200));
        await changeFilter('Skill type', 'required');

        fireEvent.change(within(section).getByLabelText('Date Range:'), { target: { value: 'Last week' } });
        fireEvent.click(within(section).getByTitle('Close Full Screen'));
        expect(within(section).queryByTitle('Close Full Screen')).not.toBeInTheDocument();
    });

    it('opens the edit modal for existing and new skills and saves them', () => {
        renderPage();
        fireEvent.click(screen.getByText('Skill: Python'));
        expect(screen.getByTestId('edit-skill-modal')).toHaveTextContent('Python');
        fireEvent.click(screen.getByText('Save skill'));
        expect(saveSkill).toHaveBeenCalledWith(existingSkill);

        skillExists.mockReturnValue(undefined);
        fireEvent.click(screen.getByText('Skill: Python'));
        expect(screen.getByTestId('edit-skill-modal')).toHaveTextContent('Python');
        fireEvent.click(screen.getByText('Save skill'));
        expect(saveSkill).toHaveBeenCalledWith({ name: 'Python', description: '', learningPath: [], disabled: false });
    });

    it('loads saved panel order and reorders panels on drop', () => {
        localStorage.setItem('statistics-panel-order', JSON.stringify(['skillDemand', 'unknown', 'keyword']));
        renderPage();
        const panels = document.querySelectorAll('.draggable-panel');
        expect(panels[0]).toHaveTextContent('Demanding skills');
        expect(panels[1]).toHaveTextContent('Keyword totals & duplicates by date');

        fireEvent.dragStart(panels[1]);
        fireEvent.dragOver(panels[0]);
        fireEvent.drop(panels[0]);
        expect(JSON.parse(localStorage.getItem('statistics-panel-order')!)[0]).toBe('keyword');
    });

    it('falls back to default order when localStorage is corrupted', () => {
        localStorage.setItem('statistics-panel-order', '{bad json');
        renderPage();
        expect(document.querySelectorAll('.draggable-panel').length).toBeGreaterThan(1);
    });
});
