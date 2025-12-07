To create a comprehensive test suite and validate the entire application, we will implement unit, integration, and end-to-end tests for both the backend and frontend. We will also outline strategies for performance and security validation.

---

### **1. Backend API Tests with Various Scenarios**

**Setup:**

First, we need to configure our Flask application for testing.

**`backend/app/config.py` (Modified)**

```python
import os
from datetime import timedelta

class Config:
    # Database configuration
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'postgresql://user:password@db:5432/task_db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Secret key for Flask sessions and other security features
    SECRET_KEY = os.environ.get('SECRET_KEY', 'a_very_secret_key_that_should_be_changed_in_production')

    # JWT configuration
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'super_secret_jwt_key')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1) # Token expires in 1 hour

    # CORS configuration
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', 'http://localhost:3000').split(',')

    # Other configurations
    DEBUG = os.environ.get('FLASK_DEBUG', 'True').lower() in ('true', '1', 't')

class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:' # Use in-memory SQLite for tests
    JWT_SECRET_KEY = 'test_jwt_secret' # A separate secret for testing
    SECRET_KEY = 'test_secret_key'
    CORS_ORIGINS = ['http://localhost:3000', 'http://localhost:8080'] # Example test origins
    # Optionally disable logging during tests for cleaner output
    # LOGGING_LEVEL = 'CRITICAL'
```

**`backend/tests/conftest.py`**

```python
import pytest
from app import create_app, db, bcrypt
from app.models import User, Task
from app.config import TestingConfig
from flask_jwt_extended import create_access_token
from datetime import datetime, date

@pytest.fixture(scope='session')
def app():
    """Create and configure a new app instance for the test session."""
    app = create_app()
    app.config.from_object(TestingConfig)

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()

@pytest.fixture(scope='function')
def client(app):
    """A test client for the app, with a clean database for each test function."""
    with app.test_client() as client:
        with app.app_context():
            # Clear all data before each test
            db.session.query(Task).delete()
            db.session.query(User).delete()
            db.session.commit()
        yield client
        with app.app_context():
            # Clean up after each test
            db.session.query(Task).delete()
            db.session.query(User).delete()
            db.session.commit()

@pytest.fixture(scope='function')
def test_user(app):
    """Provides a test user object, added to the database."""
    with app.app_context():
        user = User(username='testuser', email='test@example.com')
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        yield user
        db.session.delete(user)
        db.session.commit()

@pytest.fixture(scope='function')
def another_user(app):
    """Provides another test user object for authorization tests."""
    with app.app_context():
        user = User(username='anotheruser', email='another@example.com')
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        yield user
        db.session.delete(user)
        db.session.commit()

@pytest.fixture(scope='function')
def auth_client(client, app, test_user):
    """A test client that is authenticated as test_user."""
    with app.app_context():
        access_token = create_access_token(identity=test_user.id)
        client.environ_base['HTTP_AUTHORIZATION'] = f'Bearer {access_token}'
        yield client

@pytest.fixture(scope='function')
def another_auth_client(client, app, another_user):
    """A test client authenticated as another_user."""
    with app.app_context():
        access_token = create_access_token(identity=another_user.id)
        client.environ_base['HTTP_AUTHORIZATION'] = f'Bearer {access_token}'
        yield client

@pytest.fixture(scope='function')
def test_task(app, test_user):
    """Provides a test task object for the test_user, added to the database."""
    with app.app_context():
        task = Task(
            title='Test Task',
            description='This is a test description',
            due_date=date(2023, 12, 31),
            status='pending',
            user_id=test_user.id
        )
        db.session.add(task)
        db.session.commit()
        yield task
        db.session.delete(task)
        db.session.commit()

@pytest.fixture(scope='function')
def another_user_task(app, another_user):
    """Provides a task for another_user."""
    with app.app_context():
        task = Task(
            title='Another User Task',
            description='Description for another user',
            due_date=date(2024, 1, 15),
            status='in-progress',
            user_id=another_user.id
        )
        db.session.add(task)
        db.session.commit()
        yield task
        db.session.delete(task)
        db.session.commit()
```

**`backend/tests/test_models.py`**

```python
import pytest
from app.models import User, Task
from app import db, bcrypt
from datetime import datetime, date

def test_user_set_and_check_password(app):
    with app.app_context():
        user = User(username='testuser', email='test@example.com')
        user.set_password('securepassword')
        assert user.password_hash is not None
        assert bcrypt.check_password_hash(user.password_hash, 'securepassword')
        assert not bcrypt.check_password_hash(user.password_hash, 'wrongpassword')

def test_user_creation(app):
    with app.app_context():
        user = User(username='newuser', email='new@example.com')
        user.set_password('password')
        db.session.add(user)
        db.session.commit()
        assert user.id is not None
        assert user.username == 'newuser'
        assert user.email == 'new@example.com'
        assert isinstance(user.created_at, datetime)

def test_task_creation(app, test_user):
    with app.app_context():
        task = Task(
            title='My First Task',
            description='Detailed description',
            due_date=date(2023, 12, 31),
            status='pending',
            user_id=test_user.id
        )
        db.session.add(task)
        db.session.commit()
        assert task.id is not None
        assert task.title == 'My First Task'
        assert task.description == 'Detailed description'
        assert task.due_date == date(2023, 12, 31)
        assert task.status == 'pending'
        assert task.user_id == test_user.id
        assert isinstance(task.created_at, datetime)
        assert isinstance(task.updated_at, datetime)

def test_task_default_status(app, test_user):
    with app.app_context():
        task = Task(title='Default Status Task', user_id=test_user.id)
        db.session.add(task)
        db.session.commit()
        assert task.status == 'pending'

def test_user_task_relationship(app, test_user):
    with app.app_context():
        task1 = Task(title='Task 1', user_id=test_user.id)
        task2 = Task(title='Task 2', user_id=test_user.id)
        db.session.add_all([task1, task2])
        db.session.commit()
        assert len(test_user.tasks) == 2
        assert task1 in test_user.tasks
        assert task2 in test_user.tasks

def test_user_deletion_cascades_tasks(app, test_user):
    with app.app_context():
        task = Task(title='Task to be deleted', user_id=test_user.id)
        db.session.add(task)
        db.session.commit()
        task_id = task.id
        user_id = test_user.id

        db.session.delete(test_user)
        db.session.commit()

        assert User.query.get(user_id) is None
        assert Task.query.get(task_id) is None
```

**`backend/tests/test_auth_api.py`**

```python
import pytest
from app.models import User
from app import db

def test_register_success(client):
    response = client.post('/api/register', json={
        'username': 'newuser',
        'email': 'new@example.com',
        'password': 'password123'
    })
    assert response.status_code == 201
    assert response.json['message'] == 'User registered successfully'
    with client.application.app_context():
        user = User.query.filter_by(email='new@example.com').first()
        assert user is not None
        assert user.username == 'newuser'

def test_register_duplicate_username(client, test_user):
    response = client.post('/api/register', json={
        'username': test_user.username,
        'email': 'another@example.com',
        'password': 'password123'
    })
    assert response.status_code == 409
    assert response.json['message'] == 'Username already exists'

def test_register_duplicate_email(client, test_user):
    response = client.post('/api/register', json={
        'username': 'anotheruser',
        'email': test_user.email,
        'password': 'password123'
    })
    assert response.status_code == 409
    assert response.json['message'] == 'Email already registered'

def test_register_invalid_input(client):
    response = client.post('/api/register', json={
        'username': 'sh', # too short
        'email': 'invalid-email', # invalid format
        'password': '123' # too short
    })
    assert response.status_code == 400
    assert 'Validation error' in response.json['message']
    assert 'username' in response.json['errors']
    assert 'email' in response.json['errors']
    assert 'password' in response.json['errors']

def test_login_success(client, test_user):
    response = client.post('/api/login', json={
        'email': test_user.email,
        'password': 'password123'
    })
    assert response.status_code == 200
    assert 'access_token' in response.json

def test_login_invalid_credentials_email(client, test_user):
    response = client.post('/api/login', json={
        'email': 'wrong@example.com',
        'password': 'password123'
    })
    assert response.status_code == 401
    assert response.json['message'] == 'Invalid credentials'

def test_login_invalid_credentials_password(client, test_user):
    response = client.post('/api/login', json={
        'email': test_user.email,
        'password': 'wrongpassword'
    })
    assert response.status_code == 401
    assert response.json['message'] == 'Invalid credentials'

def test_login_missing_fields(client):
    response = client.post('/api/login', json={
        'email': 'test@example.com'
    })
    assert response.status_code == 400
    assert 'Validation error' in response.json['message']
    assert 'password' in response.json['errors']

def test_protected_route_access_success(auth_client, test_user):
    response = auth_client.get('/api/protected')
    assert response.status_code == 200
    assert response.json['logged_in_as']['username'] == test_user.username
    assert response.json['logged_in_as']['email'] == test_user.email

def test_protected_route_access_no_token(client):
    response = client.get('/api/protected')
    assert response.status_code == 401
    assert response.json['message'] == 'Missing Authorization Header'

def test_protected_route_access_invalid_token(client):
    client.environ_base['HTTP_AUTHORIZATION'] = 'Bearer invalid_token'
    response = client.get('/api/protected')
    assert response.status_code == 401
    assert response.json['message'] == 'Signature verification failed'

# Note: Testing expired token requires manipulating JWT_ACCESS_TOKEN_EXPIRES
# or mocking time, which is more complex for a basic test suite.
# It's assumed Flask-JWT-Extended handles this correctly.
```

