import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { cloneElement, type ReactElement, type ReactNode } from 'react';

type AxisProps = { dataKey?: string };
type BarProps = { dataKey?: string; name?: string; onClick?: (entry: unknown) => void };
type TooltipElementProps = {
    showDateLabel?: boolean;
    active?: boolean;
    label?: string | number;
    payload?: Array<{ color: string; name: string; value: number; payload: object }>;
};
type TooltipProps = { content?: ReactElement<TooltipElementProps> };

const captured: { xAxis?: AxisProps; bar?: BarProps; tooltip?: TooltipProps } = vi.hoisted(() => ({}));

vi.mock('recharts', () => ({
    ResponsiveContainer: ({ children }: { children?: ReactNode }) => children,
    BarChart: ({ children }: { children?: ReactNode }) => children,
    CartesianGrid: () => null,
    XAxis: (props: AxisProps) => { captured.xAxis = props; return null; },
    YAxis: () => null,
    Legend: () => null,
    LineChart: () => null,
    Line: () => null,
    Bar: (props: BarProps) => { captured.bar = props; return null; },
    Tooltip: (props: TooltipProps) => { captured.tooltip = props; return null; },
}));

import { renderFilterConfigChart, renderSkillDemandChart } from '../statisticsChartRenderers';
import type { ChartDataset } from '../chartUtils';

const data = [
    { name: 'JVM Spring', count: 987 },
    { name: 'Python Backend', count: 1224 },
] as unknown as ChartDataset;

describe('renderFilterConfigChart', () => {
    it('plots the job count per configuration name', () => {
        render(<>{renderFilterConfigChart(data)}</>);
        expect(captured.xAxis?.dataKey).toBe('name');
        expect(captured.bar?.dataKey).toBe('count');
        expect(captured.bar?.name).toBe('Job Count');
    });

    it('shows the configuration name above the count in the tooltip', () => {
        render(<>{renderFilterConfigChart(data)}</>);
        const tooltip = captured.tooltip?.content as ReactElement<TooltipElementProps>;
        // The shared tooltip must keep its label (the configuration name) enabled.
        expect(tooltip.props.showDateLabel).toBeUndefined();
        render(cloneElement(tooltip, {
            active: true,
            label: 'JVM Spring',
            payload: [{ color: '#8884d8', name: 'Job Count', value: 987, payload: {} }],
        }));
        expect(screen.getByText('JVM Spring')).toBeInTheDocument();
        expect(screen.getByText('Job Count: 987')).toBeInTheDocument();
    });
});

describe('renderSkillDemandChart', () => {
    it('calls the click handler with the skill name of the clicked bar', () => {
        const onSkillClick = vi.fn();
        render(<>{renderSkillDemandChart(data, onSkillClick)}</>);
        expect(captured.xAxis?.dataKey).toBe('name');
        expect(captured.bar?.dataKey).toBe('count');
        captured.bar?.onClick?.({ name: 'JVM Spring', count: 987 });
        expect(onSkillClick).toHaveBeenCalledWith('JVM Spring');
    });
});
