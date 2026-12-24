import React from 'react';
import type { Skill } from '../hooks/useLearnList';
import { useEditSkillForm } from '../hooks/useEditSkillForm';
import { SkillDescriptionField } from './SkillDescriptionField';
import { SkillLearningPathField } from './SkillLearningPathField';
import { SkillMetadataBadges } from './SkillMetadata';
import { SKILL_METADATA_ITEMS } from '../utils/skillMetadata';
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
    metadata, toggleMetadata,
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

  const header = (
    <>
      <h3>
        {isNewSkill ? 'Add New Skill' : isViewMode ? `Skill: ${skill.name}` : `Edit Skill: ${skill.name}`}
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
      className="skill-detail-modal"
      closeOnEscape
      closeOnOverlayClick
    >
      {skill.enrich_error && (
        <div id="skill-enrich-error" className="skill-enrich-error" role="alert">Enrich failed: {skill.enrich_error}</div>
      )}
      {isNewSkill && (
          <FormField id="skill-name-input" label="Skill Name" className="form-group">
              <input id="skill-name-input" name="skill-name" type="text" className="skill-input"
                  value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. React, Python, ..." autoFocus />
          </FormField>
      )}
      <div className="skill-top-fields">
        <FormField id="skill-category-input" label="Category" className="form-group">
          {isViewMode ? (
              <div style={{ padding: '8px 0', fontSize: '1rem' }}>{category || 'No category'}</div>
          ) : (
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                  <input id="skill-category-input" name="skill-category" type="text" className="skill-input"
                      value={category} onChange={(e) => setCategory(e.target.value)}
                      placeholder="e.g. Framework, Language, Tool..." />
                  {__AI_ENRICH_SKILL_ENABLED__ && !isNewSkill && (
                      <button type="button" className="btn-secondary"
                          style={{ fontSize: '0.8rem', padding: '4px 8px', whiteSpace: 'nowrap' }}
                          onClick={handleReviewCategory} disabled={isReviewingCategory || !name.trim()}>
                          {isReviewingCategory ? 'Suggesting...' : 'Suggest category'}
                      </button>
                  )}
              </div>
          )}
        </FormField>
        <FormField id="skill-metadata" label="Metadata" className="form-group">
          {isViewMode ? (
            <SkillMetadataBadges values={metadata} />
          ) : (
            <div className="skill-metadata-edit">
              {SKILL_METADATA_ITEMS.map((item) => {
                const active = metadata[item.key];
                return (
                  <div key={item.key} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <button
                      type="button"
                      className={`skill-meta-toggle ${active ? 'active' : 'inactive'} edit-toggle`}
                      title={`Toggle ${item.label}`}
                      onClick={() => toggleMetadata(item.key)}
                    >
                      <span className="skill-meta-toggle-icon">{item.icon}</span>
                      {item.label}: {active ? 'On' : 'Off'}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </FormField>
      </div>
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
