// File: frontend/src/hooks/useCalculator.test.js
import { renderHook, act, waitFor } from '@testing-library/react';
import useCalculator from './useCalculator';
import * as calculatorApi from '../api/calculatorApi';

// Mock the API calls
jest.mock('../api/calculatorApi', () => ({
  calculate: jest.fn(),
  getHistory: jest.fn(),
}));

describe('useCalculator', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    calculatorApi.getHistory.mockResolvedValue([]); // Default empty history
  });

  it('initializes with default values', () => {
    const { result } = renderHook(() => useCalculator());
    expect(result.current.displayValue).toBe('0');
    expect(result.current.history).toEqual([]);
    expect(result.current.historyLoading).toBe(false);
    expect(result.current.historyError).toBe(null);
    expect(result.current.calculationError).toBe(null);
  });

  it('fetches history on mount', async () => {
    const mockHistory = [{ id: '1', result: 10 }];
    calculatorApi.getHistory.mockResolvedValue(mockHistory);

    const { result } = renderHook(() => useCalculator());

    expect(result.current.historyLoading).toBe(true); // Initial loading state
    await waitFor(() => expect(result.current.historyLoading).toBe(false));
    expect(result.current.history).toEqual(mockHistory);
    expect(calculatorApi.getHistory).toHaveBeenCalledTimes(1);
  });

  it('handles digit input correctly', () => {
    const { result } = renderHook(() => useCalculator());

    act(() => result.current.handleDigit('1'));
    expect(result.current.displayValue).toBe('1');

    act(() => result.current.handleDigit('2'));
    expect(result.current.displayValue).toBe('12');
  });

  it('handles decimal input correctly', () => {
    const { result } = renderHook(() => useCalculator());

    act(() => result.current.handleDigit('1'));
    act(() => result.current.handleDecimal());
    expect(result.current.displayValue).toBe('1.');

    act(() => result.current.handleDecimal()); // Should not add another decimal
    expect(result.current.displayValue).toBe('1.');

    act(() => result.current.handleDigit('5'));
    expect(result.current.displayValue).toBe('1.5');
  });

  it('handles clear operation', () => {
    const { result } = renderHook(() => useCalculator());

    act(() => {
      result.current.handleDigit('1');
      result.current.handleOperation('add');
      result.current.handleDigit('2');
      result.current.handleClear();
    });

    expect(result.current.displayValue).toBe('0');
    expect(result.current.calculationError).toBe(null);
  });

  it('performs addition correctly via API', async () => {
    calculatorApi.calculate.mockResolvedValue({
      id: 'new-id', operand1: 10, operand2: 5, operation: 'add', result: 15, timestamp: 'now'
    });
    calculatorApi.getHistory.mockResolvedValueOnce([]).mockResolvedValueOnce([{ id: 'new-id', result: 15 }]);

    const { result } = renderHook(() => useCalculator());

    act(() => result.current.handleDigit('1'));
    act(() => result.current.handleDigit('0'));
    act(() => result.current.handleOperation('add'));
    act(() => result.current.handleDigit('5'));
    await act(async () => {
      result.current.handleEquals();
    });

    expect(calculatorApi.calculate).toHaveBeenCalledWith(10, 5, 'add');
    expect(result.current.displayValue).toBe('15');
    expect(result.current.calculationError).toBe(null);
    expect(calculatorApi.getHistory).toHaveBeenCalledTimes(2); // Initial fetch + after calculation
    await waitFor(() => expect(result.current.history).toEqual([{ id: 'new-id', result: 15 }]));
  });

  it('handles calculation error from API', async () => {
    const apiError = { error: 'Division by zero', details: ['operand2: Division by zero is not allowed.'] };
    calculatorApi.calculate.mockRejectedValue({ response: { data: apiError } });

    const { result } = renderHook(() => useCalculator());

    act(() => result.current.handleDigit('1'));
    act(() => result.current.handleOperation('divide'));
    act(() => result.current.handleDigit('0'));
    await act(async () => {
      result.current.handleEquals();
    });

    expect(result.current.displayValue).toBe('Error');
    expect(result.current.calculationError).toBe('operand2: Division by zero is not allowed.');
  });

  it('chains operations correctly', async () => {
    calculatorApi.calculate
      .mockResolvedValueOnce({ id: 'id1', operand1: 10, operand2: 5, operation: 'add', result: 15, timestamp: 't1' })
      .mockResolvedValueOnce({ id: 'id2', operand1: 15, operand2: 2, operation: 'multiply', result: 30, timestamp: 't2' });
    calculatorApi.getHistory.mockResolvedValue([]); // Keep history simple for this test

    const { result } = renderHook(() => useCalculator());

    act(() => result.current.handleDigit('1'));
    act(() => result.current.handleDigit('0')); // currentInput = "10"
    act(() => result.current.handleOperation('add')); // previousInput = "10", operation = "add", waitingForNewInput = true
    act(() => result.current.handleDigit('5')); // currentInput = "5", waitingForNewInput = false
    await act(async () => {
      result.current.handleOperation('multiply'); // Should trigger calculation (10+5) then set new operation
    });

    expect(calculatorApi.calculate).toHaveBeenCalledWith(10, 5, 'add');
    expect(result.current.displayValue).toBe('15'); // Result of 10+5
    expect(result.current.calculationError).toBe(null);

    act(() => result.current.handleDigit('2')); // currentInput = "2"
    await act(async () => {
      result.current.handleEquals(); // Should trigger calculation (15*2)
    });

    expect(calculatorApi.calculate).toHaveBeenCalledWith(15, 2, 'multiply');
    expect(result.current.displayValue).toBe('30');
  });
});