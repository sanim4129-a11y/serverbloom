// File: frontend/src/components/History/History.test.jsx
import React from 'react';
import { render, screen } from '@testing-library/react';
import History from './History';

describe('History', () => {
  const mockHistory = [
    { id: '1', operand1: 1, operand2: 2, operation: 'add', result: 3, timestamp: '2023-11-20T10:00:00Z' },
    { id: '2', operand1: 5, operand2: 3, operation: 'subtract', result: 2, timestamp: '2023-11-20T10:01:00Z' },
  ];

  it('renders history items when provided', () => {
    render(<History history={mockHistory} loading={false} error={null} />);
    expect(screen.getByText('Calculation History')).toBeInTheDocument();
    expect(screen.getByText('1 + 2 =')).toBeInTheDocument();
    expect(screen.getByText('5 - 3 =')).toBeInTheDocument();
  });

  it('renders loading message when loading is true', () => {
    render(<History history={[]} loading={true} error={null} />);
    expect(screen.getByText('Loading history...')).toBeInTheDocument();
    expect(screen.queryByText('No calculations yet.')).not.toBeInTheDocument();
  });

  it('renders error message when error is provided', () => {
    const errorMessage = 'Failed to fetch history';
    render(<History history={[]} loading={false} error={errorMessage} />);
    expect(screen.getByText(`Error: ${errorMessage}`)).toBeInTheDocument();
    expect(screen.queryByText('No calculations yet.')).not.toBeInTheDocument();
  });

  it('renders "No calculations yet" message when history is empty and not loading/error', () => {
    render(<History history={[]} loading={false} error={null} />);
    expect(screen.getByText('No calculations yet. Start calculating!')).toBeInTheDocument();
  });

  it('does not render loading or error messages when history is present', () => {
    render(<History history={mockHistory} loading={true} error="Error" />);
    expect(screen.queryByText('Loading history...')).not.toBeInTheDocument();
    expect(screen.queryByText(/Error:/)).not.toBeInTheDocument();
    expect(screen.getByText('1 + 2 =')).toBeInTheDocument(); // Still renders history
  });
});