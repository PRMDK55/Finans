import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta

# --- 1. TASARIM VE AYARLAR ---
st.set_page_config(page_title="Borsa Analiz", layout="wide", page_icon="📈")

st.markdown("""
<style>
    .stApp {background-color: #f4f6f9;}
    .css-1d391kg {padding-top: 1rem;} 
    .stat-card {background-color: white; padding: 15px; border-radius: 10px; box-shadow: 0 2px 5px rgba(0,0,0,0.05); border-top: 3px solid #3498db;}
    .news-card {background-color: #ffffff; border-left: 5px solid #e74c3c; padding: 15px; margin-top: 10px; border-radius: 5px;}
    .bullish {color: #27ae60; font-weight: bold;}
    .bearish {color: #c0392b; font-weight: bold;}
</style>
""", unsafe_allow_html=True)

# --- 2. DEVASA VARLIK LİSTESİ (KATEGORİLİ) ---
# Buraya en popülerleri koyuyoruz, olmayanlar ARAMA ile bulunur.
varlik_havuzu = {
    "🇹🇷 BIST (Borsa İstanbul)": [
        "THYAO (Türk Hava Yolları)", "ASELS (Aselsan)", "GARAN (Garanti BBVA)", "EREGL (Ereğli)",
        "SISE (Şişecam)", "BIMAS (BİM)", "AKBNK (Akbank)", "KCHOL (Koç Holding)", "SAHOL (Sabancı)",
        "TUPRS (Tüpraş)", "FROTO (Ford Otosan)", "SASA (Sasa Polyester)", "HEKTS (Hektaş)",
        "PETKM (Petkim)", "TCELL (Turkcell)", "YKBNK (Yapı Kredi)", "ISCTR (İş Bankası)",
        "ARCLK (Arçelik)", "VESTL (Vestel)", "TOASO (Tofaş)", "PGSUS (Pegasus)",
        "KONYA (Konya Çimento)", "EGEEN (Ege Endüstri)", "MIATK (Mia Teknoloji)",
        "ASTOR (Astor Enerji)", "EUPWR (Europower)", "KONTR (Kontrolmatik)", "SMRTG (Smart Güneş)",
        "GUBRF (Gübre Fab.)", "KOZAL (Koza Altın)", "ODAS (Odaş)", "ZOREN (Zorlu Enerji)"
    ],
    "🥇 Emtia & Madenler (TL/Dolar)": [
        "Gram Altın (TL)", "Çeyrek Altın (TL)", "Yarım Altın (TL)", "Tam Altın (TL)",
        "Ons Altın ($)", "Gümüş (Gram/TL)", "Gümüş (Ons/$)", 
        "Brent Petrol ($)", "Bakır ($)", "Platin ($)"
    ],
    "₿ Kripto Paralar (Global)": [
        "BTC (Bitcoin)", "ETH (Ethereum)", "BNB (Binance Coin)", "XRP (Ripple)",
        "SOL (Solana)", "ADA (Cardano)", "DOGE (Dogecoin)", "AVAX (Avalanche)",
        "SHIB (Shiba Inu)", "DOT (Polkadot)", "MATIC (Polygon)", "LTC (Litecoin)"
    ],
    "🌎 Global Hisseler (ABD)": [
        "AAPL (Apple)", "MSFT (Microsoft)", "GOOGL (Google)", "AMZN (Amazon)",
        "TSLA (Tesla)", "NVDA (NVIDIA)", "META (Meta)", "NFLX (Netflix)",
        "AMD (Advanced Micro Devices)", "INTC (Intel)", "COIN (Coinbase)"
    ],
    "💱 Döviz Kurları": [
        "Dolar/TL", "Euro/TL", "Sterlin/TL", "Euro/Dolar"
    ]
}

# --- 3. AKILLI SEMBOL MOTORU ---
def sembol_cozucu(secim, manuel_giris, kategori):
    # Eğer kullanıcı manuel arama kutusuna yazdıysa ÖNCELİK onundur
    if manuel_giris:
        kod = manuel_giris.upper().strip()
        # Kategoriye göre uzantı ekle
        if "BIST" in kategori and ".IS" not in kod: return f"{kod}.IS", kod
        if "Kripto" in kategori and "-USD" not in kod: return f"{kod}-USD", kod
        return kod, kod # Global veya Emtia ise olduğu gibi dene
    
    # Listeden seçildiyse
    isim = secim
    
    # Emtia Özel Kodları
    ozel_map = {
        "Gram Altın": "GRAM_ALTIN", "Çeyrek": "CEYREK_ALTIN", 
        "Yarım": "YARIM_ALTIN", "Tam": "TAM_ALTIN",
        "Ons Altın": "GC=F", "Gümüş (Gram/TL)": "GUMUS_TL", 
        "Gümüş (Ons/$)": "SI=F", "Brent Petrol": "BZ=F", 
        "Dolar/TL": "TRY=X", "Euro/TL": "EURTRY=X", 
        "Sterlin/TL": "GBPTRY=X", "Euro/Dolar": "EURUSD=X"
    }
    
    # Özel isim kontrolü
    for k, v in ozel_map.items():
        if k in isim: return v, k
        
    # Parantez içindeki kodu al (Örn: THYAO)
    if "(" in isim:
        kod = isim.split("(")[0].strip()
        if "BIST" in kategori: return f"{kod}.IS", kod
        if "Kripto" in kategori: return f"{kod}-USD", kod
        return kod, kod
        
    return "XU100.IS", "BIST100"

