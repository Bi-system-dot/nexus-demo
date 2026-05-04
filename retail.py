import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
from datetime import date, timedelta
import io

# Попытка импорта Prophet для ML-прогноза
try:
    from prophet import Prophet
    PROPHET_AVAILABLE = True
except ImportError:
    PROPHET_AVAILABLE = False

# === 1. НАСТРОЙКИ СТРАНИЦЫ И ПРЕМИУМ DARK-RETAIL ДИЗАЙН ===
st.set_page_config(page_title="NEXUS Retail | Аналитика", page_icon="🌸", layout="wide")

st.markdown("""
    <style>
    #MainMenu {visibility: hidden;} footer {visibility: hidden;} header {visibility: hidden;}
    /* Глубокий темный фон с легким пурпурным оттенком */
    .stApp { background-color: #120f14; color: #f3f4f6; font-family: 'Inter', sans-serif; }
    
    /* Карточки KPI (Glassmorphism Dark) */
    div[data-testid="metric-container"] {
        background: linear-gradient(145deg, rgba(30, 25, 35, 0.8) 0%, rgba(20, 15, 25, 0.9) 100%);
        border: 1px solid rgba(255, 71, 126, 0.2);
        padding: 20px;
        border-radius: 16px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.4);
        transition: transform 0.2s;
    }
    div[data-testid="metric-container"]:hover { transform: translateY(-4px); border: 1px solid rgba(255, 71, 126, 0.6); }
    [data-testid="stMetricValue"] { font-size: 32px !important; color: #ff477e !important; font-weight: 800 !important; }
    [data-testid="stMetricLabel"] { color: #9ca3af !important; font-weight: 600 !important; font-size: 14px !important;}
    
    /* Плашки Auto-Аналитика */
    .insight-box { padding: 15px; border-radius: 12px; margin-bottom: 10px; border-left: 5px solid; }
    .insight-danger { background: rgba(239, 68, 68, 0.1); border-color: #ef4444; color: #fca5a5; }
    .insight-warning { background: rgba(245, 158, 11, 0.1); border-color: #f59e0b; color: #fcd34d; }
    .insight-success { background: rgba(16, 185, 129, 0.1); border-color: #10b981; color: #6ee7b7; }
    
    /* Стилизация вкладок */
    .stTabs [data-baseweb="tab-list"] { background-color: transparent; }
    .stTabs [data-baseweb="tab"] { color: #6b7280; font-weight: 600; }
    .stTabs [aria-selected="true"] { color: #ff477e !important; border-bottom: 2px solid #ff477e !important; }
    </style>
    """, unsafe_allow_html=True)

# Палитра: Розовый, Пурпурный, Лавандовый, Мятный (Идеально для темного фона)
CUSTOM_COLORS = ["#ff477e", "#ff99ac", "#cfbaf0", "#f1c0e8", "#a3c4f3", "#8eecf5"]

# === 2. УМНЫЙ ПАРСЕР КОЛОНОК ===
def detect_retail_columns(df):
    mapping = {'date': None, 'value': None, 'category': None, 'shop': None}
    cols = [c.lower() for c in df.columns]
    
    for i, col in enumerate(cols):
        if any(w in col for w in ['дат', 'врем', 'date', 'time', 'период']): mapping['date'] = df.columns[i]
        elif any(w in col for w in ['магазин', 'точк', 'филиал', 'адрес', 'склад']): mapping['shop'] = df.columns[i]
        elif any(w in col for w in ['категор', 'товар', 'наименован', 'item', 'продукт']): mapping['category'] = df.columns[i]
        
    num_cols = df.select_dtypes(include=[np.number]).columns
    for col in num_cols:
        if any(w in col.lower() for w in ['сумм', 'выруч', 'чек', 'итого', 'цена', 'total']):
            mapping['value'] = col
            break
    if not mapping['value'] and len(num_cols) > 0: mapping['value'] = num_cols[0]
        
    return mapping

# === 3. ГЕНЕРАТОР ДЕМО-ДАННЫХ ===
@st.cache_data
def generate_retail_demo():
    np.random.seed(42)
    days = pd.date_range(end=date.today(), periods=90)
    cats = ["Сборные букеты", "Монобукеты", "Горшечные растения", "Шары и Игрушки", "Открытки и Упаковка"]
    shops = ["ТЦ Галерея", "Невский пр.", "Спальный р-н"]
    
    data = []
    for _ in range(3500):
        day = np.random.choice(days)
        hour = int(np.random.normal(16, 4)) # Пик вечером
        hour = max(9, min(22, hour)) # Работаем с 9 до 22
        
        timestamp = pd.Timestamp(day) + pd.Timedelta(hours=hour, minutes=np.random.randint(0, 59))
        cat = np.random.choice(cats, p=[0.35, 0.35, 0.1, 0.1, 0.1])
        price = np.random.randint(2500, 8000) if "букет" in cat.lower() else np.random.randint(300, 1500)
        
        data.append({
            "Дата и Время": timestamp,
            "Торговая точка": np.random.choice(shops, p=[0.4, 0.4, 0.2]),
            "Категория товара": cat,
            "Сумма чека": price
        })
    return pd.DataFrame(data)

