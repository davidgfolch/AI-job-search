import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Filters from '../Filters';
import type { JobListParams } from '../../api/ViewerApi';
import { createMockFilters } from '../../test/test-utils';

vi.mock('../../hooks/FilterConfigService', () => ({
    FilterConfigService: class {
        load = vi.fn().mockResolvedValue([]);
        save = vi.fn().mockResolvedValue(undefined);
    }
}));

describe('Filters - Modality', () => {
    const testQueryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const mockFilters = createMockFilters();
    const modalityValues = ['Remote', 'Hybrid', 'On-site'];

    let onFiltersChangeMock: (filters: Partial<JobListParams>) => void;

    beforeEach(() => {
        onFiltersChangeMock = vi.fn();
        testQueryClient.clear();
    });

    const renderAndWait = async (ui: React.ReactElement) => {
        const result = render(
            <QueryClientProvider client={testQueryClient}>
                {ui}
            </QueryClientProvider>
        );
        await waitFor(() => expect(screen.queryByRole('progressbar')).not.toBeInTheDocument());
        return result;
    };

    it('renders modality pills when modalityValues are provided', async () => {
        await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} modalityValues={modalityValues} />);
        expect(screen.getByText('Modality:')).toBeInTheDocument();
        expect(screen.getByText('All')).toBeInTheDocument();
        expect(screen.getByText('Not set')).toBeInTheDocument();
        modalityValues.forEach(val => expect(screen.getByText(val)).toBeInTheDocument());
    });

    it('toggles modality values correctly', async () => {
        await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} modalityValues={modalityValues} />);
        fireEvent.click(screen.getByText('Remote'));
        expect(onFiltersChangeMock).toHaveBeenCalledWith({ modality: ['Remote'] });

        // Now render with Remote active and click Remote again to remove
        const filtersWithRemote = { ...mockFilters, modality: ['Remote'] };
        await renderAndWait(<Filters filters={filtersWithRemote} onFiltersChange={onFiltersChangeMock} configCount={0} modalityValues={modalityValues} />);
        fireEvent.click(screen.getAllByText('Remote').pop() as HTMLElement);
        expect(onFiltersChangeMock).toHaveBeenCalledWith({ modality: undefined });
    });

    it('shows an icon and a tooltip on every modality pill', async () => {
        await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} modalityValues={modalityValues} />);
        const pillFor = (label: string) => screen.getByText(label).closest('button') as HTMLElement;

        expect(pillFor('All').querySelector('.filter-pill-icon')?.textContent).toBe('🌐');
        expect(pillFor('Not set').querySelector('.filter-pill-icon')?.textContent).toBe('❓');
        expect(pillFor('Remote').querySelector('.filter-pill-icon')?.textContent).toBe('🏠');
        expect(pillFor('On-site').querySelector('.filter-pill-icon')?.textContent).toBe('🏢');
        expect(pillFor('Remote')).toHaveAttribute('title', 'Remote');
        ['All', 'Not set', 'Remote', 'Hybrid', 'On-site'].forEach(label => {
            expect(pillFor(label)).toHaveClass('has-icon');
        });
    });

    it('clears modality when clicking All', async () => {
        const filtersWithRemote = { ...mockFilters, modality: ['Remote'] };
        await renderAndWait(<Filters filters={filtersWithRemote} onFiltersChange={onFiltersChangeMock} configCount={0} modalityValues={modalityValues} />);
        fireEvent.click(screen.getByText('All'));
        expect(onFiltersChangeMock).toHaveBeenCalledWith({ modality: undefined });
    });
});
