from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from datetime import timedelta, date
from decimal import Decimal
import re

app = Flask(__name__)

app.secret_key = 'tripsaathi_secret_key_2024'
app.permanent_session_lifetime = timedelta(days=30)

db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root',
    'database': 'tripsaathi'
}

def get_db_connection():
    try:
        conn = mysql.connector.connect(**db_config)
        print("✅ Database connected successfully")
        return conn
    except mysql.connector.Error as err:
        print(f"❌ Database Error: {err}")
        return None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user_input = request.form['user_input']
        password = request.form['password']
        
        print(f"\n🔍 Login attempt for: {user_input}")
        
        conn = get_db_connection()
        if conn is None:
            return render_template('login.html', error='Database connection failed!')
        
        cursor = conn.cursor(dictionary=True)
        
        if '@' in user_input:
            query = "SELECT * FROM users WHERE email = %s"
        else:
            query = "SELECT * FROM users WHERE username = %s"
        
        cursor.execute(query, (user_input,))
        user = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            session.permanent = True
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['full_name'] = user['full_name']
            session['role'] = user['role']
            session['logged_in'] = True
            
            if user['role'] == 'tourist':
                return redirect(url_for('tourist_dashboard'))
            else:
                return redirect(url_for('guide_dashboard'))
        else:
            return render_template('login.html', error='Invalid username/email or password!')
    
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        full_name = request.form['full_name'].strip()
        username = request.form['username'].strip()
        email = request.form['email'].strip().lower()
        phone = request.form['phone'].strip()
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        role = request.form['role']
        
        if not re.match(r'^[A-Za-z\s]+$', full_name):
            return render_template('signup.html', error='Full name can only contain letters and spaces!')
        
        if len(username) < 4 or len(username) > 20:
            return render_template('signup.html', error='Username must be 4-20 characters!')
        
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            return render_template('signup.html', error='Please enter a valid email address!')
        
        if not re.match(r'^[0-9]{10}$', phone):
            return render_template('signup.html', error='Phone number must be exactly 10 digits!')
        
        if len(password) < 6:
            return render_template('signup.html', error='Password must be at least 6 characters!')
        
        if password != confirm_password:
            return render_template('signup.html', error='Passwords do not match!')
        
        hashed_password = generate_password_hash(password)
        
        conn = get_db_connection()
        if conn is None:
            return render_template('signup.html', error='Database connection failed!')
        
        cursor = conn.cursor()
        
        try:
            user_query = """INSERT INTO users (full_name, username, email, phone, password, role)
                VALUES (%s, %s, %s, %s, %s, %s)"""
            cursor.execute(user_query, (full_name, username, email, phone, hashed_password, role))
            conn.commit()
            
            user_id = cursor.lastrowid
            
            if role == 'guide':
                city = request.form.get('city', '')
                languages = request.form.getlist('languages')
                languages_str = ', '.join(languages)
                experience = request.form.get('experience', '')
                bio = request.form.get('bio', '')
                price_per_person = request.form.get('price_per_person', '500')
                
                if not city or not languages_str or not experience:
                    cursor.close()
                    conn.close()
                    return render_template('signup.html', error='Guide must fill all fields!')
                
                try:
                    price = int(price_per_person)
                    if price < 100 or price > 10000:
                        cursor.close()
                        conn.close()
                        return render_template('signup.html', error='Price must be between ₹100-₹10,000!')
                except ValueError:
                    cursor.close()
                    conn.close()
                    return render_template('signup.html', error='Invalid price!')
                
                guide_query = """INSERT INTO guides (user_id, city, bio, languages, experience, price_per_person)
                    VALUES (%s, %s, %s, %s, %s, %s)"""
                cursor.execute(guide_query, (user_id, city, bio, languages_str, experience, price))
                conn.commit()
            
            cursor.close()
            conn.close()
            
            return render_template('signup.html', success='Account created successfully! Please login.')
        
        except mysql.connector.IntegrityError as e:
            cursor.close()
            conn.close()
            error_msg = str(e)
            if 'username' in error_msg.lower():
                return render_template('signup.html', error='Username already exists!')
            elif 'email' in error_msg.lower():
                return render_template('signup.html', error='Email already registered!')
            else:
                return render_template('signup.html', error='Username or Email already exists!')
        
        except Exception as e:
            cursor.close()
            conn.close()
            return render_template('signup.html', error=f'Error: {str(e)}')
    
    return render_template('signup.html')

