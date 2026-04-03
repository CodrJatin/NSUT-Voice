from flask import Flask, render_template, request, redirect, url_for, session, flash
import data_handler as db
import pandas as pd
import os, time
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "nsut_2026_pro"
app.config['UPLOAD_FOLDER'] = 'static/uploads'
db.init_db()

@app.context_processor
def inject_sos_count():
    unresolved_count = 0
    if os.path.exists('data/alerts.csv'):
        try:
            alerts_df = pd.read_csv('data/alerts.csv')
            unresolved_count = len(alerts_df[alerts_df['status'] == 'Pending'])
        except:
            unresolved_count = 0
    return dict(unresolved_sos=unresolved_count)

@app.route('/')
def index():
    return redirect(url_for('dashboard')) if 'user' in session else render_template('login.html')

@app.route('/login', methods=['POST'])
def login():
    email, password = request.form.get('email'), request.form.get('password')
    
    # Domain validation
    if not email.endswith('@nsut.ac.in'):
        flash("Unauthorized Domain!", "danger")
        return redirect(url_for('index'))
    
    user = db.get_user(email)
    
    if not user:
        db.add_user(email, password)
        user = db.get_user(email)
        flash("Account created successfully!", "success")

    if user and user['password'] == password:
        if user['status'] == 'Banned':
            flash("Account Banned!", "danger")
            return redirect(url_for('index'))
        
        session['user'] = email
        return redirect(url_for('dashboard'))
    
    flash("Invalid Credentials", "danger")
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user' not in session: return redirect(url_for('index'))
    df = pd.read_csv('data/complaints.csv')
    
    if os.path.exists('data/alerts.csv'):
        alerts_df = pd.read_csv('data/alerts.csv')

    stats = {'total': len(df), 'solved': len(df[df['status'] == 'Solved']), 'pending': len(df[df['status'] == 'Pending'])}
    return render_template('dashboard.html', stats=stats, user=session['user'])

@app.route('/admin/resolve-sos/<path:date_id>')
def resolve_sos_route(date_id):
    if session.get('user') == 'admin@nsut.ac.in':
        db.resolve_sos(date_id)
    return redirect(url_for('admin_alerts'))

@app.route('/public-dashboard')
def public_dashboard():
    if 'user' not in session: return redirect(url_for('index'))
    df = pd.read_csv('data/complaints.csv')
    
    msgs_df = pd.read_csv('data/messages.csv')
    msgs_df['complaint_id'] = msgs_df['complaint_id'].astype(int)
    messages = msgs_df.to_dict('records')

    upvotes_df = pd.read_csv('data/upvotes.csv')
    user_upvotes = upvotes_df[upvotes_df['user_id'] == session['user']]['complaint_id'].tolist()
    
    return render_template('public_dashboard.html', 
                           complaints=df.to_dict('records'), 
                           messages=messages,
                           user=session['user'],
                           user_upvotes=user_upvotes)

@app.route('/chat/<int:cid>', methods=['POST'])
def chat(cid):
    if 'user' in session:
        msg_text = request.form.get('message')
        if msg_text:
            db.add_message(cid, session['user'], msg_text)
    return redirect(url_for('public_dashboard') + f'#details-{cid}')

@app.route('/upvote/<int:complaint_id>')
def upvote(complaint_id):
    if 'user' not in session:
        return redirect(url_for('index'))
    
    db.toggle_upvote(session['user'], complaint_id)
    return redirect(url_for('public_dashboard') + f'#details-{complaint_id}')

@app.route('/suggestions', methods=['GET', 'POST'])
def suggestions():
    if 'user' not in session: return redirect(url_for('index'))
    if request.method == 'POST':
        db.add_suggestion(session['user'], request.form.get('text'), request.form.get('tag'))
        flash("Idea submitted to Innovation Hub!", "success")
        return redirect(url_for('dashboard'))
    s_list = pd.read_csv('data/suggestions.csv').to_dict('records') if session['user'] == 'admin@nsut.ac.in' else []
    return render_template('suggestions.html', suggestions=s_list, user=session['user'])

