import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { SkillsManagerFilters } from '../SkillsManagerFilters';
import type { SkillMetadataFilterValues } from '../../utils/skillMetadata';

const defaultValues: SkillMetadataFilterValues = { verified: 'all', ai_enriched: 'all', enrich_requested: 'all', disabled: 'all' };

const renderFilters = (props: Partial<Parameters<typeof SkillsManagerFilters>[0]> = {}) => {
  const onToggleMetadata = vi.fn();
  const onCategoryChange = vi.fn();
  const onAutoLoadMoreChange = vi.fn();
  const onNameFilterChange = vi.fn();
  const onLongNamesOnlyToggle = vi.fn();
  const utils = render(
    <SkillsManagerFilters
      filterValues={defaultValues}
      onToggleMetadata={onToggleMetadata}
      category=""
      onCategoryChange={onCategoryChange}
      autoLoadMore={true}
      onAutoLoadMoreChange={onAutoLoadMoreChange}
      isFetchingNextPage={false}
      nameFilter=""
      onNameFilterChange={onNameFilterChange}
      longNamesOnly={false}
      onLongNamesOnlyToggle={onLongNamesOnlyToggle}
      loadedCount={2}
      totalCount={10}
      {...props}
    />
  );
  return { ...utils, onToggleMetadata, onCategoryChange, onAutoLoadMoreChange, onNameFilterChange, onLongNamesOnlyToggle };
};

describe('SkillsManagerFilters', () => {
  it('renders category select defaulting to All Categories', () => {
    renderFilters();
    expect(screen.getByLabelText('Category')).toBeInTheDocument();
    expect(screen.getByDisplayValue('All Categories')).toBeInTheDocument();
  });

  it('calls onCategoryChange when category changes', () => {
    const { onCategoryChange } = renderFilters();
    fireEvent.change(screen.getByLabelText('Category'), { target: { value: 'Programming' } });
    expect(onCategoryChange).toHaveBeenCalledWith('Programming');
  });

  it("renders the 'Load all skills' checkbox checked by default", () => {
    const { onAutoLoadMoreChange } = renderFilters();
    const checkbox = screen.getByLabelText('Load all skills');
    expect(checkbox).toBeChecked();
    expect(screen.getByText('Load all skills (2/10)')).toBeInTheDocument();
    fireEvent.click(checkbox);
    expect(onAutoLoadMoreChange).toHaveBeenCalledWith(false);
  });

  it('renders the spinner while fetching the next page', () => {
    renderFilters({ isFetchingNextPage: true });
    expect(screen.getByText('·', { exact: true })).toBeInTheDocument();
  });

  it('renders the search by name input and calls onNameFilterChange', () => {
    const { onNameFilterChange } = renderFilters();
    const input = screen.getByLabelText('Search by name');
    fireEvent.change(input, { target: { value: 'react' } });
    expect(onNameFilterChange).toHaveBeenCalledWith('react');
  });

  it('renders the more than 3 words button and calls onLongNamesOnlyToggle', () => {
    const { onLongNamesOnlyToggle } = renderFilters();
    const button = screen.getByRole('button', { name: 'Names > 3 words' });
    fireEvent.click(button);
    expect(onLongNamesOnlyToggle).toHaveBeenCalled();
  });

  it('marks the more than 3 words button pressed when active', () => {
    renderFilters({ longNamesOnly: true });
    expect(screen.getByRole('button', { name: 'Names > 3 words' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('renders each metadata toggle', () => {
    renderFilters();
    expect(screen.getByTitle('Toggle Verified filter: All')).toBeInTheDocument();
    expect(screen.getByTitle('Toggle AI enriched filter: All')).toBeInTheDocument();
    expect(screen.getByTitle('Toggle AI requested filter: All')).toBeInTheDocument();
    expect(screen.getByTitle('Toggle Disabled filter: All')).toBeInTheDocument();
  });
});
