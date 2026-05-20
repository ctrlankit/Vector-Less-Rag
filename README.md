# VectorlessRag

`VectorlessRag` is a FastAPI-based RAG service that answers questions from structured documents without using a vector database. Instead of embeddings, it fetches a document tree from PageIndex, asks an LLM to choose the most relevant node IDs, and then generates a grounded answer from the matched sections.

## How It Works

For each query, the application:

1. Loads a document tree from PageIndex.
2. Compresses the tree into a lightweight structure with node IDs, titles, page numbers, and short summaries.
3. Prompts the LLM to select the minimum set of node IDs that directly answer the question.
4. Expands those nodes into full context.
5. Generates the final answer using only that context.

This keeps retrieval simple and transparent while avoiding vector indexing.

## Current API

### `POST /query`

Accepts a `query` string and returns:

- `answer`: final grounded response
- `node_list`: node IDs selected by the retrieval prompt
- `thinking`: optional reasoning text if returned by the model

Example request:

```bash
curl -X POST "http://127.0.0.1:8000/query?query=What%20is%20the%20annual%20leave%20policy%3F"
```

Example response:

```json
{
  "success": true,
  "data": {
    "answer": "Employees are entitled to ...",
    "node_list": ["0012"],
    "thinking": ""
  }
}
```

## Project Structure

```text
app/
  api/v1/endpoint.py        FastAPI route for `/query`
  config/setting.py         Environment-based settings
  core/logger.py            File logger setup
  ingestion/                Loaders for PDF, DOCX, and Excel files
  services/llm_provider.py  LLM provider configuration
  services/page_index.py    PageIndex document/tree utilities
  services/pipeline.py      End-to-end retrieval and answer pipeline
  services/prompt_provider.py
data/
  raw/                      Source files
  processed/                File hash tracking
logs/                       Daily application logs
main.py                     FastAPI app entrypoint
```

## Requirements

- Python 3.10+
- A PageIndex API key
- A Groq API key

The current implementation uses Groq through `langchain_groq` and PageIndex for document tree retrieval.

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. If `langchain-groq` is not already available in your environment, install it:

```bash
pip install langchain-groq
```

4. Create a `.env` file in the project root.

Recommended `.env` values:

```env
PAGEINDEX_API_KEY=your_pageindex_api_key
GROQ_API_KEY=your_groq_api_key
LLM_PROVIDER=groq
LLM_MODEL=llama-3.3-70b-versatile

LANGFUSE_SECRET_KEY=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_BASE_URL=
```

## Running the App

Start the API with Uvicorn:

```bash
uvicorn main:app --reload
```

Once running:

- API root: `http://127.0.0.1:8000/`
- Swagger UI: `http://127.0.0.1:8000/docs`

## Retrieval Flow Details

The main pipeline lives in `app/services/pipeline.py`.

- `get_document_tree(doc_id)` fetches the hierarchical document structure from PageIndex.
- `compress(nodes)` reduces the tree to a token-efficient representation.
- The retrieval prompt asks the LLM to return JSON with a `node_list`.
- `find_nodes_by_ids(...)` expands those selected nodes back into full text context.
- A second prompt produces the final answer using only the retrieved context.

## Document Ingestion Helpers

The repository includes lightweight loaders for:

- PDF via PyMuPDF
- DOCX via `python-docx`
- Excel via pandas

These helpers are located under `app/ingestion/`. They are useful for local preprocessing workflows, but the active query pipeline currently retrieves documents from PageIndex rather than reading directly from `data/raw/` during request handling.

## Logging

Application logs are written to:

```text
logs/app-DD-MM-YYYY.log
```

The logger is configured in `app/core/logger.py`.

## Current Limitations

- The pipeline currently uses a hard-coded `doc_id` in [app/services/pipeline.py](/d:/Python%20projects/ai-training-python/VectorlessRag/app/services/pipeline.py:10).
- `LLM_PROVIDER` currently supports only `groq`.
- The `/query` endpoint accepts the question as a query parameter, not a JSON request body.
- Langfuse environment variables exist in settings but are not currently used in the request pipeline.
- `.env.example` is empty and should be populated if you want a reusable onboarding template.

## Example Development Flow

1. Upload and index your source document in PageIndex.
2. Copy the resulting `doc_id`.
3. Replace the current hard-coded `doc_id` in `app/services/pipeline.py`.
4. Run the API locally.
5. Send queries to `/query`.

## Future Improvements

- Move `doc_id` to configuration or per-request input.
- Add request/response schemas with Pydantic models.
- Support multiple LLM providers.
- Add tests for JSON extraction, tree parsing, and node selection flow.
- Add a document ingestion endpoint instead of relying on manual setup.
