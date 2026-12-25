from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from dotenv import load_dotenv
import os
import re

# ==========================================
# API ANAHTARI (Sistemin Buluta Bağlandığı Yer)
# ==========================================
load_dotenv(override=True)
if not os.getenv("GROQ_API_KEY"):
    raise RuntimeError("Lütfen GROQ_API_KEY ortam değişkenini ayarlayın.")

print("🔍 Modeller yükleniyor...")
embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

# ==========================================
# ÇİFT MOTOR MİMARİSİ (GPT-OSS 120B - ÜCRETSİZ API)
# ==========================================
llm_chat = ChatGroq(model="openai/gpt-oss-120b", temperature=0.0)
llm_json = ChatGroq(model="openai/gpt-oss-120b", temperature=0.0).bind(response_format={"type": "json_object"})

# Veritabanı yolları
db_genel = os.path.join(os.path.dirname(__file__), "..", "chroma_db_genel")
db_gizli = os.path.join(os.path.dirname(__file__), "..", "chroma_db_gizli")

# ==========================================
# YENİ YETKİ MİMARİSİ (RBAC - Hiyerarşik Kasa)
# ==========================================
def get_dbs(role="Standart Personel"):
    """Role göre ilgili veritabanlarını (kasaları) döndürür."""
    dbs = [Chroma(persist_directory=db_genel, embedding_function=embeddings)]
    if role == "Üst Düzey Yönetici":
        dbs.append(Chroma(persist_directory=db_gizli, embedding_function=embeddings))
    return dbs

# ==========================================
# ÇOKLU KASA ARAMA MOTORU (HARD-FILTERING)
# ==========================================
def perform_search(dbs, query, selected_document, k=8, fetch_k=30):
    """Belirtilen sorguyu veritabanlarında arar ve gelişmiş mantıkla puanlar."""
    results = []
    for db in dbs:
        filter_dict = {"source": selected_document} if selected_document and selected_document != "Tüm Belgeler" else None
        results.extend(db.similarity_search(query, k=fetch_k, filter=filter_dict))

    query_upper = query.upper()
    hedef_madde_match = re.search(r'MADDE\s*(\d+)', query_upper.replace("MADDE", "MADDE "))
    hedef_madde = hedef_madde_match.group(1) if hedef_madde_match else None

    def score_doc(doc):
        score = sum(5 for word in query.split() if len(word) > 3 and re.sub(r'[^A-Z0-9]', '', word.upper()) in doc.page_content.upper())
        if "SAYGINLIK" in query_upper and "SAYGINLIK VE GÜVENİLİRLİK" in doc.page_content.upper(): score += 100
        if "IHBAR" in query_upper and "İHBAR" in doc.page_content.upper(): score += 100
        if hedef_madde:
            score += 300 if hedef_madde in (doc.metadata.get("madde_no", "")).split(",") else -10
        section = doc.metadata.get("section", "")
        if section and any(len(w) > 3 and w.upper() in section.upper() for w in query.split()): score += 20
        return score

    return sorted(results, key=score_doc, reverse=True)[:k]

def route_question(query):
    """Sorunun bankacılık mevzuatıyla mı yoksa genel kültürle mi ilgili olduğunu belirler."""
    if any(word in query.lower() for word in ["pdf", "belge", "mevzuat", "banka", "bddk", "madde", "limit", "kural"]):
        return "BANKA"
    karar = llm_chat.invoke(f"Soru bankacılık veya kurum kurallarıyla ilgiliyse 'BANKA', günlük sohbetse 'GENEL' yaz. Soru: {query}").content.strip().upper()
    return "GENEL" if "GENEL" in karar else "BANKA"

def _format_context(results):
    """Arama sonuçlarını okunaklı bir bağlam metnine dönüştürür."""
    return "\n\n---\n\n".join(f"[Kaynak: {d.metadata.get('source')} | Bölüm: {d.metadata.get('section')}]\n{d.page_content}" for d in results)

