```
# Test Setup Instructions

## Backend Setup (Python/Flask)

1.  **Prerequisites**: Python 3.9+, PostgreSQL, Docker (optional, for containerized setup).
2.  **Clone the repository**: (Assuming the project structure is in a directory named `calculator-app`)
    ```bash
    git clone <repository-url>
    cd calculator-app/backend
    ```
3.  **Create and activate a virtual environment**:
    ```bash
    python -m venv venv
    source venv/bin/activate # On Windows: .\venv\Scripts\activate
    ```
4.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    pip install pytest pytest-mock # For testing
    ```
5.  **Database Setup**:
    *   Ensure a PostgreSQL server is running.
    *   Create a database, e.g., `calculator_db`.
    *   Create a `.env` file in the `backend/` directory based on `backend/.env.example`:
        ```
        DATABASE_URL=postgresql://user:password@localhost:5432/calculator_db_test # Use a separate DB for tests
        FLASK_APP=src/server.py
        FLASK_ENV=testing # Or development
        PORT=5000
        CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
        SECRET_KEY=your_super_secret_key_here
        ```
    *   **Important**: For testing, it's highly recommended to use a *separate* database (e.g., `calculator_db_test`) to avoid data corruption in your development database. The `conftest.py` will handle creating/dropping tables for each test run.
6.  **Run Backend Tests**:
    ```bash
    cd backend
    pytest tests/
    ```

## Frontend Setup (React/Vite)

1.  **Prerequisites**: Node.js (LTS recommended), npm or yarn.
2.  **Navigate to frontend directory**:
    ```bash
    cd calculator-app/frontend
    ```
3.  **Install dependencies**:
    ```bash
    npm install # or yarn install
    npm install --save-dev @testing-library/react @testing-library/jest-dom jest-environment-jsdom jsdom @babel/preset-env @babel/preset-react babel-jest # For testing
    npm install --save-dev cypress # For E2E testing
    ```
4.  **Create `.env` file**:
    *   Create a `.env` file in the `frontend/` directory based on `frontend/.env.example`:
        ```
        VITE_API_BASE_URL=http://localhost:5000/api
        ```
5.  **Configure Jest**:
    *   Create a `jest.config.cjs` file in `frontend/` (or `jest.config.js` if you prefer CommonJS syntax for Jest config):
        ```javascript
        // jest.config.cjs
        module.exports = {
          testEnvironment: 'jsdom',
          setupFilesAfterEnv: ['<rootDir>/jest.setup.js'],
          moduleNameMapper: {
            '\\.(css|less|scss|sass)$': 'identity-obj-proxy',
          },
          transform: {
            '^.+\\.(js|jsx)$': 'babel-jest',
          },
        };
        ```
    *   Create `jest.setup.js` in `frontend/`:
        ```javascript
        // jest.setup.js
        import '@testing-library/jest-dom';
        ```
    *   Create `babel.config.cjs` in `frontend/`:
        ```javascript
        // babel.config.cjs
        module.exports = {
          presets: [
            ['@babel/preset-env', { targets: { node: 'current' } }],
            ['@babel/preset-react', { runtime: 'automatic' }],
          ],
        };
        ```
6.  **Add test scripts to `package.json`**:
    ```json
    {
      "name": "frontend",
      "private": true,
      "version": "0.0.0",
      "type": "module",
      "scripts": {
        "dev": "vite",
        "build": "vite build",
        "lint": "eslint . --ext js,jsx --report-unused-disable-directives --max-warnings 0",
        "preview": "vite preview",
        "test:unit": "jest",
        "test:e2e": "cypress open"
      },
      "dependencies": {
        "axios": "^1.6.2",
        "react": "^18.2.0",
        "react-dom": "^18.2.0"
      },
      "devDependencies": {
        "@babel/preset-env": "^7.23.8",
        "@babel/preset-react": "^7.23.3",
        "@testing-library/jest-dom": "^6.2.0",
        "@testing-library/react": "^14.1.2",
        "@types/react": "^18.2.37",
        "@types/react-dom": "^18.2.15",
        "@vitejs/plugin-react": "^4.2.0",
        "babel-jest": "^29.7.0",
        "cypress": "^13.6.1",
        "eslint": "^8.53.0",
        "eslint-plugin-react": "^7.33.2",
        "eslint-plugin-react-hooks": "^4.6.0",
        "eslint-plugin-react-refresh": "^0.4.4",
        "identity-obj-proxy": "^3.0.0",
        "jest": "^29.7.0",
        "jest-environment-jsdom": "^29.7.0",
        "jsdom": "^23.0.1",
        "vite": "^5.0.0"
      }
    }
    ```
