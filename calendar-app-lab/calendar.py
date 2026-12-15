# Copyright 2024 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
This module provides utility functions for numerical conversions.
Currently, it supports converting integer numbers to Roman numerals.
"""


def number_to_roman(number):
    """
    Converts an integer or a string representation of an integer to a Roman numeral.

    Args:
        number (int or str): The number to be converted. It must be a positive integer.

    Returns:
        str: The Roman numeral representation of the input number.

    Example:
        >>> number_to_roman(2024)
        'MMXXIV'
    """
    if number is None:
        raise ValueError("Input cannot be None")

    try:
        number = int(number)
    except (ValueError, TypeError):
        raise ValueError(f"Invalid input: {number}. Must be an integer or numeric string.")

    if number <= 0:
        raise ValueError("Number must be a positive integer.")
    
    if number > 3999:
        raise ValueError("Standard Roman numerals only support numbers up to 3999.")

    # Mapping of Roman numeral values in descending order
    # Including subtractive notation pairs
    roman_map = [
        (1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'),
        (100, 'C'), (90, 'XC'), (50, 'L'), (40, 'XL'),
        (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')
    ]

    result = ""
    for value, symbol in roman_map:
        while number >= value:
            result += symbol
            number -= value

    return result