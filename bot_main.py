import logging
import random
import string
import asyncio
import json
import os
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from telegram.constants import ParseMode

from .database import (
    get_user_points, update_user_points, get_all_offers, 
    get_offer_details, add_offer_to_db, delete_offer_from_db,
    update_offer_price_in_db, add_gift_link_to_db, get_gift_link,
    use_gift_link_in_db
)

TOKEN = os.getenv("8452316559:AAH6zw0GsU2HMaDRnyDswDqmxozIDoV8AWE", "8452316559:AAH6zw0GsU2HMaDRnyDswDqmxozIDoV8AWE")
DEVELOPER_IDS = [int(x) for x in os.getenv("DEVELOPER_IDS", "7967348137").split(",")]

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

application = None

def create_application():
    global application
    if application is None:
        application = Application.builder().token(TOKEN).build()
        setup_handlers()
    return application

def setup_handlers():
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND | filters.Document.ALL | filters.PHOTO, message_handler))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    get_user_points(user_id)
    
    if context.args:
        gift_code = context.args[0]
        link_data = get_gift_link(gift_code)
        if link_data:
            if datetime.now() > link_data['expires_at']:
                await update.message.reply_text("انتهت صلاحية رابط الهدية!", parse_mode=ParseMode.MARKDOWN)
            elif link_data['uses_left'] <= 0:
                await update.message.reply_text("تم استهلاك رابط الهدية بالكامل!", parse_mode=ParseMode.MARKDOWN)
            elif user_id in link_data['used_by_users']:
                 await update.message.reply_text("لقد استخدمت هذا الرابط من قبل!", parse_mode=ParseMode.MARKDOWN)
            else:
                keyboard = [[InlineKeyboardButton("تفعيل الهدية", callback_data=f'use_gift_{gift_code}')]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await update.message.reply_text(
                    f"عرض هدية بقيمة {link_data['points']} نقطة\n\nاضغط على الزر لتفعيل الهدية:",
                    reply_markup=reply_markup,
                    parse_mode=ParseMode.MARKDOWN
                )
                return
        else:
            await update.message.reply_text("رابط الهدية غير صالح أو منتهي الصلاحية!", parse_mode=ParseMode.MARKDOWN)

    await show_main_menu(update, context, is_message=True)

async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, is_message: bool = False):
    user_id = update.effective_user.id
    user_name = update.effective_user.first_name
    points = get_user_points(user_id)
    
    keyboard = [
        [InlineKeyboardButton(f"نقاطك {points}", callback_data='show_points')],
        [InlineKeyboardButton("ألــعـروض", callback_data='show_offers')]
    ]
    
    if user_id in DEVELOPER_IDS:
        keyboard.append([InlineKeyboardButton("صنع رابط هدية", callback_data='create_gift_link')])
        keyboard.append([InlineKeyboardButton("إضافة عرض", callback_data='add_offer')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    welcome_message = f"أهــلا وســهـلا {user_name} فــي بــوت خــدمـاتـي\n\n▫️ نقاطك الحالية {points} نقطه"
    
    query = update.callback_query
    if is_message:
        if update.message: await update.message.reply_text(welcome_message, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)
    elif query:
        try:
            await query.edit_message_text(welcome_message, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)
        except Exception as e:
            logger.error(f"Error editing message: {e}")
            if query.message: await query.message.reply_text(welcome_message, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    actions = {
        'show_points': show_points_handler,
        'show_offers': show_offers_handler,
        'create_gift_link': create_gift_link_start,
        'add_offer': add_offer_start,
        'back_to_main': lambda q, ctx: show_main_menu(update, ctx),
        'back_to_offers': show_offers_handler,
    }
    
    if data in actions:
        await actions[data](query, context)
    elif data.startswith('offer_details_'):
        await show_offer_details_handler(query, context)
    elif data.startswith('buy_offer_'):
        await buy_offer_handler(query, context)
    elif data.startswith('delete_offer_'):
        await delete_offer_start(query, context)
    elif data.startswith('confirm_delete_'):
        await delete_offer_confirm(query, context)
    elif data.startswith('edit_price_'):
        await edit_offer_price_start(query, context)
    elif data.startswith('use_gift_'):
        await use_gift_link_handler(query, context)

async def show_points_handler(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    points = get_user_points(query.from_user.id)
    message = f"نقاطك الحالية: {points} نقطة"
    keyboard = [[InlineKeyboardButton("رجوع", callback_data='back_to_main')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(text=message, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)

async def show_offers_handler(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    all_offers = get_all_offers()
    if not all_offers:
        message = "لا توجد عروض متاحة حالياً."
        keyboard = [[InlineKeyboardButton("رجوع", callback_data='back_to_main')]]
    else:
        message = "العروض المتاحة\n"
        keyboard = []
        for offer in all_offers:
            keyboard.append([InlineKeyboardButton(f"{offer['name']} - {offer['price']} نقطة", callback_data=f"offer_details_{offer['id']}")])
        keyboard.append([InlineKeyboardButton("رجوع", callback_data='back_to_main')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(text=message, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)

async def show_offer_details_handler(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    user_id = query.from_user.id
    offer_id = query.data.split('_')[2]
    offer = get_offer_details(offer_id)
    
    if not offer:
        await query.edit_message_text("العرض غير موجود!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("رجوع", callback_data='show_offers')]]))
        return

    message = f"تفاصيل العرض:\n\nالاسم: {offer['name']}\nالسعر: {offer['price']} نقطة"
    keyboard = []

    if user_id in DEVELOPER_IDS:
        keyboard.append([
            InlineKeyboardButton("تعديل السعر", callback_data=f'edit_price_{offer_id}'),
            InlineKeyboardButton("حذف العرض", callback_data=f'delete_offer_{offer_id}')
        ])
    else:
        keyboard.append([InlineKeyboardButton("شراء العرض", callback_data=f'buy_offer_{offer_id}')])

    keyboard.append([InlineKeyboardButton("رجوع إلى العروض", callback_data='show_offers')])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(text=message, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)

async def use_gift_link_handler(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    user_id = query.from_user.id
    gift_code = query.data.split('_')[2]
    link_data = get_gift_link(gift_code)
    
    if not link_data:
        await query.answer("رابط غير صالح أو منتهي الصلاحية!", show_alert=True)
        return
        
    if datetime.now() > link_data['expires_at']:
        await query.answer("انتهت صلاحية هذا الرابط!", show_alert=True)
        return
    
    if user_id in link_data['used_by_users']:
        await query.answer("لقد استخدمت هذا الرابط من قبل!", show_alert=True)
        return
    
    if link_data['uses_left'] <= 0:
        await query.answer("تم استهلاك هذا الرابط بالكامل!", show_alert=True)
        return
    
    current_points = get_user_points(user_id)
    update_user_points(user_id, current_points + link_data['points'])
    use_gift_link_in_db(gift_code, user_id)
    
    new_points = get_user_points(user_id)
    message = f"تهانينا! \n\nتم تفعيل الهدية بنجاح.\nتمت إضافة {link_data['points']} نقطة إلى رصيدك.\nنقاطك الحالية: {new_points}"
    await query.edit_message_text(message, parse_mode=ParseMode.MARKDOWN)

async def buy_offer_handler(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    user_id = query.from_user.id
    offer_id = query.data.split('_')[2]
    offer = get_offer_details(offer_id)

    if not offer:
        await query.edit_message_text("العرض لم يعد متوفراً!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("رجوع", callback_data='show_offers')]]))
        return

    user_points = get_user_points(user_id)
    offer_price = offer['price']

    if user_points >= offer_price:
        update_user_points(user_id, user_points - offer_price)
        await query.edit_message_text(f"تم الشراء بنجاح! \n\nستصلك تفاصيل العرض في رسالة منفصلة.", parse_mode=ParseMode.MARKDOWN)

        try:
            if offer['type'] == 'file':
                await context.bot.send_document(chat_id=user_id, document=offer['content'], caption=f"هذا هو ملف عرض '{offer['name']}'")
            elif offer['type'] == 'photo':
                await context.bot.send_photo(chat_id=user_id, photo=offer['content'], caption=f"هذه هي صورة عرض '{offer['name']}'")
            else:
                await context.bot.send_message(chat_id=user_id, text=f"رابط العرض '{offer['name']}':\n{offer['content']}", parse_mode=ParseMode.MARKDOWN)
        except Exception as e:
            logger.error(f"Failed to send offer content for offer {offer_id} to user {user_id}: {e}")
            await context.bot.send_message(chat_id=user_id, text="حدث خطأ أثناء إرسال محتوى العرض. يرجى التواصل مع المطور.")
            update_user_points(user_id, get_user_points(user_id) + offer_price)
    else:
        await query.answer("ليس لديك نقاط كافية لشراء هذا العرض!", show_alert=True)

async def dev_only_message(update: Update):
    await update.message.reply_text("هذه الميزة متاحة للمطورين فقط!", parse_mode=ParseMode.MARKDOWN)

async def create_gift_link_start(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['next_step'] = 'gift_points'
    await query.edit_message_text("صنع رابط هدية\n\nأرسل عدد النقاط للرابط:", parse_mode=ParseMode.MARKDOWN)

async def add_offer_start(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['next_step'] = 'offer_name'
    await query.edit_message_text("إضافة عرض جديد\n\nأرسل اسم العرض:", parse_mode=ParseMode.MARKDOWN)

async def edit_offer_price_start(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    offer_id = query.data.split('_')[2]
    context.user_data['next_step'] = 'edit_price'
    context.user_data['offer_id_to_edit'] = offer_id
    await query.edit_message_text(f"تعديل سعر العرض\n\nأرسل السعر الجديد بالنقاط للعرض (ID: {offer_id}):", parse_mode=ParseMode.MARKDOWN)

async def delete_offer_start(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    offer_id = query.data.split('_')[2]
    offer = get_offer_details(offer_id)
    if not offer:
        await query.edit_message_text("العرض غير موجود!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("رجوع", callback_data='show_offers')]]))
        return
    
    keyboard = [
        [InlineKeyboardButton("نعم، قم بالحذف", callback_data=f'confirm_delete_{offer_id}')],
        [InlineKeyboardButton("لا، تراجع", callback_data=f'offer_details_{offer_id}')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(f"هل أنت متأكد أنك تريد حذف العرض '{offer['name']}'؟\n\nلا يمكن التراجع عن هذا الإجراء.", reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)

async def delete_offer_confirm(query: Update.callback_query, context: ContextTypes.DEFAULT_TYPE):
    offer_id = query.data.split('_')[2]
    offer = get_offer_details(offer_id)
    if offer:
        delete_offer_from_db(offer_id)
        await query.edit_message_text(f"تم حذف العرض '{offer['name']}' بنجاح.", parse_mode=ParseMode.MARKDOWN)
    else:
        await query.edit_message_text("العرض تم حذفه بالفعل أو غير موجود.", parse_mode=ParseMode.MARKDOWN)
    
    await asyncio.sleep(2)
    await show_offers_handler(query, context)

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message: return
    
    user_id = update.message.from_user.id
    next_step = context.user_data.get('next_step')

    if not next_step:
        await update.message.reply_text("الرجاء استخدام الأزرار للتفاعل مع البوت.", parse_mode=ParseMode.MARKDOWN)
        return

    if user_id not in DEVELOPER_IDS:
        await dev_only_message(update)
        context.user_data.clear()
        return

    if next_step == 'gift_points':
        try:
            points = int(update.message.text)
            if points <= 0: raise ValueError
            context.user_data['gift_points'] = points
            context.user_data['next_step'] = 'gift_users_count'
            await update.message.reply_text("الخطوة 2 من 2:\n\nأرسل عدد المستخدمين الذين يمكنهم استخدام هذا الرابط:", parse_mode=ParseMode.MARKDOWN)
        except (ValueError, TypeError):
            await update.message.reply_text("خطأ! يرجى إرسال عدد صحيح وموجب للنقاط.", parse_mode=ParseMode.MARKDOWN)

    elif next_step == 'gift_users_count':
        try:
            users_count = int(update.message.text)
            if users_count <= 0: raise ValueError
            
            points = context.user_data['gift_points']
            link_code = ''.join(random.choices(string.ascii_letters + string.digits, k=32))
            bot_username = (await context.bot.get_me()).username
            gift_link_url = f"https://t.me/{bot_username}?start={link_code}"
            expiration_time = datetime.now() + timedelta(hours=3)
            
            add_gift_link_to_db(link_code, points, users_count, expiration_time)
            
            message = f"""تم صنع رابط هدية بقيمة {points} نقطة

الرابط:
[{gift_link_url}]({gift_link_url})

الرابط صالح لمدة 3 ساعات
صالح لـ {users_count} عضو

سيتم تعطيل الرابط بعد: `{expiration_time.strftime('%Y-%m-%d %H:%M:%S')}`"""
            
            await update.message.reply_text(message, parse_mode=ParseMode.MARKDOWN, disable_web_page_preview=True)
            context.user_data.clear()
            await show_main_menu(update, context, is_message=True)

        except (ValueError, TypeError):
            await update.message.reply_text("خطأ! يرجى إرسال عدد صحيح وموجب لعدد المستخدمين.", parse_mode=ParseMode.MARKDOWN)

    elif next_step == 'offer_name':
        context.user_data['offer_name'] = update.message.text
        context.user_data['next_step'] = 'offer_content'
        await update.message.reply_text("الخطوة 2 من 3:\n\nأرسل محتوى العرض (ملف، صورة، أو رابط):", parse_mode=ParseMode.MARKDOWN)

    elif next_step == 'offer_content':
        content, content_type = None, None
        if update.message.document:
            content_type, content = "file", update.message.document.file_id
        elif update.message.photo:
            content_type, content = "photo", update.message.photo[-1].file_id
        elif update.message.text and (update.message.text.startswith('http')):
            content_type, content = "link", update.message.text
        
        if content and content_type:
            context.user_data['offer_content'] = content
            context.user_data['offer_type'] = content_type
            context.user_data['next_step'] = 'offer_price'
            await update.message.reply_text("الخطوة 3 من 3:\n\nأرسل سعر العرض بالنقاط:", parse_mode=ParseMode.MARKDOWN)
        else:
            await update.message.reply_text("محتوى غير صالح! يرجى إرسال ملف، صورة، أو رابط صالح.", parse_mode=ParseMode.MARKDOWN)

    elif next_step == 'offer_price':
        try:
            price = int(update.message.text)
            if price < 0: raise ValueError

            offer_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
            add_offer_to_db(offer_id, context.user_data['offer_name'], context.user_data['offer_content'], context.user_data['offer_type'], price)
            
            await update.message.reply_text(f"تمت إضافة العرض '{context.user_data['offer_name']}' بنجاح!", parse_mode=ParseMode.MARKDOWN)
            context.user_data.clear()
            await show_main_menu(update, context, is_message=True)
        except (ValueError, TypeError):
            await update.message.reply_text("خطأ! يرجى إرسال سعر صحيح (رقم موجب).", parse_mode=ParseMode.MARKDOWN)

    elif next_step == 'edit_price':
        try:
            new_price = int(update.message.text)
            if new_price < 0: raise ValueError
            
            offer_id = context.user_data['offer_id_to_edit']
            offer = get_offer_details(offer_id)
            if offer:
                update_offer_price_in_db(offer_id, new_price)
                await update.message.reply_text(f"تم تحديث سعر العرض '{offer['name']}' إلى {new_price} نقطة بنجاح.", parse_mode=ParseMode.MARKDOWN)
            else:
                await update.message.reply_text("العرض لم يعد موجوداً.", parse_mode=ParseMode.MARKDOWN)

            context.user_data.clear()
            await show_main_menu(update, context, is_message=True)
        except (ValueError, TypeError):
            await update.message.reply_text("خطأ! يرجى إرسال سعر صحيح", parse_mode=ParseMode.MARKDOWN)

bot = create_application()