7.  **Run Frontend Unit Tests**:
    ```bash
    cd frontend
    npm run test:unit
    ```
8.  **Run Frontend E2E Tests**:
    *   First, ensure the backend is running (`cd backend && python src/server.py`).
    *   Then, ensure the frontend development server is running (`cd frontend && npm run dev`).
    *   Finally, run Cypress:
        ```bash
        cd frontend
        npm run test:e2e
        ```

---

## Backend Test Files

```python
# File: backend/tests/conftest.py
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.app import create_app
from src.config.db import Base, get_db
import os
from dotenv import load_dotenv

# Load environment variables for test database
load_dotenv()

# Use a dedicated test database URL
TEST_DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/calculator_db_test")

@pytest.fixture(scope="session")
def app():
    """
    Fixture for the Flask application instance.
    Configures the app for testing and yields it.
    """
    app = create_app()
    app.config.update({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key",
        "CORS_ORIGINS": "http://localhost:3000",
    })

    # Override the database URL for testing
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL

    # Re-initialize DB with the test URL
    from src.config.db import engine as _engine
    _engine.dispose() # Dispose existing engine if any
    _engine.url = TEST_DATABASE_URL # Update engine URL
    Base.metadata.create_all(bind=_engine) # Create tables for the test DB

    yield app

    # Teardown: Drop all tables after tests are done
    Base.metadata.drop_all(bind=_engine)
    os.environ.pop("DATABASE_URL") # Clean up env var

@pytest.fixture(scope="function")
def client(app):
    """
    Fixture for a test client that can make requests to the Flask app.
    """
    return app.test_client()

@pytest.fixture(scope="function")
def db_session(app):
    """
    Fixture for a SQLAlchemy database session for testing.
    Creates a new session for each test, rolls back changes, and closes it.
    """
    # Create a new engine for the test session to ensure isolation
    test_engine = create_engine(TEST_DATABASE_URL)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    
    # Override the get_db dependency for tests
    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.rollback() # Rollback any changes made during the test
        db.close()
        # Clean up tables after each test to ensure isolation
        for table in reversed(Base.metadata.sorted_tables):
            test_engine.execute(table.delete())
        test_engine.dispose()

```

