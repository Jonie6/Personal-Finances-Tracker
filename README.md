# Personal Finance Tracker

A Python CLI tool that ingests real bank CSV exports, auto-categorizes transactions using keyword matching, and generates spending visualizations — by category, monthly trends, and budget vs. actual.

## Features
- Loads CSV exports from major banks (Chase, BofA, and generic formats)
- Auto-categorizes transactions by keyword matching (fully customizable)
- Three charts: spending by category, monthly trends, budget vs. actual
- Budget editor — set monthly limits per category, saved to JSON
- Exports a clean categorized CSV for further analysis

## Example Output

```
==================================================
  FINANCIAL SUMMARY
==================================================
  Transactions analyzed : 87
  Date range            : 2025-01-01 → 2025-03-31
  Total income          : $  4,200.00
  Total expenses        : $  3,142.58
  Net                   : $  1,057.42

  Spending by Category:
    Groceries              $   412.33
    Food & Drink           $   318.75
    Transportation         $   201.40
    Entertainment          $    89.99
    Shopping               $   210.00
    Utilities              $   110.00
    Health                 $    45.00
    Other                  $    55.11
==================================================
```

## Requirements

- Python 3.8+
- pandas
- matplotlib

## Installation

```bash
pip install pandas matplotlib
```

## Usage

```bash
# Basic analysis + charts
python finance_tracker.py --file transactions.csv

# Filter to a specific month
python finance_tracker.py --file transactions.csv --month 2025-03

# Include budget vs. actual chart
python finance_tracker.py --file transactions.csv --budget

# Edit your monthly budget interactively
python finance_tracker.py --file transactions.csv --edit-budget
```

## How to Export Your Bank CSV

- **Chase:** Accounts → Download → CSV
- **Bank of America:** Accounts → Download → Microsoft Excel format (CSV)
- **Wells Fargo:** Accounts → Download Transactions → Comma Separated Values

## Customizing Categories

Open `finance_tracker.py` and edit the `CATEGORY_RULES` dictionary at the top. Add any merchant names or keywords that match your spending:

```python
CATEGORY_RULES = {
    "Food & Drink": ["starbucks", "moto deli", "chipotle", ...],
    "Groceries":    ["vons", "sprouts", ...],
    # Add your own categories here
}
```

## Concepts Demonstrated
- CSV ingestion and normalization with pandas
- Keyword-based text classification
- Time-series analysis and groupby aggregations
- Data visualization with matplotlib
- JSON-based persistent configuration
- Argparse CLI design