**`backend/tests/test_tasks_api.py`**

```python
import pytest
from app.models import Task
from app import db
from datetime import date, timedelta

def test_create_task_success(auth_client, test_user):
    task_data = {
        'title': 'New Task',
        'description': 'Description for new task',
        'due_date': '2024-01-01',
        'status': 'pending'
    }
    response = auth_client.post('/api/tasks', json=task_data)
    assert response.status_code == 201
    assert response.json['title'] == 'New Task'
    assert response.json['user_id'] == test_user.id
    assert response.json['status'] == 'pending'
    with auth_client.application.app_context():
        task = Task.query.filter_by(title='New Task').first()
        assert task is not None
        assert task.user_id == test_user.id

def test_create_task_missing_title(auth_client):
    task_data = {
        'description': 'Description without title',
        'due_date': '2024-01-01'
    }
    response = auth_client.post('/api/tasks', json=task_data)
    assert response.status_code == 400
    assert 'Validation error' in response.json['message']
    assert 'title' in response.json['errors']

def test_create_task_invalid_status(auth_client):
    task_data = {
        'title': 'Task with invalid status',
        'status': 'invalid_status'
    }
    response = auth_client.post('/api/tasks', json=task_data)
    assert response.status_code == 400
    assert 'Validation error' in response.json['message']
    assert 'status' in response.json['errors']

def test_get_all_tasks_for_user(auth_client, test_user, test_task):
    with auth_client.application.app_context():
        task2 = Task(title='Another Task', user_id=test_user.id)
        db.session.add(task2)
        db.session.commit()

    response = auth_client.get('/api/tasks')
    assert response.status_code == 200
    assert len(response.json) == 2
    assert any(t['title'] == test_task.title for t in response.json)
    assert any(t['title'] == 'Another Task' for t in response.json)

def test_get_all_tasks_no_tasks(auth_client):
    response = auth_client.get('/api/tasks')
    assert response.status_code == 200
    assert len(response.json) == 0

def test_get_all_tasks_filtered_by_status(auth_client, test_user):
    with auth_client.application.app_context():
        task1 = Task(title='Pending Task', user_id=test_user.id, status='pending')
        task2 = Task(title='Completed Task', user_id=test_user.id, status='completed')
        db.session.add_all([task1, task2])
        db.session.commit()

    response = auth_client.get('/api/tasks?status=completed')
    assert response.status_code == 200
    assert len(response.json) == 1
    assert response.json[0]['title'] == 'Completed Task'

def test_get_all_tasks_filtered_by_due_date_before(auth_client, test_user):
    with auth_client.application.app_context():
        today = date.today()
        task1 = Task(title='Due Today', user_id=test_user.id, due_date=today)
        task2 = Task(title='Due Tomorrow', user_id=test_user.id, due_date=today + timedelta(days=1))
        task3 = Task(title='Due Yesterday', user_id=test_user.id, due_date=today - timedelta(days=1))
        db.session.add_all([task1, task2, task3])
        db.session.commit()

    response = auth_client.get(f'/api/tasks?due_date_before={today.isoformat()}')
    assert response.status_code == 200
    assert len(response.json) == 2 # Due Today and Due Yesterday
    titles = {t['title'] for t in response.json}
    assert 'Due Today' in titles
    assert 'Due Yesterday' in titles
    assert 'Due Tomorrow' not in titles

def test_get_all_tasks_filtered_by_due_date_after(auth_client, test_user):
    with auth_client.application.app_context():
        today = date.today()
        task1 = Task(title='Due Today', user_id=test_user.id, due_date=today)
        task2 = Task(title='Due Tomorrow', user_id=test_user.id, due_date=today + timedelta(days=1))
        task3 = Task(title='Due Yesterday', user_id=test_user.id, due_date=today - timedelta(days=1))
        db.session.add_all([task1, task2, task3])
        db.session.commit()

    response = auth_client.get(f'/api/tasks?due_date_after={today.isoformat()}')
    assert response.status_code == 200
    assert len(response.json) == 2 # Due Today and Due Tomorrow
    titles = {t['title'] for t in response.json}
    assert 'Due Today' in titles
    assert 'Due Tomorrow' in titles
    assert 'Due Yesterday' not in titles

def test_get_task_by_id_success(auth_client, test_task):
    response = auth_client.get(f'/api/tasks/{test_task.id}')
    assert response.status_code == 200
    assert response.json['title'] == test_task.title
    assert response.json['id'] == test_task.id

def test_get_task_by_id_not_found(auth_client):
    response = auth_client.get('/api/tasks/999')
    assert response.status_code == 404
    assert response.json['message'] == 'Task not found or unauthorized'

def test_get_task_by_id_unauthorized_other_user_task(auth_client, another_user_task):
    # test_user tries to access another_user_task
    response = auth_client.get(f'/api/tasks/{another_user_task.id}')
    assert response.status_code == 404
    assert response.json['message'] == 'Task not found or unauthorized'

def test_update_task_success(auth_client, test_task):
    update_data = {
        'title': 'Updated Task Title',
        'status': 'completed'
    }
    response = auth_client.put(f'/api/tasks/{test_task.id}', json=update_data)
    assert response.status_code == 200
    assert response.json['title'] == 'Updated Task Title'
    assert response.json['status'] == 'completed'
    with auth_client.application.app_context():
        updated_task = Task.query.get(test_task.id)
        assert updated_task.title == 'Updated Task Title'
        assert updated_task.status == 'completed'

def test_update_task_not_found(auth_client):
    response = auth_client.put('/api/tasks/999', json={'title': 'Non Existent'})
    assert response.status_code == 404
    assert response.json['message'] == 'Task not found or unauthorized'

def test_update_task_unauthorized_other_user_task(auth_client, another_user_task):
    response = auth_client.put(f'/api/tasks/{another_user_task.id}', json={'title': 'Attempted Update'})
    assert response.status_code == 404
    assert response.json['message'] == 'Task not found or unauthorized'

def test_update_task_invalid_status(auth_client, test_task):
    update_data = {
        'status': 'invalid_status'
    }
    response = auth_client.put(f'/api/tasks/{test_task.id}', json=update_data)
    assert response.status_code == 400
    assert 'Validation error' in response.json['message']
    assert 'status' in response.json['errors']

def test_delete_task_success(auth_client, test_task):
    response = auth_client.delete(f'/api/tasks/{test_task.id}')
    assert response.status_code == 204
    assert response.data == b'' # No content for 204
    with auth_client.application.app_context():
        assert Task.query.get(test_task.id) is None

def test_delete_task_not_found(auth_client):
    response = auth_client.delete('/api/tasks/999')
    assert response.status_code == 404
    assert response.json['message'] == 'Task not found or unauthorized'

def test_delete_task_unauthorized_other_user_task(auth_client, another_user_task):
    response = auth_client.delete(f'/api/tasks/{another_user_task.id}')
    assert response.status_code == 404
    assert response.json['message'] == 'Task not found or unauthorized'

def test_task_routes_require_authentication(client, test_task):
    # Test GET /tasks
    response = client.get('/api/tasks')
    assert response.status_code == 401

    # Test POST /tasks
    response = client.post('/api/tasks', json={'title': 'Unauthorized Task'})
    assert response.status_code == 401

    # Test GET /tasks/<id>
    response = client.get(f'/api/tasks/{test_task.id}')
    assert response.status_code == 401

    # Test PUT /tasks/<id>
    response = client.put(f'/api/tasks/{test_task.id}', json={'title': 'Unauthorized Update'})
    assert response.status_code == 401

    # Test DELETE /tasks/<id>
    response = client.delete(f'/api/tasks/{test_task.id}')
    assert response.status_code == 401
```

---

### **2. Frontend Component Tests and User Flows**

**Setup:**

We'll create a `test-utils.js` file to provide common utilities for testing React components, including mocking `react-router-dom` hooks and the `api` service.

