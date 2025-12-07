// File: frontend/src/components/Calculator/CalculatorPage.test.jsx
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import CalculatorPage from './CalculatorPage';
import * as useCalculatorHook from '../../hooks/useCalculator';

// Mock the useCalculator hook to control its behavior
jest.mock('../../hooks/useCalculator');

describe('CalculatorPage', () => {
  const mockUseCalculator = {
    displayValue: '0',
    history: [],
    historyLoading: false,
    historyError: null,
    calculationError: null,
    handleDigit: jest.fn(),
    handleDecimal: jest.fn(),
    handleOperation: jest.fn(),
    handleEquals: jest.fn(),
    handleClear: jest.fn(),
  };

  beforeEach(() => {
    jest.clearAllMocks();
    useCalculatorHook.default.mockReturnValue(mockUseCalculator);
  });

  it('renders the calculator title', () => {
    render(<CalculatorPage />);
    expect(screen.getByText('Simple Calculator')).toBeInTheDocument();
  });

  it('renders the Display component with current displayValue', () => {
    mockUseCalculator.displayValue = '123';
    render(<CalculatorPage />);
    expect(screen.getByText('123')).toBeInTheDocument();
  });

  it('renders the Keypad component and passes handlers', () => {
    render(<CalculatorPage />);
    // Check for a few key buttons to ensure Keypad is rendered
    expect(screen.getByRole('button', { name: '7' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '+' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '=' })).toBeInTheDocument();

    // Simulate clicking a digit and verify handler is called
    fireEvent.click(screen.getByRole('button', { name: '7' }));
    expect(mockUseCalculator.handleDigit).toHaveBeenCalledWith('7');
  });

  it('renders the History component and passes props', () => {
    mockUseCalculator.history = [{ id: '1', operand1: 1, operand2: 1, operation: 'add', result: 2, timestamp: '2023-01-01T00:00:00Z' }];
    mockUseCalculator.historyLoading = true;
    mockUseCalculator.historyError = 'Failed';

    render(<CalculatorPage />);
    expect(screen.getByText('Calculation History')).toBeInTheDocument();
    expect(screen.getByText('Loading history...')).toBeInTheDocument();
    expect(screen.getByText('1 + 1 =')).toBeInTheDocument(); // HistoryItem should be rendered
  });

  it('displays calculation error message when present', () => {
    mockUseCalculator.calculationError = 'Division by zero is not allowed.';
    render(<CalculatorPage />);
    expect(screen.getByText('Division by zero is not allowed.')).toBeInTheDocument();
  });

  it('interacts with the calculator logic through the hook', async () => {
    // Reset mock to simulate a full flow
    useCalculatorHook.default.mockRestore();
    const { result } = renderHook(() => useCalculatorHook.default());

    // Mock API calls for this specific test
    calculatorApi.calculate.mockResolvedValue({
      id: 'new-calc', operand1: 10, operand2: 5, operation: 'add', result: 15, timestamp: 'now'
    });
    calculatorApi.getHistory.mockResolvedValueOnce([]).mockResolvedValueOnce([{ id: 'new-calc', result: 15 }]);

    render(<CalculatorPage />);

    // Simulate user input
    fireEvent.click(screen.getByRole('button', { name: '1' }));
    fireEvent.click(screen.getByRole('button', { name: '0' }));
    fireEvent.click(screen.getByRole('button', { name: '+' }));
    fireEvent.click(screen.getByRole('button', { name: '5' }));

    // Display should show '5' as current input
    expect(screen.getByText('5')).toBeInTheDocument();

    // Click equals
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: '=' }));
    });

    // Display should show result
    expect(screen.getByText('15')).toBeInTheDocument();
    expect(calculatorApi.calculate).toHaveBeenCalledWith(10, 5, 'add');

    // History should be updated
    await waitFor(() => {
      expect(screen.getByText('10 + 5 =')).toBeInTheDocument();
      expect(screen.getByText('15')).toBeInTheDocument();
    });
  });
});