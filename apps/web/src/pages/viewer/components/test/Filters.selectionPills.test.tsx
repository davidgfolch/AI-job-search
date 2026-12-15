import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Filters from '../Filters';
import type { JobListParams } from '../../api/ViewerApi';
import { createMockFilters } from '../../test/test-utils';

vi.mock('../../hooks/FilterConfigService', () => {
    return {
        FilterConfigService: class {
            load = vi.fn().mockResolvedValue([]);
            save = vi.fn().mockResolvedValue(undefined);
        }
    }
});

describe('Filters - Selection pills', () => {
    const mockFilters = createMockFilters();

    let onFiltersChangeMock: (filters: Partial<JobListParams>) => void;

    beforeEach(() => {
        onFiltersChangeMock = vi.fn();
    });

    const renderAndWait = async (ui: React.ReactElement) => {
        const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
        const result = render(
            <QueryClientProvider client={queryClient}>
                {ui}
            </QueryClientProvider>
        );
        await waitFor(() => expect(screen.queryByRole('progressbar')).not.toBeInTheDocument());
        return result;
    };

    describe('Auto select all pill', () => {
        it('renders below the modality box, right of the include/exclude box', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} modalityValues={['remote']} />);
            const pill = screen.getByText('Auto select all');
            const sideColumn = pill.closest('.filters-side-column');
            expect(sideColumn).toBeInTheDocument();
            expect(within(sideColumn as HTMLElement).getByText('Filter expanded')).toBeInTheDocument();
            const modalityGroup = sideColumn?.querySelector('.modality-filter-group');
            expect(modalityGroup).toBeInTheDocument();
            expect(modalityGroup!.compareDocumentPosition(pill) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
        });

        it('shows an icon so the pill can collapse to icon-only on small screens', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            const pill = screen.getByText('Auto select all').closest('button') as HTMLElement;
            expect(pill).toHaveClass('has-icon');
            expect(pill.querySelector('.filter-pill-icon')?.textContent).toBe('☑️');
        });

        it('enables the flag when clicked', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            fireEvent.click(screen.getByText('Auto select all'));
            expect(onFiltersChangeMock).toHaveBeenCalledWith({ auto_select_all: true });
        });

        it('shows the active state when the flag is set', async () => {
            await renderAndWait(<Filters filters={{ ...mockFilters, auto_select_all: true }} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            expect(screen.getByText('Auto select all').closest('button')).toHaveClass('active-true');
        });

        it('disables the flag when clicked again, persisting null as unselected', async () => {
            await renderAndWait(<Filters filters={{ ...mockFilters, auto_select_all: true }} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            fireEvent.click(screen.getByText('Auto select all'));
            expect(onFiltersChangeMock).toHaveBeenCalledWith({ auto_select_all: null });
        });

        it('treats null as unselected', async () => {
            await renderAndWait(<Filters filters={{ ...mockFilters, auto_select_all: null }} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            expect(screen.getByText('Auto select all').closest('button')).not.toHaveClass('active-true');
        });

        it('explains that it selects the whole filter, not only the loaded pages', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            expect(screen.getByText('Auto select all').closest('button')).toHaveAttribute(
                'title',
                'Auto select all jobs in the filter, including pages that are not loaded');
        });
    });

    describe('Filter expanded pill', () => {
        it('renders beside Auto select all without the Selection label', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            expect(screen.queryByText('Selection:')).not.toBeInTheDocument();
            const pills = screen.getByText('Filter expanded').closest('.pills-section');
            expect(within(pills as HTMLElement).getByText('Auto select all')).toBeInTheDocument();
        });

        it('enables the flag when clicked and keeps the panel expanded', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            fireEvent.click(screen.getByText('Filter expanded'));
            expect(onFiltersChangeMock).toHaveBeenCalledWith({ filter_expanded: true });
            expect(screen.getByPlaceholderText('Search jobs...')).toBeInTheDocument();
        });

        it('shows the active state when the flag is set', async () => {
            await renderAndWait(<Filters filters={{ ...mockFilters, filter_expanded: true }} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            expect(screen.getByText('Filter expanded').closest('button')).toHaveClass('active-true');
        });

        it('disables the flag and collapses the panel when clicked again, persisting null', async () => {
            await renderAndWait(<Filters filters={{ ...mockFilters, filter_expanded: true }} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            fireEvent.click(screen.getByText('Filter expanded'));
            expect(onFiltersChangeMock).toHaveBeenCalledWith({ filter_expanded: null });
            expect(screen.queryByPlaceholderText('Search jobs...')).not.toBeInTheDocument();
        });

        it('treats null as unselected', async () => {
            await renderAndWait(<Filters filters={{ ...mockFilters, filter_expanded: null }} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            expect(screen.getByText('Filter expanded').closest('button')).not.toHaveClass('active-true');
        });

        it('explains that it expands the panel when the configuration is loaded', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            expect(screen.getByText('Filter expanded').closest('button')).toHaveAttribute(
                'title',
                'Expand the filters panel when this configuration is loaded');
        });
    });
});
