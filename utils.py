import random
import string
from datetime import datetime, timedelta

def generate_account_number():
    """Generate a unique account number"""
    return 'ACC' + ''.join(random.choices(string.digits, k=10))

def generate_transaction_id():
    """Generate a unique transaction ID"""
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f'TXN{timestamp}{random_str}'

def format_currency(amount, currency='USD'):
    """Format amount as currency"""
    return f"{currency} {amount:,.2f}"

def validate_amount(amount):
    """Validate if amount is positive and valid"""
    try:
        amount = float(amount)
        return amount > 0
    except (ValueError, TypeError):
        return False

def get_date_range(days=30):
    """Get date range for filtering transactions"""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    return start_date, end_date