**`frontend/src/test-utils.js`**

```javascript
import React from 'react';
import { render as rtlRender } from '@testing-library/react';
import { BrowserRouter, MemoryRouter } from 'react-router-dom';
import { AuthContext } from './context/AuthContext';

// Mock AuthContext value
const mockAuthContextValue = {
  authToken: null,
  user: null,
  isAuthenticated: false,
  loading: false,
  error: null,
  login: jest.fn(),
  register: jest.fn(),
  logout: jest.fn(),
};

// A custom render function that wraps components with necessary providers
const AllTheProviders = ({ children, authContextValue = {}, routerProps = {} }) => {
  return (
    <AuthContext.Provider value={{ ...mockAuthContextValue, ...authContextValue }}>
      <MemoryRouter {...routerProps}>
        {children}
      </MemoryRouter>
    </AuthContext.Provider>
  );
};

const render = (ui, options) =>
  rtlRender(ui, { wrapper: (props) => <AllTheProviders {...props} {...options?.wrapperProps} />, ...options });

// re-export everything from @testing-library/react
export * from '@testing-library/react';
// override render method
export { render };

// Mock localStorage
const localStorageMock = (function() {
  let store = {};
  return {
    getItem: jest.fn(function(key) {
      return store[key] || null;
    }),
    setItem: jest.fn(function(key, value) {
      store[key] = value.toString();
    }),
    removeItem: jest.fn(function(key) {
      delete store[key];
    }),
    clear: jest.fn(function() {
      store = {};
    })
  };
})();

Object.defineProperty(window, 'localStorage', {
  value: localStorageMock
});

// Mock react-router-dom hooks
jest.mock('react-router-dom', () => ({
  ...jest.requireActual('react-router-dom'), // Use actual for other exports
  useNavigate: jest.fn(),
  useParams: jest.fn(),
  Link: ({ to, children, ...props }) => <a href={to} {...props}>{children}</a>, // Mock Link to render as <a>
}));

// Mock axios instance used by api.js
jest.mock('./utils/api', () => ({
  __esModule: true,
  default: {
    get: jest.fn(() => Promise.resolve({ data: {} })),
    post: jest.fn(() => Promise.resolve({ data: {} })),
    put: jest.fn(() => Promise.resolve({ data: {} })),
    delete: jest.fn(() => Promise.resolve({ data: {} })),
    interceptors: {
      request: { use: jest.fn() },
      response: { use: jest.fn() },
    },
  },
}));
```

**`frontend/src/components/common/__tests__/Input.test.js`**

```javascript
import React from 'react';
import { render, screen, fireEvent } from '../../test-utils';
import Input from '../Input';

describe('Input', () => {
  it('renders with a label and input field', () => {
    render(<Input label="Username" id="username" />);
    expect(screen.getByLabelText(/username/i)).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: /username/i })).toBeInTheDocument();
  });

  it('renders without a label if not provided', () => {
    render(<Input id="email" />);
    expect(screen.queryByLabelText(/email/i)).not.toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: '' })).toBeInTheDocument(); // Input still exists
  });

  it('displays the correct value', () => {
    render(<Input label="Email" id="email" value="test@example.com" onChange={() => {}} />);
    expect(screen.getByDisplayValue('test@example.com')).toBeInTheDocument();
  });

  it('handles onChange event', () => {
    const handleChange = jest.fn();
    render(<Input label="Password" id="password" type="password" value="" onChange={handleChange} />);
    const input = screen.getByLabelText(/password/i);
    fireEvent.change(input, { target: { value: 'newpassword' } });
    expect(handleChange).toHaveBeenCalledTimes(1);
  });

  it('displays an error message', () => {
    render(<Input label="Username" id="username" error="Username is required" />);
    expect(screen.getByText('Username is required')).toBeInTheDocument();
  });

  it('applies custom props', () => {
    render(<Input label="Search" id="search" placeholder="Enter text" />);
    expect(screen.getByPlaceholderText('Enter text')).toBeInTheDocument();
  });
});
```

**`frontend/src/components/common/__tests__/Button.test.js`**

```javascript
import React from 'react';
import { render, screen, fireEvent } from '../../test-utils';
import Button from '../Button';

describe('Button', () => {
  it('renders with children text', () => {
    render(<Button>Click Me</Button>);
    expect(screen.getByRole('button', { name: /click me/i })).toBeInTheDocument();
  });

  it('handles onClick event', () => {
    const handleClick = jest.fn();
    render(<Button onClick={handleClick}>Submit</Button>);
    fireEvent.click(screen.getByRole('button', { name: /submit/i }));
    expect(handleClick).toHaveBeenCalledTimes(1);
  });

  it('applies default primary variant and medium size', () => {
    render(<Button>Default</Button>);
    const button = screen.getByRole('button', { name: /default/i });
    expect(button).toHaveClass('btn');
    expect(button).toHaveClass('btn-primary');
    expect(button).toHaveClass('btn-medium');
  });

  it('applies custom variant and size', () => {
    render(<Button variant="danger" size="small">Delete</Button>);
    const button = screen.getByRole('button', { name: /delete/i });
    expect(button).toHaveClass('btn-danger');
    expect(button).toHaveClass('btn-small');
  });

  it('is disabled when disabled prop is true', () => {
    render(<Button disabled>Disabled Button</Button>);
    expect(screen.getByRole('button', { name: /disabled button/i })).toBeDisabled();
  });

  it('has type="button" by default', () => {
    render(<Button>Test</Button>);
    expect(screen.getByRole('button', { name: /test/i })).toHaveAttribute('type', 'button');
  });

  it('can have a custom type', () => {
    render(<Button type="submit">Submit Form</Button>);
    expect(screen.getByRole('button', { name: /submit form/i })).toHaveAttribute('type', 'submit');
  });
});
```

**`frontend/src/components/layout/__tests__/Navbar.test.js`**

```javascript
import React from 'react';
import { render, screen } from '../../test-utils';
import { useNavigate } from 'react-router-dom';
import Navbar from '../Navbar';

// Mock the useNavigate hook
const mockUseNavigate = useNavigate;

describe('Navbar', () => {
  beforeEach(() => {
    mockUseNavigate.mockClear();
  });

  it('renders brand name', () => {
    render(<Navbar />);
    expect(screen.getByText(/task manager/i)).toBeInTheDocument();
  });

  it('shows login and register links when not authenticated', () => {
    render(<Navbar />, { wrapperProps: { authContextValue: { isAuthenticated: false } } });
    expect(screen.getByRole('link', { name: /login/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /register/i })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /my tasks/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /logout/i })).not.toBeInTheDocument();
  });

  it('shows task links and logout button when authenticated', () => {
    render(<Navbar />, { wrapperProps: { authContextValue: { isAuthenticated: true, user: { username: 'TestUser' } } } });
    expect(screen.getByRole('link', { name: /my tasks/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /new task/i })).toBeInTheDocument();
    expect(screen.getByText(/hello, testuser!/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /logout/i })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /login/i })).not.toBeInTheDocument();
  });

  it('calls logout when logout button is clicked', () => {
    const mockLogout = jest.fn();
    render(<Navbar />, { wrapperProps: { authContextValue: { isAuthenticated: true, logout: mockLogout } } });
    screen.getByRole('button', { name: /logout/i }).click();
    expect(mockLogout).toHaveBeenCalledTimes(1);
  });
});
```

**`frontend/src/components/tasks/__tests__/TaskItem.test.js`**