@app.route('/tourist/dashboard')
def tourist_dashboard():
    if 'logged_in' not in session:
        return redirect(url_for('login'))
    return render_template('tourist_dashboard.html')

@app.route('/guides')
def guides_list():
    if 'logged_in' not in session:
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn is None:
        return "Database connection failed!"
    
    cursor = conn.cursor(dictionary=True)
    
    query = """SELECT users.id, users.full_name, users.username, users.email, users.phone,
        guides.city, guides.languages, guides.experience, guides.bio, guides.rating, 
        guides.total_reviews, guides.price_per_person
        FROM guides
        JOIN users ON guides.user_id = users.id
        WHERE users.role = 'guide'"""
    
    cursor.execute(query)
    guides = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('guides_list.html', guides=guides)

@app.route('/book/<int:guide_id>', methods=['GET', 'POST'])
def booking_form(guide_id):
    if 'logged_in' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        booking_date = request.form['booking_date']
        num_people = int(request.form['num_people'])
        tour_type = request.form['tour_type']
        message = request.form.get('message', '')
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("SELECT full_name, price_per_person FROM users JOIN guides ON users.id = guides.user_id WHERE users.id = %s", (guide_id,))
            guide = cursor.fetchone()
            
            if not guide:
                cursor.close()
                conn.close()
                return "Guide not found!"
            
            guide_name = guide['full_name']
            price_per_person = int(guide.get('price_per_person', 500))
            amount = num_people * price_per_person
            
            booking_query = """INSERT INTO bookings 
                (tourist_id, guide_id, guide_name, booking_date, num_people, tour_type, message, amount)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"""
            cursor.execute(booking_query, (session['user_id'], guide_id, guide_name,
                booking_date, num_people, tour_type, message, amount))
            conn.commit()
            
            booking_id = cursor.lastrowid
            cursor.close()
            conn.close()
            
            return redirect(url_for('payment', booking_id=booking_id))
        
        except Exception as e:
            cursor.close()
            conn.close()
            return f"Error: {str(e)}"
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """SELECT users.id, users.full_name, users.email, users.phone,
        guides.city, guides.languages, guides.experience, guides.bio, guides.rating, guides.price_per_person
        FROM users
        JOIN guides ON guides.user_id = users.id
        WHERE users.id = %s"""
    
    cursor.execute(query, (guide_id,))
    guide = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    if not guide:
        return "Guide not found!"
    
    today = date.today().isoformat()
    
    return render_template('booking_form.html', guide=guide, today=today)

@app.route('/payment/<int:booking_id>', methods=['GET', 'POST'])
def payment(booking_id):
    if 'logged_in' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        payment_method = request.form['payment_method']
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        try:
            update_query = """UPDATE bookings 
                SET payment_method = %s, payment_status = 'completed', booking_status = 'pending'
                WHERE id = %s"""
            cursor.execute(update_query, (payment_method, booking_id))
            conn.commit()
            
            cursor.close()
            conn.close()
            
            return redirect(url_for('booking_success', booking_id=booking_id))
        
        except Exception as e:
            cursor.close()
            conn.close()
            return f"Error: {str(e)}"
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
    booking = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not booking:
        return "Booking not found!"
    
    return render_template('payment.html', booking=booking)