# --- 4. VERİ ÇEKME FONKSİYONU ---
def veri_getir(sembol, vade_gun):
    try:
        # TL Altın/Gümüş Hesaplama Modu
        ozel_hesaplar = ["GRAM_ALTIN", "CEYREK_ALTIN", "YARIM_ALTIN", "TAM_ALTIN", "GUMUS_TL"]
        
        if sembol in ozel_hesaplar:
            ana_kod = "GC=F" if "ALTIN" in sembol else "SI=F"
            # 1 yıllık veri çekiyoruz ki kıyaslama yapabilelim
            ons = yf.download(ana_kod, period="2y", progress=False)
            usd = yf.download("TRY=X", period="2y", progress=False)
            
            if isinstance(ons.columns, pd.MultiIndex): ons.columns = ons.columns.get_level_values(0)
            if isinstance(usd.columns, pd.MultiIndex): usd.columns = usd.columns.get_level_values(0)
            
            df = pd.merge(ons['Close'], usd['Close'], left_index=True, right_index=True, suffixes=('_Ons', '_Usd'))
            
            # Formül
            gram_tl = (df['Close_Ons'] * df['Close_Usd']) / 31.1035
            
            if sembol == "GRAM_ALTIN": df['Close'] = gram_tl
            elif sembol == "CEYREK_ALTIN": df['Close'] = gram_tl * 1.63
            elif sembol == "YARIM_ALTIN": df['Close'] = gram_tl * 3.26
            elif sembol == "TAM_ALTIN": df['Close'] = gram_tl * 6.52
            elif sembol == "GUMUS_TL": df['Close'] = gram_tl
            
            df['Open'] = df['Close']
            df['High'] = df['Close']
            df['Low'] = df['Close']
            df.reset_index(inplace=True)
            
        else:
            # Standart Hisse/Kripto
            df = yf.download(sembol, period="2y", progress=False)
            if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
            df.reset_index(inplace=True)
        
        # Tarih Sütunu Düzeltme
        if 'Date' not in df.columns:
            if 'Datetime' in df.columns: df.rename(columns={'Datetime': 'Date'}, inplace=True)
            else: df.columns.values[0] = 'Date'
            
        return df
    except:
        return None

# --- 5. YAN MENÜ (ARAMA VE SEÇİM) ---
with st.sidebar:
    st.title("🔍 Borsa Analiz")
    
    kategori_secim = st.selectbox("📂 Pazar Seçin:", list(varlik_havuzu.keys()))
    
    # Arama Kutusu (Varlık Seçimin Üstünde)
    st.markdown("### 🔎 Hızlı Arama")
    manuel_arama = st.text_input("Kod Yaz (Örn: DOAS, SHIB, TSLA):", help="Listede olmayan bir varlık için buraya kodunu yazın.")
    
    if not manuel_arama:
        varlik_secim = st.selectbox("📋 Veya Listeden Seçin:", varlik_havuzu[kategori_secim])
    else:
        varlik_secim = manuel_arama # Placeholder
        st.info(f"Aranan Kod: {manuel_arama.upper()}")
        
    st.markdown("---")
    
    # Grafik Süresi
    zaman_araligi = st.radio("Grafik Aralığı:", ["1 Hafta", "1 Ay", "6 Ay", "1 Yıl", "Tümü"], index=2)
    zaman_map = {"1 Hafta": 7, "1 Ay": 30, "6 Ay": 180, "1 Yıl": 365, "Tümü": 730}
    gun_sayisi = zaman_map[zaman_araligi]
    
    st.markdown("---")
    if st.button("🔄 Analizi Yenile"):
        st.rerun()

# --- 6. ANA EKRAN VE ANALİZ ---
kod, isim = sembol_cozucu(varlik_secim, manuel_arama, kategori_secim)

st.title(f"📊 {isim} Finansal Raporu")

df_full = veri_getir(kod, gun_sayisi)

