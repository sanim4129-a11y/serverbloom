import pytest
from playwright.sync_api import Page, expect, sync_playwright
import os

# Define the base URL for the frontend application
# This can be configured via environment variable or a fixture for more complex setups
FRONTEND_BASE_URL = os.getenv("FRONTEND_BASE_URL", "http://localhost:25000")

@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {
        **browser_context_args,
        "ignore_https_errors": True,
    }

@pytest.fixture(scope="function", autouse=True)
def page(playwright):
    browser = playwright.chromium.launch()
    page = browser.new_page()
    page.goto(FRONTEND_BASE_URL)
    yield page
    browser.close()

def click_buttons(page: Page, *buttons):
    for button_text in buttons:
        # Handle special buttons with different aria-labels or class names
        if button_text == '=':
            page.locator("button.equals").click()
        elif button_text == 'AC':
            page.locator("button.clear").click()
        elif button_text == '+/-':
            page.locator("button[aria-label='toggle sign']").click()
        elif button_text == '%':
            page.locator("button[aria-label='percentage']").click()
        else:
            page.locator(f"button:has-text('{button_text}')").click()

def get_display_text(page: Page) -> str:
    return page.locator('.calculator-display').text_content()

# --- Test Cases ---

def test_initial_display(page: Page):
    expect(page.locator('.calculator-display')).to_have_text('0')

def test_number_input(page: Page):
    click_buttons(page, '7', '8', '9')
    expect(page.locator('.calculator-display')).to_have_text('789')

def test_add_operation(page: Page):
    click_buttons(page, '5', '+', '3', '=')
    expect(page.locator('.calculator-display')).to_have_text('8')

def test_subtract_operation(page: Page):
    click_buttons(page, '1', '0', '-', '4', '=')
    expect(page.locator('.calculator-display')).to_have_text('6')

def test_multiply_operation(page: Page):
    click_buttons(page, '6', '*', '7', '=')
    expect(page.locator('.calculator-display')).to_have_text('42')

def test_divide_operation(page: Page):
    click_buttons(page, '1', '0', '/', '2', '=')
    expect(page.locator('.calculator-display')).to_have_text('5')

def test_clear_all(page: Page):
    click_buttons(page, '1', '2', '+', '3', 'AC')
    expect(page.locator('.calculator-display')).to_have_text('0')

def test_decimal_input(page: Page):
    click_buttons(page, '1', '.', '2', '+', '0', '.', '3', '=')
    expect(page.locator('.calculator-display')).to_have_text('1.5')

def test_chained_operations(page: Page):
    click_buttons(page, '2', '+', '3', '*', '4', '=') # (2+3)*4 = 20 (assuming left-to-right or immediate execution)
    expect(page.locator('.calculator-display')).to_have_text('20')

def test_toggle_sign(page: Page):
    click_buttons(page, '5', '+/-')
    expect(page.locator('.calculator-display')).to_have_text('-5')
    click_buttons(page, '+/-')
    expect(page.locator('.calculator-display')).to_have_text('5')

def test_percentage(page: Page):
    click_buttons(page, '5', '0', '%')
    expect(page.locator('.calculator-display')).to_have_text('0.5')
    click_buttons(page, 'AC')
    click_buttons(page, '1', '0', '0', '*', '1', '0', '%', '=') # 100 * 0.10 = 10
    expect(page.locator('.calculator-display')).to_have_text('10')

def test_division_by_zero_alert(page: Page):
    page.on("dialog", lambda dialog: dialog.accept())
    click_buttons(page, '1', '0', '/', '0', '=')
    # After accepting the alert, the display should be cleared to '0'
    expect(page.locator('.calculator-display')).to_have_text('0')

def test_multiple_decimal_points_ignored(page: Page):
    click_buttons(page, '1', '.', '2', '.', '3')
    expect(page.locator('.calculator-display')).to_have_text('1.23')

def test_operator_change(page: Page):
    click_buttons(page, '5', '+', '3', '-', '1', '=') # 5+3-1 = 7
    expect(page.locator('.calculator-display')).to_have_text('7')

def test_negative_number_addition(page: Page):
    click_buttons(page, '5', '+', '+/-', '3', '=') # 5 + (-3) = 2
    expect(page.locator('.calculator-display')).to_have_text('2')

def test_large_number_input(page: Page):
    click_buttons(page, '1', '2', '3', '4', '5', '6', '7', '8', '9', '0')
    expect(page.locator('.calculator-display')).to_have_text('1234567890')