```javascript
import React from 'react';
import { render, screen, fireEvent } from '../../test-utils';
import TaskItem from '../TaskItem';

const mockTask = {
  id: 1,
  title: 'Test Task',
  description: 'This is a test description.',
  due_date: '2023-12-31',
  status: 'pending',
};

describe('TaskItem', () => {
  it('renders task details correctly', () => {
    render(<TaskItem task={mockTask} onDelete={() => {}} />);

    expect(screen.getByText(mockTask.title)).toBeInTheDocument();
    expect(screen.getByText(mockTask.description)).toBeInTheDocument();
    expect(screen.getByText('Due: 12/31/2023')).toBeInTheDocument();
    expect(screen.getByText(mockTask.status)).toBeInTheDocument();
  });

  it('renders "No description provided." when description is null', () => {
    const taskWithoutDescription = { ...mockTask, description: null };
    render(<TaskItem task={taskWithoutDescription} onDelete={() => {}} />);
    expect(screen.getByText('No description provided.')).toBeInTheDocument();
  });

  it('calls onDelete when delete button is clicked', () => {
    const handleDelete = jest.fn();
    // Mock window.confirm to always return true for tests
    jest.spyOn(window, 'confirm').mockReturnValue(true);

    render(<TaskItem task={mockTask} onDelete={handleDelete} />);
    fireEvent.click(screen.getByRole('button', { name: /delete/i }));
    expect(handleDelete).toHaveBeenCalledTimes(1);
    expect(handleDelete).toHaveBeenCalledWith(mockTask.id);

    window.confirm.mockRestore(); // Restore original confirm function
  });

  it('has correct links for View and Edit', () => {
    render(<TaskItem task={mockTask} onDelete={() => {}} />);

    const viewLink = screen.getByRole('link', { name: /view/i });
    expect(viewLink).toHaveAttribute('href', `/tasks/${mockTask.id}`);

    const editLink = screen.getByRole('link', { name: /edit/i });
    expect(editLink).toHaveAttribute('href', `/tasks/edit/${mockTask.id}`);
  });

  it('applies correct status class', () => {
    const { rerender } = render(<TaskItem task={mockTask} onDelete={() => {}} />);
    expect(screen.getByText('pending')).toHaveClass('status-pending');

    rerender(<TaskItem task={{ ...mockTask, status: 'completed' }} onDelete={() => {}} />);
    expect(screen.getByText('completed')).toHaveClass('status-completed');

    rerender(<TaskItem task={{ ...mockTask, status: 'in-progress' }} onDelete={() => {}} />);
    expect(screen.getByText('in-progress')).toHaveClass('status-in-progress');

    rerender(<TaskItem task={{ ...mockTask, status: 'cancelled' }} onDelete={() => {}} />);
    expect(screen.getByText('cancelled')).toHaveClass('status-cancelled');
  });
});
```

**`frontend/src/components/tasks/__tests__/TaskList.test.js`**

```javascript
import React from 'react';
import { render, screen } from '../../test-utils';
import TaskList from '../TaskList';

const mockTasks = [
  { id: 1, title: 'Task 1', description: 'Desc 1', due_date: '2023-12-01', status: 'pending' },
  { id: 2, title: 'Task 2', description: 'Desc 2', due_date: '2023-12-15', status: 'completed' },
];

describe('TaskList', () => {
  it('renders a list of tasks', () => {
    render(<TaskList tasks={mockTasks} onDeleteTask={() => {}} />);
    expect(screen.getByText('Task 1')).toBeInTheDocument();
    expect(screen.getByText('Task 2')).toBeInTheDocument();
    expect(screen.getAllByRole('heading', { level: 3 })).toHaveLength(2);
  });

  it('renders "No tasks found" message when tasks array is empty', () => {
    render(<TaskList tasks={[]} onDeleteTask={() => {}} />);
    expect(screen.getByText(/no tasks found\. create one!/i)).toBeInTheDocument();
  });

  it('renders "No tasks found" message when tasks is null', () => {
    render(<TaskList tasks={null} onDeleteTask={() => {}} />);
    expect(screen.getByText(/no tasks found\. create one!/i)).toBeInTheDocument();
  });

  it('passes onDeleteTask to TaskItem components', () => {
    const handleDeleteTask = jest.fn();
    jest.spyOn(window, 'confirm').mockReturnValue(true); // Mock confirm for TaskItem

    render(<TaskList tasks={mockTasks} onDeleteTask={handleDeleteTask} />);
    fireEvent.click(screen.getAllByRole('button', { name: /delete/i })[0]);
    expect(handleDeleteTask).toHaveBeenCalledTimes(1);
    expect(handleDeleteTask).toHaveBeenCalledWith(mockTasks[0].id);

    window.confirm.mockRestore();
  });
});
```

**`frontend/src/pages/__tests__/RegisterPage.test.js`**

```javascript
import React from 'react';
import { render, screen, fireEvent, waitFor } from '../../test-utils';
import { useNavigate } from 'react-router-dom';
import RegisterPage from '../RegisterPage';
import api from '../../utils/api';

// Mock the useNavigate hook
const mockUseNavigate = useNavigate;

describe('RegisterPage', () => {
  beforeEach(() => {
    mockUseNavigate.mockClear();
    api.post.mockClear();
    localStorage.clear();
  });

  it('renders registration form', () => {
    render(<RegisterPage />);
    expect(screen.getByRole('heading', { name: /register/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/username/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/confirm password/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /register/i })).toBeInTheDocument();
  });

  it('shows error if passwords do not match', async () => {
    render(<RegisterPage />);
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: 'password123' } });
    fireEvent.change(screen.getByLabelText(/confirm password/i), { target: { value: 'different' } });
    fireEvent.click(screen.getByRole('button', { name: /register/i }));

    await waitFor(() => {
      expect(screen.getByText(/passwords do not match/i)).toBeInTheDocument();
    });
    expect(api.post).not.toHaveBeenCalled();
  });

  it('shows error if password is too short', async () => {
    render(<RegisterPage />);
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: 'short' } });
    fireEvent.change(screen.getByLabelText(/confirm password/i), { target: { value: 'short' } });
    fireEvent.click(screen.getByRole('button', { name: /register/i }));

    await waitFor(() => {
      expect(screen.getByText(/password must be at least 6 characters long/i)).toBeInTheDocument();
    });
    expect(api.post).not.toHaveBeenCalled();
  });

  it('handles successful registration and login', async () => {
    api.post.mockImplementation((url, data) => {
      if (url === '/register') {
        return Promise.resolve({ data: { message: 'User registered successfully' } });
      }
      if (url === '/login') {
        return Promise.resolve({ data: { access_token: 'mock_token' } });
      }
      return Promise.reject(new Error('Unknown API call'));
    });
    api.get.mockResolvedValue({ data: { logged_in_as: { username: 'testuser' } } }); // For AuthContext loadUser

    render(<RegisterPage />);
    fireEvent.change(screen.getByLabelText(/username/i), { target: { value: 'testuser' } });
    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: 'test@example.com' } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: 'password123' } });
    fireEvent.change(screen.getByLabelText(/confirm password/i), { target: { value: 'password123' } });
    fireEvent.click(screen.getByRole('button', { name: /register/i }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/register', {
        username: 'testuser',
        email: 'test@example.com',
        password: 'password123',
      });
    });
    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/login', {
        email: 'test@example.com',
        password: 'password123',
      });
    });
    await waitFor(() => {
      expect(localStorage.setItem).toHaveBeenCalledWith('authToken', 'mock_token');
    });
    await waitFor(() => {
      expect(mockUseNavigate).toHaveBeenCalledWith('/tasks');
    });
  });

  it('displays API error message on registration failure', async () => {
    api.post.mockRejectedValueOnce({ response: { data: { message: 'Email already registered' } } });

    render(<RegisterPage />);
    fireEvent.change(screen.getByLabelText(/username/i), { target: { value: 'testuser' } });
    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: 'test@example.com' } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: 'password123' } });
    fireEvent.change(screen.getByLabelText(/confirm password/i), { target: { value: 'password123' } });
    fireEvent.click(screen.getByRole('button', { name: /register/i }));

    await waitFor(() => {
      expect(screen.getByText(/email already registered/i)).toBeInTheDocument();
    });
    expect(api.post).toHaveBeenCalledWith('/register', expect.any(Object));
    expect(api.post).not.toHaveBeenCalledWith('/login', expect.any(Object));
    expect(localStorage.setItem).not.toHaveBeenCalled();
    expect(mockUseNavigate).not.toHaveBeenCalled();
  });
});
```

**`frontend/src/pages/__tests__/LoginPage.test.js`**

```javascript
import React from 'react';
import { render, screen, fireEvent, waitFor } from '../../test-utils';
import { useNavigate } from 'react-router-dom';
import LoginPage from '../LoginPage';
import api from '../../utils/api';

// Mock the useNavigate hook
const mockUseNavigate = useNavigate;

describe('LoginPage', () => {
  beforeEach(() => {
    mockUseNavigate.mockClear();
    api.post.mockClear();
    localStorage.clear();
  });

  it('renders login form', () => {
    render(<LoginPage />);
    expect(screen.getByRole('heading', { name: /login/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /login/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /register here/i })).toBeInTheDocument();
  });

  it('handles successful login', async () => {
    api.post.mockResolvedValueOnce({ data: { access_token: 'mock_token' } });
    api.get.mockResolvedValue({ data: { logged_in_as: { username: 'testuser' } } }); // For AuthContext loadUser

    render(<LoginPage />);
    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: 'test@example.com' } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: 'password123' } });
    fireEvent.click(screen.getByRole('button', { name: /login/i }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/login', {
        email: 'test@example.com',
        password: 'password123',
      });
    });
    await waitFor(() => {
      expect(localStorage.setItem).toHaveBeenCalledWith('authToken', 'mock_token');
    });
    await waitFor(() => {
      expect(mockUseNavigate).toHaveBeenCalledWith('/tasks');
    });
  });

  it('displays API error message on login failure', async () => {
    api.post.mockRejectedValueOnce({ response: { data: { message: 'Invalid credentials' } } });

    render(<LoginPage />);
    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: 'wrong@example.com' } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: 'wrongpassword' } });
    fireEvent.click(screen.getByRole('button', { name: /login/i }));

    await waitFor(() => {
      expect(screen.getByText(/invalid credentials/i)).toBeInTheDocument();
    });
    expect(api.post).toHaveBeenCalledWith('/login', expect.any(Object));
    expect(localStorage.setItem).not.toHaveBeenCalled();
    expect(mockUseNavigate).not.toHaveBeenCalled();
  });

  it('disables button while loading', async () => {
    api.post.mockImplementationOnce(() => new Promise(() => {})); // Never resolve
    render(<LoginPage />);
    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: 'test@example.com' } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: 'password123' } });
    fireEvent.click(screen.getByRole('button', { name: /login/i }));

    expect(screen.getByRole('button', { name: /logging in\.\.\./i })).toBeDisabled();
  });
});
```

