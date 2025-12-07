// File: frontend/src/components/Calculator/Keypad.test.jsx
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import Keypad from './Keypad';

describe('Keypad', () => {
  const mockHandlers = {
    handleDigit: jest.fn(),
    handleDecimal: jest.fn(),
    handleOperation: jest.fn(),
    handleEquals: jest.fn(),
    handleClear: jest.fn(),
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders all digit buttons', () => {
    render(<Keypad {...mockHandlers} />);
    ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9'].forEach(digit => {
      expect(screen.getByRole('button', { name: digit })).toBeInTheDocument();
    });
  });

  it('renders all operator buttons', () => {
    render(<Keypad {...mockHandlers} />);
    ['÷', '×', '-', '+'].forEach(op => {
      expect(screen.getByRole('button', { name: op })).toBeInTheDocument();
    });
  });

  it('renders decimal, equals, and clear buttons', () => {
    render(<Keypad {...mockHandlers} />);
    expect(screen.getByRole('button', { name: '.' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '=' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'C' })).toBeInTheDocument();
  });

  it('calls handleDigit when a digit button is clicked', () => {
    render(<Keypad {...mockHandlers} />);
    fireEvent.click(screen.getByRole('button', { name: '7' }));
    expect(mockHandlers.handleDigit).toHaveBeenCalledTimes(1);
    expect(mockHandlers.handleDigit).toHaveBeenCalledWith('7');
  });

  it('calls handleDecimal when the decimal button is clicked', () => {
    render(<Keypad {...mockHandlers} />);
    fireEvent.click(screen.getByRole('button', { name: '.' }));
    expect(mockHandlers.handleDecimal).toHaveBeenCalledTimes(1);
  });

  it('calls handleOperation with correct value when an operator button is clicked', () => {
    render(<Keypad {...mockHandlers} />);
    fireEvent.click(screen.getByRole('button', { name: '+' }));
    expect(mockHandlers.handleOperation).toHaveBeenCalledTimes(1);
    expect(mockHandlers.handleOperation).toHaveBeenCalledWith('add');

    fireEvent.click(screen.getByRole('button', { name: '÷' }));
    expect(mockHandlers.handleOperation).toHaveBeenCalledWith('divide');
  });

  it('calls handleEquals when the equals button is clicked', () => {
    render(<Keypad {...mockHandlers} />);
    fireEvent.click(screen.getByRole('button', { name: '=' }));
    expect(mockHandlers.handleEquals).toHaveBeenCalledTimes(1);
  });

  it('calls handleClear when the clear button is clicked', () => {
    render(<Keypad {...mockHandlers} />);
    fireEvent.click(screen.getByRole('button', { name: 'C' }));
    expect(mockHandlers.handleClear).toHaveBeenCalledTimes(1);
  });
});