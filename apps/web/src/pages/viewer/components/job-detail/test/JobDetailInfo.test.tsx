import { describe, it, expect, vi, beforeEach } from 'vitest';
import { fireEvent, screen } from '@testing-library/react';
import JobDetailInfo from '../JobDetailInfo';
import { renderWithProviders, createMockJob } from '../../../test/test-utils';

vi.mock('../../../hooks/useSalaryHistory', () => ({
    useCompanySalaryHistory: () => ({ data: [], isLoading: false }),
    useSalaryHistory: () => ({ data: [], isLoading: false }),
}));

const TOOLTIP = 'click to remove & flag as invalid modality';

const renderInfo = (overrides: Parameters<typeof createMockJob>[0] = {}) => {
    const onUpdate = vi.fn();
    const job = createMockJob({ modality: ['REMOTE', 'HYBRID'], ...overrides });
    renderWithProviders(<JobDetailInfo job={job} appliedCompanyJobs={[]} loadingApplied={false}
        onUpdate={onUpdate} onToggleCalculator={vi.fn()} />);
    return { onUpdate, job };
};

describe('JobDetailInfo - modality removal', () => {
    beforeEach(() => vi.clearAllMocks());

    it.each(['REMOTE', 'HYBRID', 'ON_SITE'])('shows removal tooltip on %s pill', (modality) => {
        renderInfo({ modality: [modality] });
        expect(screen.getByTitle(TOOLTIP)).toHaveTextContent(modality);
    });

    it('asks for confirmation before updating the job', () => {
        const { onUpdate } = renderInfo();
        fireEvent.click(screen.getByText('REMOTE'));
        expect(screen.getByRole('dialog')).toBeInTheDocument();
        expect(onUpdate).not.toHaveBeenCalled();
    });

    it('does nothing when confirmation is cancelled', () => {
        const { onUpdate } = renderInfo();
        fireEvent.click(screen.getByText('REMOTE'));
        fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
        expect(onUpdate).not.toHaveBeenCalled();
    });

    it.each([
        ['prepends the note to existing comments', 'Test comment', 'aienrich: invalid modality (HYBRID)\nTest comment'],
        ['sets the note when comments are empty', null, 'aienrich: invalid modality (HYBRID)'],
    ])('%s on confirmation', (_label, comments, expectedComments) => {
        const { onUpdate } = renderInfo({ comments });
        fireEvent.click(screen.getByText('HYBRID'));
        fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
        expect(onUpdate).toHaveBeenCalledWith({
            flagged: true,
            comments: expectedComments,
            modality: ['REMOTE'],
        });
    });

    it('clears modality to null when the last pill is confirmed', () => {
        const { onUpdate } = renderInfo({ modality: ['REMOTE'] });
        fireEvent.click(screen.getByText('REMOTE'));
        fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
        expect(onUpdate).toHaveBeenCalledWith({
            flagged: true,
            comments: 'aienrich: invalid modality (REMOTE)\nTest comment',
            modality: null,
        });
    });
});