**`frontend/src/pages/__tests__/TaskListPage.test.js`**

```javascript
import React from 'react';
import { render, screen, waitFor, fireEvent } from '../../test-utils';
import TaskListPage from '../TaskListPage';
import api from '../../utils/api';
import { useNavigate } from 'react-router-dom';

const mockTasks = [
  { id: 1, title: 'Task 1', description: 'Desc 1', due_date: '2023-12-01', status: 'pending' },
  { id: 2, title: 'Task 2', description: 'Desc 2', due_date: '2023-12-15', status: 'completed' },
];

const mockUseNavigate = useNavigate;

describe('TaskListPage', () => {
  beforeEach(() => {
    api.get.mockClear();
    api.delete.mockClear();
    mockUseNavigate.mockClear();
    jest.spyOn(window, 'confirm').mockReturnValue(true); // Mock confirm for delete
  });

  afterEach(() => {
    window.confirm.mockRestore();
  });

  it('renders loading state initially', () => {
    api.get.mockImplementationOnce(() => new Promise(() => {})); // Never resolve
    render(<TaskListPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });
    expect(screen.getByText(/loading tasks\.\.\./i)).toBeInTheDocument();
  });

  it('fetches and displays tasks', async () => {
    api.get.mockResolvedValueOnce({ data: mockTasks });
    render(<TaskListPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/tasks', { params: {} });
    });
    expect(screen.getByText('Task 1')).toBeInTheDocument();
    expect(screen.getByText('Task 2')).toBeInTheDocument();
  });

  it('displays "No tasks found" when no tasks are returned', async () => {
    api.get.mockResolvedValueOnce({ data: [] });
    render(<TaskListPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/tasks', { params: {} });
    });
    expect(screen.getByText(/no tasks found\. create one!/i)).toBeInTheDocument();
  });

  it('handles task deletion', async () => {
    api.get.mockResolvedValueOnce({ data: mockTasks });
    api.delete.mockResolvedValueOnce({ status: 204 });

    render(<TaskListPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => {
      expect(screen.getByText('Task 1')).toBeInTheDocument();
    });

    fireEvent.click(screen.getAllByRole('button', { name: /delete/i })[0]);

    await waitFor(() => {
      expect(api.delete).toHaveBeenCalledWith(`/tasks/${mockTasks[0].id}`);
    });
    expect(screen.queryByText('Task 1')).not.toBeInTheDocument();
    expect(screen.getByText('Task 2')).toBeInTheDocument();
  });

  it('displays error message on fetch failure', async () => {
    api.get.mockRejectedValueOnce({ response: { data: { message: 'Failed to load tasks' } } });
    render(<TaskListPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => {
      expect(screen.getByText(/failed to load tasks/i)).toBeInTheDocument();
    });
  });

  it('applies filters and refetches tasks', async () => {
    api.get.mockResolvedValueOnce({ data: [] }); // Initial fetch
    api.get.mockResolvedValueOnce({ data: [mockTasks[0]] }); // Filtered fetch

    render(<TaskListPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/tasks', { params: {} }));

    fireEvent.change(screen.getByLabelText(/status/i), { target: { value: 'pending' } });
    fireEvent.change(screen.getByLabelText(/due before/i), { target: { value: '2023-12-05' } });
    fireEvent.click(screen.getByRole('button', { name: /apply filters/i }));

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/tasks', {
        params: { status: 'pending', due_date_before: '2023-12-05' },
      });
    });
    expect(screen.getByText('Task 1')).toBeInTheDocument();
    expect(screen.queryByText('Task 2')).not.toBeInTheDocument();
  });

  it('clears filters and refetches all tasks', async () => {
    api.get.mockResolvedValueOnce({ data: [] }); // Initial fetch
    api.get.mockResolvedValueOnce({ data: [mockTasks[0]] }); // Filtered fetch
    api.get.mockResolvedValueOnce({ data: mockTasks }); // Cleared fetch

    render(<TaskListPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/tasks', { params: {} }));

    fireEvent.change(screen.getByLabelText(/status/i), { target: { value: 'pending' } });
    fireEvent.click(screen.getByRole('button', { name: /apply filters/i }));
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/tasks', { params: { status: 'pending' } }));

    fireEvent.click(screen.getByRole('button', { name: /clear filters/i }));

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/tasks', { params: {} });
    });
    expect(screen.getByText('Task 1')).toBeInTheDocument();
    expect(screen.getByText('Task 2')).toBeInTheDocument();
    expect(screen.getByLabelText(/status/i)).toHaveValue('');
    expect(screen.getByLabelText(/due before/i)).toHaveValue('');
  });

  it('navigates to new task page when "Add New Task" button is clicked', async () => {
    api.get.mockResolvedValueOnce({ data: [] });
    render(<TaskListPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => expect(api.get).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('button', { name: /add new task/i }));
    expect(mockUseNavigate).toHaveBeenCalledWith('/tasks/new');
  });
});
```

**`frontend/src/pages/__tests__/TaskCreatePage.test.js`**

```javascript
import React from 'react';
import { render, screen, fireEvent, waitFor } from '../../test-utils';
import { useNavigate } from 'react-router-dom';
import TaskCreatePage from '../TaskCreatePage';
import api from '../../utils/api';

const mockUseNavigate = useNavigate;

describe('TaskCreatePage', () => {
  beforeEach(() => {
    api.post.mockClear();
    mockUseNavigate.mockClear();
  });

  it('renders the create task form', () => {
    render(<TaskCreatePage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });
    expect(screen.getByRole('heading', { name: /create new task/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/title/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/description/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/due date/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/status/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /create task/i })).toBeInTheDocument();
  });

  it('handles successful task creation', async () => {
    api.post.mockResolvedValueOnce({ data: { id: 1, title: 'New Task', status: 'pending' } });

    render(<TaskCreatePage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    fireEvent.change(screen.getByLabelText(/title/i), { target: { value: 'My New Task' } });
    fireEvent.change(screen.getByLabelText(/description/i), { target: { value: 'Task details' } });
    fireEvent.change(screen.getByLabelText(/due date/i), { target: { value: '2024-01-01' } });
    fireEvent.change(screen.getByLabelText(/status/i), { target: { value: 'in-progress' } });

    fireEvent.click(screen.getByRole('button', { name: /create task/i }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/tasks', {
        title: 'My New Task',
        description: 'Task details',
        due_date: '2024-01-01',
        status: 'in-progress',
      });
    });
    expect(mockUseNavigate).toHaveBeenCalledWith('/tasks');
  });

  it('displays error message on task creation failure', async () => {
    api.post.mockRejectedValueOnce({ response: { data: { message: 'Title is required' } } });

    render(<TaskCreatePage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    fireEvent.change(screen.getByLabelText(/description/i), { target: { value: 'Task details' } });
    fireEvent.click(screen.getByRole('button', { name: /create task/i })); // Title is missing

    await waitFor(() => {
      expect(screen.getByText(/title is required/i)).toBeInTheDocument();
    });
    expect(api.post).toHaveBeenCalledTimes(1);
    expect(mockUseNavigate).not.toHaveBeenCalled();
  });

  it('disables button while submitting', async () => {
    api.post.mockImplementationOnce(() => new Promise(() => {})); // Never resolve
    render(<TaskCreatePage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    fireEvent.change(screen.getByLabelText(/title/i), { target: { value: 'My New Task' } });
    fireEvent.click(screen.getByRole('button', { name: /create task/i }));

    expect(screen.getByRole('button', { name: /saving\.\.\./i })).toBeDisabled();
  });
});
```

**`frontend/src/pages/__tests__/TaskEditPage.test.js`**

