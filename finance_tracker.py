"""
Personal Finance Tracker
========================
Loads bank CSV exports, auto-categorizes transactions, and generates
spending charts: by category, monthly trends, and budget vs. actual.

Requirements:
    pip install pandas matplotlib

Usage:
    python finance_tracker.py --file transactions.csv
    python finance_tracker.py --file transactions.csv --budget
    python finance_tracker.py --file transactions.csv --month 2025-03
"""

import argparse
import json
import os
import re
from datetime import datetime
from collections import defaultdict

try:
    import pandas as pd
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker
except ImportError:
    print("Missing libraries. Run: pip install pandas matplotlib")
    exit(1)


# ── Category Rules ────────────────────────────────────────────────────────────
# Add your own keywords here to improve auto-categorization.

CATEGORY_RULES = {
    "Food & Drink":    ["starbucks", "mcdonald", "chipotle", "subway", "doordash",
                        "grubhub", "uber eats", "chick-fil", "taco bell", "panda",
                        "pizza", "sushi", "coffee", "cafe", "deli", "restaurant",
                        "moto deli"],
    "Groceries":       ["walmart", "target", "kroger", "safeway", "trader joe",
                        "whole foods", "sprouts", "ralph", "vons", "costco", "aldi"],
    "Transportation":  ["shell", "chevron", "arco", "76 gas", "exxon", "mobil",
                        "uber", "lyft", "parking", "toll", "autozone", "jiffy lube"],
    "Entertainment":   ["netflix", "spotify", "hulu", "disney", "amazon prime",
                        "youtube", "steam", "playstation", "xbox", "ticketmaster",
                        "movie", "cinema", "concert"],
    "Shopping":        ["amazon", "ebay", "etsy", "shein", "zara", "h&m",
                        "nordstrom", "best buy", "apple store", "nike", "adidas"],
    "Health":          ["cvs", "walgreens", "rite aid", "pharmacy", "doctor",
                        "dentist", "gym", "planet fitness", "24 hour fitness"],
    "Utilities":       ["at&t", "verizon", "t-mobile", "internet", "electric",
                        "water bill", "gas bill", "sdge", "cox"],
    "Education":       ["tuition", "csusm", "miracosta", "textbook", "chegg",
                        "coursera", "udemy", "amazon education"],
    "Income":          ["payroll", "direct deposit", "venmo credit", "zelle credit",
                        "refund", "cashback"],
}

DEFAULT_BUDGET = {
    "Food & Drink":    200,
    "Groceries":       300,
    "Transportation":  150,
    "Entertainment":   50,
    "Shopping":        100,
    "Health":          50,
    "Utilities":       100,
    "Education":       100,
    "Other":           100,
}

BUDGET_FILE = "budget.json"


# ── CSV Loading ───────────────────────────────────────────────────────────────