@app.route('/booking-success/<int:booking_id>')
def booking_success(booking_id):
    if 'logged_in' not in session:
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
    booking = cursor.fetchone()
    
    if booking:
        cursor.execute("SELECT phone FROM users WHERE id = %s", (booking['guide_id'],))
        guide_data = cursor.fetchone()
        guide_phone = guide_data['phone'] if guide_data else ''
    else:
        guide_phone = ''
    
    cursor.close()
    conn.close()
    
    if not booking:
        return "Booking not found!"
    
    return render_template('booking_success.html', booking=booking, guide_phone=guide_phone)

@app.route('/guide/dashboard')
def guide_dashboard():
    if 'logged_in' not in session:
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """SELECT users.full_name, users.username, users.email, users.phone,
        guides.city, guides.languages, guides.experience, guides.bio, guides.rating, guides.total_reviews
        FROM users
        LEFT JOIN guides ON guides.user_id = users.id
        WHERE users.id = %s"""
    
    cursor.execute(query, (session['user_id'],))
    guide_info = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    return render_template('guide_dashboard.html', guide=guide_info)

@app.route('/guide/edit-profile', methods=['GET', 'POST'])
def guide_edit_profile():
    if 'logged_in' not in session or session['role'] != 'guide':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        phone = request.form.get('phone', '').strip()
        city = request.form.get('city', '').strip()
        languages = request.form.getlist('languages')
        languages_str = ', '.join(languages) if languages else ''
        experience = request.form.get('experience', '').strip()
        bio = request.form.get('bio', '').strip()
        price_per_person = request.form.get('price_per_person', '').strip()
        
        if not re.match(r'^[0-9]{10}$', phone):
            cursor.close()
            conn.close()
            return redirect(url_for('guide_edit_profile'))
        
        try:
            price = int(price_per_person)
            if price < 100 or price > 10000:
                cursor.close()
                conn.close()
                return redirect(url_for('guide_edit_profile'))
        except ValueError:
            cursor.close()
            conn.close()
            return redirect(url_for('guide_edit_profile'))
        
        try:
            cursor.execute("UPDATE users SET phone = %s WHERE id = %s", (phone, session['user_id']))
            
            cursor.execute("""UPDATE guides 
                SET city = %s, languages = %s, experience = %s, bio = %s, price_per_person = %s 
                WHERE user_id = %s""",
                (city, languages_str, experience, bio, price, session['user_id']))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            print(f"✅ Guide profile updated")
            return redirect(url_for('guide_dashboard'))
        
        except Exception as e:
            cursor.close()
            conn.close()
            print(f"❌ Error: {str(e)}")
            return redirect(url_for('guide_edit_profile'))
    
    query = """SELECT users.phone, guides.city, guides.languages, guides.experience, 
        guides.bio, guides.price_per_person
        FROM users
        LEFT JOIN guides ON guides.user_id = users.id
        WHERE users.id = %s"""
    
    cursor.execute(query, (session['user_id'],))
    profile = cursor.fetchone()
    cursor.close()
    conn.close()
    
    return render_template('guide_edit_profile.html', profile=profile)

@app.route('/tourist/edit-profile', methods=['GET', 'POST'])
def tourist_edit_profile():
    if 'logged_in' not in session or session['role'] != 'tourist':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        phone = request.form.get('phone', '').strip()
        
        if not re.match(r'^[0-9]{10}$', phone):
            cursor.close()
            conn.close()
            return redirect(url_for('tourist_edit_profile'))
        
        try:
            cursor.execute("UPDATE users SET phone = %s WHERE id = %s", (phone, session['user_id']))
            conn.commit()
            cursor.close()
            conn.close()
            
            print(f"✅ Tourist profile updated")
            return redirect(url_for('tourist_dashboard'))
        
        except Exception as e:
            cursor.close()
            conn.close()
            print(f"❌ Error: {str(e)}")
            return redirect(url_for('tourist_edit_profile'))
    
    cursor.execute("SELECT phone FROM users WHERE id = %s", (session['user_id'],))
    profile = cursor.fetchone()
    cursor.close()
    conn.close()
    
    return render_template('tourist_edit_profile.html', profile=profile)

