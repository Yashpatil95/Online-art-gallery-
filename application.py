import os
import uuid
import logging
from flask import Flask, session, render_template, request, Response, redirect, send_from_directory, url_for, flash
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash
from db import db_init, db
from models import User, Product, Cart
from sqlalchemy import func
from datetime import datetime
from flask_session import Session
from helpers import login_required
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('SQLALCHEMY_DATABASE_URI', 'sqlite:///items.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = os.getenv('SQLALCHEMY_TRACK_MODIFICATIONS', 'False').lower() == 'true'
app.config['SESSION_TYPE'] = os.getenv('SESSION_TYPE', 'filesystem')
app.config['SESSION_PERMANENT'] = os.getenv('SESSION_PERMANENT', 'False').lower() == 'true'

db_init(app)

# Configure session to use filesystem
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

#static file path
@app.route("/static/<path:path>")
def static_dir(path):
    return send_from_directory("static", path)

#signup as merchant
@app.route("/signup", methods=["GET","POST"])
def signup():
	if request.method=="POST":
		session.clear()
		password = request.form.get("password")
		repassword = request.form.get("repassword")
		if(password!=repassword):
			return render_template("error.html", message="Passwords do not match!")

		#hash password
		pw_hash = generate_password_hash(password, method='pbkdf2:sha256', salt_length=8)
		
		fullname = request.form.get("fullname")
		username = request.form.get("username")
		#store in database
		new_user =User(fullname=fullname,username=username,password=pw_hash)
		try:
			db.session.add(new_user)
			db.session.commit()
		except:
			return render_template("error.html", message="Username already exists!")
		return render_template("login.html", msg="Account created!")
	return render_template("signup.html")

#signup as Buyer
@app.route("/user_signup", methods=["GET","POST"])
def user_signup():
	if request.method=="POST":
		session.clear()
		password = request.form.get("password")
		repassword = request.form.get("repassword")
		if(password!=repassword):
			return render_template("error.html", message="Passwords do not match!")

		#hash password
		pw_hash = generate_password_hash(password, method='pbkdf2:sha256', salt_length=8)
		
		fullname = request.form.get("fullname")
		username = request.form.get("username")
		#store in database
		new_user =User(fullname=fullname,username=username,password=pw_hash)
		try:
			db.session.add(new_user)
			db.session.commit()
		except:
			return render_template("error.html", message="Username already exists!")
		return render_template("user_login.html", msg="Account created!")
	return render_template("user_signup.html")

#login as merchant
@app.route("/login", methods=["GET", "POST"])
def login():
	if request.method=="POST":
		session.clear()
		username = request.form.get("username", "").strip()
		password = request.form.get("password", "")

		if not username or not password:
			flash("Username and password are required.", "error")
			return render_template("login.html")

		result = User.query.filter_by(username=username).first()
		# Ensure username exists and password is correct
		if result is None or not check_password_hash(result.password, password):
			logger.warning(f"Failed login attempt for username: {username}")
			flash("Invalid username and/or password", "error")
			return render_template("login.html")
		# Remember which user has logged in
		session["username"] = result.username
		logger.info(f"User logged in: {username}")
		flash("Login successful!", "success")
		return redirect("/home")
	return render_template("login.html")

#login as Buyer
@app.route("/user_login", methods=["GET", "POST"])
def user_login():
	if request.method=="POST":
		session.clear()
		username = request.form.get("username")
		password = request.form.get("password")
		result = User.query.filter_by(username=username).first()
		print(result)
		# Ensure username exists and password is correct
		if result == None or not check_password_hash(result.password, password):
			return render_template("error.html", message="Invalid username and/or password")
		# Remember which user has logged in
		session["username"] = result.username
		return redirect("/")
	return render_template("user_login.html")

@app.route("/user")
def user():
	return render_template("user.html")
#logout
@app.route("/logout")
def logout():
	session.clear()
	return redirect("/user")

#view all products
@app.route("/")
def index():
	rows = Product.query.all()
	user_count = User.query.count()
	recent_products = Product.query.order_by(Product.pro_id.desc()).limit(5).all()
	subq = db.session.query(Product.username, func.count(Product.pro_id).label('product_count')).select_from(Product).group_by(Product.username).subquery()
	featured_sellers = db.session.query(subq.c.username, subq.c.product_count).order_by(subq.c.product_count.desc()).limit(5).all()
	return render_template("index.html", rows=rows, user_count=user_count, recent_products=recent_products, featured_sellers=featured_sellers)

#merchant home page to add new products and edit existing products
@app.route("/home", methods=["GET", "POST"], endpoint='home')
@login_required
def home():
	if request.method == "POST":
		image = request.files['image']
		filename = str(uuid.uuid1())+os.path.splitext(image.filename)[1]
		image.save(os.path.join("static/images", filename))
		category= request.form.get("category")
		name = request.form.get("pro_name")
		description = request.form.get("description")
		price_range = request.form.get("price_range")
		comments = request.form.get("comments")
		new_pro = Product(category=category,name=name,description=description,price_range=price_range,comments=comments, filename=filename, username=session['username'])
		db.session.add(new_pro)
		db.session.commit()
		rows = Product.query.filter_by(username=session['username'])
		return render_template("home.html", rows=rows, message="Product added")
	
	rows = Product.query.filter_by(username=session['username'])
	return render_template("home.html", rows=rows)

#when edit product option is selected this function is loaded
@app.route("/edit/<int:pro_id>", methods=["GET", "POST"], endpoint='edit')
@login_required
def edit(pro_id):
	#select only the editing product from db
	result = Product.query.filter_by(pro_id = pro_id).first()
	if request.method == "POST":
		#throw error when some merchant tries to edit product of other merchant
		if result.username != session['username']:
			return render_template("error.html", message="You are not authorized to edit this product")
		category= request.form.get("category")
		name = request.form.get("pro_name")
		description = request.form.get("description")
		price_range = request.form.get("price_range")
		comments = request.form.get("comments")
		result.category = category
		result.name = name
		result.description = description
		result.comments = comments
		result.price_range = price_range
		db.session.commit()
		rows = Product.query.filter_by(username=session['username'])
		return render_template("home.html", rows=rows, message="Product edited")
	return render_template("edit.html", result=result)
@app.route('/delete/<int:pro_id>', methods=['POST'])
def delete(pro_id):
    # Delete product logic
    product = Product.query.get(pro_id)
    db.session.delete(product)
    db.session.commit()

    return redirect(url_for('index'))

@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    if 'username' not in session:
        return redirect('/user_login')
    user = User.query.filter_by(username=session['username']).first()
    product = Product.query.get(product_id)
    if product:
        # Check if item already in cart
        existing_item = Cart.query.filter_by(user_id=user.usr_id, product_id=product_id).first()
        if existing_item:
            existing_item.quantity += 1
        else:
            new_item = Cart(user_id=user.usr_id, product_id=product_id)
            db.session.add(new_item)
        db.session.commit()
    return redirect('/')

@app.route('/cart')
def view_cart():
    if 'username' not in session:
        return redirect('/user_login')
    user = User.query.filter_by(username=session['username']).first()
    cart_items = Cart.query.filter_by(user_id=user.usr_id).all()
    return render_template('cart.html', cart_items=cart_items)

@app.route('/remove_from_cart/<int:item_id>', methods=['POST'])
def remove_from_cart(item_id):
    if 'username' not in session:
        return redirect('/user_login')
    cart_item = Cart.query.get(item_id)
    if cart_item:
        db.session.delete(cart_item)
        db.session.commit()
    return redirect('/cart')

@app.route('/checkout')
def checkout():
    if 'username' not in session:
        return redirect('/user_login')
    user = User.query.filter_by(username=session['username']).first()
    cart_items = Cart.query.filter_by(user_id=user.usr_id).all()
    return render_template('checkout.html', cart_items=cart_items)

@app.route('/place_order', methods=['POST'])
def place_order():
    if 'username' not in session:
        return redirect('/user_login')
    user = User.query.filter_by(username=session['username']).first()
    # Clear the cart after placing order
    Cart.query.filter_by(user_id=user.usr_id).delete()
    db.session.commit()
    return render_template('order_success.html')

if __name__ == '__main__':
    # Run the Flask app
    app.run(debug=True)
