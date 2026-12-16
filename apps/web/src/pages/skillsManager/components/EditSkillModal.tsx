import React from 'react';
import type { Skill } from '../hooks/useLearnList';
import { useEditSkillForm } from '../hooks/useEditSkillForm';
import { SkillDescriptionField } from './SkillDescriptionField';
import { SkillLearningPathField } from './SkillLearningPathField';
import { FormField } from '../../common/components/core/FormField';
import { Modal } from '../../common/components/core/Modal';
import '../../common/components/core/Modal.css';
import './SkillDetailModal.css';

declare const __AI_ENRICH_SKILL_ENABLED__: boolean;

interface EditSkillModalProps {
  skill: Skill;
  onSave: (skill: Skill) => void;
  onUpdate?: (skill: Skill) => void;
  onClose: () => void;
  onNext?: () => void;
  onPrevious?: () => void;
  hasNext?: boolean;
  hasPrevious?: boolean;
  startInEditMode?: boolean;
}

export const EditSkillModal = ({ skill, onSave, onUpdate, onClose, onNext, onPrevious, hasNext, hasPrevious, startInEditMode = false }: EditSkillModalProps) => {
  const {
    name, setName,
    category, setCategory,
    description, setDescription,
    learningPath,
    newLinkInput, setNewLinkInput,
    isPolling,
    isReviewingCategory,
    isNewSkill,
    handleAddLink,
    handleRemoveLink,
    handleClearAllLinks,
    handleSave,
    handleAutoFill,
    handleReviewCategory,
    handleReload,
    handleLinkInputKeyDown
  } = useEditSkillForm({ skill, onSave, onUpdate });

  const [isViewMode, setIsViewMode] = React.useState(!isNewSkill && !startInEditMode);
  const [isExpanded, setIsExpanded] = React.useState(false);

  const header = (
    <>
      <h3>
        {isNewSkill 
          ? 'Add New Skill' 
          : isViewMode 
            ? `Skill: ${skill.name}` 
            : `Edit Skill: ${skill.name}`
        }
      </h3>
      <div style={{ display: 'flex', gap: '8px', marginLeft: '1rem' }}>
        {__AI_ENRICH_SKILL_ENABLED__ && (
          <button
            className="btn-secondary"
            style={{ fontSize: '0.8rem', padding: '4px 8px' }}
            onClick={handleAutoFill}
            disabled={isPolling || !name.trim()}
          >
            {isPolling ? 'Generating...' : 'Auto-fill with AI'}
          </button>
        )}
        <button
            className="btn-secondary"
            onClick={() => setIsExpanded(!isExpanded)}
            style={{ padding: '4px 8px', fontSize: '1.2rem', lineHeight: '1rem' }}
            title={isExpanded ? "Collapse" : "Expand"}
        >
            {isExpanded ? '↙' : '↗'}
        </button>
        {!isNewSkill && (
            <button 
                className="btn-secondary" 
                onClick={() => setIsViewMode(!isViewMode)}
                style={{ padding: '4px 8px', fontSize: '0.9rem' }}
            >
                {isViewMode ? 'Edit' : 'View'}
            </button>
        )}
        {!isNewSkill && (
          <button
            className="btn-secondary"
            style={{ padding: '4px 8px', fontSize: '1.2rem', lineHeight: '1rem' }}
            onClick={handleReload}
            title="Reload all skills"
          >
            ↻
          </button>
        )}
        {!isNewSkill && (
          <>
            <button
              className="btn-secondary"
              onClick={onPrevious}
              disabled={!hasPrevious}
              style={{ padding: '4px 8px', fontSize: '1.2rem', lineHeight: '1rem' }}
              title="Previous Skill"
            >
              ⏮
            </button>
            <button
              className="btn-secondary"
              onClick={onNext}
              disabled={!hasNext}
              style={{ padding: '4px 8px', fontSize: '1.2rem', lineHeight: '1rem' }}
              title="Next Skill"
            >
              ⏭
            </button>
          </>
        )}
      </div>
    </>
  );

  return (
    <Modal
      isOpen={true}
      onClose={onClose}
      header={header}
      className={`skill-detail-modal ${isExpanded ? 'expanded' : ''}`}
      closeOnEscape
      closeOnOverlayClick
    >
      {isNewSkill && (
          <FormField id="skill-name-input" label="Skill Name" className="form-group">
              <input
                  id="skill-name-input"
                  name="skill-name"
                  type="text"
                  className="skill-input"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. React, Python, ..."
                  autoFocus
              />
          </FormField>
      )}
      
      <FormField id="skill-category-input" label="Category" className="form-group">
        {isViewMode ? (
            <div style={{ padding: '8px 0', fontSize: '1rem' }}>{category || 'No category'}</div>
        ) : (
            <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                <input
                    id="skill-category-input"
                    name="skill-category"
                    type="text"
                    className="skill-input"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    placeholder="e.g. Framework, Language, Tool..."
                />
                {__AI_ENRICH_SKILL_ENABLED__ && !isNewSkill && (
                    <button
                        type="button"
                        className="btn-secondary"
                        style={{ fontSize: '0.8rem', padding: '4px 8px', whiteSpace: 'nowrap' }}
                        onClick={handleReviewCategory}
                        disabled={isReviewingCategory || !name.trim()}
                    >
                        {isReviewingCategory ? 'Suggesting...' : 'Suggest category'}
                    </button>
                )}
            </div>
        )}
      </FormField>

      <SkillDescriptionField
         description={description}
         setDescription={setDescription}
         isViewMode={isViewMode}
      />

      <SkillLearningPathField
        learningPath={learningPath}
        skillLearningPath={learningPath}
        isViewMode={isViewMode}
        newLinkInput={newLinkInput}
        setNewLinkInput={setNewLinkInput}
        handleAddLink={handleAddLink}
        handleRemoveLink={handleRemoveLink}
        handleClearAllLinks={handleClearAllLinks}
        handleLinkInputKeyDown={handleLinkInputKeyDown}
      />
      {!isViewMode && (
        <div className="modal-footer">
          <button className="btn-primary" onClick={handleSave}>{isNewSkill ? 'Create Skill' : 'Save Changes'}</button>
        </div>
      )}
    </Modal>
  );
};
