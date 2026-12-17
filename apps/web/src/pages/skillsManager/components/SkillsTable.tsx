import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import type { Skill } from '../hooks/useLearnList';
import { toSkillMetadataValues } from '../utils/skillMetadata';
import { SkillMetadataBadges } from './SkillMetadata';

interface SkillsTableProps {
  skills: Skill[];
  onEdit: (skill: Skill) => void;
  onRemove: (skillName: string) => void;
  onToggleDisabled: (skill: Skill) => void;
  onRemoveLearningPathLink: (skillName: string, linkIndex: number) => void;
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

export const SkillsTable = ({ skills, onEdit, onRemove, onToggleDisabled, onRemoveLearningPathLink }: SkillsTableProps) => {
  return (
    <div className="skills-table-container">
      <table className="skills-table">
        <thead>
          <tr>
            <th className="col-skill">Skill</th>
            <th className="col-desc">Description</th>
            <th className="col-links">Learning Path</th>
            <th className="col-actions">Actions</th>
          </tr>
        </thead>
        <tbody>
          {skills.map((skill) => (
            <tr
              key={skill.name}
              className={`skill-row ${skill.disabled ? 'disabled' : ''}`}>
              <td>
                <span className="skill-name text-no-wrap">{skill.name}</span>
                {skill.category && (
                    <div style={{ fontSize: '0.8em', color: '#888', marginTop: '2px' }}>
                        {skill.category}
                    </div>
                )}
                <SkillMetadataBadges values={toSkillMetadataValues(skill)} />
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
    </div>
  );
};