# === 4. САЙДБАР И ЗАГРУЗКА ДАННЫХ ===
with st.sidebar:
    st.markdown("## 🌸 NEXUS Retail")
    st.markdown("Аналитика сетей")
    st.markdown("---")
    
    uploaded_file = st.file_uploader("📂 Загрузить файл (Excel/CSV)", type=['xlsx', 'csv'])
    
    if uploaded_file is None:
        st.info("💡 Демо-режим (Сеть цветочных бутиков)")
        df_raw = generate_retail_demo()
    else:
        try:
            df_raw = pd.read_csv(uploaded_file) if uploaded_file.name.endswith('.csv') else pd.read_excel(uploaded_file)
            st.success("✅ Данные загружены")
        except Exception as e:
            st.error(f"Ошибка чтения файла: {e}")
            st.stop()

    detected = detect_retail_columns(df_raw)
    
    with st.expander("⚙️ Настройка колонок (Если ИИ ошибся)", expanded=False):
        col_date = st.selectbox("📅 Дата и время:", df_raw.columns, index=df_raw.columns.get_loc(detected['date']) if detected['date'] else 0)
        col_val = st.selectbox("💰 Сумма чека:", df_raw.columns, index=df_raw.columns.get_loc(detected['value']) if detected['value'] else 0)
        col_cat = st.selectbox("🛍️ Товар/Категория:", df_raw.columns, index=df_raw.columns.get_loc(detected['category']) if detected['category'] else 0)
        
        shop_opts = ['Нет разделения (1 магазин)'] + list(df_raw.columns)
        shop_idx = (df_raw.columns.get_loc(detected['shop']) + 1) if detected['shop'] else 0
        col_shop = st.selectbox("🏪 Точка продаж (опц.):", shop_opts, index=shop_idx)

# Стандартизация данных
df = df_raw.copy()
df['__Date'] = pd.to_datetime(df[col_date], errors='coerce')
df = df.dropna(subset=['__Date']) # Удаляем битые даты
df['__Value'] = pd.to_numeric(df[col_val], errors='coerce').fillna(0)
df['__Category'] = df[col_cat].astype(str)
df['__Shop'] = df[col_shop].astype(str) if col_shop != 'Нет разделения (1 магазин)' else 'Главный магазин'

# Вытаскиваем часы и дни недели
df['Date_Only'] = df['__Date'].dt.date
df['Hour'] = df['__Date'].dt.hour
df['Day_Name'] = df['__Date'].dt.day_name()

# === ФИЛЬТРЫ И СИМУЛЯТОР СПИСАНИЙ ===
with st.sidebar:
    st.markdown("---")
    st.subheader("🎯 Фильтры")
    min_date, max_date = df['Date_Only'].min(), df['Date_Only'].max()
    date_range = st.date_input("Период", [min_date, max_date], min_value=min_date, max_value=max_date)
    
    shops = df['__Shop'].unique()
    selected_shops = st.multiselect("Магазины", options=shops, default=shops)
    
    st.markdown("---")
    st.subheader("🥀 Симулятор списаний")
    st.caption("Оцените скрытые убытки (просрочка, увядание).")
    spoil_pct = st.slider("Ваш % списаний от выручки:", min_value=0.0, max_value=15.0, value=5.0, step=0.5)

# Применение фильтров
if len(date_range) == 2:
    df_f = df[(df['Date_Only'] >= date_range[0]) & (df['Date_Only'] <= date_range[1])]
else: df_f = df.copy()
if selected_shops: df_f = df_f[df_f['__Shop'].isin(selected_shops)]

# === 5. ИНТЕРФЕЙС И ГРАФИКИ ===
st.title("🌷 Дашборд Владельца Сети")

total_rev = df_f['__Value'].sum()
total_checks = len(df_f)
avg_check = total_rev / total_checks if total_checks > 0 else 0
spoilage_lost = total_rev * (spoil_pct / 100) # Расчет убытков

c1, c2, c3, c4 = st.columns(4)
c1.metric("💰 Выручка", f"{int(total_rev):,} ₽".replace(",", " "))
c2.metric("💳 Средний чек", f"{int(avg_check):,} ₽".replace(",", " "))
c3.metric("🧾 Пробито чеков", f"{total_checks:,}".replace(",", " "))
c4.metric("🗑️ Скрытые убытки", f"- {int(spoilage_lost):,} ₽".replace(",", " "), delta=f"{spoil_pct}% списаний", delta_color="inverse")

# Авто-Инсайты
insights = ""
if spoil_pct > 7:
    insights += f"<div class='insight-box insight-danger'>🚨 <b>Критический уровень списаний:</b> Вы теряете {int(spoilage_lost):,} ₽. Это деньги, вынутые из вашей чистой прибыли. ИИ-прогноз поможет оптимизировать закупки.</div>"
elif spoil_pct > 0:
    insights += f"<div class='insight-box insight-warning'>⚠️ <b>Оптимизация:</b> Сократив списания хотя бы на 2%, вы добавите к прибыли {int(total_rev * 0.02):,} ₽.</div>"

