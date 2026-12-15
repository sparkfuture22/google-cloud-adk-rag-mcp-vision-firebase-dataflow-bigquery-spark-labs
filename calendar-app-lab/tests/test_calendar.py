import unittest
from calendar import number_to_roman

class TestCalendar(unittest.TestCase):
    """Unit tests for the number_to_roman function."""

    def test_single_digits(self):
        """Test basic single Roman numeral symbols."""
        self.assertEqual(number_to_roman(1), 'I')
        self.assertEqual(number_to_roman(5), 'V')
        self.assertEqual(number_to_roman(10), 'X')
        self.assertEqual(number_to_roman(50), 'L')
        self.assertEqual(number_to_roman(100), 'C')
        self.assertEqual(number_to_roman(500), 'D')
        self.assertEqual(number_to_roman(1000), 'M')

    def test_additive_combinations(self):
        """Test numbers that are simple additions of symbols."""
        self.assertEqual(number_to_roman(2), 'II')
        self.assertEqual(number_to_roman(3), 'III')
        self.assertEqual(number_to_roman(6), 'VI')
        self.assertEqual(number_to_roman(11), 'XI')
        self.assertEqual(number_to_roman(15), 'XV')
        self.assertEqual(number_to_roman(20), 'XX')
        self.assertEqual(number_to_roman(1666), 'MDCLXVI')

    def test_subtractive_combinations(self):
        """Test numbers that require subtractive notation (e.g., 4, 9, 40)."""
        self.assertEqual(number_to_roman(4), 'IV')
        self.assertEqual(number_to_roman(9), 'IX')
        self.assertEqual(number_to_roman(40), 'XL')
        self.assertEqual(number_to_roman(90), 'XC')
        self.assertEqual(number_to_roman(400), 'CD')
        self.assertEqual(number_to_roman(900), 'CM')

    def test_complex_numbers(self):
        """Test complex combinations including subtractive and additive forms."""
        self.assertEqual(number_to_roman(2024), 'MMXXIV')
        self.assertEqual(number_to_roman(1987), 'MCMLXXXVII')
        self.assertEqual(number_to_roman(3999), 'MMMCMXCIX')

    def test_input_types(self):
        """Test that the function handles both integers and numeric strings."""
        self.assertEqual(number_to_roman("10"), 'X')
        self.assertEqual(number_to_roman("2024"), 'MMXXIV')

    def test_invalid_inputs(self):
        """Test how the function handles non-integer inputs or non-numeric strings."""
        with self.assertRaises(ValueError):
            number_to_roman("abc")
        with self.assertRaises(ValueError):
            number_to_roman(-5)
        with self.assertRaises(ValueError):
            number_to_roman(0)
        with self.assertRaises(ValueError):
            number_to_roman(4000)

if __name__ == '__main__':
    unittest.main()
