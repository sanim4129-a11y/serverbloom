import { evaluateExpression } from '../app.js'; // Assuming app.js will have the evaluation logic

export function createCalculatorComponent() {
    const calculatorDiv = document.createElement('div');
    calculatorDiv.className = 'calculator';

    const displayDiv = document.createElement('div');
    displayDiv.className = 'calculator-display';
    displayDiv.textContent = '0'; // Initial display value
    calculatorDiv.appendChild(displayDiv);

    const buttonsDiv = document.createElement('div');
    buttonsDiv.className = 'calculator-buttons';
    calculatorDiv.appendChild(buttonsDiv);

    const buttonLayout = [
        { text: 'AC', className: 'clear' }, { text: '+/-', className: 'operator' }, { text: '%', className: 'operator' }, { text: '/', className: 'operator' },
        { text: '7' }, { text: '8' }, { text: '9' }, { text: '*', className: 'operator' },
        { text: '4' }, { text: '5' }, { text: '6' }, { text: '-', className: 'operator' },
        { text: '1' }, { text: '2' }, { text: '3' }, { text: '+', className: 'operator' },
        { text: '0' }, { text: '.', className: '' }, { text: '=', className: 'equals' }
    ];

    let currentInput = '0';
    let previousInput = '';
    let operator = null;
    let resetDisplay = false;

    const updateDisplay = () => {
        displayDiv.textContent = currentInput;
    };

    const handleNumberClick = (number) => {
        if (resetDisplay) {
            currentInput = number;
            resetDisplay = false;
        } else {
            currentInput = currentInput === '0' ? number : currentInput + number;
        }
        updateDisplay();
    };

    const handleDecimalClick = () => {
        if (resetDisplay) {
            currentInput = '0.';
            resetDisplay = false;
        } else if (!currentInput.includes('.')) {
            currentInput += '.';
        }
        updateDisplay();
    };

    const handleOperatorClick = (op) => {
        if (operator && !resetDisplay) {
            // If there's a pending operation and user clicks another operator, evaluate first
            handleEqualsClick();
            previousInput = currentInput;
        } else if (!resetDisplay) {
            previousInput = currentInput;
        }
        operator = op;
        resetDisplay = true;
        updateDisplay(); // Update display to show current number before operator is applied
    };

    const handleEqualsClick = async () => {
        if (operator && previousInput !== '') {
            const expression = `${previousInput} ${operator} ${currentInput}`;
            try {
                const result = await evaluateExpression(expression);
                currentInput = String(result);
                previousInput = '';
                operator = null;
                resetDisplay = true;
                updateDisplay();
            } catch (error) {
                currentInput = 'Error';
                previousInput = '';
                operator = null;
                resetDisplay = true;
                updateDisplay();
                console.error('Calculation error:', error);
            }
        }
    };

    const handleClearClick = () => {
        currentInput = '0';
        previousInput = '';
        operator = null;
        resetDisplay = false;
        updateDisplay();
    };

    const handleSignChangeClick = () => {
        currentInput = String(parseFloat(currentInput) * -1);
        updateDisplay();
    };

    const handlePercentageClick = () => {
        currentInput = String(parseFloat(currentInput) / 100);
        updateDisplay();
    };

    buttonLayout.forEach(button => {
        const btn = document.createElement('button');
        btn.className = `calculator-button ${button.className || ''}`.trim();
        btn.textContent = button.text;
        btn.setAttribute('aria-label', `Calculator button ${button.text}`);

        btn.addEventListener('click', () => {
            const value = button.text;
            if (!isNaN(value) || value === '0') {
                handleNumberClick(value);
            } else if (value === '.') {
                handleDecimalClick();
            } else if (value === 'AC') {
                handleClearClick();
            } else if (value === '+/-') {
                handleSignChangeClick();
            } else if (value === '%') {
                handlePercentageClick();
            } else if (value === '=') {
                handleEqualsClick();
            } else { // Operators
                handleOperatorClick(value);
            }
        });
        buttonsDiv.appendChild(btn);
    });

    return calculatorDiv;
}