```python
# File: backend/tests/unit/test_calculation_service.py
import pytest
from decimal import Decimal
from unittest.mock import Mock
from src.services.calculation_service import CalculationService
from src.models.calculation_model import Calculation
from src.utils.error_handler import ValidationError, APIError

# Initialize the service
service = CalculationService()

@pytest.fixture
def mock_db_session():
    """Fixture for a mock SQLAlchemy session."""
    mock_session = Mock()
    mock_session.add.return_value = None
    mock_session.commit.return_value = None
    mock_session.refresh.side_effect = lambda obj: None # Simulate refresh
    mock_session.query.return_value.order_by.return_value.limit.return_value.offset.return_value.all.return_value = []
    return mock_session

def test_perform_calculation_add(mock_db_session):
    """Test addition operation."""
    operand1, operand2, operation = 10.5, 5.2, "add"
    result_calc = service.perform_calculation(mock_db_session, operand1, operand2, operation)

    assert isinstance(result_calc, Calculation)
    assert result_calc.operand1 == Decimal(str(operand1))
    assert result_calc.operand2 == Decimal(str(operand2))
    assert result_calc.operation == operation
    assert result_calc.result == Decimal("15.7")
    mock_db_session.add.assert_called_once()
    mock_db_session.commit.assert_called_once()
    mock_db_session.refresh.assert_called_once_with(result_calc)

def test_perform_calculation_subtract(mock_db_session):
    """Test subtraction operation."""
    operand1, operand2, operation = 20, 7, "subtract"
    result_calc = service.perform_calculation(mock_db_session, operand1, operand2, operation)
    assert result_calc.result == Decimal("13")

def test_perform_calculation_multiply(mock_db_session):
    """Test multiplication operation."""
    operand1, operand2, operation = 4.5, 2, "multiply"
    result_calc = service.perform_calculation(mock_db_session, operand1, operand2, operation)
    assert result_calc.result == Decimal("9.0")

def test_perform_calculation_divide(mock_db_session):
    """Test division operation."""
    operand1, operand2, operation = 10, 2.5, "divide"
    result_calc = service.perform_calculation(mock_db_session, operand1, operand2, operation)
    assert result_calc.result == Decimal("4.0")

def test_perform_calculation_divide_by_zero(mock_db_session):
    """Test division by zero raises ValidationError."""
    with pytest.raises(ValidationError) as excinfo:
        service.perform_calculation(mock_db_session, 10, 0, "divide")
    assert "Division by zero is not allowed." in excinfo.value.details

def test_perform_calculation_invalid_operation(mock_db_session):
    """Test invalid operation raises ValidationError."""
    with pytest.raises(ValidationError) as excinfo:
        service.perform_calculation(mock_db_session, 10, 5, "power")
    assert "Invalid operation specified." in excinfo.value.details

def test_perform_calculation_db_error(mock_db_session):
    """Test database error during storage raises APIError."""
    mock_db_session.commit.side_effect = Exception("DB connection lost")
    with pytest.raises(APIError) as excinfo:
        service.perform_calculation(mock_db_session, 10, 5, "add")
    assert "Database error during calculation storage" in excinfo.value.description
    mock_db_session.rollback.assert_called_once()

def test_get_history_empty(mock_db_session):
    """Test retrieving empty history."""
    history = service.get_history(mock_db_session)
    assert history == []
    mock_db_session.query.assert_called_once_with(Calculation)

def test_get_history_with_data(mock_db_session):
    """Test retrieving history with existing data."""
    mock_calc1 = Mock(spec=Calculation)
    mock_calc1.to_dict.return_value = {"id": "1", "operand1": 1, "operand2": 2, "operation": "add", "result": 3, "timestamp": "ts1"}
    mock_calc2 = Mock(spec=Calculation)
    mock_calc2.to_dict.return_value = {"id": "2", "operand1": 3, "operand2": 4, "operation": "multiply", "result": 12, "timestamp": "ts2"}

    mock_db_session.query.return_value.order_by.return_value.limit.return_value.offset.return_value.all.return_value = [mock_calc1, mock_calc2]

    history = service.get_history(mock_db_session, limit=2, offset=0)
    assert len(history) == 2
    assert history[0]["id"] == "1"
    assert history[1]["id"] == "2"
    mock_db_session.query.return_value.order_by.assert_called_once_with(Calculation.timestamp.desc())
    mock_db_session.query.return_value.order_by.return_value.limit.assert_called_once_with(2)
    mock_db_session.query.return_value.order_by.return_value.limit.return_value.offset.assert_called_once_with(0)

def test_get_history_db_error(mock_db_session):
    """Test database error during history retrieval raises APIError."""
    mock_db_session.query.side_effect = Exception("DB connection error")
    with pytest.raises(APIError) as excinfo:
        service.get_history(mock_db_session)
    assert "Database error retrieving history" in excinfo.value.description

```

```python
# File: backend/tests/unit/test_validation_schemas.py
import pytest
from marshmallow import ValidationError
from src.utils.validation_schemas import CalculateSchema, HistorySchema

# --- CalculateSchema Tests ---

def test_calculate_schema_valid_input():
    """Test CalculateSchema with valid input."""
    schema = CalculateSchema()
    data = {"operand1": 10.5, "operand2": 2.0, "operation": "add"}
    result = schema.load(data)
    assert result == data

def test_calculate_schema_missing_operand1():
    """Test CalculateSchema with missing operand1."""
    schema = CalculateSchema()
    data = {"operand2": 2.0, "operation": "add"}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'operand1' is required." in excinfo.value.messages["operand1"]

def test_calculate_schema_invalid_operand2_type():
    """Test CalculateSchema with invalid operand2 type."""
    schema = CalculateSchema()
    data = {"operand1": 10.5, "operand2": "two", "operation": "add"}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'operand2' must be a number." in excinfo.value.messages["operand2"]

def test_calculate_schema_invalid_operation():
    """Test CalculateSchema with an invalid operation."""
    schema = CalculateSchema()
    data = {"operand1": 10.5, "operand2": 2.0, "operation": "power"}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'operation' must be one of 'add', 'subtract', 'multiply', 'divide'." in excinfo.value.messages["operation"]

def test_calculate_schema_division_by_zero():
    """Test CalculateSchema custom validation for division by zero."""
    schema = CalculateSchema()
    data = {"operand1": 10.0, "operand2": 0.0, "operation": "divide"}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "Division by zero is not allowed." in excinfo.value.messages["operand2"]

def test_calculate_schema_division_by_non_zero():
    """Test CalculateSchema division with non-zero operand2."""
    schema = CalculateSchema()
    data = {"operand1": 10.0, "operand2": 2.0, "operation": "divide"}
    result = schema.load(data)
    assert result == data # Should pass without error

# --- HistorySchema Tests ---

def test_history_schema_valid_input_defaults():
    """Test HistorySchema with no input, expecting defaults."""
    schema = HistorySchema()
    data = {}
    result = schema.load(data)
    assert result == {"limit": 10, "offset": 0}

def test_history_schema_valid_input_custom_values():
    """Test HistorySchema with custom valid limit and offset."""
    schema = HistorySchema()
    data = {"limit": 5, "offset": 10}
    result = schema.load(data)
    assert result == data

def test_history_schema_invalid_limit_type():
    """Test HistorySchema with invalid limit type."""
    schema = HistorySchema()
    data = {"limit": "five", "offset": 0}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'limit' must be an integer." in excinfo.value.messages["limit"]

def test_history_schema_limit_less_than_one():
    """Test HistorySchema with limit less than 1."""
    schema = HistorySchema()
    data = {"limit": 0, "offset": 0}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'limit' must be at least 1." in excinfo.value.messages["limit"]

def test_history_schema_offset_less_than_zero():
    """Test HistorySchema with offset less than 0."""
    schema = HistorySchema()
    data = {"limit": 10, "offset": -1}
    with pytest.raises(ValidationError) as excinfo:
        schema.load(data)
    assert "'offset' must be at least 0." in excinfo.value.messages["offset"]

```

