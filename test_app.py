import pytest
from app import app  # Import your Flask app instance


@pytest.fixture
def client():
    # Put the app into testing mode so exceptions propagate clearly
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client

def test_health():
    # Create a test client using the Flask application configured for testing
    with app.test_client() as client:
        # Send a GET request to the /health endpoint
        response = client.get("/health")

        # Assert that the response status code is 200 (OK)
        assert response.status_code == 200

        # Assert that the response JSON matches the expected output
        assert response.get_json() == {"status": "healthy"}

def test_version(monkeypatch):
    # Create a test client using the Flask application configured for testing
    with app.test_client() as client:
        expected_version = "test-sha-123"
        monkeypatch.setenv("APP_VERSION", expected_version)
        # Send a GET request to the /version endpoint
        response = client.get("/version")

        # Assert that the response status code is 200 (OK)
        assert response.status_code == 200

        # Assert that the response JSON matches the expected output
        assert response.get_data(as_text=True) == f"Version: {expected_version}!"
        

def test_holland_route(client, capsys):
    # 1. Simulate a GET request to /holland
    response = client.get("/holland")

    # 2. Verify the HTTP status code is 200 (OK)
    assert response.status_code == 200

    # 3. Verify the returned response body (decode bytes to string)
    assert response.get_data(as_text=True) == "Hello, Holland!\n\n </br> Holland is a region in the Netherlands, known for its windmills, tulips, and canals.\n\n"

    # 4. (Optional) Verify the print output using pytest's built-in capsys fixture
    captured = capsys.readouterr()
    assert "hello Holland" in captured.out