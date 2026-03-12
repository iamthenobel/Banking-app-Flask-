from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///banking.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'index'

# Database Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    address = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    account = db.relationship('Account', backref='user', uselist=False, cascade='all, delete-orphan')
    transactions_sent = db.relationship('Transaction', foreign_keys='Transaction.sender_id', backref='sender', lazy=True)
    transactions_received = db.relationship('Transaction', foreign_keys='Transaction.receiver_id', backref='receiver', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Account(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    account_number = db.Column(db.String(20), unique=True, nullable=False)
    account_type = db.Column(db.String(50), nullable=False)  # Savings, Current, etc.
    balance = db.Column(db.Float, default=0.0)
    currency = db.Column(db.String(3), default='USD')
    is_active = db.Column(db.Boolean, default=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.String(50), unique=True, nullable=False)
    amount = db.Column(db.Float, nullable=False)
    transaction_type = db.Column(db.String(50), nullable=False)  # Deposit, Transfer, Withdrawal
    status = db.Column(db.String(20), default='Completed')
    description = db.Column(db.String(200))
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Helper Functions
def generate_account_number():
    import random
    return 'ACC' + str(random.randint(10000000, 99999999))

def generate_transaction_id():
    import random
    import string
    return 'TXN' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/create_account', methods=['GET', 'POST'])
def create_account():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        full_name = request.form.get('full_name')
        phone = request.form.get('phone')
        address = request.form.get('address')
        account_type = request.form.get('account_type')

        # Check if user exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'error')
            return redirect(url_for('create_account'))
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'error')
            return redirect(url_for('create_account'))

        # Create new user
        user = User(
            username=username,
            email=email,
            full_name=full_name,
            phone=phone,
            address=address
        )
        user.set_password(password)
        
        # Create account for user
        account = Account(
            account_number=generate_account_number(),
            account_type=account_type,
            balance=100.0,  # Welcome bonus
            user=user
        )

        db.session.add(user)
        db.session.add(account)
        db.session.commit()

        flash('Account created successfully! You received $100 welcome bonus.', 'success')
        return redirect(url_for('index'))

    return render_template('create_account.html')

@app.route('/login', methods=['POST'])
def login():
    username = request.form.get('username')
    password = request.form.get('password')
    
    user = User.query.filter_by(username=username).first()
    
    if user and user.check_password(password):
        login_user(user)
        return redirect(url_for('dashboard'))
    
    flash('Invalid username or password', 'error')
    return redirect(url_for('index'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    recent_transactions = Transaction.query.filter(
        (Transaction.sender_id == current_user.id) | 
        (Transaction.receiver_id == current_user.id)
    ).order_by(Transaction.timestamp.desc()).limit(5).all()
    
    return render_template('dashboard.html', 
                         user=current_user,
                         account=current_user.account,
                         transactions=recent_transactions)

@app.route('/deposit', methods=['GET', 'POST'])
@login_required
def deposit():
    if request.method == 'POST':
        amount = float(request.form.get('amount'))
        
        if amount <= 0:
            flash('Amount must be greater than 0', 'error')
            return redirect(url_for('deposit'))
        
        # Update account balance
        current_user.account.balance += amount
        
        # Create transaction record
        transaction = Transaction(
            transaction_id=generate_transaction_id(),
            amount=amount,
            transaction_type='Deposit',
            description=f'Deposit of ${amount}',
            receiver_id=current_user.id
        )
        
        db.session.add(transaction)
        db.session.commit()
        
        flash(f'Successfully deposited ${amount}', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('deposit.html')

@app.route('/send_money', methods=['GET', 'POST'])
@login_required
def send_money():
    if request.method == 'POST':
        receiver_account = request.form.get('receiver_account')
        amount = float(request.form.get('amount'))
        description = request.form.get('description', '')
        
        # Find receiver
        receiver_account_obj = Account.query.filter_by(account_number=receiver_account).first()
        
        if not receiver_account_obj:
            flash('Receiver account not found', 'error')
            return redirect(url_for('send_money'))
        
        receiver = User.query.get(receiver_account_obj.user_id)
        
        if receiver.id == current_user.id:
            flash('Cannot send money to yourself', 'error')
            return redirect(url_for('send_money'))
        
        if amount <= 0:
            flash('Amount must be greater than 0', 'error')
            return redirect(url_for('send_money'))
        
        if current_user.account.balance < amount:
            flash('Insufficient balance', 'error')
            return redirect(url_for('send_money'))
        
        # Process transaction
        current_user.account.balance -= amount
        receiver.account.balance += amount
        
        # Create transaction record
        transaction = Transaction(
            transaction_id=generate_transaction_id(),
            amount=amount,
            transaction_type='Transfer',
            status='Completed',
            description=description,
            sender_id=current_user.id,
            receiver_id=receiver.id
        )
        
        db.session.add(transaction)
        db.session.commit()
        
        flash(f'Successfully sent ${amount} to {receiver.full_name}', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('send_money.html')

@app.route('/transactions')
@login_required
def transactions():
    all_transactions = Transaction.query.filter(
        (Transaction.sender_id == current_user.id) | 
        (Transaction.receiver_id == current_user.id)
    ).order_by(Transaction.timestamp.desc()).all()
    
    return render_template('transactions.html', transactions=all_transactions)

@app.route('/account_details')
@login_required
def account_details():
    return render_template('account_details.html', 
                         user=current_user,
                         account=current_user.account)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=5000, debug=True)
