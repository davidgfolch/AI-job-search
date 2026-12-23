import { useState, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import type { Skill } from '../hooks/useLearnList';
import { toSkillMetadataValues } from '../utils/skillMetadata';
import { SkillMetadataBadges } from './SkillMetadata';
import { useAutoLoadMore } from '../../viewer/hooks/useAutoLoadMore';

interface SkillsTableProps {
  skills: Skill[];
  onEdit: (skill: Skill) => void;
  onRemove: (skillName: string) => void;
  onToggleDisabled: (skill: Skill) => void;
  onRemoveLearningPathLink: (skillName: string, linkIndex: number) => void;
  onLoadMore?: () => void;
  hasMore?: boolean;
  isLoadingMore?: boolean;
  total?: number;
  autoLoadMore?: boolean;
  selectedNames?: Set<string>;
  onToggleSelect?: (skillName: string) => void;
  onToggleSelectAll?: (checked: boolean) => void;
}

const SkillDescriptionCell = ({ description }: { description: string }) => {
  const [expanded, setExpanded] = useState(false);

  return (
    <div
      className={`read-only-text ${expanded ? 'expanded' : ''}`}
      onClick={() => setExpanded(!expanded)}
      title={expanded ? "Click to collapse" : "Click to expand"}
    >
      <ReactMarkdown>{description}</ReactMarkdown>
    </div>
  );
};

export const SkillsTable = ({ skills, onEdit, onRemove, onToggleDisabled, onRemoveLearningPathLink, onLoadMore, hasMore, isLoadingMore, total, autoLoadMore, selectedNames = new Set(), onToggleSelect, onToggleSelectAll }: SkillsTableProps) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const sentinelRef = useRef<HTMLDivElement>(null);
  const allSelected = skills.length > 0 && skills.every(skill => selectedNames.has(skill.name));
  const someSelected = skills.some(skill => selectedNames.has(skill.name));

  // Always call useAutoLoadMore in the same order (hook rule) —
  // it will be a no-op when autoLoadMore is true because hasMore and onLoadMore
  // are set to values that short-circuit the scroll-loading logic.
  useAutoLoadMore({
    contentRef: containerRef,
    sentinelRef,
    itemCount: skills.length,
    hasMore: autoLoadMore ? false : !!hasMore && !!total && skills.length < total,
    isLoading: autoLoadMore ? false : !!isLoadingMore,
    onLoadMore: autoLoadMore ? undefined : onLoadMore,
  });

  return (
    <div className="skills-table-container" ref={containerRef}>
      <table className="skills-table">
        <thead>
          <tr>
            <th className="col-select">
              <input
                type="checkbox"
                aria-label="Select all skills"
                checked={allSelected}
                ref={(el) => { if (el) el.indeterminate = someSelected && !allSelected; }}
                onChange={(e) => onToggleSelectAll?.(e.target.checked)}
              />
            </th>
            <th className="col-skill">Skill</th>
            <th className="col-desc">Description</th>
            <th className="col-links">Learning Path</th>
            <th className="col-actions">Actions</th>
          </tr>
        </thead>
        <tbody>
          {skills.map((skill, index) => (
            <tr
              key={skill.name}
              className={`skill-row ${skill.disabled ? 'disabled' : ''}${selectedNames.has(skill.name) ? ' selected' : ''}`}>
              <td className="select-cell">
                <input
                  type="checkbox"
                  aria-label={`Select ${skill.name}`}
                  checked={selectedNames.has(skill.name)}
                  onChange={() => onToggleSelect?.(skill.name)}
                />
              </td>
              <td>
                <span className="skill-name">{skill.name}</span>
                {skill.category && (
                  <div style={{ fontSize: '0.8em', color: '#888', marginTop: '2px' }}>
                    {skill.category}
                  </div>
                )}
                <SkillMetadataBadges values={toSkillMetadataValues(skill)} />
                {skill.enrich_error && (
                  <span id={`skill-enrich-error-${index}`} className="skill-meta-badge skill-meta-error" title={skill.enrich_error} aria-label={`Enrich failed: ${skill.enrich_error}`}>⚠</span>
                )}
              </td>
              <td>
                <SkillDescriptionCell description={skill.description} />
              </td>
              <td>
                <div className="links-list read-only">
                  {skill.learningPath && skill.learningPath.map((link, i) => (
                    <div key={i} className="link-item">
                      <a href={link.url} target="_blank" rel="noopener noreferrer" className="link-url text-no-wrap">
                        {link.url}
                      </a>
                      <span className="link-source" title={`Source: ${link.source}`}>{link.source}</span>
                      <button
                        className="btn-icon delete link-remove"
                        onClick={(e) => {
                          e.stopPropagation();
                          onRemoveLearningPathLink(skill.name, i);
                        }}
                        title="Remove link"
                      >
                        ×
                      </button>
                    </div>
                  ))}
                </div>
              </td>
              <td className="actions-cell">
                <button
                  className="btn-icon edit"
                  onClick={() => onEdit(skill)}
                  title="Edit Skill">
                  ✎
                </button>
                <button
                  className="btn-icon toggle-disabled"
                  onClick={() => onToggleDisabled(skill)}
                  title={skill.disabled ? "Enable Skill" : "Disable Skill"}>
                  {skill.disabled ? '▶' : '⏸'}
                </button>
                <button
                  className="btn-icon delete"
                  onClick={() => onRemove(skill.name)}
                  title="Delete Skill">
                  ×
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {/* Stable bottom-of-list marker. It must not be a table row: a row that gets replaced when a
          page is appended would leave the IntersectionObserver watching a mid-list element. */}
      <div ref={sentinelRef} className="skills-table-sentinel" aria-hidden="true" />
    </div>
  );
};