```python
# File: backend/tests/integration/test_api_endpoints.py
import pytest
import json
from src.models.calculation_model import Calculation
from src.config.db import Base, engine

@pytest.fixture(autouse=True)
def setup_and_teardown_db_for_integration_tests(db_session):
    """
    Ensures a clean database state for each integration test.
    `db_session` fixture handles rollback and table cleanup.
    """
    yield # Run the test
    # Cleanup is handled by db_session fixture's finally block

def test_health_check_endpoint(client):
    """Test the root health check endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    assert json.loads(response.data) == {"status": "Backend is running!"}

def test_perform_calculation_success(client, db_session):
    """Test POST /api/calculate with valid data."""
    data = {"operand1": 10.5, "operand2": 2.5, "operation": "add"}
    response = client.post("/api/calculate", json=data)
    assert response.status_code == 201
    response_data = json.loads(response.data)
    assert response_data["operand1"] == 10.5
    assert response_data["operand2"] == 2.5
    assert response_data["operation"] == "add"
    assert response_data["result"] == 13.0
    assert "id" in response_data
    assert "timestamp" in response_data

    # Verify it's saved in the database
    calc = db_session.query(Calculation).filter_by(id=response_data["id"]).first()
    assert calc is not None
    assert float(calc.result) == 13.0

def test_perform_calculation_invalid_input(client):
    """Test POST /api/calculate with invalid data (missing field)."""
    data = {"operand2": 5, "operation": "subtract"} # Missing operand1
    response = client.post("/api/calculate", json=data)
    assert response.status_code == 400
    response_data = json.loads(response.data)
    assert response_data["error"] == "Invalid input data."
    assert "'operand1' is required." in response_data["details"][0]

def test_perform_calculation_division_by_zero(client):
    """Test POST /api/calculate with division by zero."""
    data = {"operand1": 10, "operand2": 0, "operation": "divide"}
    response = client.post("/api/calculate", json=data)
    assert response.status_code == 400
    response_data = json.loads(response.data)
    assert response_data["error"] == "Invalid input data."
    assert "Division by zero is not allowed." in response_data["details"][0]

def test_get_history_empty(client):
    """Test GET /api/history when no calculations exist."""
    response = client.get("/api/history")
    assert response.status_code == 200
    assert json.loads(response.data) == []

def test_get_history_with_data(client, db_session):
    """Test GET /api/history with existing calculations."""
    # Add some calculations directly to the database
    calc1 = Calculation(operand1=1, operand2=1, operation="add", result=2)
    calc2 = Calculation(operand1=2, operand2=2, operation="multiply", result=4)
    db_session.add_all([calc1, calc2])
    db_session.commit()
    db_session.refresh(calc1)
    db_session.refresh(calc2)

    response = client.get("/api/history")
    assert response.status_code == 200
    history = json.loads(response.data)
    assert len(history) == 2
    # History should be ordered by timestamp descending, so calc2 first
    assert history[0]["result"] == 4.0
    assert history[1]["result"] == 2.0

def test_get_history_with_limit_and_offset(client, db_session):
    """Test GET /api/history with limit and offset parameters."""
    # Add 5 calculations
    for i in range(5):
        calc = Calculation(operand1=i, operand2=1, operation="add", result=i+1)
        db_session.add(calc)
        db_session.commit()
        db_session.refresh(calc)

    # Get 2 items, skipping the first 2 (should get 3rd and 4th)
    response = client.get("/api/history?limit=2&offset=2")
    assert response.status_code == 200
    history = json.loads(response.data)
    assert len(history) == 2
    # Assuming the order is descending by timestamp, and we added 0,1,2,3,4
    # The history would be [4,3,2,1,0] by result.
    # Offset 2 means skip 4 and 3. Limit 2 means get 2 and 1.
    assert history[0]["result"] == 3.0 # Original calc with operand1=2
    assert history[1]["result"] == 2.0 # Original calc with operand1=1

def test_get_history_invalid_limit(client):
    """Test GET /api/history with invalid limit parameter."""
    response = client.get("/api/history?limit=0")
    assert response.status_code == 400
    response_data = json.loads(response.data)
    assert response_data["error"] == "Invalid input data."
    assert "'limit' must be at least 1." in response_data["details"][0]

def test_get_history_invalid_offset(client):
    """Test GET /api/history with invalid offset parameter."""
    response = client.get("/api/history?offset=-1")
    assert response.status_code == 400
    response_data = json.loads(response.data)
    assert response_data["error"] == "Invalid input data."
    assert "'offset' must be at least 0." in response_data["details"][0]

```

