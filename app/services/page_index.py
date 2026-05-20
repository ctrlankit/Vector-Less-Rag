import asyncio
import json
from pathlib import Path

from pageindex import PageIndexAPIError, PageIndexClient
from app.config.setting import Settings

pi_client = PageIndexClient(api_key=Settings.PAGEINDEX_API_KEY)


def format_submission_result(result: dict) -> str:
    document = result.get("document", {})
    formatted = {
        "doc_id": result.get("doc_id"),
        "status": result.get("status"),
        "document": {
            "name": document.get("name"),
            "description": document.get("description"),
            "page_count": document.get("pageNum"),
            "created_at": document.get("createdAt"),
            "folder_id": document.get("folderId"),
        },
    }
    return json.dumps(formatted, indent=2)


async def submit_document(
    path: str,
    poll_interval: float = 2.0,
    timeout: float = 120.0,
):
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Document not found: {path}")

    if not Settings.PAGEINDEX_API_KEY:
        raise ValueError("PAGEINDEX_API_KEY is not configured.")

    try:
        result = pi_client.submit_document(str(file_path))
        doc_id = result["doc_id"]
    except KeyError as exc:
        raise ValueError("PageIndex response did not include a doc_id.") from exc
    except PageIndexAPIError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Failed to submit document: {file_path.name}") from exc

    elapsed = 0.0
    last_status = "queued"

    while elapsed <= timeout:
        document = pi_client.get_document(doc_id)
        last_status = document.get("status", "unknown")

        if last_status == "completed":
            return {
                "doc_id": doc_id,
                "status": last_status,
                "document": document,
                "submission": result,
            }

        if last_status == "failed":
            raise RuntimeError(f"Document processing failed for doc_id={doc_id}.")

        await asyncio.sleep(poll_interval)
        elapsed += poll_interval

    raise TimeoutError(
        f"Timed out waiting for document processing. doc_id={doc_id}, last_status={last_status}"
    )


async def get_document(doc_id: str):
    result = pi_client.get_document(doc_id)
    return result


async def get_document_tree(doc_id: str):
    result = pi_client.get_tree(doc_id, node_summary=True)
    return result


def print_tree(nodes, indent=0):
    """Recursively print tree titles for a visual overview."""
    for node in nodes:
        prefix = "  " * indent + ("└─ " if indent > 0 else "")
        page = node.get("page_index", "?")
        print(f"{prefix}[{node['node_id']}] {node['title']}  (p.{page})")
        if node.get("nodes"):
            print_tree(node["nodes"], indent + 1)


## Compress tree to save tokens
def compress(nodes):
    out = []
    for n in nodes:
        text_preview = (
            n.get("summary")
            or n.get("prefix_summary")
            or n.get("text", "")
        )

        entry = {
            "node_id": n["node_id"],
            "title": n["title"],
            "page": n.get("page_index", "?"),
            "text_preview": text_preview[:300],
        }
        if n.get("nodes"):
            entry["children"] = compress(n["nodes"])
        out.append(entry)
    return out


def find_nodes_by_ids(tree: list, target_ids: list) -> list:
    """Recursively walk the tree and collect nodes matching target_ids."""
    found = []
    for node in tree:
        if node["node_id"] in target_ids:
            found.append(node)
        if node.get("nodes"):
            found.extend(find_nodes_by_ids(node["nodes"], target_ids))
    return found


if __name__ == "__main__":
    get_document = asyncio.run(get_document_tree("pi-cmp8idivp000801qzn7qtc5ft"))
    print(json.dumps(get_document, indent=2))