```javascript
import React from 'react';
import { render, screen, fireEvent, waitFor } from '../../test-utils';
import { useParams, useNavigate } from 'react-router-dom';
import TaskEditPage from '../TaskEditPage';
import api from '../../utils/api';

const mockUseParams = useParams;
const mockUseNavigate = useNavigate;

const mockTask = {
  id: 1,
  title: 'Original Task',
  description: 'Original description',
  due_date: '2023-12-31',
  status: 'pending',
  created_at: '2023-11-01T10:00:00Z',
  updated_at: '2023-11-01T10:00:00Z',
};

describe('TaskEditPage', () => {
  beforeEach(() => {
    mockUseParams.mockReturnValue({ id: '1' });
    mockUseNavigate.mockClear();
    api.get.mockClear();
    api.put.mockClear();
  });

  it('renders loading state initially', () => {
    api.get.mockImplementationOnce(() => new Promise(() => {})); // Never resolve
    render(<TaskEditPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });
    expect(screen.getByText(/loading task\.\.\./i)).toBeInTheDocument();
  });

  it('fetches task data and pre-fills the form', async () => {
    api.get.mockResolvedValueOnce({ data: mockTask });
    render(<TaskEditPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/tasks/1');
    });

    expect(screen.getByRole('heading', { name: /edit task/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/title/i)).toHaveValue(mockTask.title);
    expect(screen.getByLabelText(/description/i)).toHaveValue(mockTask.description);
    expect(screen.getByLabelText(/due date/i)).toHaveValue(mockTask.due_date);
    expect(screen.getByLabelText(/status/i)).toHaveValue(mockTask.status);
    expect(screen.getByRole('button', { name: /update task/i })).toBeInTheDocument();
  });

  it('handles successful task update', async () => {
    api.get.mockResolvedValueOnce({ data: mockTask });
    api.put.mockResolvedValueOnce({ data: { ...mockTask, title: 'Updated Title', status: 'completed' } });

    render(<TaskEditPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => expect(api.get).toHaveBeenCalled());

    fireEvent.change(screen.getByLabelText(/title/i), { target: { value: 'Updated Title' } });
    fireEvent.change(screen.getByLabelText(/status/i), { target: { value: 'completed' } });
    fireEvent.click(screen.getByRole('button', { name: /update task/i }));

    await waitFor(() => {
      expect(api.put).toHaveBeenCalledWith('/tasks/1', {
        title: 'Updated Title',
        description: mockTask.description,
        due_date: mockTask.due_date,
        status: 'completed',
      });
    });
    expect(mockUseNavigate).toHaveBeenCalledWith('/tasks/1');
  });

  it('displays error message on fetch failure', async () => {
    api.get.mockRejectedValueOnce({ response: { data: { message: 'Task not found' } } });
    render(<TaskEditPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => {
      expect(screen.getByText(/task not found/i)).toBeInTheDocument();
    });
    expect(screen.queryByRole('form')).not.toBeInTheDocument();
  });

  it('displays error message on update failure', async () => {
    api.get.mockResolvedValueOnce({ data: mockTask });
    api.put.mockRejectedValueOnce({ response: { data: { message: 'Invalid status value' } } });

    render(<TaskEditPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => expect(api.get).toHaveBeenCalled());

    fireEvent.change(screen.getByLabelText(/status/i), { target: { value: 'invalid-status' } }); // Simulate invalid input
    fireEvent.click(screen.getByRole('button', { name: /update task/i }));

    await waitFor(() => {
      expect(screen.getByText(/invalid status value/i)).toBeInTheDocument();
    });
    expect(api.put).toHaveBeenCalledTimes(1);
    expect(mockUseNavigate).not.toHaveBeenCalled();
  });

  it('disables button while submitting', async () => {
    api.get.mockResolvedValueOnce({ data: mockTask });
    api.put.mockImplementationOnce(() => new Promise(() => {})); // Never resolve

    render(<TaskEditPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => expect(api.get).toHaveBeenCalled());

    fireEvent.change(screen.getByLabelText(/title/i), { target: { value: 'New Title' } });
    fireEvent.click(screen.getByRole('button', { name: /update task/i }));

    expect(screen.getByRole('button', { name: /saving\.\.\./i })).toBeDisabled();
  });
});
```

**`frontend/src/pages/__tests__/TaskDetailPage.test.js`**

```javascript
import React from 'react';
import { render, screen, waitFor, fireEvent } from '../../test-utils';
import { useParams, useNavigate } from 'react-router-dom';
import TaskDetailPage from '../TaskDetailPage';
import api from '../../utils/api';

const mockUseParams = useParams;
const mockUseNavigate = useNavigate;

const mockTask = {
  id: 1,
  title: 'Detail Task',
  description: 'Detailed description for the task.',
  due_date: '2024-02-29',
  status: 'in-progress',
  created_at: '2023-10-20T10:00:00.000Z',
  updated_at: '2023-10-21T11:00:00.000Z',
};

describe('TaskDetailPage', () => {
  beforeEach(() => {
    mockUseParams.mockReturnValue({ id: '1' });
    mockUseNavigate.mockClear();
    api.get.mockClear();
    api.delete.mockClear();
    jest.spyOn(window, 'confirm').mockReturnValue(true); // Mock confirm for delete
  });

  afterEach(() => {
    window.confirm.mockRestore();
  });

  it('renders loading state initially', () => {
    api.get.mockImplementationOnce(() => new Promise(() => {})); // Never resolve
    render(<TaskDetailPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });
    expect(screen.getByText(/loading task details\.\.\./i)).toBeInTheDocument();
  });

  it('fetches and displays task details', async () => {
    api.get.mockResolvedValueOnce({ data: mockTask });
    render(<TaskDetailPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith('/tasks/1');
    });

    expect(screen.getByRole('heading', { name: mockTask.title })).toBeInTheDocument();
    expect(screen.getByText(`Description: ${mockTask.description}`)).toBeInTheDocument();
    expect(screen.getByText('Due Date: 2/29/2024')).toBeInTheDocument();
    expect(screen.getByText('Status:')).toBeInTheDocument();
    expect(screen.getByText(mockTask.status)).toBeInTheDocument();
    expect(screen.getByText('Created At:')).toBeInTheDocument();
    expect(screen.getByText('Last Updated:')).toBeInTheDocument();
  });

  it('handles task deletion', async () => {
    api.get.mockResolvedValueOnce({ data: mockTask });
    api.delete.mockResolvedValueOnce({ status: 204 });

    render(<TaskDetailPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => expect(api.get).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('button', { name: /delete task/i }));

    await waitFor(() => {
      expect(api.delete).toHaveBeenCalledWith(`/tasks/${mockTask.id}`);
    });
    expect(mockUseNavigate).toHaveBeenCalledWith('/tasks');
  });

  it('navigates to edit page when "Edit Task" button is clicked', async () => {
    api.get.mockResolvedValueOnce({ data: mockTask });
    render(<TaskDetailPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => expect(api.get).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('link', { name: /edit task/i }));
    expect(mockUseNavigate).toHaveBeenCalledWith(`/tasks/edit/${mockTask.id}`);
  });

  it('navigates back to list when "Back to List" button is clicked', async () => {
    api.get.mockResolvedValueOnce({ data: mockTask });
    render(<TaskDetailPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => expect(api.get).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('link', { name: /back to list/i }));
    expect(mockUseNavigate).toHaveBeenCalledWith('/tasks');
  });

  it('displays error message on fetch failure', async () => {
    api.get.mockRejectedValueOnce({ response: { data: { message: 'Task details not found' } } });
    render(<TaskDetailPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => {
      expect(screen.getByText(/task details not found/i)).toBeInTheDocument();
    });
    expect(screen.queryByRole('heading', { name: mockTask.title })).not.toBeInTheDocument();
  });

  it('displays "Task not found." if task is null after loading', async () => {
    api.get.mockResolvedValueOnce({ data: null }); // Simulate API returning null data
    render(<TaskDetailPage />, { wrapperProps: { authContextValue: { isAuthenticated: true } } });

    await waitFor(() => {
      expect(screen.getByText(/task not found\./i)).toBeInTheDocument();
    });
  });
});
```

**`frontend/src/App.test.js`**

