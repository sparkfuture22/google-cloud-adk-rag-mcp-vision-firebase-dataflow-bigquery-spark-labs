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
Main entry point for the Roman Numeral Converter Flask application.
This module defines the web routes and handles HTTP requests for the application.
"""


import os
from flask import Flask, render_template, request
import calendar

app = Flask(__name__)


@app.route("/", methods=["GET"])
def home_page():
    """
    Renders the homepage of the application.

    Returns:
        str: The rendered HTML content of index.html.
    """
    return render_template("index.html")


@app.route("/convert", methods=["POST"])
def convert():
    """
    Handles the POST request for number conversion.
    Retrieves the number from the form, converts it to Roman numerals,
    and renders the result page or shows an error message.

    Returns:
        str: The rendered HTML content of convert.html or index.html with an error message.
    """
    number = request.form["number"]
    try:
        roman = calendar.number_to_roman(number)
        return render_template("convert.html", number=number, roman=roman)
    except ValueError as e:
        return render_template("index.html", error=str(e))


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
