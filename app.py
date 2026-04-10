from flask import Flask, request, abort
from linebot import LineBotApi, WebhookHandler
from linebot.exceptions import InvalidSignatureError
from linebot.models import MessageEvent, TextMessage, TextSendMessage
import re
from datetime import datetime
import os

app = Flask(__name__)

# -----------------------------------------------------------
# 1. LINE Bot 設定 (請替換成你自己的 Token 與 Secret)
# 建議實戰時改用 os.environ.get('CHANNEL_ACCESS_TOKEN')
# -----------------------------------------------------------
CHANNEL_ACCESS_TOKEN = '5fLKXyJqCP8+O53JtSVwSWfy+ioSrmbv8eyTgF5HSI560kGYdLr4+RgUpCCaO/GY9wK7n//TjrbEK93lTpDy/bskI6qxlJKJFlNydHIPf1IfvXfUdk9cPLKHlLnw0FTpQXUMz3gzgPlcVIq1HHpmIAdB04t89/1O/w1cDnyilFU='
CHANNEL_SECRET = '487a17a6b2162882a3f2fa4b27bda4a3'

line_bot_api = LineBotApi(CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(CHANNEL_SECRET)

# -----------------------------------------------------------
# 2. 雙格式轉換邏輯 (核心功能)
# -----------------------------------------------------------
def transform_report_dual_format(raw_text):
    patterns = {
        "date": r"日期：\s*(\d+/\d+)",
        "total_in": r"廢棄物進廠量：\s*([\d.]+)",
        "agency_total": r"機關交付量\s*:\s*([\d.]+)",
        "general": r"一般：\s*([\d.]+)",
        "industrial": r"事廢：\s*([\d.]+)",
        "other_county": r"外縣市一般廢：\s*([\d.]+)",
        "vendor_self": r"廠商自收量：\s*([\d.]+)",
        "burn_total": r"焚化處理量：\s*([\d.]+)",
        "f1": r"一號爐：\s*([\d.]+)\s*公噸",
        "f2": r"二號爐：\s*([\d.]+)\s*公噸",
        "f3": r"三號爐：\s*([\d.]+)\s*公噸",
        "h1": r"一號爐：\s*([\d.]+)\s*Kcal/Kg",
        "h2": r"二號爐：\s*([\d.]+)\s*Kcal/Kg",
        "h3": r"三號爐：\s*([\d.]+)\s*Kcal/Kg",
        "pit_storage": r"貯坑存量狀況：\s*([\d.]+)",
        "pit_percent": r"約佔\s*([\d.]+)%"
    }

    data = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, raw_text)
        data[key] = match.group(1) if match else "0"

    # --- 通用格式 ---
    f3_val = data['f3']
    f3_display = f"{f3_val}公噸"
    if float(f3_val) == 0:
        f3_display += "(於4/6 17:00停止投料，開始歲修)"
    percent_display = int(float(data['pit_percent']))

    format_1 = (
        f"日期：{data['date']}\n"
        f"廢棄物進廠量：{data['total_in']}公噸\n"
        f"機關交付量：{data['agency_total']}公噸(一般：{data['general']}公噸；事廢：{data['industrial']}公噸；外縣市一般廢：{data['other_county']}公噸)\n"
        f"廠商自收量：{data['vendor_self']}公噸\n\n"
        f"焚化運轉情形：\n"
        f"焚化處理量：{data['burn_total']}公噸\n"
        f"一號爐{data['f1']}公噸、二號爐{data['f2']}公噸、三號爐{f3_display}\n"
        f"貯坑存量狀況：{data['pit_storage']}公噸/16000約佔{percent_display}%\n"
    )

    # --- 仁武廠格式 ---
    try:
        dt = datetime.strptime(f"2026/{data['date']}", "%Y/%m/%d")
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        date_str = f"2026年{dt.strftime('%m月%d日')} {weekdays[dt.weekday()]}"
    except:
        date_str = f"2026年{data['date']} (日期解析錯誤)"

    total_in_fmt = f"{float(data['total_in']):,.2f}"
    agency_fmt = f"{float(data['agency_total']):,.2f}"
    vendor_fmt = f"{float(data['vendor_self']):,.2f}"
    h1_fmt = f"{int(round(float(data['h1']))):,}"
    h2_fmt = f"{int(round(float(data['h2']))):,}"
    h3_val_num = float(data['h3'])
    
    if h3_val_num == 0:
        h3_fmt = "0 kcal/kg(於4/6 17:00停止投料，開始歲修)"
    else:
        h3_fmt = f"{int(round(h3_val_num)):,} kcal/kg"

    pit_storage_fmt = f"{int(float(data['pit_storage'])):,}"
    pit_height = "19.8"
    doors_open = "11、12、13、14"

    format_2 = (
        f"仁武廠:\n"
        f"{date_str}\n"
        f"進廠量：{total_in_fmt}公噸\n"
        f"(甲方：{agency_fmt}公噸；乙方：{vendor_fmt}公噸)\n"
        f"焚化量：{data['burn_total']}公噸\n"
        f"1號爐熱值：{h1_fmt} kcal/kg\n"
        f"2號爐熱值：{h2_fmt} kcal/kg\n"
        f"3號爐熱值：{h3_fmt}\n"
        f"貯坑存量：{pit_storage_fmt}公噸，貯坑高度：{pit_height}公尺\n"
        f"傾卸平台目前開啟{doors_open}號門，廢棄物正常收受進廠，尖峰時事廢車輛須等待"
    )

    return f"{format_1}\n====================\n\n{format_2}"

# -----------------------------------------------------------
# 3. 建立 Webhook 路由 (接收 LINE 的資料)
# -----------------------------------------------------------
@app.route("/callback", methods=['POST'])
def callback():
    signature = request.headers['X-Line-Signature']
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return 'OK'

# -----------------------------------------------------------
# 4. 訊息處理邏輯 (判斷是否為報表)
# -----------------------------------------------------------
@handler.add(MessageEvent, message=TextMessage)
def handle_message(event):
    user_msg = event.message.text
    
    # 判斷訊息是否包含報表特徵，避免一般聊天觸發
    if "廢棄物進廠量" in user_msg and "機關交付量" in user_msg:
        try:
            # 執行轉換
            reply_text = transform_report_dual_format(user_msg)
        except Exception as e:
            # 若格式有缺漏，回傳錯誤提示而不是讓 Bot 當機
            reply_text = f"轉換失敗，請確認貼上的報表格式是否完整。\n(錯誤代碼: {e})"
        
        # 回傳結果給使用者
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text=reply_text)
        )

# -----------------------------------------------------------
# 5. 啟動伺服器
# -----------------------------------------------------------
if __name__ == "__main__":
    # 使用 Port 8080 (適合多數雲端平台)
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port)