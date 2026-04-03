import pandas as pd
import os
from datetime import datetime
import csv

# File Paths
USERS_FILE = 'data/users.csv'
COMPLAINTS_FILE = 'data/complaints.csv'
SUGGEST_FILE = 'data/suggestions.csv'
UPVOTES_FILE = 'data/upvotes.csv'
MESSAGES_FILE = 'data/messages.csv'
ALERTS_FILE = 'data/alerts.csv'

def init_db():
    if not os.path.exists('data'): os.makedirs('data')
    if not os.path.exists('static/uploads'): os.makedirs('static/uploads')
    
    if not os.path.exists(USERS_FILE):
        pd.DataFrame([
            ['admin@nsut.ac.in', 'admin123', 0, 0, 'Active'],
            ['student@nsut.ac.in', 'pass123', 0, 0, 'Active']
        ], columns=['college_id', 'password', 'strikes', 'monthly_count', 'status']).to_csv(USERS_FILE, index=False)
    
    if not os.path.exists(COMPLAINTS_FILE):
        pd.DataFrame(columns=['id', 'user_id', 'title', 'desc', 'category', 'img', 'is_anon', 'upvotes', 'status', 'date']).to_csv(COMPLAINTS_FILE, index=False)

    if not os.path.exists(SUGGEST_FILE):
        pd.DataFrame(columns=['user_id', 'text', 'tag', 'date']).to_csv(SUGGEST_FILE, index=False)

    if not os.path.exists(UPVOTES_FILE):
        pd.DataFrame(columns=['user_id', 'complaint_id']).to_csv(UPVOTES_FILE, index=False)

    if not os.path.exists(MESSAGES_FILE):
        pd.DataFrame(columns=['complaint_id', 'user_id', 'text', 'date']).to_csv(MESSAGES_FILE, index=False)

    if not os.path.exists(ALERTS_FILE):
        pd.DataFrame(columns=['user_id', 'location_link', 'coords', 'status', 'date']).to_csv(ALERTS_FILE, index=False)
        

def get_user(email):
    df = pd.read_csv(USERS_FILE)
    user = df[df['college_id'] == email]
    return user.iloc[0].to_dict() if not user.empty else None

def add_user(email, password):
    df = pd.read_csv(USERS_FILE)
    # Check again to prevent duplicate rows
    if email not in df['college_id'].values:
        new_user = {
            'college_id': email, 
            'password': password, 
            'strikes': 0, 
            'monthly_count': 0, 
            'status': 'Active'
        }
        pd.concat([df, pd.DataFrame([new_user])]).to_csv(USERS_FILE, index=False)

import csv
import pandas as pd
from datetime import datetime

def add_complaint(user_id, title, desc, category, img, is_anon):
    df = pd.read_csv(COMPLAINTS_FILE)
    
    new_id = 1 if df.empty else df['id'].max() + 1
    
    new_row = {
        'id': new_id, 
        'user_id': user_id, 
        'title': title, 
        'desc': desc, 
        'category': category, 
        'img': img, 
        'is_anon': is_anon, 
        'upvotes': 0, 
        'status': 'Pending', 
        'date': datetime.now().strftime("%Y-%m-%d")
    }
    pd.concat([df, pd.DataFrame([new_row])]).to_csv(
        COMPLAINTS_FILE, 
        index=False, 
        quoting=csv.QUOTE_NONNUMERIC
    )
    
    users = pd.read_csv(USERS_FILE)
    users['monthly_count'] = pd.to_numeric(users['monthly_count'], errors='coerce').fillna(0)
    users.loc[users['college_id'] == user_id, 'monthly_count'] += 1
    users.to_csv(USERS_FILE, index=False)


def add_suggestion(user_id, text, tag):
    df = pd.read_csv(SUGGEST_FILE)
    
    new_row = {
        'user_id': user_id, 
        'text': text, 
        'tag': tag, 
        'date': datetime.now().strftime("%Y-%m-%d")
    }
    
    new_df = pd.DataFrame([new_row])
    updated_df = pd.concat([df, new_df])
    
    updated_df.to_csv(SUGGEST_FILE, index=False, quoting=csv.QUOTE_NONNUMERIC)

def issue_strike(uid):
    users = pd.read_csv(USERS_FILE)
    idx = users.index[users['college_id'] == uid].tolist()
    if idx:
        users.at[idx[0], 'strikes'] += 1
        if users.at[idx[0], 'strikes'] >= 3: users.at[idx[0], 'status'] = 'Banned'
        users.to_csv(USERS_FILE, index=False)

def toggle_upvote(user_id, complaint_id):
    upvotes_df = pd.read_csv(UPVOTES_FILE)
    complaints_df = pd.read_csv(COMPLAINTS_FILE)
    
    existing = upvotes_df[(upvotes_df['user_id'] == user_id) & 
                          (upvotes_df['complaint_id'] == int(complaint_id))]
    
    if existing.empty:
        new_row = {'user_id': user_id, 'complaint_id': int(complaint_id)}
        upvotes_df = pd.concat([upvotes_df, pd.DataFrame([new_row])])
        complaints_df.loc[complaints_df['id'] == int(complaint_id), 'upvotes'] += 1
    else:
        upvotes_df = upvotes_df.drop(existing.index)
        complaints_df.loc[complaints_df['id'] == int(complaint_id), 'upvotes'] -= 1

    upvotes_df.to_csv(UPVOTES_FILE, index=False)
    complaints_df.to_csv(COMPLAINTS_FILE, index=False)

import csv # Add this import at the top

def add_message(complaint_id, user_id, text):
    df = pd.read_csv(MESSAGES_FILE)
    new_row = {
        'complaint_id': int(complaint_id),
        'user_id': user_id,
        'text': text,
        'date': datetime.now().strftime("%Y-%m-%d %H:%M")
    }
    pd.concat([df, pd.DataFrame([new_row])]).to_csv(
        MESSAGES_FILE, 
        index=False, 
        quoting=csv.QUOTE_NONNUMERIC # Fixes commas in chat!
    )

def add_sos_alert(user_id, lat, lon):
    df = pd.read_csv(ALERTS_FILE)
    maps_link = f"https://www.google.com/maps?q={lat},{lon}"
    
    new_row = {
        'user_id': user_id,
        'location_link': maps_link,
        'coords': f"{lat}, {lon}",
        'status': 'Pending',  # Ensure this is 'Pending'
        'date': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    pd.concat([df, pd.DataFrame([new_row])]).to_csv(ALERTS_FILE, index=False)

def resolve_sos(date_str):
    df = pd.read_csv(ALERTS_FILE)
    # We use the date/timestamp as a unique ID for the alert
    df.loc[df['date'] == date_str, 'status'] = 'Resolved'
    df.to_csv(ALERTS_FILE, index=False)