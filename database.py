import os
import json
from datetime import datetime
from supabase import create_client, Client

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

supabase: Client = None

def get_supabase():
    global supabase
    if supabase is None:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    return supabase

def setup_database():
    pass

def get_user_points(user_id):
    try:
        sb = get_supabase()
        response = sb.table('users').select('points').eq('user_id', user_id).execute()
        
        if response.data:
            return response.data[0]['points']
        else:
            sb.table('users').insert({
                'user_id': user_id,
                'points': 0
            }).execute()
            return 0
    except Exception as e:
        print(f"Error getting user points: {e}")
        return 0

def update_user_points(user_id, new_points):
    try:
        sb = get_supabase()
        sb.table('users').upsert({
            'user_id': user_id,
            'points': new_points
        }).execute()
    except Exception as e:
        print(f"Error updating user points: {e}")

def get_all_offers():
    try:
        sb = get_supabase()
        response = sb.table('offers').select('*').order('name').execute()
        return [{"id": row['offer_id'], "name": row['name'], "price": row['price']} for row in response.data]
    except Exception as e:
        print(f"Error getting offers: {e}")
        return []

def get_offer_details(offer_id):
    try:
        sb = get_supabase()
        response = sb.table('offers').select('*').eq('offer_id', offer_id).execute()
        
        if response.data:
            row = response.data[0]
            return {"name": row['name'], "content": row['content'], "type": row['type'], "price": row['price']}
        return None
    except Exception as e:
        print(f"Error getting offer details: {e}")
        return None

def add_offer_to_db(offer_id, name, content, type, price):
    try:
        sb = get_supabase()
        sb.table('offers').insert({
            'offer_id': offer_id,
            'name': name,
            'content': content,
            'type': type,
            'price': price
        }).execute()
    except Exception as e:
        print(f"Error adding offer: {e}")

def delete_offer_from_db(offer_id):
    try:
        sb = get_supabase()
        sb.table('offers').delete().eq('offer_id', offer_id).execute()
    except Exception as e:
        print(f"Error deleting offer: {e}")

def update_offer_price_in_db(offer_id, new_price):
    try:
        sb = get_supabase()
        sb.table('offers').update({'price': new_price}).eq('offer_id', offer_id).execute()
    except Exception as e:
        print(f"Error updating offer price: {e}")

def add_gift_link_to_db(code, points, uses, expires_at):
    try:
        sb = get_supabase()
        sb.table('gift_links').insert({
            'link_code': code,
            'points': points,
            'uses_left': uses,
            'expires_at': expires_at.isoformat(),
            'used_by_users': json.dumps([])
        }).execute()
    except Exception as e:
        print(f"Error adding gift link: {e}")

def get_gift_link(code):
    try:
        sb = get_supabase()
        response = sb.table('gift_links').select('*').eq('link_code', code).execute()
        
        if response.data:
            row = response.data[0]
            return {
                "points": row['points'],
                "uses_left": row['uses_left'],
                "expires_at": datetime.fromisoformat(row['expires_at']),
                "used_by_users": set(json.loads(row['used_by_users']))
            }
        return None
    except Exception as e:
        print(f"Error getting gift link: {e}")
        return None

def use_gift_link_in_db(code, user_id):
    try:
        link = get_gift_link(code)
        if not link:
            return
        
        link['uses_left'] -= 1
        link['used_by_users'].add(user_id)
        
        sb = get_supabase()
        sb.table('gift_links').update({
            'uses_left': link['uses_left'],
            'used_by_users': json.dumps(list(link['used_by_users']))
        }).eq('link_code', code).execute()
    except Exception as e:
        print(f"Error using gift link: {e}")