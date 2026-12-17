import { screen, waitFor, fireEvent, within } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import JobDetailPanels from '../JobDetailPanels';
import { jobsApi } from '../../api/ViewerApi';
import { skillsApi } from '../../../skillsManager/api/SkillsManagerApi';
import { renderWithProviders, createMockJob } from '../../test/test-utils';

vi.mock('../../api/ViewerApi', () => ({
    jobsApi: {
        getJobs: vi.fn(),
        getJob: vi.fn(),
        updateJob: vi.fn(),
        getAppliedJobsByCompany: vi.fn(),
    },
}));

vi.mock('../../../skillsManager/api/SkillsManagerApi', () => ({
    skillsApi: {
        getSkills: vi.fn(),
    }
}));

// The trail is rendered by both panels, left first.
const getAllBreadcrumbs = () => screen.getAllByRole('navigation', { name: 'Duplicate history' });

vi.mock('../../../settings/api/SettingsApi', () => ({
    settingsApi: {
        getEnvSettings: vi.fn(() => Promise.resolve({ WEB_UI_GROSS_YEAR_URL: 'https://custom.url' })),
    }
}));

describe('JobDetailPanels', () => {
    const props = { collapsedPanel: 'none' as const, onUpdate: vi.fn(), onOpenDuplicated: vi.fn(), onCloseDuplicated: vi.fn(), onSelectDuplicated: vi.fn(), onSelectLeftVersion: vi.fn() };

    beforeEach(() => {
        vi.resetAllMocks();
        vi.mocked(jobsApi.getAppliedJobsByCompany).mockResolvedValue([]);
        vi.mocked(jobsApi.getJob).mockImplementation(async id => createMockJob({ id, duplicated_id: null }));
        vi.mocked(skillsApi.getSkills).mockResolvedValue({ items: [], total: 0, page: 1, size: 100 });
    });

    it('offers to open the duplicate of the duplicated job', async () => {
        const selectedJob = createMockJob({ id: 1, duplicated_id: 2 });
        const duplicatedJob = createMockJob({ id: 2, title: 'Old duplicated', duplicated_id: '3' });
        renderWithProviders(<JobDetailPanels {...props} selectedJob={selectedJob} duplicatedJob={duplicatedJob} />);

        await waitFor(() => expect(screen.getByText('Old duplicated')).toBeInTheDocument());
        // The selected job hides its own button while the duplicated panel is open, so the only one belongs to the duplicated job.
        const buttons = screen.getAllByText('Open Duplicated');
        expect(buttons).toHaveLength(1);
        fireEvent.click(buttons[0]);
        expect(props.onOpenDuplicated).toHaveBeenCalledWith(3);
    });

    it('closes the comparison from the X of the duplicated panel', async () => {
        renderWithProviders(<JobDetailPanels {...props}
            selectedJob={createMockJob({ id: 1, duplicated_id: 2 })}
            duplicatedJob={createMockJob({ id: 2, title: 'Old duplicated', duplicated_id: null })} />);

        await waitFor(() => expect(screen.getByText('Old duplicated')).toBeInTheDocument());
        // Only the duplicated panel offers the X, since it is the one closing the comparison.
        fireEvent.click(screen.getByRole('button', { name: 'Close duplicated view' }));
        expect(props.onCloseDuplicated).toHaveBeenCalled();
    });

    it('closes the comparison with Escape', async () => {
        renderWithProviders(<JobDetailPanels {...props}
            selectedJob={createMockJob({ id: 1, duplicated_id: 2 })}
            duplicatedJob={createMockJob({ id: 2, title: 'Old duplicated', duplicated_id: null })} />);

        await waitFor(() => expect(screen.getByText('Old duplicated')).toBeInTheDocument());
        fireEvent.keyDown(window, { key: 'Escape' });
        expect(props.onCloseDuplicated).toHaveBeenCalled();
    });

    it('does not close the comparison with Escape while a modal is open or a field has focus', async () => {
        renderWithProviders(<JobDetailPanels {...props}
            selectedJob={createMockJob({ id: 1, duplicated_id: 2 })}
            duplicatedJob={createMockJob({ id: 2, title: 'Old duplicated', duplicated_id: null })} />);

        await waitFor(() => expect(screen.getByText('Old duplicated')).toBeInTheDocument());
        const input = document.createElement('input');
        document.body.appendChild(input);
        fireEvent.keyDown(input, { key: 'Escape' });
        input.remove();
        const modal = document.createElement('div');
        modal.className = 'modal-overlay';
        document.body.appendChild(modal);
        try { fireEvent.keyDown(window, { key: 'Escape' }); } finally { modal.remove(); }
        expect(props.onCloseDuplicated).not.toHaveBeenCalled();
    });

    it('hides the button when the duplicated job has no duplicate', async () => {
        const selectedJob = createMockJob({ id: 1, duplicated_id: 2 });
        const duplicatedJob = createMockJob({ id: 2, title: 'Old duplicated', duplicated_id: null });
        renderWithProviders(<JobDetailPanels {...props} selectedJob={selectedJob} duplicatedJob={duplicatedJob} />);

        await waitFor(() => expect(screen.getByText('Old duplicated')).toBeInTheDocument());
        expect(screen.queryByText('Open Duplicated')).not.toBeInTheDocument();
    });

    it('shows the duplicate history and walks back through it', async () => {
        const first = createMockJob({ id: 2, title: 'First duplicated', created: '2023-06-15T12:00:00' });
        const second = createMockJob({ id: 3, title: 'Second duplicated', created: '2023-06-16T12:00:00' });
        renderWithProviders(<JobDetailPanels {...props}
            selectedJob={createMockJob({ id: 1, title: 'Original', duplicated_id: 2, created: '2023-06-14T12:00:00' })}
            duplicatedJob={second} duplicatedHistory={[first, second]} />);

        await waitFor(() => expect(screen.getAllByText('Second duplicated').length).toBeGreaterThan(0));
        const breadcrumb = getAllBreadcrumbs()[1];
        // One label for the trail, then the created timestamps of each hop in the standard date/time format.
        expect(within(breadcrumb).getByText('Duplicated jobs')).toBeInTheDocument();
        expect(within(breadcrumb).getAllByText(/(1[456]\/6|6\/1[456])\/2023/)).toHaveLength(3);
        expect(within(breadcrumb).getAllByText(/12:00/)).toHaveLength(3);
        expect(within(breadcrumb).queryByText('Original job')).not.toBeInTheDocument();

        fireEvent.click(within(breadcrumb).getByTitle('Back to #2 First duplicated'));
        expect(props.onSelectDuplicated).toHaveBeenCalledWith(0);

        // The first crumb closes the duplicated view.
        fireEvent.click(within(breadcrumb).getByTitle('Back to #1 Original'));
        expect(props.onCloseDuplicated).toHaveBeenCalled();
        // The job on screen is the current hop, not a link back to itself.
        expect(within(breadcrumb).queryByTitle('Back to #3 Second duplicated')).not.toBeInTheDocument();
        // The left panel keeps showing its own version and its own trail, with the origin as the current crumb.
        expect(within(getAllBreadcrumbs()[0]).getByTitle('#1 Original')).toBeInTheDocument();
    });

    it('shows the duplicate trail in both panels and moves the left one through it', async () => {
        const first = createMockJob({ id: 2, title: 'First duplicated', created: '2023-06-15T12:00:00' });
        const second = createMockJob({ id: 3, title: 'Second duplicated', created: '2023-06-16T12:00:00' });
        renderWithProviders(<JobDetailPanels {...props}
            selectedJob={createMockJob({ id: 1, title: 'Original', duplicated_id: 2, created: '2023-06-14T12:00:00' })}
            duplicatedJob={second} duplicatedHistory={[first, second]} leftJob={first} />);

        await waitFor(() => expect(getAllBreadcrumbs()).toHaveLength(2));
        const [leftBreadcrumb, rightBreadcrumb] = getAllBreadcrumbs();
        // The left panel shows the first hop, so that crumb is plain text there.
        expect(within(leftBreadcrumb).queryByTitle('Back to #2 First duplicated')).not.toBeInTheDocument();
        // The right panel still shows the last hop.
        expect(within(rightBreadcrumb).queryByTitle('Back to #3 Second duplicated')).not.toBeInTheDocument();

        fireEvent.click(within(leftBreadcrumb).getByTitle('Back to #3 Second duplicated'));
        expect(props.onSelectLeftVersion).toHaveBeenCalledWith(second);
        fireEvent.click(within(leftBreadcrumb).getByTitle('Back to #1 Original'));
        expect(props.onSelectLeftVersion).toHaveBeenCalledWith(null);
        expect(props.onSelectDuplicated).not.toHaveBeenCalled();
    });
});
