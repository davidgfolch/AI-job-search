interface SkillsBulkActionsProps {
  selectedCount: number;
  onDelete: () => void;
  onUnverify: () => void;
  onResetCategory: () => void;
  onClear: () => void;
}

export const SkillsBulkActions = ({ selectedCount, onDelete, onUnverify, onResetCategory, onClear }: SkillsBulkActionsProps) => {
  if (selectedCount === 0) return null;
  return (
    <div className="bulk-actions">
      <span className="bulk-count">{selectedCount} selected</span>
      <button className="btn-secondary" onClick={onDelete}>Delete selected</button>
      <button className="btn-secondary" onClick={onUnverify}>Set verified=0</button>
      <button className="btn-secondary" onClick={onResetCategory}>Reset category</button>
      <button className="btn-secondary" onClick={onClear}>Clear selection</button>
    </div>
  );
};