@app.route('/guide/bookings')
def guide_bookings():
    if 'logged_in' not in session or session['role'] != 'guide':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """SELECT bookings.*, users.full_name as tourist_name,
        users.email as tourist_email, users.phone as tourist_phone
        FROM bookings
        JOIN users ON bookings.tourist_id = users.id
        WHERE bookings.guide_id = %s
        ORDER BY bookings.created_at DESC"""
    
    cursor.execute(query, (session['user_id'],))
    bookings = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('guide_bookings.html', bookings=bookings)

@app.route('/guide/reviews')
def guide_reviews():
    if 'logged_in' not in session or session['role'] != 'guide':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        reviews_query = """SELECT reviews.*, bookings.booking_date
            FROM reviews
            JOIN bookings ON reviews.booking_id = bookings.id
            WHERE reviews.guide_id = %s
            ORDER BY reviews.created_at DESC"""
        
        cursor.execute(reviews_query, (session['user_id'],))
        reviews = cursor.fetchall()
        
        total_reviews = len(reviews)
        
        if total_reviews > 0:
            total_rating = sum(review['rating'] for review in reviews)
            average_rating = round(total_rating / total_reviews, 1)
            
            rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
            for review in reviews:
                rating_counts[review['rating']] += 1
        else:
            average_rating = 0
            rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        
        cursor.close()
        conn.close()
        
        return render_template('guide_reviews.html',
            reviews=reviews,
            total_reviews=total_reviews,
            average_rating=average_rating,
            rating_counts=rating_counts)
    
    except Exception as e:
        cursor.close()
        conn.close()
        return "Error loading reviews!"

@app.route('/guide/<int:guide_id>/reviews')
def view_guide_reviews(guide_id):
    if 'logged_in' not in session:
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("""SELECT users.full_name, guides.rating, guides.total_reviews, guides.city
            FROM users 
            JOIN guides ON users.id = guides.user_id
            WHERE users.id = %s""", (guide_id,))
        guide = cursor.fetchone()
        
        if not guide:
            cursor.close()
            conn.close()
            return "Guide not found!"
        
        cursor.execute("""SELECT reviews.*, bookings.booking_date
            FROM reviews
            JOIN bookings ON reviews.booking_id = bookings.id
            WHERE reviews.guide_id = %s
            ORDER BY reviews.created_at DESC""", (guide_id,))
        reviews = cursor.fetchall()
        
        total_reviews = len(reviews)
        average_rating = guide['rating'] if guide['rating'] else 0
        
        rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for review in reviews:
            rating_counts[review['rating']] += 1
        
        cursor.close()
        conn.close()
        
        return render_template('public_reviews.html',
            guide=guide,
            reviews=reviews,
            total_reviews=total_reviews,
            average_rating=average_rating,
            rating_counts=rating_counts)
    
    except Exception as e:
        cursor.close()
        conn.close()
        return "Error loading reviews!"

@app.route('/guide/booking/<int:booking_id>/<action>')
def update_booking_status(booking_id, action):
    if 'logged_in' not in session or session['role'] != 'guide':
        return redirect(url_for('login'))
    
    if action not in ['accept', 'reject']:
        return "Invalid action!"
    
    new_status = 'confirmed' if action == 'accept' else 'cancelled'
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT guide_id FROM bookings WHERE id = %s", (booking_id,))
        result = cursor.fetchone()
        
        if not result or result[0] != session['user_id']:
            cursor.close()
            conn.close()
            return "Access denied!"
        
        update_query = "UPDATE bookings SET booking_status = %s WHERE id = %s"
        cursor.execute(update_query, (new_status, booking_id))
        conn.commit()
        
        cursor.close()
        conn.close()
        
        return redirect(url_for('guide_bookings'))
    
    except Exception as e:
        cursor.close()
        conn.close()
        return f"Error: {str(e)}"

