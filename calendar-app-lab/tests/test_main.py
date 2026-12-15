import unittest
from main import app

class TestWebRoutes(unittest.TestCase):
    """Unit tests for the Flask web routes."""

    def setUp(self):
        """Set up the test client before each test."""
        app.config['TESTING'] = True
        self.client = app.test_client()

    def test_home_page(self):
        """Test that the homepage loads correctly."""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Roman Numerals', response.data)

    def test_conversion_route(self):
        """Test the conversion route with a valid number."""
        response = self.client.post('/convert', data={'number': '2024'})
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'2024', response.data)
        self.assertIn(b'MMXXIV', response.data)

    def test_conversion_route_subtractive(self):
        """Test the conversion route with a subtractive notation case."""
        response = self.client.post('/convert', data={'number': '944'})
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'CMXLIV', response.data)

    def test_conversion_route_invalid(self):
        """Test the conversion route with an invalid negative number."""
        response = self.client.post('/convert', data={'number': '-5'})
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Number must be a positive integer.', response.data)
        self.assertIn(b'Error:', response.data)

if __name__ == '__main__':
    unittest.main()