@app.route('/handbook')
def handbook():
    if 'user' not in session: return redirect(url_for('index'))
    return render_template('handbook.html')

@app.route('/admin/solve/<int:id>')
def solve(id):
    if session.get('user') == 'admin@nsut.ac.in':
        df = pd.read_csv('data/complaints.csv')
        df.loc[df['id'] == id, 'status'] = 'Solved'
        df.to_csv('data/complaints.csv', index=False)
    return redirect(url_for('public_dashboard'))

@app.route('/admin/strike/<path:uid>')
def strike(uid):
    if session.get('user') == 'admin@nsut.ac.in':
        db.issue_strike(uid)
    return redirect(url_for('public_dashboard'))

@app.route('/raise', methods=['POST'])
def raise_issue():
    if 'user' not in session: return redirect(url_for('index'))
    
    file = request.files.get('evidence')
    filename = ""
    
    if file and file.filename != '':
        filename = secure_filename(f"{int(time.time())}_{file.filename}")
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
    
    db.add_complaint(
        session['user'], 
        request.form.get('title'), 
        request.form.get('desc'), 
        request.form.get('cat'), 
        filename, 
        'anon' in request.form
    )
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('index'))

@app.route('/my-complaints')
def my_complaints():
    if 'user' not in session: return redirect(url_for('index'))
    df = pd.read_csv('data/complaints.csv')
    user_data = df[df['user_id'] == session['user']].to_dict('records')
    return render_template('my_complaints.html', complaints=user_data)

@app.route('/delete-complaint/<int:id>')
def delete_complaint(id):
    if 'user' not in session:
        return redirect(url_for('index'))
    
    # Load the complaints database
    df = pd.read_csv('data/complaints.csv')
    
    # Find the specific complaint
    complaint = df[df['id'] == id]
    
    if not complaint.empty:
        # Security: Check if current user is the owner or the admin
        if complaint.iloc[0]['user_id'] == session['user'] or session['user'] == 'admin@nsut.ac.in':
            
            # Optional: Delete associated image file from static/uploads
            img_name = complaint.iloc[0]['img']
            if pd.notna(img_name) and img_name != "":
                img_path = os.path.join(app.config['UPLOAD_FOLDER'], img_name)
                if os.path.exists(img_path):
                    os.remove(img_path)
            
            # Filter out the deleted complaint and save the CSV
            df = df[df['id'] != id]
            df.to_csv('data/complaints.csv', index=False)
            flash("Complaint deleted successfully", "success")
        else:
            flash("Unauthorized action", "danger")
            
    return redirect(url_for('my_complaints'))

@app.route('/send-sos', methods=['POST'])
def send_sos():
    if 'user' not in session: 
        return {"status": "error", "message": "Unauthorized"}, 403
    
    try:
        data = request.get_json()
        if not data:
            return {"status": "error", "message": "No data received"}, 400
            
        lat = data.get('lat')
        lon = data.get('lon')
        
        if lat and lon:
            # Call the function from data_handler.py
            db.add_sos_alert(session['user'], lat, lon)
            return {"status": "success"}, 200
        else:
            return {"status": "error", "message": "Missing coordinates"}, 400
            
    except Exception as e:
        print(f"SOS Error: {e}") # This will show the real error in your terminal
        return {"status": "error", "message": str(e)}, 500

@app.route('/admin/alerts')
def view_alerts():
    if session.get('user') != 'admin@nsut.ac.in': return redirect(url_for('index'))
    alerts = pd.read_csv('data/alerts.csv').to_dict('records')
    return render_template('admin_alerts.html', alerts=alerts)


@app.route('/admin/alerts')
def admin_alerts():
    if session.get('user') != 'admin@nsut.ac.in':
        return redirect(url_for('index'))
    
    # Check if file exists, if not, create empty list
    if os.path.exists('data/alerts.csv'):
        alerts = pd.read_csv('data/alerts.csv').to_dict('records')
    else:
        alerts = []
        
    return render_template('admin_alerts.html', alerts=alerts)


if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