@app.route('/tourist/bookings')
def tourist_bookings():
    if 'logged_in' not in session or session['role'] != 'tourist':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """SELECT bookings.*, guides.city as guide_city, users.phone as guide_phone
        FROM bookings
        JOIN users ON bookings.guide_id = users.id
        LEFT JOIN guides ON guides.user_id = users.id
        WHERE bookings.tourist_id = %s
        ORDER BY bookings.created_at DESC"""
    
    cursor.execute(query, (session['user_id'],))
    bookings = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('tourist_bookings.html', bookings=bookings)

@app.route('/tourist/cancel-booking/<int:booking_id>')
def cancel_booking_tourist(booking_id):
    if 'logged_in' not in session or session['role'] != 'tourist':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT tourist_id, booking_status, amount FROM bookings WHERE id = %s", (booking_id,))
        booking = cursor.fetchone()
        
        if not booking or booking['tourist_id'] != session['user_id']:
            cursor.close()
            conn.close()
            return "Access denied!"
        
        if booking['booking_status'] == 'pending':
            refund_amount = float(booking['amount'])
            cancellation_charges = 0.0
        elif booking['booking_status'] == 'confirmed':
            amount = float(booking['amount'])
            cancellation_charges = amount * 0.2
            refund_amount = amount * 0.8
        else:
            cursor.close()
            conn.close()
            return "Cannot cancel!"
        
        update_query = """UPDATE bookings 
            SET booking_status = 'cancelled', cancelled_by = 'tourist',
            cancellation_charges = %s, refund_amount = %s
            WHERE id = %s"""
        cursor.execute(update_query, (cancellation_charges, refund_amount, booking_id))
        conn.commit()
        
        cursor.close()
        conn.close()
        
        return redirect(url_for('tourist_bookings'))
    
    except Exception as e:
        cursor.close()
        conn.close()
        return f"Error: {str(e)}"

@app.route('/review/<int:booking_id>', methods=['GET', 'POST'])
def review_form(booking_id):
    if 'logged_in' not in session or session['role'] != 'tourist':
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        rating = int(request.form['rating'])
        review_text = request.form['review_text'].strip()
        
        try:
            cursor.execute("SELECT guide_id, guide_name FROM bookings WHERE id = %s", (booking_id,))
            booking = cursor.fetchone()
            
            if not booking:
                cursor.close()
                conn.close()
                return "Booking not found!"
            
            review_query = """INSERT INTO reviews (booking_id, tourist_id, guide_id, tourist_name, rating, review_text)
                VALUES (%s, %s, %s, %s, %s, %s)"""
            cursor.execute(review_query, (
                booking_id, 
                session['user_id'], 
                booking['guide_id'],
                session['full_name'],
                rating, 
                review_text
            ))
            conn.commit()
            
            cursor.execute("""SELECT AVG(rating) as avg_rating, COUNT(*) as total 
                FROM reviews WHERE guide_id = %s""", (booking['guide_id'],))
            rating_data = cursor.fetchone()
            
            avg_rating = round(rating_data['avg_rating'], 1)
            total_reviews = rating_data['total']
            
            cursor.execute("""UPDATE guides SET rating = %s, total_reviews = %s 
                WHERE user_id = %s""", (avg_rating, total_reviews, booking['guide_id']))
            conn.commit()
            
            cursor.close()
            conn.close()
            
            return redirect(url_for('tourist_bookings'))
        
        except Exception as e:
            cursor.close()
            conn.close()
            return f"Error: {str(e)}"
    
    cursor.execute("SELECT guide_name, booking_date FROM bookings WHERE id = %s", (booking_id,))
    booking = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not booking:
        return "Booking not found!"
    
    return render_template('review_form.html', 
        guide_name=booking['guide_name'],
        tour_date=booking['booking_date'])

@app.route('/logout')
def logout():
    username = session.get('username', 'Unknown')
    session.clear()
    print(f"🚪 User logged out: {username}")
    return redirect(url_for('index'))

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🚀 TripSaathi Flask App Starting...")
    print("="*50 + "\n")
    app.run(debug=True)