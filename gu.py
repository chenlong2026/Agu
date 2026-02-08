import akshare as ak
import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import time
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests
import json
from pathlib import Path
import plotly.express as px

# ====================== 全局配置（突出核心信息+手机适配）======================
st.set_page_config(
    page_title="A股选股工具-核心买卖点版",
    layout="responsive",
    initial_sidebar_state="collapsed" if st.query_params.get("mobile") else "expanded"
)

# 统计数据存储（本地永久保存）
STAT_FILE = Path(Path.home(), "stock_strategy_stats_v2.json")
def init_stats():
    return {"trade_records": [], "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
def load_stats():
    if STAT_FILE.exists():
        try:
            with open(STAT_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            st.warning(f"读取统计数据失败，初始化新数据：{str(e)[:30]}")
            return init_stats()
    else:
        return init_stats()
def save_stats(stats_data):
    stats_data["update_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(STAT_FILE, "w", encoding="utf-8") as f:
        json.dump(stats_data, f, ensure_ascii=False, indent=4)

# ====================== 页面样式优化（核心信息高亮+手机适配）======================
st.markdown("""
<style>
/* 核心买卖点高亮样式（最显眼） */
.core-info {background: #e8f4f8; border-left: 4px solid #1E88E5; padding: 12px; margin: 8px 0; border-radius: 6px;}
.core-label {font-weight: bold; color: #1E88E5; font-size: 16px;}
.core-value {font-size: 18px; font-weight: bold; color: #26A69A;}
.loss-value {color: #FF5252;}
.strategy-title {font-size: 17px; font-weight: bold; color: #263238; margin: 10px 0 5px 0;}

/* 手机端适配 */
@media (max-width: 768px) {
    .stButton>button {width: 100%; font-size: 16px; height: 48px; margin: 5px 0;}
    .stDataFrame {font-size: 14px; width: 100% !important;}
    .core-value {font-size: 20px;}
    .strategy-content {font-size: 14px; line-height: 1.6;}
}
/* 电脑端样式 */
@media (min-width: 769px) {
    .core-info {padding: 15px; margin: 10px 0;}
    .strategy-content {font-size: 15px; line-height: 1.8;}
}
/* 隐藏次要元素，突出核心 */
.secondary-info {color: #757575; font-size: 13px;}
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# ====================== 保留原有功能（统计/推送等）======================
# 推送配置
PUSH_SWITCH = st.sidebar.checkbox('开启标的推送', value=False)
PUSH_TYPE = st.sidebar.selectbox('推送方式', ['微信企业号', 'QQ邮箱'], index=1)
EMAIL_SENDER = st.sidebar.text_input('发送邮箱', value='your_email@qq.com')
EMAIL_PWD = st.sidebar.text_input('邮箱授权码', type='password')
EMAIL_RECEIVER = st.sidebar.text_input('接收邮箱', value='your_phone_email@139.com')
WECHAT_CORPID = st.sidebar.text_input('企业微信CorpID')
WECHAT_CORPSECRET = st.sidebar.text_input('企业微信CorpSecret', type='password')
WECHAT_AGENTID = st.sidebar.text_input('企业微信AgentID', value='1000002')

# 统计功能
def add_trade_record(profit_pct, is_stop_loss=False):
    stats = load_stats()
    now = datetime.now()
    stats["trade_records"].append({
        "trade_id": len(stats["trade_records"]) + 1,
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "profit_pct": round(float(profit_pct), 2),
        "is_profit": profit_pct > 0,
        "is_stop_loss": is_stop_loss,
        "month": now.strftime("%Y-%m"),
        "year": now.strftime("%Y")
    })
    save_stats(stats)
    st.success(f"交易记录添加成功！收益：{profit_pct}% | 止损：{'是' if is_stop_loss else '否'}")

def get_filtered_records(filter_period="全部历史"):
    stats = load_stats()
    if not stats["trade_records"]:
        return pd.DataFrame()
    df = pd.DataFrame(stats["trade_records"])
    df["date"] = pd.to_datetime(df["date"])
    today = pd.to_datetime(datetime.now().strftime("%Y-%m-%d"))
    if filter_period == "近7天":
        df = df[df["date"] >= today - timedelta(days=7)]
    elif filter_period == "近30天":
        df = df[df["date"] >= today - timedelta(days=30)]
    elif filter_period == "近90天":
        df = df[df["date"] >= today - timedelta(days=90)]
    elif filter_period == "今年":
        df = df[df["year"] == datetime.now().strftime("%Y")]
    return df.sort_values("date", ascending=False).reset_index(drop=True)

def show_advanced_stats():
    st.markdown('### 📊 策略执行效果（统计数据）', unsafe_allow_html=True)
    filter_period = st.radio("选择统计周期", ["全部历史", "近7天", "近30天", "近90天", "今年"], horizontal=True, key="stat_filter")
    df = get_filtered_records(filter_period)
    if df.empty:
        st.info("暂无交易记录，录入后自动生成统计")
        return
    total_trades = len(df)
    win_trades = len(df[df["is_profit"] == True])
    win_rate = round((win_trades / total_trades) * 100, 2) if total_trades > 0 else 0.0
    total_profit = round(df["profit_pct"].sum(), 2)
    col1, col2, col3 = st.columns(3)
    with col1: st.metric("总交易次数", total_trades)
    with col2: st.metric("胜率", f"{win_rate}%")
    with col3: st.metric("累计收益", f"{total_profit}%")
    st.dataframe(df[["date", "profit_pct", "is_profit", "is_stop_loss"]].rename(columns={"date":"交易日期", "profit_pct":"收益(%)", "is_profit":"是否盈利", "is_stop_loss":"是否止损"}), use_container_width=True, hide_index=True)

# 推送功能
def send_email_push(content):
    if not EMAIL_SENDER or not EMAIL_PWD or not EMAIL_RECEIVER:
        st.warning('邮箱配置不完整，跳过推送')
        return
    try:
        msg = MIMEMultipart()
        msg['From'] = EMAIL_SENDER
        msg['To'] = EMAIL_RECEIVER
        msg['Subject'] = f'A股选股结果-{datetime.now().strftime("%Y-%m-%d %H:%M")}'
        msg.attach(MIMEText(content, 'html', 'utf-8'))
        server = smtplib.SMTP_SSL('smtp.qq.com', 465)
        server.login(EMAIL_SENDER, EMAIL_PWD)
        server.sendmail(EMAIL_SENDER, EMAIL_RECEIVER, msg.as_string())
        server.quit()
        st.success('邮箱推送成功！')
    except Exception as e:
        st.error(f'邮箱推送失败：{str(e)[:50]}')

def send_wechat_push(content):
    token = get_wechat_token()
    if not token:
        st.warning('企业微信配置不完整，跳过推送')
        return
    try:
        url = f'https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}'
        data = {"touser": "@all", "msgtype": "text", "agentid": WECHAT_AGENTID, "text": {"content": content}, "safe": 0}
        res = requests.post(url, json=data).json()
        if res.get('errcode') == 0: st.success('微信推送成功！')
        else: st.error(f'微信推送失败：{res.get("errmsg")}')
    except Exception as e: st.error(f'微信推送异常：{str(e)[:50]}')

def send_push(result_df):
    if not PUSH_SWITCH or result_df.empty: return
    content = f"""📌 A股选股结果（{datetime.now().strftime("%Y-%m-%d %H:%M")}）
筛选标的：{len(result_df)}只 {'⚠️ 不足5只建议放弃' if len(result_df)<5 else '✅ 可按规则买入'}
【核心买卖点（前10）】"""
    for idx, row in result_df.head(10).iterrows():
        content += f"\n{idx+1}. {row['股票名称']}({row['股票代码']})"
        content += f"\n买入点：{row['买入建议点']} | 1档止盈：{row['第一档止盈（必卖50-60%）']} | 止损点：{row['买入后总止损点']}"
    content += "\n\n📝 核心策略：次日尾盘买入 | 4.8%止盈50-60% | 8.5%清仓 | 止损2%"
    if PUSH_TYPE == 'QQ邮箱': send_email_push(content)
    else: send_wechat_push(content)

# 辅助函数
def is_a_stock_trading():
    now = datetime.now()
    if now.weekday() >=5: return False, "非交易日（周六/周日）"
    morning = (now.replace(hour=9, minute=30), now.replace(hour=11, minute=30))
    afternoon = (now.replace(hour=13, minute=0), now.replace(hour=15, minute=0))
    if morning[0]<=now<=morning[1] or afternoon[0]<=now<=afternoon[1]: return True, "交易中"
    else: return False, f"非交易时间（当前{now.strftime('%H:%M:%S')}）"

def get_sh_index():
    try:
        sh_df = ak.stock_zh_index_spot()
        sh_data = sh_df[sh_df['代码'] == '000001'].iloc[0]
        return True, round(float(sh_data['最新价']),2), float(sh_data['涨跌幅'].replace('%',''))
    except: return False, 0, 0

# 全局变量
vol_shrink_min, vol_shrink_max, single_position, max_stock_num = 30, 50, 1.5, 10
def calc_tech_and_trade_point(kline, back_pct_min, back_pct_max, profit_pct1, profit_pct2, stop_loss_pct, fall_protect_pct, vol_mild_up, vol_blast_up):
    kline['ma5'] = kline['close'].rolling(5, min_periods=1).mean()
    break_close = kline.iloc[-1]['close']
    back_price_low = break_close * (1 - back_pct_max/100)
    back_price_high = break_close * (1 - back_pct_min/100)
    buy_price = round((back_price_low + back_price_high)/2,2)
    take_profit1 = round(buy_price * (1 + profit_pct1/100),2)
    take_profit2 = round(buy_price * (1 + profit_pct2/100),2)
    stop_loss_price = max(round(buy_price*(1-stop_loss_pct/100),2), round(min(kline.iloc[-1]['open'],kline.iloc[-1]['ma5']),2))
    fall_sell_price = round(take_profit1*(1-fall_protect_pct/100),2)
    vol_base = kline.iloc[-1]['volume']
    return {
        'buy_price': buy_price, 'take_profit1': take_profit1, 'take_profit2': take_profit2,
        'stop_loss_price': stop_loss_price, 'fall_sell_price': fall_sell_price,
        'back_price_low': round(back_price_low,2), 'back_price_high': round(back_price_high,2)
    }

# ====================== 核心优化：选股结果突出买卖点和策略======================
@st.cache_data(ttl=10, show_spinner=False)
def select_shanghai_a_stock(*args):
    _trading_days, _price_amplitude, _pct_min, _pct_max, _vol_multiple, _name_max_len, _back_pct_min, _back_pct_max, _profit_pct1, _profit_pct2, _stop_loss_pct, _fall_protect_pct, _vol_mild_up, _vol_blast_up, _sh_index_red, _close_5min_vol_pct = args
    try:
        df_spot = ak.stock_zh_a_spot()
        df_spot = df_spot[(df_spot['代码'].str.startswith('60')) & (~df_spot['名称'].str.contains('ST|*ST', na=False)) & (df_spot['最新价']>0) & (df_spot['名称'].str.len()<=_name_max_len)].reset_index(drop=True)
        df_spot.rename(columns={'代码':'stock_code', '名称':'stock_name', '最新价':'current_price', '涨跌幅':'pct_change', '成交量':'volume'}, inplace=True)
        df_spot['pct_change'] = df_spot['pct_change'].astype(str).str.replace('%','').astype(float)
        if df_spot.empty: return pd.DataFrame()
        
        sh_ok, sh_close, sh_pct = get_sh_index()
        result_list = []
        for _, row in df_spot.iterrows():
            try:
                code, name, current_price, current_pct, current_vol = row['stock_code'], row['stock_name'], row['current_price'], row['pct_change'], row['volume']
                kline = ak.stock_zh_a_daily(symbol=code, adjust="qfq")[-120:][['open','high','low','close','volume']]
                if len(kline) < 120: continue
                kline_trend = kline[-_trading_days:]
                amp = (kline_trend['high'].max()-kline_trend['low'].min())/kline_trend['low'].min()*100
                if amp > _price_amplitude: continue
                pre_30_vol = kline[-120:-_trading_days]['volume'].mean()
                if kline_trend['volume'].mean() < 0.8*pre_30_vol: continue
                if not (_pct_min <= current_pct <= _pct_max): continue
                vol_ratio = current_vol / kline_trend['volume'].rolling(30, min_periods=1).mean().iloc[-1] if kline_trend['volume'].rolling(30, min_periods=1).mean().iloc[-1]>0 else 0
                if vol_ratio < _vol_multiple: continue
                if _sh_index_red and sh_ok and sh_pct < 0: continue
                
                trade_index = calc_tech_and_trade_point(kline_trend, _back_pct_min, _back_pct_max, _profit_pct1, _profit_pct2, _stop_loss_pct, _fall_protect_pct, _vol_mild_up, _vol_blast_up)
                # 核心买卖点和策略（突出显示用）
                result_list.append({
                    '股票代码': code,
                    '股票名称': name,
                    '当前价格': round(current_price