# ==========================================
# ANA SOHBET MOTORU (RAG)
# ==========================================
def ask_local_rag(query, selected_document=None, role="Standart Personel"):
    """Kullanıcı sorusuna bağlam üzerinden cevap verir."""
    soru_tipi = "BANKA" if selected_document and selected_document != "Tüm Belgeler" else route_question(query)

    if soru_tipi == "GENEL":
        cevap = llm_chat.invoke(f"Soru: {query}\nSen Türkçe asistanısın. İngilizce YASAK. Sadece Türkçe cevap ver.").content.strip()
        return f"İşte genel bilgimle bulduğum cevap: {cevap}"
    
    dbs = get_dbs(role)
    
    if any(q in query.lower() for q in ["tablo", "çizelge"]) and "tarih" not in query.lower():
        tablolar = []
        for db in dbs:
            filter_dict = {"$and": [{"source": selected_document}, {"content_type": "table"}]} if selected_document and selected_document != "Tüm Belgeler" else {"content_type": "table"}
            tablolar.extend(db.get(where=filter_dict).get("documents", []))
        return "İşte belgedeki tablo(lar):\n\n" + "\n\n---\n\n".join(tablolar) if tablolar else "⚠️ Tablo bulunamadı."

    results = perform_search(dbs, query, selected_document)
    if not results:
        return "⚠️ Erişim reddedildi veya belge bulunamadı."

    if any(k in query.lower() for k in ["aynen", "tam metnini", "birebir", "değiştirmeden"]):
        return f"İşte belgeden birebir alınan metin:\n\n{_format_context(results[:2])}"

    prompt = f"""Sen kıdemli bir mevzuat ve uyum uzmanısın.
SADECE aşağıdaki METİN bölümünde verilen resmi kaynakları kullanarak SORU'yu yanıtla. 
Yorum katma, bilgi uydurma. Cevap metinde yoksa sadece 'Bu belgede cevap bulunmamaktadır.' de.

METİN:
{_format_context(results)}

SORU: {query}
CEVAP:"""
    
    return f"İşte mevzuattan bulduğum cevap:\n{llm_chat.invoke(prompt).content.strip()}"

# ==========================================
# PYDANTIC ŞEMALARI (JSON Yapılandırması)
# ==========================================

class OzetBolumu(BaseModel):
    baslik: str = Field(description="Kategori başlığı (Örn: Amaç, Kredi Sınırları)")
    maddeler: list[str] = Field(description="Maddeler halinde açıklamalar")

class OzetSifikasi(BaseModel): bolumler: list[OzetBolumu]
class RiskSifikasi(BaseModel): riskler: list[str]
class ZamanCizelgesiOgesi(BaseModel): sure_veya_tarih: str; olay_aciklamasi: str
class ZamanCizelgesiSifikasi(BaseModel): olaylar: list[ZamanCizelgesiOgesi]
class TerimOgesi(BaseModel): terim: str; tanim: str
class TerimSozluguSifikasi(BaseModel): terimler: list[TerimOgesi]

# ==========================================
# JSON ARAÇLARI YARDIMCI FONKSİYONU
# ==========================================
def _run_json_tool(role, doc, search_terms, pydantic_model, prompt_template, result_key, formatter):
    """Ortak JSON analiz ve parse mantığını çalıştırır."""
    results = perform_search(get_dbs(role), search_terms, doc, k=10 if result_key == "bolumler" else 8)
    if not results: return "⚠️ Yeterli metin bulunamadı."
    
    parser = JsonOutputParser(pydantic_object=pydantic_model)
    prompt = PromptTemplate(template=prompt_template, input_variables=["metin"], partial_variables={"format_instructions": parser.get_format_instructions()})
    
    try:
        sonuc = (prompt | llm_json | parser).invoke({"metin": _format_context(results)})
        items = sonuc.get(result_key, [])
        if not items and isinstance(sonuc, dict):
            for k, v in sonuc.items():
                if isinstance(v, list): items = v; break
        return formatter(items) if items else "⚠️ Geçerli veri çıkarılamadı."
    except Exception as e:
        return f"⚠️ Analiz hatası: {e}"

