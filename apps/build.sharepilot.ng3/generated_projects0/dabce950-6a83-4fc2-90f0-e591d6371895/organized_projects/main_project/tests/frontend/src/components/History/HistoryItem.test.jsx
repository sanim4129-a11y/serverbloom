// File: frontend/src/components/History/HistoryItem.test.jsx
import React from 'react';
import { render, screen } from '@testing-library/react';
import HistoryItem from './HistoryItem';

describe('HistoryItem', () => {
  const mockCalculation = {
    id: '123',
    operand1: 10,
    operand2: 5,
    operation: 'add',
    result: 15,
    timestamp: '2023-11-20T10:00:00.000Z',
  };

  it('renders the calculation expression and result', () => {
    render(<HistoryItem calculation={mockCalculation} />);
    expect(screen.getByText('10 + 5 =')).toBeInTheDocument();
    expect(screen.getByText('15')).toBeInTheDocument();
  });

  it('renders the formatted timestamp', () => {
    render(<HistoryItem calculation={mockCalculation} />);
    // Adjusting for locale-specific date formatting, checking for parts
    const timestampElement = screen.getByText(/2023/);
    expect(timestampElement).toBeInTheDocument();
    expect(timestampElement).toHaveTextContent(/10:00:00 AM|10:00:00/); // Handles AM/PM or 24hr format
  });

  it('uses correct symbol for subtraction', () => {
    const subCalc = { ...mockCalculation, operation: 'subtract', result: 5 };
    render(<HistoryItem calculation={subCalc} />);
    expect(screen.getByText('10 - 5 =')).toBeInTheDocument();
  });

  it('uses correct symbol for multiplication', () => {
    const mulCalc = { ...mockCalculation, operation: 'multiply', result: 50 };
    render(<HistoryItem calculation={mulCalc} />);
    expect(screen.getByText('10 × 5 =')).toBeInTheDocument();
  });

  it('uses correct symbol for division', () => {
    const divCalc = { ...mockCalculation, operation: 'divide', result: 2 };
    render(<HistoryItem calculation={divCalc} />);
    expect(screen.getByText('10 ÷ 5 =')).toBeInTheDocument();
  });

  it('handles unknown operation gracefully', () => {
    const unknownOpCalc = { ...mockCalculation, operation: 'modulo', result: 0 };
    render(<HistoryItem calculation={unknownOpCalc} />);
    expect(screen.getByText('10 modulo 5 =')).toBeInTheDocument();
  });
});