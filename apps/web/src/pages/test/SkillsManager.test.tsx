import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import SkillsManager from '../skillsManager/SkillsManager';
import * as useLearnListHook from '../skillsManager/hooks/useLearnList';
import { 
    initialSkills, 
    setupLearnListMock, 
    mockRemoveSkill,
    mockRemoveSkills,
    mockSaveSkill,
    mockUpdateSkill,
    mockUpdateSkills,
    MockEditSkillModal 
} from './SkillsManager.test.utils';
import type { ComponentProps } from 'react';

// Mock the hook
vi.mock('../skillsManager/hooks/useLearnList', () => ({
  useLearnList: vi.fn(),
}));

// Mock the Modal
vi.mock('../skillsManager/components/EditSkillModal', () => ({
  EditSkillModal: (props: ComponentProps<typeof MockEditSkillModal>) => MockEditSkillModal(props)
}));

describe('SkillsManager', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setupLearnListMock(useLearnListHook);
  });

  describe('Rendering', () => {
    it.each([
        ['filled', initialSkills, 'React', true],
        ['empty', [], 'No skills in your learn list yet', false]
    ])('renders %s state correctly', (_, skills, expectedText, hasTable) => {
        setupLearnListMock(useLearnListHook, skills);
        render(<SkillsManager />);
        expect(screen.getByText(new RegExp(expectedText, 'i'))).toBeInTheDocument();
        if (hasTable) {
            expect(screen.getByRole('table')).toBeInTheDocument();
        } else {
            expect(screen.queryByRole('table')).not.toBeInTheDocument();
        }
    });

    it('filters skills by name', () => {
        render(<SkillsManager />);
        fireEvent.change(screen.getByLabelText('Search by name'), { target: { value: 'type' } });
        expect(screen.getByText('TypeScript')).toBeInTheDocument();
        expect(screen.queryByText('React')).not.toBeInTheDocument();
    });

    it('filters skills by any of multiple terms', () => {
        render(<SkillsManager />);
        fireEvent.change(screen.getByLabelText('Search by name'), { target: { value: 'react | type' } });
        expect(screen.getByText('React')).toBeInTheDocument();
        expect(screen.getByText('TypeScript')).toBeInTheDocument();
        expect(screen.queryByText('Node.js')).not.toBeInTheDocument();
    });

    it('shows only names with more than 3 words when the button is active', () => {
        setupLearnListMock(useLearnListHook, [
            { name: 'React', description: '', learningPath: [] },
            { name: 'Machine Learning With Python', description: '', learningPath: [] },
        ]);
        render(<SkillsManager />);
        fireEvent.click(screen.getByRole('button', { name: 'Names > 3 words' }));
        expect(screen.getByText('Machine Learning With Python')).toBeInTheDocument();
        expect(screen.queryByText('React')).not.toBeInTheDocument();
    });

    it('toggles between table and markdown view', () => {
        render(<SkillsManager />);
        const toggleButton = screen.getByText('View MD');
        
        // Initial State
        expect(toggleButton).toBeInTheDocument();
        expect(screen.getByRole('table')).toBeInTheDocument();
        
        // Switch to MD
        fireEvent.click(toggleButton);
        expect(screen.getByText('View Table')).toBeInTheDocument();
        expect(screen.queryByRole('table')).not.toBeInTheDocument();
        expect(screen.getByRole('heading', { level: 1, name: /My Skills/i })).toBeInTheDocument();
        
        // Switch back
        fireEvent.click(screen.getByText('View Table'));
        expect(screen.getByRole('table')).toBeInTheDocument();
    });
  });

  describe('Interactions', () => {
      it('calls removeSkill only after confirmation', () => {
        render(<SkillsManager />);
        fireEvent.click(screen.getAllByTitle('Delete Skill')[0]);
        expect(mockRemoveSkill).not.toHaveBeenCalled();
        fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
        expect(mockRemoveSkill).toHaveBeenCalledWith('React');
      });

      it('does not remove the skill when confirmation is cancelled', () => {
        render(<SkillsManager />);
        fireEvent.click(screen.getAllByTitle('Delete Skill')[0]);
        fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
        expect(mockRemoveSkill).not.toHaveBeenCalled();
      });

      it('toggles a skill disabled state', () => {
        render(<SkillsManager />);
        fireEvent.click(screen.getAllByTitle('Disable Skill')[0]);
        expect(mockUpdateSkill).toHaveBeenCalledWith('React', { disabled: true });
      });

      it('deletes selected skills in one bulk call after confirmation', () => {
        render(<SkillsManager />);
        fireEvent.click(screen.getByLabelText('Select React'));
        fireEvent.click(screen.getByLabelText('Select Node.js'));
        fireEvent.click(screen.getByRole('button', { name: 'Delete selected' }));
        expect(mockRemoveSkills).not.toHaveBeenCalled();
        fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
        expect(mockRemoveSkills).toHaveBeenCalledTimes(1);
        expect(mockRemoveSkills).toHaveBeenCalledWith(['React', 'Node.js']);
      });

      it('sets verified=0 for selected skills in one bulk call', () => {
        render(<SkillsManager />);
        fireEvent.click(screen.getByLabelText('Select React'));
        fireEvent.click(screen.getByRole('button', { name: 'Set verified=0' }));
        expect(mockUpdateSkills).toHaveBeenCalledWith(['React'], { verified: false });
      });

      it('resets category for selected skills in one bulk call', () => {
        render(<SkillsManager />);
        fireEvent.click(screen.getByLabelText('Select React'));
        fireEvent.click(screen.getByRole('button', { name: 'Reset category' }));
        expect(mockUpdateSkills).toHaveBeenCalledWith(['React'], { category: '' });
      });
  });

  describe('Modal Operations', () => {
      it('opens modal on edit click and saves changes', () => {
        // Setup with one skill
        setupLearnListMock(useLearnListHook, [initialSkills[0]]); 
        render(<SkillsManager />);
        
        fireEvent.click(screen.getByTitle('Edit Skill'));
        
        const textarea = screen.getByDisplayValue('Frontend Lib');
        fireEvent.change(textarea, { target: { value: 'New Desc' } });
        fireEvent.click(screen.getByText('Save Changes'));
        
        expect(mockSaveSkill).toHaveBeenCalledWith(expect.objectContaining({
          name: 'React',
          description: 'New Desc'
        }));
      });

      it('opens modal on add skill click and creates new skill', () => {
        setupLearnListMock(useLearnListHook, []);
        render(<SkillsManager />);

        fireEvent.click(screen.getByText('+ Add Skill'));
        
        fireEvent.change(screen.getByPlaceholderText('Skill Name'), { target: { value: 'New Skill' } });
        fireEvent.click(screen.getByText('Create Skill'));

        expect(mockSaveSkill).toHaveBeenCalledWith(expect.objectContaining({
          name: 'New Skill',
          description: ''
        }));
      });
  });
});
