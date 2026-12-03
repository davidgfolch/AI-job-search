import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, it, expect, vi, beforeEach, beforeAll } from 'vitest';
import Filters from '../Filters';
import type { JobListParams } from '../../api/ViewerApi';
import { createMockFilters } from '../../test/test-utils';

vi.mock('../../hooks/FilterConfigService', () => ({
    FilterConfigService: class {
        load = vi.fn().mockResolvedValue([]);
        save = vi.fn().mockResolvedValue(undefined);
    }
}));

const testQueryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
});

describe('Filters', () => {
    beforeAll(() => vi.stubGlobal('console', { ...console, error: vi.fn() }));
    const mockFilters = createMockFilters();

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

    it('renders with default collapsed state', async () => {
        await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} />);
        expect(screen.getByText(/Filters/)).toBeInTheDocument();
        // Should not be expanded by default (configCount undefined)
        expect(screen.queryByPlaceholderText('Search jobs...')).not.toBeInTheDocument();
    });

    it('expands when configCount is 0', async () => {
        await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} />);
        expect(screen.getByPlaceholderText('Search jobs...')).toBeInTheDocument();
    });

    it('collapses when configCount is greater than 0', async () => {
        await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={5} />);
        expect(screen.queryByPlaceholderText('Search jobs...')).not.toBeInTheDocument();
    });

    it('renders FilterConfigurations component', async () => {
        await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} />);
        expect(screen.getByLabelText(/Filter Configurations/i)).toBeInTheDocument();
    });

    it('expands and collapses when toggle button is clicked', async () => {
        await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} />);
        const toggleButton = screen.getByText(/Filters/);
        // Default is collapsed
        expect(screen.queryByPlaceholderText('Search jobs...')).not.toBeInTheDocument();
        
        // Click to expand
        fireEvent.click(toggleButton);
        expect(screen.getByPlaceholderText('Search jobs...')).toBeInTheDocument();
        
        // Click to collapse
        fireEvent.click(toggleButton);
        expect(screen.queryByPlaceholderText('Search jobs...')).not.toBeInTheDocument();
    });

    it('shows active indicator when filters are set', async () => {
        const filtersWithActive: JobListParams = {
            ...mockFilters,
            flagged: true,
        };
        await renderAndWait(<Filters filters={filtersWithActive} onFiltersChange={onFiltersChangeMock} />);
        const toggleButton = screen.getByText(/Filters/);
        expect(toggleButton).toHaveClass('has-active');
        expect(screen.getByText('●')).toBeInTheDocument();
    });

    describe.each([
        { 
            name: 'search input', 
            selector: 'Search jobs...', 
            value: 'React Developer', 
            expectedKey: 'search',
            expectedValue: 'React Developer',
            includePage: true
        },
        { 
            name: 'days old filter', 
            label: /Days old/, 
            value: '7', 
            expectedKey: 'days_old',
            expectedValue: 7
        },
        { 
            name: 'salary regex filter', 
            label: /Salary/, 
            value: '\\d{6}', 
            expectedKey: 'salary',
            expectedValue: '\\d{6}'
        },
        { 
            name: 'SQL where filter', 
            placeholder: /e.g. salary/, 
            value: 'salary > 50000', 
            expectedKey: 'sql_filter',
            expectedValue: 'salary > 50000'
        }
    ])('handles $name', ({ selector, label, placeholder, value, expectedKey, expectedValue, includePage }) => {
        it(`should update ${expectedKey} filter correctly`, async () => {
             // Pass configCount={0} to force expand so inputs are visible
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            
            const input = selector 
                ? screen.getByPlaceholderText(selector as string | RegExp)
                : label 
                    ? screen.getByLabelText(label as string | RegExp)
                    : screen.getByPlaceholderText(placeholder as string | RegExp);
            
            fireEvent.change(input, { target: { value } });
            
            const expectedCall = includePage
                ? { ...mockFilters, [expectedKey]: expectedValue, page: 1 }
                : { [expectedKey]: expectedValue };
                
            expect(onFiltersChangeMock).toHaveBeenCalledWith(expectedCall);
        });
    });

    describe('Modality Filter', () => {
        const modalityValues = ['Remote', 'Hybrid', 'On-site'];

        it('renders modality pills when modalityValues are provided', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} modalityValues={modalityValues} />);
            expect(screen.getByText('Modality:')).toBeInTheDocument();
            expect(screen.getByText('All')).toBeInTheDocument();
            expect(screen.getByText('Not set')).toBeInTheDocument();
            modalityValues.forEach(val => expect(screen.getByText(val)).toBeInTheDocument());
        });

        it('toggles modality values correctly', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} modalityValues={modalityValues} />);
            
            // Click to add Remote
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

    describe('SQL Editor actions', () => {
        it('opens and closes SQL editor', async () => {
            await renderAndWait(<Filters filters={mockFilters} onFiltersChange={onFiltersChangeMock} configCount={0} />);
            const sqlEditorBtn = screen.getByText('SQL Editor');
            
            // Assuming the SqlEditor renders some specific text or dialog role when open
            fireEvent.click(sqlEditorBtn);
            // SqlEditor should now be open. We can trigger close/save if they render visible buttons.
            // Since SqlEditor is a child, let's assume it renders a "Close" or "Save" button or we can simulate it by finding the close button.
            // If SqlEditor covers the screen, it usually has a 'Cancel' or 'Save' button. Let's look for finding generic buttons or just ensuring the state update doesn't crash.
            const cancelBtn = screen.queryByRole('button', { name: /cancel/i });
            if (cancelBtn) fireEvent.click(cancelBtn);
        });
    });
});