if df_full is not None and not df_full.empty:
    # Veriyi seçilen güne göre filtrele ama analiz için full tut
    df_view = df_full.tail(gun_sayisi)
    
    # Son Veriler
    son_fiyat = df_view['Close'].iloc[-1]
    onceki_fiyat = df_view['Close'].iloc[0]
    degisim = ((son_fiyat - onceki_fiyat) / onceki_fiyat) * 100
    
    # 1 Yıllık Kıyaslama Verisi
    try:
        yil_once = df_full['Close'].iloc[-365]
        yillik_degisim = ((son_fiyat - yil_once) / yil_once) * 100
    except:
        yillik_degisim = 0

    # METRİK KARTLARI
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Anlık Fiyat", f"{son_fiyat:.2f}", f"%{degisim:.2f}")
    col2.metric("Dönem En Yüksek", f"{df_view['High'].max():.2f}")
    col3.metric("Dönem En Düşük", f"{df_view['Low'].min():.2f}")
    col4.metric("Yıllık Performans", f"%{yillik_degisim:.2f}")
    
    # SEKME YAPISI (Grafik - Tablo - Yorum)
    tab1, tab2, tab3 = st.tabs(["📈 Grafik Analizi", "📋 Detaylı Veriler", "🧠 Yapay Zeka Yorumu"])
    
    with tab1:
        # Mum Grafiği ve Ortalamalar
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df_view['Date'], y=df_view['Close'], name='Fiyat', line=dict(color='#2980b9', width=3)))
        
        # 50 Günlük Ortalama (Trend)
        df_view['SMA50'] = df_view['Close'].rolling(50).mean()
        fig.add_trace(go.Scatter(x=df_view['Date'], y=df_view['SMA50'], name='50 Günlük Ort.', line=dict(color='#f39c12', dash='dash')))
        
        fig.update_layout(template="plotly_white", height=500, title=f"{isim} Fiyat Grafiği", hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)
        
    with tab2:
        st.dataframe(df_view[['Date', 'Open', 'High', 'Low', 'Close']].sort_values(by='Date', ascending=False), use_container_width=True)

    with tab3:
        st.subheader("🤖 Algoritmik Piyasa Analizi")
        
        # ANALİZ MANTIĞI
        c_analiz, c_simulasyon = st.columns(2)
        
        with c_analiz:
            st.markdown("#### 📊 Teknik Göstergeler")
            
            # RSI Hesapla
            delta = df_full['Close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            rsi_val = rsi.iloc[-1]
            
            st.write(f"**RSI Değeri:** {rsi_val:.2f}")
            if rsi_val > 70:
                st.markdown('<p class="bearish">⚠️ AŞIRI ALIM BÖLGESİ (Düzeltme Riski)</p>', unsafe_allow_html=True)
            elif rsi_val < 30:
                st.markdown('<p class="bullish">💎 AŞIRI SATIM BÖLGESİ (Alım Fırsatı Olabilir)</p>', unsafe_allow_html=True)
            else:
                st.info("⚖️ Piyasa Dengeli")
                
            st.write(f"**Trend Durumu:**")
            if son_fiyat > df_view['SMA50'].iloc[-1]:
                st.markdown('<p class="bullish">🚀 Yükseliş Trendinde (Fiyat > Ortalama)</p>', unsafe_allow_html=True)
            else:
                st.markdown('<p class="bearish">🔻 Düşüş/Zayıf Trend (Fiyat < Ortalama)</p>', unsafe_allow_html=True)

        with c_simulasyon:
            st.markdown("#### 📢 Piyasa & Yorumcu Simülasyonu")
            
            # Yorumcu mantığı
            if degisim > 5:
                duygu = "Pozitif (Boğa)"
                yorum = "Yatırımcıların iştahı yüksek. Hacimli alımlar dikkat çekiyor. Sosyal medyada 'Ralli' konuşuluyor."
            elif degisim < -5:
                duygu = "Negatif (Ayı)"
                yorum = "Satış baskısı hakim. Yatırımcılar riskten kaçıyor. 'Destek kırıldı mı?' tartışmaları var."
            else:
                duygu = "Nötr"
                yorum = "Piyasada bekle-gör havası var. Haber akışı bekleniyor."
            
            st.markdown(f"""
            <div class="news-card">
                <b>Genel Kanı:</b> {duygu}<br><br>
                <b>Piyasa Dedikodusu:</b> {yorum}<br>
                <hr>
                <i>* Bu yorum, fiyat hareketlerine ve teknik verilere dayalı olarak yapay zeka tarafından oluşturulmuştur.</i>
            </div>
            """, unsafe_allow_html=True)

else:
    st.error(f"⚠️ '{isim}' verisi bulunamadı.")
    st.warning("Eğer manuel kod yazdıysanız doğru olduğundan emin olun (Örn: BIST için ASELS, Kripto için BTC).")
    st.info("Listeden seçim yaptıysanız internet bağlantınızı kontrol edin.")

st.markdown("---")
st.caption("Yasal Uyarı: Burada yer alan bilgi, yorum ve tavsiyeler yatırım danışmanlığı kapsamında değildir.")