from flask import Flask, render_template, request, redirect, url_for, send_file
import json
import os
import csv
from datetime import datetime

app = Flask(__name__)

# ============================================================
# DATABASE CONFIGURATION
# ============================================================

DATA_FOLDER = "data"
EXPORT_FOLDER = "exports"
FILE_PATH = os.path.join(DATA_FOLDER, "database.json")

all_transactions = []
monthly_budget = 0.0


# ============================================================
# DATABASE FUNCTIONS
# ============================================================

def save_data_to_file():
    """Save transactions and budget into database.json."""

    if not os.path.exists(DATA_FOLDER):
        os.makedirs(DATA_FOLDER)

    save_package = {
        "transactions": all_transactions,
        "budget": monthly_budget
    }

    with open(FILE_PATH, "w", encoding="utf-8") as file:
        json.dump(save_package, file, indent=4)


def load_data_from_file():
    """Load transactions and budget from database.json."""

    global all_transactions, monthly_budget

    try:
        with open(FILE_PATH, "r", encoding="utf-8") as file:
            data_package = json.load(file)

            all_transactions = data_package.get("transactions", [])
            monthly_budget = data_package.get("budget", 0.0)

    except FileNotFoundError:

        all_transactions = []
        monthly_budget = 0.0


# Load database when Flask starts
load_data_from_file()


# ============================================================
# FINANCIAL CALCULATIONS
# ============================================================

def calculate_finances():
    """Calculate the main financial statistics."""

    total_income = 0.0
    total_expenses = 0.0

    for transaction in all_transactions:

        if transaction["type"].lower() == "income":
            total_income += transaction["amount"]

        elif transaction["type"].lower() == "expense":
            total_expenses += transaction["amount"]

    net_balance = total_income - total_expenses

    if total_income > 0:
        savings_rate = (net_balance / total_income) * 100
    else:
        savings_rate = 0.0

    if monthly_budget > 0:
        budget_percentage = (total_expenses / monthly_budget) * 100
        remaining_budget = monthly_budget - total_expenses
    else:
        budget_percentage = 0.0
        remaining_budget = 0.0

    return {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "net_balance": net_balance,
        "savings_rate": savings_rate,
        "budget_percentage": budget_percentage,
        "remaining_budget": remaining_budget
    }


def calculate_categories():
    """Calculate expense totals grouped by category."""

    category_totals = {}

    for transaction in all_transactions:

        if transaction["type"].lower() == "expense":

            category = transaction["category"].title()
            amount = transaction["amount"]

            if category in category_totals:
                category_totals[category] += amount
            else:
                category_totals[category] = amount

    return category_totals


# ============================================================
# HOME / DASHBOARD
# ============================================================

@app.route("/")
def home():

    finances = calculate_finances()
    categories = calculate_categories()

    return render_template(
        "index.html",
        transactions=all_transactions,
        monthly_budget=monthly_budget,
        finances=finances,
        categories=categories
    )


# ============================================================
# ADD INCOME
# ============================================================

@app.route("/add-income", methods=["POST"])
def add_income():

    global all_transactions

    try:

        amount = float(request.form["amount"])
        category = request.form["category"].strip()

        if amount <= 0 or not category:
            return redirect(url_for("home"))

        transaction = {
            "type": "Income",
            "amount": amount,
            "category": category,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M")
        }

        all_transactions.append(transaction)

        save_data_to_file()

    except ValueError:
        pass

    return redirect(url_for("home"))


# ============================================================
# ADD EXPENSE
# ============================================================

@app.route("/add-expense", methods=["POST"])
def add_expense():

    global all_transactions

    try:

        amount = float(request.form["amount"])
        category = request.form["category"].strip()

        if amount <= 0 or not category:
            return redirect(url_for("home"))

        transaction = {
            "type": "Expense",
            "amount": amount,
            "category": category,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M")
        }

        all_transactions.append(transaction)

        save_data_to_file()

    except ValueError:
        pass

    return redirect(url_for("home"))


# ============================================================
# DELETE TRANSACTION
# ============================================================

@app.route("/delete/<int:index>", methods=["POST"])
def delete_transaction(index):

    global all_transactions

    if 0 <= index < len(all_transactions):

        all_transactions.pop(index)

        save_data_to_file()

    return redirect(url_for("home"))


# ============================================================
# SET MONTHLY BUDGET
# ============================================================

@app.route("/set-budget", methods=["POST"])
def set_budget():

    global monthly_budget

    try:

        new_budget = float(request.form["budget"])

        if new_budget >= 0:
            monthly_budget = new_budget
            save_data_to_file()

    except ValueError:
        pass

    return redirect(url_for("home"))


# ============================================================
# SEARCH TRANSACTIONS
# ============================================================

@app.route("/search")
def search():

    keyword = request.args.get("keyword", "").strip().lower()

    if not keyword:
        return redirect(url_for("home"))

    results = []

    for transaction in all_transactions:

        category = transaction["category"].lower()
        transaction_type = transaction["type"].lower()

        if keyword in category or keyword in transaction_type:
            results.append(transaction)

    finances = calculate_finances()
    categories = calculate_categories()

    return render_template(
        "index.html",
        transactions=results,
        monthly_budget=monthly_budget,
        finances=finances,
        categories=categories,
        search_keyword=keyword
    )


# ============================================================
# EXPORT CSV
# ============================================================

@app.route("/export")
def export_data():

    if not os.path.exists(EXPORT_FOLDER):
        os.makedirs(EXPORT_FOLDER)

    file_path = os.path.join(
        EXPORT_FOLDER,
        "finance_report.csv"
    )

    with open(
        file_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as csv_file:

        fieldnames = [
            "Type",
            "Category",
            "Amount",
            "Date"
        ]

        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        for transaction in all_transactions:

            writer.writerow({
                "Type": transaction["type"],
                "Category": transaction["category"],
                "Amount": transaction["amount"],
                "Date": transaction.get("date", "N/A")
            })

    return send_file(
        file_path,
        as_attachment=True,
        download_name="finance_report.csv"
    )


# ============================================================
# LOAD CSV
# ============================================================

@app.route("/load-csv", methods=["POST"])
def load_csv():

    global all_transactions

    uploaded_file = request.files.get("csv_file")

    if not uploaded_file:
        return redirect(url_for("home"))

    try:

        new_transactions = []

        stream = uploaded_file.stream.read().decode("utf-8").splitlines()

        reader = csv.DictReader(stream)

        for row in reader:

            transaction = {
                "type": row["Type"],
                "category": row["Category"],
                "amount": float(row["Amount"]),
                "date": row.get("Date", "Imported")
            }

            new_transactions.append(transaction)

        all_transactions = new_transactions

        save_data_to_file()

    except Exception as error:

        print("CSV import error:", error)

    return redirect(url_for("home"))


# ============================================================
# RUN APPLICATION
# ============================================================
# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == '__main__':
    import threading
    import webview

    # Start Flask in a background thread
    flask_thread = threading.Thread(target=lambda: app.run(port=5000, debug=False, use_reloader=False))
    flask_thread.daemon = True
    flask_thread.start()

    # Create and launch the native desktop window
    webview.create_window(
        "Finance Manager",
        "http://127.0.0.1:5000"
    )
    webview.start()
