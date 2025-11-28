import requests
from bs4 import BeautifulSoup

base_url = 'http://127.0.0.1:5000'
session = requests.Session()

# Test home page
print("Testing home page...")
response = session.get(base_url + '/')
print(f"Home page status: {response.status_code}")
if response.status_code == 200:
    print("Home page loaded successfully")
else:
    print("Home page failed")

# Test user login
print("\nTesting user login...")
login_data = {'username': 'testuser', 'password': 'testpass'}
response = session.post(base_url + '/user_login', data=login_data)
print(f"Login status: {response.status_code}")
if response.status_code == 302 and response.headers.get('Location') == '/':
    print("Login successful, redirected to home")
else:
    print("Login failed")

# Test add to cart (assuming product ID 1 exists)
print("\nTesting add to cart...")
response = session.post(base_url + '/add_to_cart/1')
print(f"Add to cart status: {response.status_code}")
if response.status_code == 302 and response.headers.get('Location') == '/':
    print("Add to cart successful, redirected to home")
else:
    print("Add to cart failed")

# Test view cart
print("\nTesting view cart...")
response = session.get(base_url + '/cart')
print(f"View cart status: {response.status_code}")
if response.status_code == 200:
    soup = BeautifulSoup(response.text, 'html.parser')
    cart_items = soup.find_all('tr')
    if len(cart_items) > 1:  # More than header row
        print("Cart has items")
    else:
        print("Cart is empty")
else:
    print("View cart failed")

# Test checkout
print("\nTesting checkout...")
response = session.get(base_url + '/checkout')
print(f"Checkout status: {response.status_code}")
if response.status_code == 200:
    print("Checkout page loaded successfully")
else:
    print("Checkout failed")

# Test place order
print("\nTesting place order...")
order_data = {'name': 'Test User', 'email': 'test@example.com', 'address': '123 Test St'}
response = session.post(base_url + '/place_order', data=order_data)
print(f"Place order status: {response.status_code}")
if response.status_code == 200:
    soup = BeautifulSoup(response.text, 'html.parser')
    if 'Order Placed Successfully' in response.text:
        print("Order placed successfully")
    else:
        print("Order placement failed")
else:
    print("Place order failed")

# Test remove from cart (if cart has items)
print("\nTesting remove from cart...")
# First check cart again
response = session.get(base_url + '/cart')
if response.status_code == 200:
    soup = BeautifulSoup(response.text, 'html.parser')
    remove_form = soup.find('form', action=lambda x: x and 'remove_from_cart' in x)
    if remove_form:
        item_id = remove_form['action'].split('/')[-1]
        response = session.post(base_url + f'/remove_from_cart/{item_id}')
        print(f"Remove from cart status: {response.status_code}")
        if response.status_code == 302:
            print("Remove from cart successful")
        else:
            print("Remove from cart failed")
    else:
        print("No items to remove")
else:
    print("Could not check cart for removal")

print("\nTesting completed.")
