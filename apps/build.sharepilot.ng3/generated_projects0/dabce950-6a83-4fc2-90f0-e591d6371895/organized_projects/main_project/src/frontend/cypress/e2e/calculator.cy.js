// File: frontend/cypress/e2e/calculator.cy.js
/// <reference types="cypress" />

describe('Calculator End-to-End Tests', () => {
  beforeEach(() => {
    // Ensure the backend is running and the database is clean before each test
    // This might involve a custom Cypress command or a direct API call
    // For this example, we'll assume the backend is running and history is cleared
    cy.request('DELETE', 'http://localhost:5000/api/clear-history-for-tests').then(() => {
      cy.visit('/');
    });
  });

  it('should perform a basic addition and display the result', () => {
    cy.get('.Display_display__*').should('have.text', '0'); // Initial display

    cy.get('button').contains('5').click();
    cy.get('button').contains('+').click();
    cy.get('button').contains('3').click();
    cy.get('button').contains('=').click();

    cy.get('.Display_display__*').should('have.text', '8');
  });

  it('should perform a subtraction and update history', () => {
    cy.get('button').contains('1').click();
    cy.get('button').contains('0').click();
    cy.get('button').contains('-').click();
    cy.get('button').contains('4').click();
    cy.get('button').contains('=').click();

    cy.get('.Display_display__*').should('have.text', '6');

    // Verify history update
    cy.get('.History_historyList__* li').should('have.length', 1);
    cy.get('.History_historyList__* li').first().should('contain.text', '10 - 4 = 6');
  });

  it('should handle division by zero and display an error', () => {
    cy.get('button').contains('7').click();
    cy.get('button').contains('÷').click();
    cy.get('button').contains('0').click();
    cy.get('button').contains('=').click();

    cy.get('.Display_display__*').should('have.text', 'Error');
    cy.get('.CalculatorPage_errorMessage__*').should('be.visible').and('contain.text', 'Division by zero is not allowed.');
  });

  it('should chain multiple operations', () => {
    cy.get('button').contains('2').click();
    cy.get('button').contains('×').click();
    cy.get('button').contains('3').click();
    cy.get('button').contains('+').click(); // This should trigger 2*3=6
    cy.get('.Display_display__*').should('have.text', '6'); // Intermediate result

    cy.get('button').contains('4').click();
    cy.get('button').contains('=').click(); // This should trigger 6+4=10

    cy.get('.Display_display__*').should('have.text', '10');
    cy.get('.History_historyList__* li').should('have.length', 2);
    cy.get('.History_historyList__* li').first().should('contain.text', '6 + 4 = 10');
    cy.get('.History_historyList__* li').eq(1).should('contain.text', '2 × 3 = 6');
  });

  it('should clear the display and reset state', () => {
    cy.get('button').contains('1').click();
    cy.get('button').contains('+').click();
    cy.get('button').contains('2').click();
    cy.get('.Display_display__*').should('have.text', '2');

    cy.get('button').contains('C').click();
    cy.get('.Display_display__*').should('have.text', '0');
    cy.get('.CalculatorPage_errorMessage__*').should('not.exist'); // Error message should be cleared
  });

  it('should load history on page load', () => {
    // Perform a calculation first to ensure history exists
    cy.get('button').contains('1').click();
    cy.get('button').contains('+').click();
    cy.get('button').contains('1').click();
    cy.get('button').contains('=').click();
    cy.get('.Display_display__*').should('have.text', '2');

    // Reload the page
    cy.reload();

    // History should be reloaded from the backend
    cy.get('.History_historyList__* li').should('have.length', 1);
    cy.get('.History_historyList__* li').first().should('contain.text', '1 + 1 = 2');
  });
});