from langchain_community.document_loaders import PyMuPDFLoader, WebBaseLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
import os
import re

# Tablo çıkarımı için opsiyonel kütüphane kontrolü
try:
    import pdfplumber
    PDFPLUMBER_VAR = True
except ImportError:
    PDFPLUMBER_VAR = False
    print("⚠️ pdfplumber kurulu değil. Tablolar düz metin olarak işlenecek.")

print("📥 Veri yükleme (Ingestion) modülü başlatılıyor...")
embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")

# Veritabanı yolları
db_genel = os.path.join(os.path.dirname(__file__), "..", "chroma_db_genel")
db_gizli = os.path.join(os.path.dirname(__file__), "..", "chroma_db_gizli")

def get_paths(role):
    """Kullanıcı rolüne göre veri ve veritabanı yollarını döndürür."""
    if role == "Üst Düzey Yönetici":
        data_dir = os.path.join(os.path.dirname(__file__), "..", "data_gizli")
        return data_dir, db_gizli
    data_dir = os.path.join(os.path.dirname(__file__), "..", "data_genel")
    return data_dir, db_genel

# Metin parçalama ayarları
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1500,
    chunk_overlap=300,
    separators=["\n\nMADDE", "\n\nMadde", "\n\n", "\n", ". ", " ", ""],
)

# Başlık tespiti için regex
BASLIK_PATTERN = re.compile(
    r"(MADDE\s+\d+[\.\-–]?.{0,80}|Madde\s+\d+[\.\-–]?.{0,80}|^[A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ\s]{5,60}$)",
    re.MULTILINE,
)

def _tag_sections(full_text: str, chunks: list):
    """Her chunk'a ilgili başlığı etiketler."""
    headings = [(m.start(), m.group(0).strip()[:80]) for m in BASLIK_PATTERN.finditer(full_text)]
    if not headings:
        for c in chunks:
            c.metadata["section"] = "Genel"
        return chunks

    for c in chunks:
        pos = full_text.find(c.page_content[:60]) if c.page_content else -1
        current_heading = "Genel"
        if pos != -1:
            for start, heading in headings:
                if start <= pos:
                    current_heading = heading
                else:
                    break
        c.metadata["section"] = current_heading
    return chunks

# Madde numarası tespiti için regex
MADDE_NO_PATTERN = re.compile(r"\bMADDE\s+(\d+)\b", re.IGNORECASE)

def _tag_madde_numbers(chunks):
    """Chunk'lara madde numaralarını etiketler."""
    for c in chunks:
        no_listesi = sorted(set(MADDE_NO_PATTERN.findall(c.page_content)))
        c.metadata["madde_no"] = ",".join(no_listesi)
    return chunks

def _extract_tables(file_path, dosya_adi):
    """PDF içindeki tabloları çıkarır."""
    table_docs = []
    if not PDFPLUMBER_VAR:
        return table_docs
    try:
        with pdfplumber.open(file_path) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                for table in page.extract_tables():
                    if not table or len(table) < 2:
                        continue
                    satirlar = [" | ".join([(hucre or "").strip().replace("\n", " ") for hucre in row]) for row in table]
                    tablo_metni = "\n".join(satirlar)
                    if len(tablo_metni.strip()) >= 10:
                        table_docs.append(Document(
                            page_content=tablo_metni,
                            metadata={"source": dosya_adi, "section": f"TABLO (Sayfa {page_num})", "content_type": "table", "madde_no": ""}
                        ))
    except Exception as e:
        print(f"⚠️ Tablo çıkarımı hatası: {e}")
    return table_docs

def _footer_header_temizle(documents, esik_oran=0.5):
    """Tekrar eden footer/header satırlarını temizler."""
    if len(documents) < 3:
        return documents

    satir_sayaci = {}
    for d in documents:
        for s in set(s.strip() for s in d.page_content.split("\n") if s.strip()):
            satir_sayaci[s] = satir_sayaci.get(s, 0) + 1

    toplam_sayfa = len(documents)
    tekrar_eden_satirlar = {s for s, adet in satir_sayaci.items() if adet / toplam_sayfa >= esik_oran and len(s) < 120}

    for d in documents:
        temiz_satirlar = [s for s in d.page_content.split("\n") if s.strip() not in tekrar_eden_satirlar and not re.fullmatch(r"\s*\d{1,4}\s*", s)]
        d.page_content = "\n".join(temiz_satirlar)

    return documents

def process_and_ingest_data(file_path, role="Standart Personel"):
    """PDF verilerini işler ve veritabanına ekler."""
    _, target_db = get_paths(role)
    dosya_adi = os.path.basename(file_path)

    loader = PyMuPDFLoader(file_path)
    documents = loader.load()

    if not documents or not any(len(d.page_content.strip()) > 20 for d in documents):
        print(f"⚠️ {file_path} okunamadı (taranmış olabilir).")
        return

    documents = _footer_header_temizle(documents)
    full_text = "\n\n".join(d.page_content for d in documents)

    chunks = text_splitter.split_documents(documents)
    chunks = _tag_madde_numbers(_tag_sections(full_text, chunks))
    for c in chunks:
        c.metadata.update({"source": dosya_adi, "content_type": "text"})

    chunks.extend(_extract_tables(file_path, dosya_adi))

    Chroma.from_documents(chunks, embeddings, persist_directory=target_db).persist()
    print(f"✅ {dosya_adi} başarıyla '{role}' kasasına işlendi!")

def process_and_ingest_url(url, role="Standart Personel"):
    """Web içeriğini işler ve veritabanına ekler."""
    data_dir, target_db = get_paths(role)
    os.makedirs(data_dir, exist_ok=True)

    loader = WebBaseLoader(url)
    documents = loader.load()

    if not documents:
        print(f"⚠️ {url} adresinden metin alınamadı.")
        return

    safe_name = f"web_{re.sub(r'[^A-Za-z0-9]', '_', url.split('://')[-1])[:40]}.txt"
    with open(os.path.join(data_dir, safe_name), "w", encoding="utf-8") as f:
        f.write(documents[0].page_content)

    full_text = documents[0].page_content
    chunks = text_splitter.split_documents(documents)
    chunks = _tag_madde_numbers(_tag_sections(full_text, chunks))
    for c in chunks:
        c.metadata.update({"source": safe_name, "content_type": "text"})

    Chroma.from_documents(chunks, embeddings, persist_directory=target_db).persist()
    print(f"✅ URL başarıyla '{role}' kasasına işlendi!")