st.markdown(insights, unsafe_allow_html=True)
st.markdown("<br>", unsafe_allow_html=True)

tab1, tab2, tab3 = st.tabs(["🕒 Нагрузка флористов (Смены)", "🛍️ Товарная аналитика", "🧠 ML-Прогноз выручки"])

# --- ВКЛАДКА 1: ТЕПЛОВАЯ КАРТА ---
with tab1:
    st.subheader("👥 График нагрузки (Когда нужны сотрудники?)")
    st.markdown("Темные квадраты — часы пик. Если в это время работает 1 флорист, вы теряете клиентов из-за очередей.")
    
    # Проверка, есть ли в данных реальные часы, а не просто нули (если загрузили даты без времени)
    if df_f['Hour'].nunique() <= 1:
        st.warning("⚠️ В загруженном файле нет времени продаж (только даты). Тепловая карта нагрузки недоступна.")
    else:
        pivot_hours = df_f.groupby(['Day_Name', 'Hour']).size().reset_index(name='Чеков')
        days_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        rus_days = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
        
        pivot_hours['Day_Name'] = pivot_hours['Day_Name'].map(dict(zip(days_order, rus_days)))
        heatmap_data = pivot_hours.pivot(index='Day_Name', columns='Hour', values='Чеков').fillna(0)
        heatmap_data = heatmap_data.reindex(rus_days)
        
        fig_heat = px.imshow(heatmap_data, text_auto=".0f", color_continuous_scale="RdPu", aspect="auto",
                             labels=dict(x="Время суток (Часы)", y="День недели", color="Чеков пробито"))
        
        fig_heat.update_layout(template="plotly_dark", plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig_heat, use_container_width=True)

# --- ВКЛАДКА 2: АНАЛИТИКА ПРОДАЖ ---
with tab2:
    col_cats, col_shops = st.columns(2)
    
    with col_cats:
        st.subheader("🍩 Структура продаж")
        cat_sales = df_f.groupby('__Category')['__Value'].sum().reset_index().sort_values('__Value', ascending=False)
        fig_cats = px.pie(cat_sales.head(7), names='__Category', values='__Value', hole=0.6, 
                          color_discrete_sequence=CUSTOM_COLORS, template="plotly_dark")
        fig_cats.update_layout(plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', margin=dict(t=20, b=20, l=0, r=0))
        st.plotly_chart(fig_cats, use_container_width=True)

    with col_shops:
        st.subheader("🏪 Рейтинг точек")
        shop_sales = df_f.groupby('__Shop')['__Value'].sum().reset_index().sort_values('__Value', ascending=True)
        fig_shops = px.bar(shop_sales, x='__Value', y='__Shop', orientation='h', 
                           color='__Shop', color_discrete_sequence=CUSTOM_COLORS, template="plotly_dark")
        fig_shops.update_layout(showlegend=False, plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', margin=dict(t=20, b=20, l=0, r=0))
        st.plotly_chart(fig_shops, use_container_width=True)

# --- ВКЛАДКА 3: MACHINE LEARNING ---
with tab3:
    st.subheader("🔮 ИИ-Прогноз спроса (Machine Learning)")
    st.markdown("Модель учитывает сезонность и выходные дни. Помогает понять, сколько цветов закупать к выходным.")
    
    df_prophet = df_f.groupby('Date_Only')["__Value"].sum().reset_index()
    df_prophet.columns = ['ds', 'y']
    
    if PROPHET_AVAILABLE and len(df_prophet) > 14:
        with st.spinner("Анализируем тренды..."):
            m = Prophet(yearly_seasonality=False, daily_seasonality=False)
            m.fit(df_prophet)
            future = m.make_future_dataframe(periods=14)
            forecast = m.predict(future)
            
            fig_ml = go.Figure()
            # Исторические данные (Факт)
            fig_ml.add_trace(go.Scatter(x=df_prophet['ds'], y=df_prophet['y'], mode='lines', name='Факт', line=dict(color='#ff477e', width=2)))
            # Прогноз
            fig_ml.add_trace(go.Scatter(x=forecast['ds'].iloc[-14:], y=forecast['yhat'].iloc[-14:], mode='lines', name='Прогноз', line=dict(color='#cfbaf0', width=2, dash='dash')))
            # Доверительный интервал
            fig_ml.add_trace(go.Scatter(x=forecast['ds'].iloc[-14:], y=forecast['yhat_upper'].iloc[-14:], mode='lines', line=dict(width=0), showlegend=False))
            fig_ml.add_trace(go.Scatter(x=forecast['ds'].iloc[-14:], y=forecast['yhat_lower'].iloc[-14:], fill='tonexty', mode='lines', line=dict(width=0), fillcolor='rgba(207, 186, 240, 0.2)', name='Дов. интервал'))
            
            fig_ml.update_layout(template="plotly_dark", plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)', hovermode="x unified")
            st.plotly_chart(fig_ml, use_container_width=True)
    else:
        st.info("💡 Для работы ML-прогноза нужно больше исторических данных (минимум 14 дней продаж).")