# ==========================================
# ANALİZ ARAÇLARI (TOOLS)
# ==========================================

def tool_summarize_document(selected_document=None, role="Standart Personel"):
    prompt = """Yönetim kurulu için KATEGORİLERE AYRILMIŞ profesyonel bir özet hazırla.
Rakamları ve oranları ASLA karıştırma. SADECE TÜRKÇE YAZ.
{format_instructions}
METİN:
{metin}"""
    def formatter(items):
        lines = []
        for b in items:
            if isinstance(b, dict):
                baslik = b.get("baslik", "") or b.get("title", "")
                maddeler = b.get("maddeler", []) or b.get("items", [])
                if baslik: lines.append(f"### {baslik}")
                if isinstance(maddeler, list): lines.extend(f"* {m}" for m in maddeler)
                lines.append("")
        return "📄 **Yönetici Özeti:**\n\n" + "\n".join(lines)
    return _run_json_tool(role, selected_document, "amaç kapsam yükümlülükler şartlar", OzetSifikasi, prompt, "bolumler", formatter)

def tool_extract_notes(selected_document=None, role="Standart Personel"):
    prompt = """Belgedeki kritik YASAL LİMİTLERİ çıkar. İfadeleri 'aşamaz', 'zorundadır' gibi net bitir.
{format_instructions}
METİN:
{metin}"""
    def formatter(items):
        satirlar = []
        for r in items:
            if isinstance(r, str):
                satirlar.append(f"⚠️ {r}")
            elif isinstance(r, dict):
                aciklama = r.get("description", "") or r.get("risk", "") or " ".join(str(v) for v in r.values())
                satirlar.append(f"⚠️ {aciklama}")
        gecerli_satirlar = [s for s in satirlar if len(s) > 5]
        return "İşte önemli BDDK uyumluluk riskleri:\n\n" + "\n\n".join(gecerli_satirlar[:5])
    return _run_json_tool(role, selected_document, "risk yasak limit ceza", RiskSifikasi, prompt, "riskler", formatter)

def tool_generate_timeline(selected_document=None, role="Standart Personel"):
    prompt = """Rakamsal süreleri (15 gün, 6 ay vb.) ve tarihleri olaylarıyla bul.
{format_instructions}
METİN:
{metin}"""
    def formatter(items):
        satirlar = [f"🗓️ **{o.get('sure_veya_tarih', '')}**: {o.get('olay_aciklamasi', '')}" for o in items if isinstance(o, dict)]
        return "İşte kurumsal zaman çizelgesi:\n\n" + "\n\n".join(s for s in satirlar if "**: " in s)
    return _run_json_tool(role, selected_document, "tarih süre ay yıl", ZamanCizelgesiSifikasi, prompt, "olaylar", formatter)

def tool_generate_flashcards(selected_document=None, role="Standart Personel"):
    prompt = """3 teknik bankacılık veya hukuk terimini seç ve açıkla.
{format_instructions}
METİN:
{metin}"""
    def formatter(items):
        satirlar = []
        for t in items:
            if isinstance(t, dict):
                terim = t.get('terim', '') or t.get('term', '')
                tanim = t.get('tanim', '') or t.get('definition', '')
                if terim and tanim:
                    satirlar.append(f"🏦 **{terim}**\n💡 {tanim}")
        gecerli_satirlar = [s for s in satirlar if len(s) > 10]
        return "İşte finansal terim sözlüğü:\n\n" + "\n\n---\n\n".join(gecerli_satirlar[:3])
    return _run_json_tool(role, selected_document, "tanım ifade eder", TerimSozluguSifikasi, prompt, "terimler", formatter)