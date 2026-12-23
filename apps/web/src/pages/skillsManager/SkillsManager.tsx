import { useState, useMemo, useCallback } from 'react';
import { useLearnList, type Skill } from './hooks/useLearnList';
import { useSkillSelection } from './hooks/useSkillSelection';
import { useBulkSkillActions } from './hooks/useBulkSkillActions';
import { SkillsTable } from './components/SkillsTable';
import { EditSkillModal } from './components/EditSkillModal';
import { SkillsManagerFilters } from './components/SkillsManagerFilters';
import { SkillsBulkActions } from './components/SkillsBulkActions';
import type { SkillMetadataFilterValues } from './utils/skillMetadata';
import { generateSkillsMarkdown, normalizeName } from './utils/skillUtils';
import { downloadFile } from '../common/utils/fileUtils';
import ReactMarkdownCustom from '../common/components/core/ReactMarkdownCustom';
import PageHeader from '../common/components/PageHeader';
import ConfirmModal from '../common/components/core/ConfirmModal';
import { useConfirmationModal } from '../common/hooks/useConfirmationModal';
import './SkillsManager.css';

const SkillsManager = () => {
  const [filterValues, setFilterValues] = useState<SkillMetadataFilterValues>({ verified: 'all', ai_enriched: 'all', enrich_requested: 'all', disabled: 'all' });
  const [category, setCategory] = useState<string>('');
  const [nameFilter, setNameFilter] = useState<string>('');
  const [longNamesOnly, setLongNamesOnly] = useState(false);
  const [autoLoadMore, setAutoLoadMore] = useState(true);

  const filters = useMemo(() => ({
    verified: filterValues.verified === 'all' ? undefined : filterValues.verified === 'on',
    ai_enriched: filterValues.ai_enriched === 'all' ? undefined : filterValues.ai_enriched === 'on',
    enrich_requested: filterValues.enrich_requested === 'all' ? undefined : filterValues.enrich_requested === 'on',
    disabled: filterValues.disabled === 'all' ? undefined : filterValues.disabled === 'on',
    category: category || undefined,
  }), [filterValues, category]);

  const { learnList, removeSkill, removeSkills, saveSkill, updateSkill, updateSkills, isLoading, error, fetchNextPage, hasNextPage, isFetchingNextPage, total } = useLearnList(filters, { autoLoadMore });
  const filteredList = useMemo(() => {
    const terms = nameFilter.toLowerCase().split(/[|,]/).map(t => t.trim()).filter(Boolean);
    return learnList.filter(skill => (!terms.length || terms.some(t => skill.name.toLowerCase().includes(t)))
      && (!longNamesOnly || skill.name.trim().split(/\s+/).filter(Boolean).length > 3));
  }, [learnList, nameFilter, longNamesOnly]);

  const [editingSkill, setEditingSkill] = useState<Skill | null>(null);
  const [viewMode, setViewMode] = useState<'table' | 'markdown'>('table');
  const confirmationModal = useConfirmationModal();
  const selection = useSkillSelection();
  const { confirm } = confirmationModal;
  const { selectedNames, toggleSelect, toggleSelectAll, clearSelection } = selection;
  const bulk = useBulkSkillActions({ learnList, selectedNames, removeSkills, updateSkills, confirm, clearSelection });

  const handleMetadataToggle = (key: 'verified' | 'ai_enriched' | 'enrich_requested' | 'disabled') => {
    setFilterValues((prev: SkillMetadataFilterValues) => {
      const current = prev[key];
      const next: 'on' | 'off' | 'all' = current === 'all' ? 'on' : current === 'on' ? 'off' : 'all';
      return { ...prev, [key]: next };
    });
  };

  const handleRemove = useCallback((skill: string) => {
    confirm(`Delete "${skill}" from the database?`, () => { removeSkill(skill); });
  }, [confirm, removeSkill]);

  const handleToggleDisabled = useCallback((skill: Skill) => {
    updateSkill(skill.name, { disabled: !skill.disabled });
  }, [updateSkill]);

  const handleRemoveLearningPathLink = useCallback((skillName: string, linkIndex: number) => {
    const skill = learnList.find(s => s.name === skillName);
    if (!skill) return;
    updateSkill(skillName, { learningPath: skill.learningPath.filter((_, i) => i !== linkIndex) });
  }, [learnList, updateSkill]);

  const handleToggleSelectAll = useCallback((checked: boolean) => toggleSelectAll(filteredList.map(s => s.name), checked), [filteredList, toggleSelectAll]);

  const saveEdit = (skill: Skill) => { saveSkill(skill); setEditingSkill(null); };
  const handleAddSkill = () => { setEditingSkill({ name: '', description: '', learningPath: [] }); };

  const editingIndex = editingSkill?.name ? filteredList.findIndex(s => normalizeName(s.name) === normalizeName(editingSkill.name)) : -1;
  const hasPrevious = editingIndex > 0;
  const hasNext = editingIndex !== -1 && editingIndex < filteredList.length - 1;
  const handlePrevious = () => { if (hasPrevious) setEditingSkill(filteredList[editingIndex - 1]); };
  const handleNext = () => { if (hasNext) setEditingSkill(filteredList[editingIndex + 1]); };

  const handleExport = () => { downloadFile(generateSkillsMarkdown(learnList), 'my-skills.md', 'text/markdown'); };

  return (
    <>
    <PageHeader title="Skills Manager" />
    <div className="skills-manager">
        <SkillsManagerFilters
          filterValues={filterValues}
          onToggleMetadata={handleMetadataToggle}
          category={category}
          onCategoryChange={setCategory}
          autoLoadMore={autoLoadMore}
          onAutoLoadMoreChange={setAutoLoadMore}
          isFetchingNextPage={isFetchingNextPage}
          nameFilter={nameFilter}
          onNameFilterChange={setNameFilter}
          longNamesOnly={longNamesOnly}
          onLongNamesOnlyToggle={() => setLongNamesOnly(prev => !prev)}
          loadedCount={learnList.length}
          totalCount={total}
        />

        <div className="actions-group">
          <button className="btn-secondary" onClick={handleExport} disabled={!learnList.length} title="Export to Markdown">Export</button>
          <button className="btn-secondary" onClick={() => setViewMode(prev => prev === 'table' ? 'markdown' : 'table')} disabled={!learnList.length} title={viewMode === 'table' ? "Show Markdown" : "Show Table"}>{viewMode === 'table' ? 'View MD' : 'View Table'}</button>
          <button className="btn-primary" onClick={handleAddSkill}>+ Add Skill</button>
        </div>

        <SkillsBulkActions selectedCount={bulk.selectedSkills.length} onDelete={bulk.deleteSelected} onUnverify={bulk.unverifySelected} onResetCategory={bulk.resetCategorySelected} onClear={selection.clearSelection} />

      {error && <div className="error-message" style={{ color: 'red', margin: '10px 0' }}>{error}</div>}
      {isLoading && <div className="loading-indicator">Loading skills...</div>}

      {!isLoading && filteredList.length === 0 ? (
        <div className="empty-state">
          <p>{learnList.length === 0 ? 'No skills in your learn list yet.' : 'No skills match the current filters.'}</p>
        </div>
      ) : (
        viewMode === 'table' ? (
          <SkillsTable
            skills={filteredList}
            onEdit={setEditingSkill}
            onRemove={handleRemove}
            onToggleDisabled={handleToggleDisabled}
            onRemoveLearningPathLink={handleRemoveLearningPathLink}
            onLoadMore={fetchNextPage}
            hasMore={hasNextPage}
            isLoadingMore={isFetchingNextPage}
            total={total}
            autoLoadMore={autoLoadMore}
            selectedNames={selectedNames}
            onToggleSelect={toggleSelect}
            onToggleSelectAll={handleToggleSelectAll}
          />
        ) : (
          <div className="markdown-view">
            <ReactMarkdownCustom>{generateSkillsMarkdown(filteredList)}</ReactMarkdownCustom>
          </div>
        )
      )}

      {editingSkill && (
        <EditSkillModal
          skill={editingSkill}
          onSave={saveEdit}
          onUpdate={(skill) => updateSkill(skill.name, skill)}
          onClose={() => setEditingSkill(null)}
          onNext={handleNext}
          onPrevious={handlePrevious}
          hasNext={hasNext}
          hasPrevious={hasPrevious}
        />
      )}

      <ConfirmModal isOpen={confirmationModal.isOpen} message={confirmationModal.message} onConfirm={confirmationModal.handleConfirm} onCancel={confirmationModal.close} />
    </div>
    </>
  );
};

export default SkillsManager;
