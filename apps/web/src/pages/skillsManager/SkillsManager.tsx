import { useState, useMemo } from 'react';
import { useLearnList, type Skill } from './hooks/useLearnList';
import { SkillsTable } from './components/SkillsTable';
import { EditSkillModal } from './components/EditSkillModal';
import { SkillsManagerFilters } from './components/SkillsManagerFilters';
import type { SkillMetadataFilterValues } from './utils/skillMetadata';
import { generateSkillsMarkdown, normalizeName } from './utils/skillUtils';
import { downloadFile } from '../common/utils/fileUtils';
import ReactMarkdownCustom from '../common/components/core/ReactMarkdownCustom';
import PageHeader from '../common/components/PageHeader';
import ConfirmModal from '../common/components/core/ConfirmModal';
import { useConfirmationModal } from '../common/hooks/useConfirmationModal';
import './SkillsManager.css';

const SkillsManager = () => {
  const [filterValues, setFilterValues] = useState<SkillMetadataFilterValues>({
    verified: 'all',
    ai_enriched: 'all',
    enrich_requested: 'all',
    disabled: 'all',
  });
  const [category, setCategory] = useState<string>('');
  const [autoLoadMore, setAutoLoadMore] = useState(true);

  const filters = useMemo(() => ({
    verified: filterValues.verified === 'all' ? undefined : filterValues.verified === 'on',
    ai_enriched: filterValues.ai_enriched === 'all' ? undefined : filterValues.ai_enriched === 'on',
    enrich_requested: filterValues.enrich_requested === 'all' ? undefined : filterValues.enrich_requested === 'on',
    disabled: filterValues.disabled === 'all' ? undefined : filterValues.disabled === 'on',
    category: category || undefined,
  }), [filterValues, category]);

  const { learnList, removeSkill, saveSkill, updateSkill, isLoading, error, fetchNextPage, hasNextPage, isFetchingNextPage, total } = useLearnList(
    filters,
    { autoLoadMore }
  );
  const [editingSkill, setEditingSkill] = useState<Skill | null>(null);
  const [viewMode, setViewMode] = useState<'table' | 'markdown'>('table');
  const confirmationModal = useConfirmationModal();

  const handleMetadataToggle = (key: 'verified' | 'ai_enriched' | 'enrich_requested' | 'disabled') => {
    setFilterValues((prev: SkillMetadataFilterValues) => {
      const current = prev[key];
      const next: 'on' | 'off' | 'all' = current === 'all' ? 'on' : current === 'on' ? 'off' : 'all';
      return { ...prev, [key]: next };
    });
  };

  const handleRemove = (skill: string) => {
    confirmationModal.confirm(`Delete "${skill}" from the database?`, () => {
      removeSkill(skill);
    });
  };

  const handleToggleDisabled = (skill: Skill) => {
    updateSkill(skill.name, { disabled: !skill.disabled });
  };

  const handleRemoveLearningPathLink = (skillName: string, linkIndex: number) => {
    const skill = learnList.find(s => s.name === skillName);
    if (!skill) return;
    const newLearningPath = skill.learningPath.filter((_, i) => i !== linkIndex);
    updateSkill(skillName, { learningPath: newLearningPath });
  };

  const saveEdit = (skill: Skill) => {
      saveSkill(skill);
      setEditingSkill(null);
  };

  const handleAddSkill = () => {
      setEditingSkill({
          name: '',
          description: '',
          learningPath: [],
      });
  };

  const editingIndex = editingSkill?.name
      ? learnList.findIndex(s => normalizeName(s.name) === normalizeName(editingSkill.name))
      : -1;
  const hasPrevious = editingIndex > 0;
  const hasNext = editingIndex !== -1 && editingIndex < learnList.length - 1;

  const handlePrevious = () => {
      if (hasPrevious) setEditingSkill(learnList[editingIndex - 1]);
  };

  const handleNext = () => {
      if (hasNext) setEditingSkill(learnList[editingIndex + 1]);
  };

  const handleExport = () => {
    const markdown = generateSkillsMarkdown(learnList);
    downloadFile(markdown, 'my-skills.md', 'text/markdown');
  };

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
        />

        <div className="actions-group">
          <button
            className="btn-secondary"
            onClick={handleExport}
            disabled={!learnList.length}
            title="Export to Markdown"
          >
              Export
          </button>
          <button
              className="btn-secondary"
              onClick={() => setViewMode(prev => prev === 'table' ? 'markdown' : 'table')}
              disabled={!learnList.length}
              title={viewMode === 'table' ? "Show Markdown" : "Show Table"}
          >
              {viewMode === 'table' ? 'View MD' : 'View Table'}
          </button>
          <button className="btn-primary" onClick={handleAddSkill}>
              + Add Skill
          </button>
        </div>

      {error && <div className="error-message" style={{ color: 'red', margin: '10px 0' }}>{error}</div>}
      {isLoading && <div className="loading-indicator">Loading skills...</div>}

      {!isLoading && learnList.length === 0 ? (
        <div className="empty-state">
          <p>No skills in your learn list yet.</p>
        </div>
      ) : (
        viewMode === 'table' ? (
          <SkillsTable
            skills={learnList}
            onEdit={setEditingSkill}
            onRemove={handleRemove}
            onToggleDisabled={handleToggleDisabled}
            onRemoveLearningPathLink={handleRemoveLearningPathLink}
            onLoadMore={fetchNextPage}
            hasMore={hasNextPage}
            isLoadingMore={isFetchingNextPage}
            total={total}
            autoLoadMore={autoLoadMore}
          />
        ) : (
          <div className="markdown-view">
            <ReactMarkdownCustom>{generateSkillsMarkdown(learnList)}</ReactMarkdownCustom>
          </div>
        )
      )}

      {editingSkill && (
        <EditSkillModal
          skill={editingSkill}
          onSave={saveEdit}
          onUpdate={(skill) => updateSkill(skill.name, skill)} // Used for autofill updates
          onClose={() => setEditingSkill(null)}
          onNext={handleNext}
          onPrevious={handlePrevious}
          hasNext={hasNext}
          hasPrevious={hasPrevious}
        />
      )}

      <ConfirmModal
        isOpen={confirmationModal.isOpen}
        message={confirmationModal.message}
        onConfirm={confirmationModal.handleConfirm}
        onCancel={confirmationModal.close}
      />
    </div>
    </>
  );
};

export default SkillsManager;
