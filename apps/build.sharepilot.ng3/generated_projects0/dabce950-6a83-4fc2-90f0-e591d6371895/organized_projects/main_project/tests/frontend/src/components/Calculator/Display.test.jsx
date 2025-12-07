// File: frontend/src/components/Calculator/Display.test.jsx
import React from 'react';
import { render, screen } from '@testing-library/react';
import Display from './Display';

describe('Display', () => {
  it('renders the provided value', () => {
    render(<Display value="123.45" />);
    expect(screen.getByText('123.45')).toBeInTheDocument();
  });

  it('renders "0" when value is "0"', () => {
    render(<Display value="0" />);
    expect(screen.getByText('0')).toBeInTheDocument();
  });

  it('renders negative numbers correctly', () => {
    render(<Display value="-789" />);
    expect(screen.getByText('-789')).toBeInTheDocument();
  });

  it('renders long numbers correctly', () => {
    const longNumber = "123456789012345";
    render(<Display value={longNumber} />);
    expect(screen.getByText(longNumber)).toBeInTheDocument();
  });
});