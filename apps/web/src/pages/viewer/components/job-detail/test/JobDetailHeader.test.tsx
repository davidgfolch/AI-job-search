import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import JobDetailHeader from '../JobDetailHeader';
import type { Job } from '../../../api/ViewerApi';
import { ShortcutsContext, defaultValue } from '../../../shortcutsContext';

describe('JobDetailHeader', () => {
  const mockJob: Job = {
    id: 1,
    title: 'Software Engineer',
    url: 'https://example.com/job',
  } as Job;

  const renderWithContext = (modifierPressed = false) =>
    render(
      <ShortcutsContext.Provider value={{ ...defaultValue(), modifierPressed }}>
        <JobDetailHeader job={mockJob} />
      </ShortcutsContext.Provider>
    );

  it('renders job title as link', () => {
    render(<JobDetailHeader job={mockJob} />);
    const link = screen.getByRole('link', { name: 'Software Engineer' });
    expect(link).toHaveAttribute('href', 'https://example.com/job');
  });

  it('includes the open URL shortcut in the link tooltip', () => {
    render(<JobDetailHeader job={mockJob} />);
    expect(screen.getByRole('link', { name: 'Software Engineer' })).toHaveAttribute('title', 'Open job URL — Alt+O');
  });

  it('shows open URL shortcut badge when modifier is held', () => {
    renderWithContext(true);
    expect(screen.getByText('Alt+O')).toBeInTheDocument();
  });

  it('does not show open URL shortcut badge by default', () => {
    renderWithContext(false);
    expect(screen.queryByText('Alt+O')).not.toBeInTheDocument();
  });

  it('shows detail focus shortcut badge when modifier is held', () => {
    renderWithContext(true);
    expect(screen.getByText('Alt+J')).toBeInTheDocument();
  });

  it('does not show detail focus shortcut badge by default', () => {
    renderWithContext(false);
    expect(screen.queryByText('Alt+J')).not.toBeInTheDocument();
  });

  it('does not render buttons when callbacks not provided', () => {
    render(<JobDetailHeader job={mockJob} />);
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('closes the duplicated view from the X button', () => {
    const onClose = vi.fn();
    render(<JobDetailHeader job={mockJob} onClose={onClose} />);
    fireEvent.click(screen.getByRole('button', { name: 'Close duplicated view' }));
    expect(onClose).toHaveBeenCalled();
  });

  it('opens the only duplicated job from its button', () => {
    const onOpenDuplicated = vi.fn();
    render(<JobDetailHeader job={{ ...mockJob, duplicated_id: 7 } as Job} onOpenDuplicated={onOpenDuplicated} />);
    fireEvent.click(screen.getByRole('button', { name: 'Open Duplicated' }));
    expect(onOpenDuplicated).toHaveBeenCalledWith(7);
  });

  it('lists the duplicate chain with status badges and without titles', () => {
    const onOpenDuplicated = vi.fn();
    const duplicatedJobs: Job[] = [
      { id: 2, title: 'Old one', created: '2024-05-01 10:00:00', applied: true, interview: true } as Job,
      { id: 3, title: 'Old two', created: '2024-06-02', flagged: true } as Job,
    ];
    render(<JobDetailHeader job={{ ...mockJob, duplicated_id: 2 } as Job} duplicatedJobs={duplicatedJobs} onOpenDuplicated={onOpenDuplicated} />);

    expect(screen.queryByRole('button', { name: 'Open Duplicated' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Open Duplicated (2)' }));

    expect(screen.getByRole('listbox', { name: 'Open duplicated job' })).toBeInTheDocument();
    expect(screen.getByText('Applied')).toBeInTheDocument();
    expect(screen.getByText('Interview')).toBeInTheDocument();
    expect(screen.getByText('Flagged')).toBeInTheDocument();
    expect(screen.getByText('2024-05-01')).toBeInTheDocument();
    expect(screen.queryByText(/Old one/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Old two/)).not.toBeInTheDocument();
    expect(screen.queryByText(/#\d/)).not.toBeInTheDocument();

    fireEvent.click(screen.getAllByRole('option')[1]);
    expect(onOpenDuplicated).toHaveBeenCalledWith(3, duplicatedJobs);
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
  });

  it('opens the duplicate chain path up to the selected job', () => {
    const onOpenDuplicated = vi.fn();
    const duplicatedJobs: Job[] = [{ id: 2 } as Job, { id: 3 } as Job, { id: 4 } as Job];
    render(<JobDetailHeader job={{ ...mockJob, duplicated_id: 2 } as Job} duplicatedJobs={duplicatedJobs} onOpenDuplicated={onOpenDuplicated} />);

    fireEvent.click(screen.getByRole('button', { name: 'Open Duplicated (3)' }));
    fireEvent.click(screen.getAllByRole('option')[1]);

    expect(onOpenDuplicated).toHaveBeenCalledWith(3, duplicatedJobs.slice(0, 2));
  });

  it('closes the duplicated picker with Escape', () => {
    const onOpenDuplicated = vi.fn();
    render(<JobDetailHeader job={{ ...mockJob, duplicated_id: 2 } as Job} duplicatedJobs={[{ id: 2 } as Job, { id: 3 } as Job]} onOpenDuplicated={onOpenDuplicated} />);

    fireEvent.click(screen.getByRole('button', { name: 'Open Duplicated (2)' }));
    fireEvent.keyDown(screen.getByRole('listbox'), { key: 'Escape' });

    expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
    expect(onOpenDuplicated).not.toHaveBeenCalled();
  });
});