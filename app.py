import streamlit as st
import os
from src.retrieval_generation import (
    ask_local_rag, 
    tool_summarize_document, 
    tool_extract_notes, 
    tool_generate_timeline, 
    tool_generate_flashcards
)
from src.data_ingestion import process_and_ingest_data, process_and_ingest_url

# Sayfa yapılandırması
st.set_page_config(page_title="Mevzuat Asistanı", layout="wide")

# ==========================================
# KURUMSAL TASARIM VE CSS STILLERİ
# ==========================================
st.markdown(f"""
<style>
/* Streamlit Varsayılan Menülerini ve Deploy Butonunu Gizle */
#MainMenu {{visibility: hidden;}}
header {{visibility: hidden;}}
.stDeployButton {{display:none;}}
footer {{visibility: hidden;}}

/* ARKA PLAN */
.stApp {{
    background: linear-gradient(135deg, #FFFFFF 0%, #FFF6DC 100%);
}}

/* Genel Metin Renkleri */
h1, h2, h3, p, label, div {{ color: #1A1A1A; }}

/* 1. TÜM NORMAL BUTONLAR İÇİN: SARI */
div.stButton > button {{ 
    background-color: #FCB000 !important; 
    border-radius: 6px !important; 
    border: none !important; 
    box-shadow: 0 4px 6px rgba(0,0,0,0.1) !important;
    transition: all 0.3s ease !important;
}}
div.stButton > button * {{
    color: #1A1A1A !important; 
    font-weight: 700 !important; 
}}
div.stButton > button:hover {{ 
    background-color: #E59F00 !important; 
    box-shadow: 0 6px 8px rgba(0,0,0,0.15) !important;
}}
div.stButton > button:hover * {{
    color: #1A1A1A !important;
}}

/* 2. YIKICI/ÇIKIŞ İŞLEMLERİ İÇİN: KOYU GRİ VE BEYAZ YAZI */
div.stButton > button[kind="primary"] {{
    background-color: #444444 !important; 
}}
div.stButton > button[kind="primary"] * {{
    color: #FFFFFF !important; 
}}
div.stButton > button[kind="primary"]:hover {{
    background-color: #222222 !important; 
}}
div.stButton > button[kind="primary"]:hover * {{
    color: #FCB000 !important; 
}}
</style>
""", unsafe_allow_html=True)

# Demo giriş şifresi .env dosyasından okunur
APP_PASSWORD = os.getenv("APP_PASSWORD")

# Oturum yönetimi başlatma
if "logged_in" not in st.session_state:
    st.session_state.update({"logged_in": False, "user_role": None, "messages": []})

# ==========================================
# 2. KURUMSAL GİRİŞ EKRANI (Üstteki boşluk kaldırıldı)
# ==========================================
def login():
    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        # Başlık ve giriş alanları
        st.markdown(f"<div style='text-align:center'><h1>Mevzuat <span style='color:#FCB000;'>Asistanı</span></h1><h3 style='color: #555555; font-weight: 400; font-size: 1.1rem;'>Bankacılık Mevzuatı için RAG Tabanlı Asistan</h3></div>", unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)
        
        username = st.text_input("Kullanıcı Adı")
        password = st.text_input("Şifre", type="password")
        
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Güvenli Giriş Yap", use_container_width=True):
            if APP_PASSWORD and password == APP_PASSWORD and username in ["admin", "uzman"]:
                st.session_state.update({"logged_in": True, "user_role": "Üst Düzey Yönetici" if username == "admin" else "Standart Personel", "messages": []})
                st.rerun()
            else:
                st.error("Hatalı kullanıcı adı veya şifre!")
                
        st.markdown("<div style='text-align: center; color: #444; font-size: 12px; margin-top: 35px;'>Elif Nur Turanlı - Kişisel proje</div>", unsafe_allow_html=True)

