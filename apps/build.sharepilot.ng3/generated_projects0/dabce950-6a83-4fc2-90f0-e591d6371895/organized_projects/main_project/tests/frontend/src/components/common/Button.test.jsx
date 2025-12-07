// File: frontend/src/components/common/Button.test.jsx
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import Button from './Button';

describe('Button', () => {
  it('renders with the correct value', () => {
    render(<Button value="5" onClick={() => {}} />);
    expect(screen.getByRole('button', { name: '5' })).toBeInTheDocument();
  });

  it('calls onClick with its value when clicked', () => {
    const handleClick = jest.fn();
    render(<Button value="+" onClick={handleClick} />);
    fireEvent.click(screen.getByRole('button', { name: '+' }));
    expect(handleClick).toHaveBeenCalledTimes(1);
    expect(handleClick).toHaveBeenCalledWith('+');
  });

  it('applies custom className', () => {
    render(<Button value="C" onClick={() => {}} className="clear-button" />);
    const button = screen.getByRole('button', { name: 'C' });
    expect(button).toHaveClass('clear-button');
  });

  it('has type="button" by default', () => {
    render(<Button value="1" onClick={() => {}} />);
    expect(screen.getByRole('button')).toHaveAttribute('type', 'button');
  });

  it('can have a custom type', () => {
    render(<Button value="Submit" onClick={() => {}} type="submit" />);
    expect(screen.getByRole('button')).toHaveAttribute('type', 'submit');
  });
});