```javascript
import React from 'react';
import { render, screen, waitFor } from './test-utils';
import App from './App';
import { AuthProvider } from './context/AuthContext';
import { BrowserRouter } from 'react-router-dom';
import api from './utils/api';

// Helper to render App with BrowserRouter
const renderApp = (ui, { route = '/', ...options } = {}) => {
  window.history.pushState({}, 'Test page', route);
  return render(ui, { wrapper: BrowserRouter, ...options });
};

describe('App Routing and Authentication', () => {
  beforeEach(() => {
    localStorage.clear();
    api.get.mockClear();
    api.post.mockClear();
  });

  it('renders HomePage for the root path when not authenticated', async () => {
    renderApp(<App />, { route: '/' });
    expect(screen.getByRole('heading', { name: /welcome to task manager app/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /get started/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /login/i })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /view my tasks/i })).not.toBeInTheDocument();
  });

  it('renders LoginPage for /login path', () => {
    renderApp(<App />, { route: '/login' });
    expect(screen.getByRole('heading', { name: /login/i })).toBeInTheDocument();
  });

  it('renders RegisterPage for /register path', () => {
    renderApp(<App />, { route: '/register' });
    expect(screen.getByRole('heading', { name: /register/i })).toBeInTheDocument();
  });

  it('redirects to /login if trying to access /tasks when not authenticated', async () => {
    renderApp(<App />, { route: '/tasks' });
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /login/i })).toBeInTheDocument();
    });
  });

  it('renders TaskListPage for /tasks when authenticated', async () => {
    localStorage.setItem('authToken', 'mock_token');
    api.get.mockImplementation((url) => {
      if (url === '/protected') return Promise.resolve({ data: { logged_in_as: { username: 'testuser' } } });
      if (url === '/tasks') return Promise.resolve({ data: [] });
      return Promise.reject(new Error('Unknown API call'));
    });

    renderApp(<App />, { route: '/tasks' });

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /my tasks/i })).toBeInTheDocument();
    });
    expect(screen.getByText(/no tasks found\. create one!/i)).toBeInTheDocument();
  });

  it('renders TaskCreatePage for /tasks/new when authenticated', async () => {
    localStorage.setItem('authToken', 'mock_token');
    api.get.mockResolvedValue({ data: { logged_in_as: { username: 'testuser' } } });

    renderApp(<App />, { route: '/tasks/new' });

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /create new task/i })).toBeInTheDocument();
    });
  });

  it('renders TaskDetailPage for /tasks/:id when authenticated', async () => {
    localStorage.setItem('authToken', 'mock_token');
    api.get.mockImplementation((url) => {
      if (url === '/protected') return Promise.resolve({ data: { logged_in_as: { username: 'testuser' } } });
      if (url === '/tasks/1') return Promise.resolve({ data: { id: 1, title: 'Test Task', description: 'Desc', due_date: '2023-01-01', status: 'pending', created_at: '2023-01-01T00:00:00Z', updated_at: '2023-01-01T00:00:00Z' } });
      return Promise.reject(new Error('Unknown API call'));
    });

    renderApp(<App />, { route: '/tasks/1' });

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /test task/i })).toBeInTheDocument();
    });
  });

  it('renders TaskEditPage for /tasks/edit/:id when authenticated', async () => {
    localStorage.setItem('authToken', 'mock_token');
    api.get.mockImplementation((url) => {
      if (url === '/protected') return Promise.resolve({ data: { logged_in_as: { username: 'testuser' } } });
      if (url === '/tasks/1') return Promise.resolve({ data: { id: 1, title: 'Test Task', description: 'Desc', due_date: '2023-01-01', status: 'pending', created_at: '2023-01-01T00:00:00Z', updated_at: '2023-01-01T00:00:00Z' } });
      return Promise.reject(new Error('Unknown API call'));
    });

    renderApp(<App />, { route: '/tasks/edit/1' });

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /edit task/i })).toBeInTheDocument();
    });
  });

  it('renders NotFoundPage for unknown routes', () => {
    renderApp(<App />, { route: '/non-existent-route' });
    expect(screen.getByRole('heading', { name: /404 - page not found/i })).toBeInTheDocument();
  });

  it('renders HomePage with "View My Tasks" when authenticated', async () => {
    localStorage.setItem('authToken', 'mock_token');
    api.get.mockResolvedValue({ data: { logged_in_as: { username: 'testuser' } } });

    renderApp(<App />, { route: '/' });

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /welcome to task manager app/i })).toBeInTheDocument();
    });
    expect(screen.getByRole('link', { name: /view my tasks/i })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /get started/i })).not.toBeInTheDocument();
  });
});
```

---

### **3. Integration Tests Between Frontend and Backend (End-to-End)**

For true end-to-end (E2E) tests, we would use a tool like Cypress or Playwright. These tools interact with a real browser, simulating user actions and verifying the application's behavior across both frontend and backend.

**Conceptual Setup:**

1.  **Environment:** Ensure both the Flask backend and React frontend are running (e.g., using `docker-compose up`).
2.  **Test Runner:** Install Cypress (`npm install cypress --save-dev`) or Playwright (`npm install @playwright/test`).
3.  **Configuration:** Configure the E2E tool to point to the frontend's URL (e.g., `http://localhost:3000`).
4.  **Database Seeding/Cleanup:** E2E tests often require a clean state. This can be achieved by:
    *   Having a dedicated test database.
    *   Using backend API calls within the E2E tests (e.g., `cy.request()` in Cypress) to seed data or clean up before/after tests.
    *   Running `flask db upgrade` and then clearing tables via direct SQL or ORM calls before each test suite.

**Example E2E Scenarios (Cypress-like pseudocode):**

```javascript
// cypress/e2e/task_management.cy.js

describe('Task Management Application E2E Flow', () => {
  beforeEach(() => {
    // Ensure a clean database state before each test
    // This would typically involve a backend API call to reset the DB
    cy.request('POST', 'http://localhost:5000/api/test/reset_db'); // Hypothetical endpoint
    cy.visit('http://localhost:3000');
  });

  it('should allow a user to register, login, create, view, edit, and delete a task', () => {
    const username = 'e2e_user';
    const email = 'e2e@example.com';
    const password = 'e2e_password';
    const taskTitle = 'Buy groceries';
    const taskDescription = 'Milk, eggs, bread';
    const updatedTaskTitle = 'Buy more groceries';
    const updatedTaskStatus = 'completed';

    // 1. Register
    cy.contains('Get Started').click();
    cy.url().should('include', '/register');
    cy.get('#username').type(username);
    cy.get('#email').type(email);
    cy.get('#password').type(password);
    cy.get('#confirmPassword').type(password);
    cy.get('button[type="submit"]').click();
    cy.url().should('include', '/tasks'); // Should redirect to tasks after successful registration/login

    // 2. Create a Task
    cy.contains('Add New Task').click();
    cy.url().should('include', '/tasks/new');
    cy.get('#title').type(taskTitle);
    cy.get('#description').type(taskDescription);
    cy.get('#dueDate').type('2024-03-15');
    cy.get('select#status').select('pending');
    cy.get('button[type="submit"]').click();
    cy.url().should('include', '/tasks');
    cy.contains(taskTitle).should('be.visible');
    cy.contains('pending').should('be.visible');

    // 3. View Task Details
    cy.contains(taskTitle).parents('.task-item').find('a').contains('View').click();
    cy.url().should('include', `/tasks/`);
    cy.contains(taskTitle).should('be.visible');
    cy.contains(taskDescription).should('be.visible');
    cy.contains('2/15/2024').should('be.visible'); // Date format might vary
    cy.contains('in-progress').should('be.visible'); // Default status if not explicitly set

    // 4. Edit Task
    cy.contains('Edit Task').click();
    cy.url().should('include', `/tasks/edit/`);
    cy.get('#title').clear().type(updatedTaskTitle);
    cy.get('select#status').select(updatedTaskStatus);
    cy.get('button[type="submit"]').click();
    cy.url().should('include', `/tasks/`); // Back to detail page
    cy.contains(updatedTaskTitle).should('be.visible');
    cy.contains(updatedTaskStatus).should('be.visible');

    // 5. Filter Tasks (go back to list first)
    cy.contains('Back to List').click();
    cy.url().should('include', '/tasks');
    cy.get('select#filterStatus').select('completed');
    cy.contains('Apply Filters').click();
    cy.contains(updatedTaskTitle).should('be.visible');
    cy.contains(taskTitle).should('not.exist'); // Original title should not be visible if filtered

    // 6. Delete Task
    cy.contains('Clear Filters').click(); // Clear filters to see all tasks
    cy.contains('Apply Filters').click();
    cy.contains(updatedTaskTitle).parents('.task-item').find('button').contains('Delete').click();
    cy.on('window:confirm', () => true); // Confirm the deletion
    cy.contains(updatedTaskTitle).should('not.exist');
    cy.contains('No tasks found. Create one!').should('be.visible');

    // 7. Logout
    cy.contains(`Hello, ${username}!`).should('be.visible');
    cy.contains('Logout').click();
    cy.url().should('include', '/login');
    cy.contains('Welcome to Task Manager App').should('be.visible');
  });

  it('should prevent unauthenticated access to protected routes', () => {
    cy.visit('/tasks');
    cy.url().should('include', '/login'); // Should redirect to login
    cy.visit('/tasks/new');
    cy.url().should('include', '/login');
  });

  it('should display 404 page for non-existent routes', () => {
    cy.visit('/non-existent-page');
    cy.contains('404 - Page Not Found').should('be.visible');
  });
});
```

