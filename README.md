# Mevzuat Asistanı

[Türkçe](README.tr.md)

A RAG (Retrieval-Augmented Generation) assistant that answers questions about Turkish banking regulations, using the documents you upload.

> A personal project I built during my internship at VakıfBank. It is not an official product of the bank and contains no bank data. Answers are not legal advice.

![Main screen](docs/images/main.png)

![Articles found in the selected document](docs/images/answer.png)

## Features

- **Question answering over documents:** the model is told to answer only from the passages found in the documents.
- **Search made for regulations:** article numbers and section titles are tagged, and results are re-ranked with them.
- **Adding sources:** PDF files or web pages. Tables in PDFs are extracted separately.
- **Role-based access:** general and confidential documents live in two separate vector databases. Only the manager role can search the confidential one.
- **Analysis tools:** executive summary, compliance risks, timeline and a glossary of financial terms.

## How it works

```mermaid
flowchart LR
    A[PDF or web page] --> B[Split into chunks]
    B --> C[Tag articles and sections]
    C --> D[(ChromaDB)]
    Q[Question] --> E[Similarity search]
    D --> E
    E --> F[Re-rank by article and keywords]
    F --> G[LLM answer]
```

## Built with

| Layer | Technology |
|---|---|
| Interface | Streamlit |
| RAG | LangChain |
| Vector database | ChromaDB |
| Embeddings | paraphrase-multilingual-MiniLM-L12-v2 |
| Language model | openai/gpt-oss-120b (Groq API) |
| PDF processing | PyMuPDF, pdfplumber |

## Getting started

```bash
git clone https://github.com/eliftrnl/mevzuat-asistani.git
cd mevzuat-asistani
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Add your Groq API key and a demo password to `.env`, then start the app:

```bash
streamlit run app.py
```

Sign in as `admin` (manager) or `uzman` (standard user) with the `APP_PASSWORD` value from `.env`.

The vector database is not in the repository. On first use, upload the sample PDFs from `data_genel/` in the app.

## Project structure

```
app.py                        Interface, sign-in and roles
src/data_ingestion.py         Reading, splitting and tagging documents
src/retrieval_generation.py   Search, question answering and analysis tools
data_genel/                   Sample regulation documents
```

## Limitations

The sign-in screen is for demo purposes only. It is not a real authentication system.