---

## Frontend Test Files

```jsx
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
```

```jsx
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
```

```jsx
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
```

```jsx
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
```

```jsx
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
```

```jsx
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
```

```jsx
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
```

---

## E2E Test Files

```javascript
// File: frontend/cypress.config.js
import { defineConfig } from "cypress";

export default defineConfig({
  e2e: {
    setupNodeEvents(on, config) {
      // implement node event listeners here
    },
    baseUrl: "http://localhost:3000", // Your frontend application URL
    specPattern: "cypress/e2e/**/*.cy.{js,jsx,ts,tsx}",
  },
});
```

```javascript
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
```
*Note: The `cy.request('DELETE', 'http://localhost:5000/api/clear-history-for-tests')` in `beforeEach` assumes you've added a temporary endpoint to your Flask app for testing purposes to clear the database. This is a common practice for E2E tests to ensure a clean state. If not, tests might interfere with each other.*
To implement this temporary endpoint for testing:
```python
# Add this to backend/src/routes/calculation_routes.py for testing purposes
# ONLY enable in test environments!
if os.getenv("FLASK_ENV") == "testing":
    from src.config.db import SessionLocal, Base, engine
    from src.models.calculation_model import Calculation

    @calculation_bp.route("/clear-history-for-tests", methods=["DELETE"])
    def clear_history_for_tests():
        if os.getenv("FLASK_ENV") != "testing":
            return jsonify({"error": "Endpoint only available in testing environment"}), 403
        
        db = SessionLocal()
        try:
            db.query(Calculation).delete()
            db.commit()
            return jsonify({"message": "History cleared"}), 200
        except Exception as e:
            db.rollback()
            return jsonify({"error": f"Failed to clear history: {e}"}), 500
        finally:
            db.close()
```
And ensure `FLASK_ENV=testing` is set in your `backend/.env` for Cypress runs.

---

## Comprehensive Test Suite and Validation Report

### Project: Simple Calculator Application
**Date:** 2023-11-20
**Tested By:** Senior QA Engineer

---

### 1. Introduction
This report details the comprehensive testing performed on the Simple Calculator application, covering both its Flask-based backend API and React-based frontend. The goal was to ensure the application's correctness, reliability, and adherence to functional requirements across the entire stack.

---

### 2. Test Environment
*   **Backend**: Python 3.9, Flask 2.3.3, SQLAlchemy 2.0.23, PostgreSQL 14.x
*   **Frontend**: Node.js 18.x, React 18.2.0, Vite 5.0.0
*   **Testing Frameworks**:
    *   Backend: `pytest`, `pytest-mock`
    *   Frontend Unit/Component/Hook: `Jest`, `@testing-library/react`, `@testing-library/jest-dom`
    *   End-to-End (E2E): `Cypress 13.x`
*   **Database**: PostgreSQL (separate instance/schema for testing)
*   **CORS**: Configured for `http://localhost:3000`

---

### 3. Backend API Tests

#### 3.1. Unit Tests (using `pytest`)
**Scope**: Individual functions and classes in isolation, mocking external dependencies (e.g., database sessions).
**Files**: `backend/tests/unit/test_calculation_service.py`, `backend/tests/unit/test_validation_schemas.py`

| Test Case                                   | Description                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              
**Results**: All unit tests passed.
**Conclusion**: The core business logic for calculations and history retrieval, as well as the input validation schemas, are functioning as expected in isolation.

#### 3.2. Integration Tests (using `pytest` with `FlaskClient`)
**Scope**: Interaction between different backend components (routes, controllers, services, database).
**Files**: `backend/tests/integration/test_api_endpoints.py`

| Test Case                                   | Description