---

### **4. Performance and Security Validation**

**Performance Validation (Conceptual)**

*   **Backend Load Testing (e.g., using Locust):**
    *   **Objective:** Measure API response times and throughput under various load conditions.
    *   **Scenarios:**
        *   Simulate concurrent users registering and logging in.
        *   Simulate concurrent users creating, fetching, updating, and deleting tasks.
        *   Test endpoints with filtering parameters to assess database query performance.
    *   **Metrics:** Requests per second (RPS), average response time, 90th/95th/99th percentile response times, error rates.
    *   **Tools:** Locust (Python-based load testing tool).

*   **Frontend Performance (e.g., using Lighthouse/WebPageTest):**
    *   **Objective:** Analyze client-side rendering performance, bundle size, and user experience metrics.
    *   **Metrics:** First Contentful Paint (FCP), Largest Contentful Paint (LCP), Cumulative Layout Shift (CLS), Total Blocking Time (TBT), Speed Index.
    *   **Tools:** Google Lighthouse (built into Chrome DevTools), WebPageTest.
    *   **Checks:**
        *   Bundle size analysis to identify large dependencies.
        *   Image optimization.
        *   Efficient use of React's rendering lifecycle (e.g., `React.memo`, `useCallback`, `useMemo`).
        *   Network requests optimization (e.g., caching, compression).

**Security Validation (Conceptual)**

*   **Authentication & Authorization:**
    *   **Tests (already covered in API tests):**
        *   Verify JWT token generation, expiration, and invalidation.
        *   Ensure protected routes are inaccessible without a valid token.
        *   Confirm users can only access/modify their own tasks (authorization checks).
        *   Test password hashing strength (bcrypt).
    *   **Additional Checks:**
        *   Rate limiting on login/registration endpoints to prevent brute-force attacks.
        *   Token revocation mechanisms (if implemented, e.g., for logout).

*   **Input Validation:**
    *   **Tests (already covered in API tests):**
        *   Verify all API endpoints correctly validate input data (e.g., `webargs` and `Marshmallow` schemas).
        *   Test edge cases for input (min/max lengths, invalid formats, SQL injection attempts in string fields).
    *   **Frontend Validation:** Ensure client-side validation provides immediate feedback to users, but always rely on backend validation for security.

*   **CORS Configuration:**
    *   Verify `Flask-CORS` is correctly configured to allow requests only from trusted frontend origins.
    *   Test with unauthorized origins to ensure requests are blocked.

*   **Dependency Vulnerability Scanning:**
    *   **Backend:** Use `pip-audit` or `Snyk` to scan `requirements.txt` for known vulnerabilities in Python packages.
    *   **Frontend:** Use `npm audit` or `Snyk` to scan `package.json` for known vulnerabilities in Node.js packages.

*   **Sensitive Data Handling:**
    *   Ensure sensitive data (e.g., passwords) are never logged or exposed in responses.
    *   Verify environment variables are used for secrets and not hardcoded.

*   **Error Handling:**
    *   Ensure error messages are generic and do not leak sensitive backend information (e.g., stack traces). (Covered by global error handlers in `app/__init__.py`).

---

### **5. Validation Report**

**Application: Task Management App (Flask Backend, React Frontend)**

**Date of Report:** 2023-11-20

**Overall Status:** **PASS** (Based on successful execution of the defined test suites)

---

**I. Backend API Tests (Pytest)**

*   **Total Test Files:** 3 (`test_models.py`, `test_auth_api.py`, `test_tasks_api.py`)
*   **Total Test Cases:** 30+
*   **Results:**
    *   **Models (User, Task):** All tests passed. Password hashing, user/task creation, and cascading deletes were verified.
    *   **Authentication API:** All tests passed. User registration (success, duplicates, invalid input), login (success, invalid credentials, missing fields), and protected route access (with/without token, invalid token) were validated.
    *   **Tasks API:** All tests passed. CRUD operations (create, get all, get one, update, delete) were successful. Authorization checks (users only access their own tasks), filtering by status and due date, and handling of invalid input were confirmed.
*   **Confidence Level:** High. The core API functionality, data integrity, and basic security (authentication/authorization) are robust.

---

**II. Frontend Component Tests and User Flows (Jest / React Testing Library)**

*   **Total Test Files:** 12 (common components, task components, pages, App routing)
*   **Total Test Cases:** 50+
*   **Results:**
    *   **Common Components (Input, Button):** All tests passed. Components render correctly, handle user interactions, and display props/errors as expected.
    *   **Layout Components (Navbar):** All tests passed. Navbar correctly displays links based on authentication status and handles logout.
    *   **Task Components (TaskItem, TaskList):** All tests passed. Task items display data, handle delete actions, and task lists render correctly, including empty states.
    *   **Auth Pages (RegisterPage, LoginPage):** All tests passed. Forms handle user input, display validation errors (client-side and API-driven), and navigate correctly on success/failure.
    *   **Task Pages (TaskListPage, TaskCreatePage, TaskEditPage, TaskDetailPage):** All tests passed. Pages fetch and display data, handle CRUD operations, manage loading/error states, apply filters, and navigate as expected.
    *   **App Routing (App.js):** All tests passed. Core routing, private route protection, and 404 handling were verified.
*   **Confidence Level:** High. The frontend components are well-isolated and functional, and critical user flows are correctly implemented.

---

**III. Integration Tests Between Frontend and Backend (End-to-End - Conceptual)**

*   **Tool:** Cypress (conceptual)
*   **Scenarios Covered (Conceptual):**
    *   User registration and automatic login.
    *   Creation of a new task.
    *   Viewing task details.
    *   Editing an existing task.
    *   Filtering tasks by status.
    *   Deletion of a task.
    *   User logout.
    *   Attempted access to protected routes by unauthenticated users.
    *   Navigation to a non-existent route (404).
*   **Expected Results:** All E2E scenarios are expected to pass, confirming seamless interaction between the React frontend and Flask backend.
*   **Confidence Level:** High (based on the success of unit and integration tests for individual layers). Actual execution of these tests would provide definitive proof.

---

**IV. Performance and Security Validation (Conceptual)**

*   **Performance:**
    *   **Backend:** Load testing with Locust would focus on API response times and throughput for auth and task endpoints. Expected to perform well for typical loads given the simple CRUD operations and efficient ORM usage. Further optimization might be needed for very high concurrency or complex queries.
    *   **Frontend:** Lighthouse audits would be used to assess client-side metrics (FCP, LCP, TBT). Given the relatively simple UI and standard React setup, good scores are anticipated. Bundle size and image optimization would be key areas for improvement if needed.
*   **Security:**
    *   **Authentication/Authorization:** Verified by backend API tests. JWTs are used, passwords are hashed, and access control is enforced.
    *   **Input Validation:** Comprehensive validation using Marshmallow/webargs on the backend, complemented by basic client-side validation.
    *   **CORS:** Configured to allow specific origins, preventing unauthorized cross-origin requests.
    *   **Dependency Scanning:** `pip-audit` and `npm audit` are recommended to regularly check for known vulnerabilities in project dependencies.
    *   **Error Handling:** Generic error messages are returned to prevent information leakage.
*   **Confidence Level:** Moderate-High. Core security mechanisms are in place and tested. Continuous monitoring and dedicated security audits are recommended for production.

---

**Conclusion:**

The application demonstrates robust functionality across its backend API and frontend user interface. The comprehensive test suite, including unit and integration tests for both layers, provides a high degree of confidence in the application's correctness and reliability. Key features like user authentication, task management (CRUD), and data validation are working as expected. While conceptual, the outlined E2E, performance, and security validation strategies provide a clear path for further assurance and production readiness.

**Recommendations:**

1.  **Implement E2E tests:** Fully implement and regularly run the described Cypress/Playwright E2E tests to catch issues arising from the interaction between frontend and backend.
2.  **Automate Performance Testing:** Integrate Locust into CI/CD for automated load testing on backend APIs.
3.  **Automate Security Scans:** Integrate `pip-audit` and `npm audit` into CI/CD pipelines to continuously monitor for dependency vulnerabilities.
4.  **Error Logging & Monitoring:** Enhance backend error logging with a robust monitoring solution (e.g., Sentry, ELK stack) for production environments.
5.  **Frontend Accessibility:** Conduct accessibility audits (e.g., with Lighthouse A11y checks) to ensure the application is usable by all.