def load_csv(filepath):
    """
    Load a bank CSV and normalize columns to: date, description, amount.
    Handles common formats from Chase, BofA, and generic exports.
    """
    df = pd.read_csv(filepath)
    df.columns = [c.strip().lower() for c in df.columns]

    # Normalize date column
    date_candidates = [c for c in df.columns if "date" in c]
    if not date_candidates:
        raise ValueError("No date column found in CSV.")
    df["date"] = pd.to_datetime(df[date_candidates[0]])

    # Normalize description column
    desc_candidates = [c for c in df.columns if any(k in c for k in ["desc", "memo", "name", "payee", "merchant"])]
    if not desc_candidates:
        raise ValueError("No description column found in CSV.")
    df["description"] = df[desc_candidates[0]].astype(str)

    # Normalize amount column
    # Some banks use separate debit/credit columns
    if "amount" in df.columns:
        df["amount"] = pd.to_numeric(df["amount"].astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce")
    elif "debit" in df.columns and "credit" in df.columns:
        debit  = pd.to_numeric(df["debit"].astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce").fillna(0)
        credit = pd.to_numeric(df["credit"].astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce").fillna(0)
        df["amount"] = credit - debit  # positive = income, negative = expense
    else:
        raise ValueError("No amount/debit/credit column found in CSV.")

    df = df[["date", "description", "amount"]].dropna()
    df = df[df["amount"] != 0]
    return df.sort_values("date")


# ── Categorization ────────────────────────────────────────────────────────────

def categorize(description):
    """Match a transaction description to a category using keyword rules."""
    desc_lower = description.lower()
    for category, keywords in CATEGORY_RULES.items():
        if any(kw in desc_lower for kw in keywords):
            return category
    return "Other"


def apply_categories(df):
    df["category"] = df["description"].apply(categorize)
    return df


# ── Filtering ─────────────────────────────────────────────────────────────────

def filter_by_month(df, month_str):
    """Filter to a specific month, e.g. '2025-03'."""
    try:
        month = pd.Period(month_str, freq="M")
        mask = df["date"].dt.to_period("M") == month
        return df[mask]
    except Exception:
        print(f"Invalid month format '{month_str}'. Use YYYY-MM.")
        return df


def expenses_only(df):
    """Return only spending rows (negative amounts, excluding Income)."""
    return df[(df["amount"] < 0) & (df["category"] != "Income")].copy()


# ── Budget ────────────────────────────────────────────────────────────────────

def load_budget():
    if os.path.exists(BUDGET_FILE):
        with open(BUDGET_FILE) as f:
            return json.load(f)
    return DEFAULT_BUDGET.copy()


def save_budget(budget):
    with open(BUDGET_FILE, "w") as f:
        json.dump(budget, f, indent=2)
    print(f"Budget saved to {BUDGET_FILE}")


def edit_budget_interactively(budget):
    print("\nCurrent monthly budget (press Enter to keep):")
    for cat, amount in budget.items():
        val = input(f"  {cat:<20} ${amount:>6}  → ").strip()
        if val:
            try:
                budget[cat] = float(val)
            except ValueError:
                print(f"  Invalid input, keeping ${amount}")
    save_budget(budget)
    return budget


# ── Charts ────────────────────────────────────────────────────────────────────

COLORS = ["#4C9BE8", "#E87C4C", "#4CE88A", "#E8D44C",
          "#A44CE8", "#E84C7C", "#4CE8D4", "#E8A44C", "#7C7C7C"]


def chart_spending_by_category(df, title_suffix=""):
    exp = expenses_only(df)
    if exp.empty:
        print("No expense data to chart.")
        return

    totals = exp.groupby("category")["amount"].sum().abs().sort_values(ascending=False)

    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.bar(totals.index, totals.values, color=COLORS[:len(totals)], edgecolor="white", linewidth=0.8)

    for bar, val in zip(bars, totals.values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                f"${val:.0f}", ha="center", va="bottom", fontsize=9, fontweight="bold")

    ax.set_title(f"Spending by Category{title_suffix}", fontsize=14, fontweight="bold", pad=12)
    ax.set_ylabel("Amount ($)")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
    ax.set_xticklabels(totals.index, rotation=30, ha="right")
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    fname = "chart_by_category.png"
    plt.savefig(fname, dpi=150)
    print(f"Saved: {fname}")
    plt.show()


def chart_monthly_trends(df):
    exp = expenses_only(df)
    if exp.empty:
        print("No expense data to chart.")
        return

    exp["month"] = exp["date"].dt.to_period("M")
    monthly = exp.groupby("month")["amount"].sum().abs()

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(monthly.index.astype(str), monthly.values,
            marker="o", color="#4C9BE8", linewidth=2.5, markersize=7)
    ax.fill_between(range(len(monthly)), monthly.values, alpha=0.12, color="#4C9BE8")

    for i, (label, val) in enumerate(zip(monthly.index.astype(str), monthly.values)):
        ax.text(i, val + 10, f"${val:.0f}", ha="center", fontsize=9, fontweight="bold")

    ax.set_title("Monthly Spending Trends", fontsize=14, fontweight="bold", pad=12)
    ax.set_ylabel("Total Spent ($)")
    ax.set_xticks(range(len(monthly)))
    ax.set_xticklabels(monthly.index.astype(str), rotation=30, ha="right")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    fname = "chart_monthly_trends.png"
    plt.savefig(fname, dpi=150)
    print(f"Saved: {fname}")
    plt.show()


def chart_budget_vs_actual(df, budget):
    exp = expenses_only(df)
    if exp.empty:
        print("No expense data to chart.")
        return

    actual = exp.groupby("category")["amount"].sum().abs()
    categories = [c for c in budget if c in actual.index or budget[c] > 0]

    budget_vals = [budget.get(c, 0) for c in categories]
    actual_vals = [actual.get(c, 0) for c in categories]

    x = range(len(categories))
    width = 0.38

    fig, ax = plt.subplots(figsize=(10, 5))
    bars_b = ax.bar([i - width/2 for i in x], budget_vals, width, label="Budget",
                    color="#4CE88A", edgecolor="white")
    bars_a = ax.bar([i + width/2 for i in x], actual_vals, width, label="Actual",
                    color=[("#E84C4C" if a > b else "#4C9BE8") for a, b in zip(actual_vals, budget_vals)],
                    edgecolor="white")

    ax.set_title("Budget vs. Actual Spending", fontsize=14, fontweight="bold", pad=12)
    ax.set_ylabel("Amount ($)")
    ax.set_xticks(list(x))
    ax.set_xticklabels(categories, rotation=30, ha="right")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
    ax.legend()
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    fname = "chart_budget_vs_actual.png"
    plt.savefig(fname, dpi=150)
    print(f"Saved: {fname}")
    plt.show()


# ── Summary Print ─────────────────────────────────────────────────────────────

def print_summary(df):
    exp = expenses_only(df)
    income = df[df["category"] == "Income"]["amount"].sum()

    print("\n" + "=" * 50)
    print("  FINANCIAL SUMMARY")
    print("=" * 50)
    print(f"  Transactions analyzed : {len(df)}")
    print(f"  Date range            : {df['date'].min().date()} → {df['date'].max().date()}")
    print(f"  Total income          : ${income:>10,.2f}")
    print(f"  Total expenses        : ${abs(exp['amount'].sum()):>10,.2f}")
    print(f"  Net                   : ${(income + exp['amount'].sum()):>10,.2f}")

    print("\n  Spending by Category:")
    totals = exp.groupby("category")["amount"].sum().abs().sort_values(ascending=False)
    for cat, amt in totals.items():
        print(f"    {cat:<22} ${amt:>8,.2f}")
    print("=" * 50)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Personal Finance Tracker")
    parser.add_argument("--file",   required=True,      help="Path to your bank CSV export")
    parser.add_argument("--month",  default=None,        help="Filter to a month, e.g. 2025-03")
    parser.add_argument("--budget", action="store_true", help="Show budget vs. actual chart")
    parser.add_argument("--edit-budget", action="store_true", help="Edit your monthly budget")
    args = parser.parse_args()

    # Load & process
    print(f"\nLoading {args.file}...")
    df = load_csv(args.file)
    df = apply_categories(df)

    if args.month:
        df = filter_by_month(df, args.month)
        print(f"Filtered to: {args.month}")

    print_summary(df)

    budget = load_budget()

    if args.edit_budget:
        budget = edit_budget_interactively(budget)

    # Generate all three charts
    suffix = f" ({args.month})" if args.month else ""
    chart_spending_by_category(df, suffix)
    chart_monthly_trends(df)

    if args.budget or args.edit_budget:
        chart_budget_vs_actual(df, budget)

    # Save categorized CSV
    out = args.file.replace(".csv", "_categorized.csv")
    df.to_csv(out, index=False)
    print(f"\nCategorized transactions saved to: {out}")


if __name__ == "__main__":
    main()
