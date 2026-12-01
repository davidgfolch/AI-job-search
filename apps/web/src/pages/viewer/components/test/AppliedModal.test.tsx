import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AppliedModal from '../AppliedModal';

// Mock IntersectionObserver for useAutoResizeTextArea
globalThis.IntersectionObserver = vi.fn(function(this: object) {
    return { observe: vi.fn(), unobserve: vi.fn(), disconnect: vi.fn() };
}) as unknown as typeof IntersectionObserver;

describe('AppliedModal', () => {
    const defaultProps = {
        isOpen: true,
        defaultComment: '',
        onConfirm: vi.fn(),
        onCancel: vi.fn(),
    };

    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('should not render when isOpen is false', () => {
        render(<AppliedModal {...defaultProps} isOpen={false} />);
        expect(screen.queryByText('Mark as Applied')).not.toBeInTheDocument();
    });

    it('should render modal when isOpen is true', () => {
        render(<AppliedModal {...defaultProps} />);
        expect(screen.getByText('Mark as Applied')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Enter comment...')).toBeInTheDocument();
        expect(screen.getByText('Mark applied+comment')).toBeInTheDocument();
        expect(screen.getByText('Just mark applied')).toBeInTheDocument();
        expect(screen.getByText('Press Enter to save comment, Esc to apply without comment. Close or click outside to cancel.')).toBeInTheDocument();
    });

    it('should display default comment in textarea', () => {
        render(<AppliedModal {...defaultProps} />);
        const textarea = screen.getByPlaceholderText('Enter comment...');
        expect(textarea).toHaveValue('');
    });

    it('should call onConfirm with comment when Mark applied+comment button is clicked', () => {
        const mockConfirm = vi.fn();
        render(<AppliedModal {...defaultProps} onConfirm={mockConfirm} />);
        
        const okButton = screen.getByText('Mark applied+comment');
        fireEvent.click(okButton);
        
        expect(mockConfirm).toHaveBeenCalledWith(true, '');
    });

    it('should call onConfirm without comment when Just mark applied button is clicked', () => {
        const mockConfirm = vi.fn();
        render(<AppliedModal {...defaultProps} onConfirm={mockConfirm} />);
        
        const justApplyButton = screen.getByText('Just mark applied');
        fireEvent.click(justApplyButton);
        
        expect(mockConfirm).toHaveBeenCalledWith(false, '');
    });

    it('should cancel without marking applied when the close button is clicked', () => {
        const mockConfirm = vi.fn();
        const mockOnCancel = vi.fn();
        render(<AppliedModal {...defaultProps} onConfirm={mockConfirm} onCancel={mockOnCancel} />);
        
        fireEvent.click(screen.getByRole('button', { name: 'Close' }));
        
        expect(mockOnCancel).toHaveBeenCalledTimes(1);
        expect(mockConfirm).not.toHaveBeenCalled();
    });

    it('should call onConfirm with edited comment when user modifies text', () => {
        const mockConfirm = vi.fn();
        render(<AppliedModal {...defaultProps} onConfirm={mockConfirm} />);
        
        const textarea = screen.getByPlaceholderText('Enter comment...');
        fireEvent.change(textarea, { target: { value: '- applied with custom note' } });
        
        const okButton = screen.getByText('Mark applied+comment');
        fireEvent.click(okButton);
        
        expect(mockConfirm).toHaveBeenCalledWith(true, '- applied with custom note');
    });

    it('should call onCancel when overlay is clicked', () => {
        const mockOnCancel = vi.fn();
        render(<AppliedModal {...defaultProps} onCancel={mockOnCancel} />);
        
        const overlay = screen.getByText('Mark as Applied').closest('.modal-overlay');
        fireEvent.click(overlay!);
        
        expect(mockOnCancel).toHaveBeenCalled();
    });

    it('should confirm with Enter key', () => {
        const mockConfirm = vi.fn();
        render(<AppliedModal {...defaultProps} onConfirm={mockConfirm} />);
        
        fireEvent.keyDown(document, { key: 'Enter' });
        
        expect(mockConfirm).toHaveBeenCalledWith(true, '');
    });

    it('should apply job without comment with Escape key', () => {
        const mockConfirm = vi.fn();
        render(<AppliedModal {...defaultProps} onConfirm={mockConfirm} />);
        
        fireEvent.keyDown(document, { key: 'Escape' });
        
        expect(mockConfirm).toHaveBeenCalledWith(true, '');
    });

    it('should not confirm with Enter key when Shift+Enter is pressed', () => {
        const mockConfirm = vi.fn();
        render(<AppliedModal {...defaultProps} onConfirm={mockConfirm} />);
        
        fireEvent.keyDown(document, { key: 'Enter', shiftKey: true });
        
        expect(mockConfirm).not.toHaveBeenCalled();
    });

    it('should focus textarea when modal opens', async () => {
        render(<AppliedModal {...defaultProps} />);
        
        const textarea = screen.getByPlaceholderText('Enter comment...');
        await waitFor(() => expect(textarea).toHaveFocus());
    });
});