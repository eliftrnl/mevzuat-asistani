# Mevzuat Asistanı

[English](README.md)

Bankacılık mevzuatı belgeleri üzerinde Türkçe soru-cevap ve analiz yapan, RAG (Retrieval-Augmented Generation) tabanlı bir Streamlit uygulaması.

> VakıfBank'taki stajım döneminde geliştirdiğim kişisel bir projedir. Bankanın resmi ürünü değildir ve banka verisi içermez. Yanıtlar hukuki tavsiye değildir.

## Ekran görüntüleri

![Ana ekran](docs/images/main.png)

![Belgeden bulunan maddeler](docs/images/answer.png)

## Özellikler

- **Belge üzerinden soru-cevap:** Yanıtlar, yüklenen belgelerden bulunan bölümlere dayanarak üretilir.
- **Mevzuata uygun arama:** Madde numaraları ve bölüm başlıkları etiketlenir, arama sonuçları bunlara göre yeniden sıralanır.
- **Belge ekleme:** PDF dosyaları veya web adresleri eklenebilir. PDF'lerdeki tablolar ayrıca çıkarılır.
- **Rol bazlı erişim:** Genel ve gizli belgeler iki ayrı vektör veritabanında tutulur. Gizli belgelerde yalnızca yönetici rolü arama yapabilir.
- **Analiz araçları:** Yönetici özeti, uyumluluk risk analizi, zaman çizelgesi ve finansal terim sözlüğü.

## Kullanılan teknolojiler

| Katman | Teknoloji |
|---|---|
| Arayüz | Streamlit |
| RAG | LangChain |
| Vektör veritabanı | ChromaDB |
| Embedding | paraphrase-multilingual-MiniLM-L12-v2 |
| Dil modeli | openai/gpt-oss-120b (Groq API) |
| PDF işleme | PyMuPDF, pdfplumber |

## Kurulum

```bash
git clone https://github.com/eliftrnl/mevzuat-asistani.git
cd mevzuat-asistani
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

`.env` dosyasına Groq API anahtarını ve giriş için kullanacağın demo şifresini yaz, sonra uygulamayı başlat:

```bash
streamlit run app.py
```

Giriş için kullanıcı adı `admin` (yönetici) veya `uzman` (standart personel), şifre ise `.env` dosyasındaki `APP_PASSWORD` değeridir.

Vektör veritabanı repoda yer almaz. İlk kullanımda `data_genel/` klasöründeki örnek PDF'leri uygulamanın **Kaynak Yönetimi** bölümünden yükle.

## Proje yapısı

```
app.py                        Arayüz, giriş ve roller
src/data_ingestion.py         Belge okuma, parçalama, etiketleme
src/retrieval_generation.py   Arama, soru-cevap ve analiz araçları
data_genel/                   Örnek mevzuat belgeleri
```

## Sınırlamalar

Giriş ekranı demo amaçlıdır, gerçek bir kimlik doğrulama sistemi değildir.
