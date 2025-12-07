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