# ==========================================
# 3. ANA PLATFORM EKRANI
# ==========================================
def main_app():
    role = st.session_state.user_role
    
    c1, c2 = st.columns([9, 1])
    c1.markdown(f"<div style='display: flex; align-items: center;'><h2 style='margin: 0; border-left: 4px solid #FCB000; padding-left: 15px;'>Mevzuat Asistanı <span style='font-size: 18px; color: #555555; font-weight: normal;'>| {role}</span></h2></div>", unsafe_allow_html=True)
    
    if c2.button("Çıkış Yap", type="primary"):
        st.session_state.update({"logged_in": False, "user_role": None, "messages": []})
        st.rerun()
        
    st.divider()
    col_left, col_center, col_right = st.columns([1.2, 2.5, 1.2], gap="large")

    # Sol Panel: Kaynak Yönetimi
    with col_left:
        st.subheader("Kaynak Yönetimi")
        target_role = "Standart Personel"
        
        if role == "Üst Düzey Yönetici":
            kasa = st.radio("Hedef Kasa:", ["Gizli", "Genel"], horizontal=True)
            target_role = "Üst Düzey Yönetici" if kasa == "Gizli" else "Standart Personel"
            
        file = st.file_uploader("PDF/TXT Yükle", type=["pdf", "txt"])
        if file:
            folder = "data_gizli" if target_role == "Üst Düzey Yönetici" else "data_genel"
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, file.name)
            with open(path, "wb") as f: f.write(file.getbuffer())
            with st.spinner("İşleniyor..."):
                process_and_ingest_data(path, target_role)
                st.success("Belge Eklendi!")
                
        st.divider()
        url = st.text_input("Web URL Ekle", placeholder="https://www.bddk.org.tr/...")
        if st.button("URL İşle", type="primary", use_container_width=True) and url:
            with st.spinner("İşleniyor..."): 
                process_and_ingest_url(url, target_role)
                st.success("Web kaynağı eklendi!")

        st.divider()
        st.markdown("**İncelenecek Belge:**")
        docs = ["Tüm Belgeler"]
        folders = ["data_genel"] + (["data_gizli"] if role == "Üst Düzey Yönetici" else [])
        for f in folders:
            if os.path.exists(f): docs.extend([d for d in os.listdir(f) if d.endswith(('.pdf', '.txt'))])
        selected_doc = st.radio("Seçim Yapın:", list(dict.fromkeys(docs)), label_visibility="collapsed")

    # Orta Panel: Mevzuat Asistanı (Sohbet)
    with col_center:
        st.subheader("Mevzuat Asistanı")
        chat_box = st.container(height=550)
        
        if not st.session_state.messages:
            st.session_state.messages.append({"role": "assistant", "content": "Size nasıl yardımcı olabilirim?"})
            
        for m in st.session_state.messages:
            chat_box.chat_message(m["role"]).markdown(m["content"])
            
        if prompt := st.chat_input(f"{selected_doc} içinde arayın..."):
            st.session_state.messages.append({"role": "user", "content": prompt})
            chat_box.chat_message("user").markdown(prompt)
            with chat_box.chat_message("assistant"):
                with st.spinner("Taranıyor..."):
                    cevap = ask_local_rag(prompt, selected_doc, role)
                    st.markdown(cevap)
                    st.session_state.messages.append({"role": "assistant", "content": cevap})

    # Sağ Panel: Analiz Araçları
    with col_right:
        st.subheader("Analiz Araçları")
        st.markdown(f"<span style='font-size:14px; color:#666;'>Aktif Kapsam: <b>{selected_doc}</b></span><br><br>", unsafe_allow_html=True)
        
        tools = {
            "Yönetici Özeti Çıkar": (tool_summarize_document, "Özetleniyor..."),
            "Uyumluluk Risk Analizi": (tool_extract_notes, "Riskler aranıyor..."),
            "Kurumsal Zaman Çizelgesi": (tool_generate_timeline, "Tarihler bulunuyor..."),
            "Finansal Terim Sözlüğü": (tool_generate_flashcards, "Terimler çıkarılıyor...")
        }
        
        for name, (func, spinner_msg) in tools.items():
            if st.button(name, use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": f"Lütfen '{selected_doc}' için {name.lower()}."})
                with st.spinner(spinner_msg):
                    st.session_state.messages.append({"role": "assistant", "content": func(selected_doc, role)})
                st.rerun()
                
        st.divider()
        if st.button("Sohbeti Temizle", type="primary", use_container_width=True):
            st.session_state.messages = []
            st.rerun()

if st.session_state.logged_in:
    main_app()
else:
    login()